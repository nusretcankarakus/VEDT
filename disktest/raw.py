"""Block-device engine with separate laboratory and operator-authorized modes."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets
import re
import shutil
import subprocess
import time

from . import REPORT_VERSION, RELEASE
from .device import PinnedDevice, SafetyError, require_lab
from .engine import DeadlineExceeded
from .fio import FioError, FioDataMismatch, _stop, parse_result
from .safety import Authorization, Identity
from .smart import read_smart
from .progress import Progress


class ThermalLimit(RuntimeError):
    pass


@dataclass(frozen=True)
class RawSettings:
    target: Identity
    allow_destroy: bool = False
    laboratory: bool = False
    timeout_seconds: float = 300
    stall_seconds: float = 30
    maximum_temperature_c: float = 70
    mixed_operations: int = 256
    inject_corruption: bool = False
    idle_observation_seconds: float = 0
    cooling_seconds: float = 0
    read_only: bool = False
    monitor_only: bool = False

    def validate(self, confirmation):
        if any(type(value) is not str or not value.strip() for value in
               (self.target.serial, self.target.model)) or type(self.target.size_bytes) is not int or type(self.target.wwn) is not str:
            raise ValueError('Hedefin seri/model/kapasite alanları eksik veya kimlik türü geçersiz.')
        if type(self.read_only) is not bool or type(self.monitor_only) is not bool or (self.read_only and self.inject_corruption):
            raise SafetyError('Test modu geçersiz.')
        if self.allow_destroy is not (not self.read_only) or type(self.laboratory) is not bool:
            raise SafetyError('Veri silme yetkisi açıkça gerekli.')
        if confirmation != self.target.serial or not confirmation:
            raise SafetyError('Seri numarası onayı eşleşmiyor.')
        if self.laboratory and self.target.serial not in {'DT-RAW-SATA1', 'DT-RAW-NVME1'}:
            raise SafetyError('Bu sürüm yalnızca iki dosya tabanlı QEMU hedefini kabul eder.')
        if self.laboratory and self.target.size_bytes != 64 * 1024**2:
            raise SafetyError('Laboratuvar hedefi tam 64 MiB olmalı.')
        if self.target.size_bytes < 64 * 1024**2 or self.target.size_bytes % 512:
            raise SafetyError('Hedef en az 64 MiB ve sektör hizalı olmalı.')
        if self.inject_corruption and not self.laboratory:
            raise SafetyError('Kontrollü bozulma yalnızca laboratuvarda kullanılabilir.')
        for value, low, high in [(self.timeout_seconds, 1, 604800), (self.stall_seconds, 2, 120),
                                  (self.idle_observation_seconds, 0, 120), (self.cooling_seconds, 0, 120),
                                  (self.maximum_temperature_c, 30, 90)]:
            if type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError('Geçersiz laboratuvar süre/sıcaklık sınırı.')
        if type(self.mixed_operations) is not int or not 1 <= self.mixed_operations <= 4096:
            raise ValueError('Karışık işlem sayısı 1-4096 olmalı.')
        if type(self.inject_corruption) is not bool:
            raise ValueError('Hata enjeksiyonu yalnızca boolean olabilir.')


def capacity_ranges(size, sector):
    """Exact coverage, large sequential body and a separately aligned tail."""
    if sector not in (512, 4096) or size < 64 * 1024**2 or size % sector:
        raise ValueError('Geçersiz kapasite/sektör hizası.')
    large = 1024**2
    body = size // large * large
    ranges = [{'offset': 0, 'size': body, 'bs': large, 'verify_interval': 65536}]
    tail = size - body
    if tail:
        block = 65536
        while tail % block:
            block //= 2
        if block < sector:
            raise ValueError('Son bölüm sektör hizalı değil.')
        ranges.append({'offset': body, 'size': tail, 'bs': block, 'verify_interval': block})
    return ranges


def load_settings(path):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    try:
        data['target'] = Identity(**data['target'])
        return RawSettings(**data)
    except (TypeError, KeyError) as exc:
        raise ValueError('Laboratuvar yapılandırması geçersiz.') from exc


def persistent_reports(path):
    path.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(['findmnt', '--json', '--evaluate', '--target', str(path.resolve()),
                             '--output', 'SOURCE,FSTYPE'], capture_output=True,
                            text=True, timeout=10, check=True)
    fs = json.loads(result.stdout)['filesystems'][0]
    if fs['fstype'] not in {'ext4', 'xfs', 'vfat', 'exfat', 'ntfs3'} or not fs['source'].startswith('/dev/'):
        raise SafetyError('Ham test için kalıcı, yerel blok aygıtındaki rapor alanı gerekli.')
    if shutil.disk_usage(path).free < 16 * 1024**2:
        raise SafetyError('Rapor alanında boş yer yetersiz.')


def smart_delta(before, after):
    changes = {}
    warnings = []
    for key in ('media_errors', 'num_err_log_entries', 'critical_warning'):
        old = before.get('raw', {}).get('nvme_smart_health_information_log', {}).get(key)
        new = after.get('raw', {}).get('nvme_smart_health_information_log', {}).get(key)
        if type(old) is int and type(new) is int:
            changes[key] = {'before': old, 'after': new, 'delta': new - old}
            if new < old:
                warnings.append('SMART sayacı geriledi: ' + key)
    def ata(raw):
        return {row['id']: row.get('raw', {}).get('value')
                for row in raw.get('ata_smart_attributes', {}).get('table', []) if 'id' in row}
    old_ata = ata(before.get('raw', {}))
    new_ata = ata(after.get('raw', {}))
    for code in (5, 187, 188, 196, 197, 198, 199):
        old, new = old_ata.get(code), new_ata.get(code)
        if type(old) is int and type(new) is int:
            changes[f'ata_{code}'] = {'before': old, 'after': new, 'delta': new - old}
            if new < old:
                warnings.append(f'SMART sayacı geriledi: ATA {code}')
    return changes, warnings


def run_raw(settings, confirmation, reports, event=lambda _: None, *, accept_data_loss=False, options=None):
    settings.validate(confirmation)
    if settings.laboratory:
        require_lab()
    elif not settings.read_only and accept_data_loss is not True:
        raise SafetyError('Operatörün açık veri silme onayı gerekli.')
    persistent_reports(reports)
    executable = shutil.which('fio')
    if not executable:
        raise RuntimeError('fio kurulu değil.')
    fio_version = subprocess.run([executable, '--version'], capture_output=True,
                                 text=True, timeout=10, check=True).stdout.strip()
    if not fio_version.startswith('fio-'):
        raise RuntimeError('Bulunan program Flexible I/O Tester değil.')
    started = time.monotonic()
    session = {
        'schema_version': 1, 'version': REPORT_VERSION, 'release': RELEASE, 'id': secrets.token_hex(12),
        'started_at': datetime.now(timezone.utc).isoformat(), 'mode': 'lab-raw' if settings.laboratory else 'raw-device',
        'physical_hardware_tested': False, 'virtual_block_target_tested': False,
        'identity_authorized': False, 'full_capacity_verified': False,
        'target': {'kind': 'qemu-block-device' if settings.laboratory else 'block-device', 'bytes': settings.target.size_bytes,
                   'identity': asdict(settings.target)},
        'settings': {**asdict(settings), 'scenario': 'lab-data-mismatch' if settings.inject_corruption else 'lab-raw'},
        'status': 'RUNNING', 'stages': [], 'fio_results': [], 'telemetry': [],
        'fio_version': fio_version, 'temperature_c': None, 'error': None,
        'warnings': ['LAB: Yalnızca 64 MiB dosya tabanlı QEMU blok aygıtı sınandı.',
                     'Hedef sanal diskin verileri silinir; fiziksel donanım kabulü yapılmadı.',
                     'Anlık I/O, Linux tamamlanan aygıt sayaçlarından alınır; başka aygıt I/O işlemleri ölçümü etkileyebilir.'],
    }
    if not settings.laboratory:
        session['settings']['scenario'] = 'raw-device'
        session['warnings'] = ['Geliştirme sürümü: fiziksel donanım kabulü henüz tamamlanmadı.',
                               'Test hedefinin tüm verileri silinir.']
    from .measure import Meter, system_info
    from .live_stats import Live
    live=Live()
    meter = Meter(settings.target.size_bytes)
    session['host'] = system_info()
    if settings.read_only:
        session['mode'] = 'read-only'
        session['settings']['scenario']='read-only'
        session['warnings'] = ['Salt okunur yüzey taraması. Yazma ve kapasite doğrulaması yapılmaz.']
    authorization = Authorization(settings.target, settings.allow_destroy, settings.read_only)
    temperature_samples = []
    progress = Progress(settings.target.size_bytes, settings.mixed_operations)
    stage_started = {}

    def publish(current=None, completed=0, phase=None, **values):
        now = time.monotonic()
        state = progress.snapshot(session['stages'], now-started, current, completed,
            now-stage_started[current] if current in stage_started else 0, phase)
        if not settings.laboratory and state['stage_index'] in (0,1):
            t=state['stage_elapsed_seconds']
            done=values.get('event_kind')=='end' and session['stages'][-1]['status']=='PASS'
            state.update(percent=100 if done else min(99.9,t*100/30),stage_bytes=completed,
                         stage_eta_seconds=0 if done else max(0,30-t))
        if current and values.get('event_kind') in ('begin','update'):
            live.sample(current,now-started,values.get('mib_per_s'),values.pop('sample_dt',0),meter.drop)
        values['live']=live.snapshot(now-started)
        values['profile']=(options or {}).get('profile','')
        if 'nand' in session:
            from .f2 import view
            values['nand_view']=view(session['nand'],(expected or {}).get('controller'))
        event({**values, **state, 'nand_label': session.get('nand',{}).get('cell_type') or ('Belirsiz' if 'nand' in session else 'Bekliyor'), 'temperature_c': session['temperature_c']})
        return {key: state[key] for key in ('elapsed_seconds', 'eta_seconds', 'stage_elapsed_seconds', 'stage_eta_seconds',
            'overall_eta_seconds', 'overall_eta_provisional', 'overall_percent', 'percent')}


    def snapshot():
        if not options:return
        from .journal import checkpoint
        from .temperature import summarize
        session.update(profile=options['profile'],elapsed_seconds=time.monotonic()-started,
                       temperature_samples=temperature_samples,temperature_summary=summarize(temperature_samples),
                       performance=meter.summary(),account_name=options.get('form'))
        checkpoint(Path(reports),session)

    def check_time():
        if time.monotonic() - started >= settings.timeout_seconds:
            raise DeadlineExceeded('Toplam test süresi aşıldı.')

    def smart(device, phase='kontrol', stage=None):
        check_time()
        try:
            data = read_smart(device.path, timeout=3)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            data = {'health': 'UNKNOWN', 'temperature_c': None, 'acquisition_ok': False,
                    'raw': {}, 'messages': [str(exc)]}
        if phase == 'kontrol':
            session['smart_after' if session.get('smart_before') else 'smart_before'] = data
        try:
            changes,_=smart_delta(session.get('smart_before') or {},data)
        except (AttributeError,KeyError,TypeError):
            changes={}
        live.smart(data,changes)
        if hasattr(event,'smart_panel'):
            event.smart_panel(session.get('smart_before') or {},data)
        value = data['temperature_c']
        session['temperature_c'] = value
        temperature_samples.append({'elapsed_seconds': round(time.monotonic() - started, 3),
                                    'phase': phase, 'stage': stage, 'temperature_c': value})
        if not settings.monitor_only and value is not None and value >= settings.maximum_temperature_c:
            raise ThermalLimit(f'Sıcaklık sınırı: {value} C')
        if data['health'] == 'FAIL':
            raise FioError('SMART güncel arıza/eşik hatası bildiriyor.')
        return data

    try:
        publish(phase='Aygıt ve sıcaklık kontrolleri', event_kind='begin', mib_per_s=0)
        with PinnedDevice(authorization, laboratory=settings.laboratory, **({'read_only': True} if settings.read_only else {})) as device:
            session['identity_authorized'] = True
            session['device_path'] = str(device.path)
            session['logical_sector_bytes'] = device.logical_sector
            session['native_ids'] = device.native_ids()
            publish(phase='SMART sağlık bilgileri okunuyor', event_kind='begin', mib_per_s=0)
            before = smart(device)
            session['smart_before'] = before
            from .connection import connection_info
            session['connection'] = connection_info(device.path, before)
            from .nand import probe, sample_for
            expected = sample_for(settings.target.serial)
            if not settings.laboratory:
                publish(phase='NAND kimliği / TLC–QLC kontrolü', event_kind='begin', mib_per_s=0)
                session['nand'] = probe(device, expected)
                for field in ('expected','comparison','controller_comparison','manufacturer_comparison','model_comparison'):
                    session['nand'].pop(field,None)
                if options:
                    from .journal import write
                    def nand_log():
                        evidence=dict(serial=settings.target.serial,nand=session['nand'],
                                      before=before.get('raw',{}).get('ata_smart_error_log'),
                                      after=session.get('smart_post_nand',{}).get('raw',{}).get('ata_smart_error_log'))
                        write(Path(reports)/('nand-'+session['id']+'.json'),json.dumps(evidence,ensure_ascii=False).encode())
                    nand_log()
                session['smart_post_nand'] = smart(device,'NAND sonrası')
                if options:nand_log()
                if not session['nand'].get('cell_type'):
                    session['warnings'].append('NAND türü belirlenemedi.')
                device.boundary()
            snapshot()
            if options and not settings.read_only and not settings.laboratory and options['profile'] in ('NUMUNE','DAYANIKLILIK') and options.get('trim'):
                from .rest import prepare
                session['trim']=prepare(device,options,publish,smart,getattr(event,'keys',None))
                if (isinstance(session['trim'],dict) and expected and expected.get('controller')=='SM2259XT3'
                        and not session['nand'].get('cell_type')):
                    from .nand_transport import Reader
                    from .nand import evaluate
                    publish(phase='SM2259XT3 • TRIM sonrası R1/R5',event_kind='begin')
                    device.boundary()
                    try:
                        Reader(device).smi_after_trim(session['nand'])
                    except (OSError,ValueError) as exc:
                        session['nand']['errors'].append('R1/R5 • '+str(exc))
                    else:
                        session['nand']['method']='SMI R1/R5 • deneysel, fiziksel doğrulama gerekli'
                        session['nand']=evaluate(session['nand'])
                        session['warnings'].remove('NAND türü belirlenemedi.')
                        session['warnings'].append('R1/R5 NAND sonucu deneyseldir. Fiziksel doğrulama gerekli.')
                    device.boundary()
                    session['smart_post_nand']=smart(device,'R1/R5 sonrası')
                    nand_log()
                snapshot()
            if settings.idle_observation_seconds and before['temperature_c'] is not None:
                smart(device, 'boşta')
                publish(phase='Boşta sıcaklık gözlemi', event_kind='update', mib_per_s=0)
                idle_end = time.monotonic() + settings.idle_observation_seconds
                while time.monotonic() < idle_end:
                    check_time()
                    time.sleep(max(0, min(5, idle_end - time.monotonic())))
                    smart(device, 'boşta')
                    publish(phase='Boşta sıcaklık gözlemi', event_kind='update', mib_per_s=0)
            size = settings.target.size_bytes
            ranges = capacity_ranges(size, device.logical_sector)
            session['capacity_io_ranges'] = ranges
            block = 65536
            session['io_policy'] = 'readonly' if settings.read_only else 'full-capacity-large-body-exact-tail-sha256'
            if block < device.logical_sector:
                raise SafetyError('Blok boyutu mantıksal sektörden küçük.')

            def stage(name, options, workload_size=size, bs=block, verify_only=False,
                      require_bytes=None, direction='both', offset=0, row=None, completed_before=0, total_bytes=None, sequential=False, final_part=True):
                stage_started.setdefault(name, time.monotonic())
                check_time()
                device.boundary()
                smart(device, 'aşama öncesi', name)
                if row is None:
                    row = {'name': name, 'status': 'RUNNING', 'bytes': 0, 'seconds': 0, 'mib_per_s': 0}
                    session['stages'].append(row)
                row['status'] = 'RUNNING'
                since = time.monotonic()
                baseline = device.stats()
                previous = baseline
                previous_time = since
                last_progress = since
                last_smart = since - 5
                process = None
                stdout = stderr = ''
                live_count = 0
                command = [executable, '--name=disktest-raw', f'--filename=/proc/self/fd/{device.fd}',
                           f'--size={workload_size}', f'--offset={offset}', f'--bs={bs}',
                           '--ioengine=libaio' if sequential else '--ioengine=psync',
                           '--iodepth=16' if sequential else '--iodepth=1',
                           '--numjobs=1', '--direct=1', '--allow_file_create=0', '--eta=never',
                           '--output-format=json', '--verify_state_save=0', '--verify_state_load=0',
                           '--verify_fatal=1', '--end_fsync=1'] + options
                try:
                    publish(name, completed_before, event_kind='begin', mib_per_s=0)
                    if settings.read_only and ('--readonly' not in command or direction != 'read' or verify_only):
                        raise SafetyError('Salt okunur modda yazma reddedildi.')
                    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                               text=True, start_new_session=True, pass_fds=(device.fd,))
                    while True:
                        check_time()
                        device.check_fd()
                        try:
                            stdout, stderr = process.communicate(timeout=0.5)
                            break
                        except subprocess.TimeoutExpired:
                            now = time.monotonic()
                            current = device.stats()
                            if current[0] < previous[0] or current[1] < previous[1]:
                                raise SafetyError('Aygıt sayaçları sıfırlandı; kimlik/güncellik belirsiz.')
                            delta = tuple(current[i] - baseline[i] for i in (0, 1))
                            completed = delta[0] if direction == 'read' else delta[1] if direction == 'write' else sum(delta)
                            live_count = completed if "--time_based" in options else min(completed, require_bytes or workload_size)
                            if sequential and offset == 0:
                                meter.feed(name, now-since, live_count, session.get('temperature_c'))
                            if current != previous:
                                last_progress = now
                            if now - last_progress >= settings.stall_seconds:
                                raise DeadlineExceeded('Süre sınırı boyunca tamamlanan I/O görülmedi.')
                            if now - last_smart >= 5:
                                smart(device, 'yük', name)
                                last_smart = time.monotonic()
                            speed = sum(current[i] - previous[i] for i in (0, 1)) / 1024**2 / max(now - previous_time, 1e-9)
                            sample = {'stage': name, 'elapsed_seconds': now - started,
                                      'source': 'linux-completed-device-io', 'read_bytes': delta[0],
                                      'write_bytes': delta[1], 'mib_per_s': speed,
                                      'eta_seconds': max(0, ((require_bytes or workload_size)-completed) * (now-since) / completed) if completed > 0 else None,
                                      'percent': min(100, (completed_before + completed) * 100 / (total_bytes or require_bytes)) if require_bytes else None,
                                      'temperature_c': session['temperature_c']}
                            sample.update(publish(name, completed_before+live_count, event_kind='update',
                                                  mib_per_s=speed, sample_dt=now-previous_time, source=sample['source']))
                            session['telemetry'].append(sample)
                            if len(session['telemetry']) > 4096:
                                session['telemetry'] = session['telemetry'][::2] + session['telemetry'][-1:]
                                session['telemetry_downsampled'] = True
                            previous, previous_time = current, now
                    if sequential and offset == 0 and not process.returncode:
                        meter.feed(name,time.monotonic()-since,workload_size,session.get('temperature_c'))
                    result, count = parse_result(stdout, process.returncode, verify_only=verify_only)
                    smart(device, 'aşama sonrası', name)
                    session['fio_results'].append({'stage': name, 'argv': command, 'result': result,
                                                   'stderr': stderr, 'phantom_writes_excluded': verify_only})
                    if "--time_based" in options and (not count or result["jobs"][0]["read"].get("runtime",0)<29500):
                        raise FioError("30 saniyelik okuma ölçümü eksik.")
                    if require_bytes is not None and count != require_bytes:
                        raise FioError(f'Aşama eksik: {count}/{require_bytes} bayt.')
                    row['bytes'] += count
                    job = result['jobs'][0]
                    row['mib_per_s'] = row['bytes'] / 1024**2 / max(row['seconds'] + time.monotonic() - since, 1e-9)
                    device.boundary()
                    row['status'] = 'PASS' if final_part else 'RUNNING'
                except BaseException as exc:
                    if process is not None:
                        try:
                            _stop(process)
                        except subprocess.TimeoutExpired:
                            session['worker_may_still_be_running'] = process.pid
                    row['status'] = 'STOPPED' if isinstance(exc, KeyboardInterrupt) else 'FAIL'
                    session['failure_diagnostics'] = {'stdout': stdout[-30000:], 'stderr': stderr[-6000:]}
                    if isinstance(exc, FioDataMismatch):
                        match = re.search(r'at file .+ offset (\d+), length (\d+)', stderr)
                        if match:
                            offset, length = map(int, match.groups())
                            session['verification_failure_range'] = {'offset_bytes': offset, 'length_bytes': length}
                            exc.args = (f'Veri uyuşmazlığı: {offset} bayt adresinden başlayan {length} baytlık blok.',)
                    raise
                finally:
                    row['seconds'] = time.monotonic() - stage_started[name]
                    if row['status'] in ('FAIL', 'STOPPED') and completed_before+live_count > row['bytes']:
                        row['observed_bytes'] = completed_before+live_count
                        row['observed_mib_per_s'] = row['observed_bytes']/1024**2/max(row['seconds'], 1e-9)
                    publish(name, max(row['bytes'], completed_before+live_count), event_kind='end',
                            mib_per_s=row['mib_per_s'])

                if final_part:
                    snapshot()
                    if options and len(session['stages'])==6:
                        from .journal import write
                        write(Path(reports)/('on-rapor-'+session['id']+'.txt'),
                              ('ÖN RAPOR • Son sağlık kontrolleri bekleniyor\n'+settings.target.serial+'\n'+
                               '\n'.join(f"{r['name']} • {r['status']} • {r['bytes']} bayt • {r['seconds']:.1f} sn" for r in session['stages'])).encode())

            def capacity_stage(name, options, verify_only=False, direction='read'):
                row = {'name': name, 'status': 'RUNNING', 'bytes': 0, 'seconds': 0, 'mib_per_s': 0}
                session['stages'].append(row)
                for part in ranges:
                    stage(name, options + [f"--verify_interval={part['verify_interval']}"],
                          workload_size=part['size'], bs=part['bs'], offset=part['offset'],
                          verify_only=verify_only, require_bytes=part['size'], direction=direction,
                          row=row, completed_before=row['bytes'], total_bytes=size, sequential=True,
                          final_part=part is ranges[-1])
                if row['bytes'] != size:
                    raise FioError('Tam kapasite kapsamı eksik.')

            bench = min(size, 32 * 1024**2) if settings.laboratory else size//block*block
            timed=[] if settings.laboratory else ["--time_based","--runtime=30"]
            stage('Sıralı okuma ölçümü', ['--rw=read', '--readonly']+timed, workload_size=bench,
                  require_bytes=None if timed else bench, direction='read')
            session['virtual_block_target_tested'] = settings.laboratory
            stage('4 KiB rastgele okuma / QD1', ['--rw=randread', '--readonly']+(timed or ['--io_size=4194304','--number_ios=1024']), bs=4096, require_bytes=None if timed else 4194304, direction='read')
            if settings.read_only:
                capacity_stage('Tam kapasite geri okuma doğrulaması', ['--rw=read','--readonly'])
                # Retain the tracking name until cooling finishes.
                session['surface_read_complete']=True
            else:
                capacity_stage('Tam kapasite yazma / SHA-256', ['--rw=write', '--verify=sha256', '--do_verify=0'], direction='write')
                if settings.inject_corruption:
                    device.boundary()
                    offset = block + 17
                    original = os.pread(device.fd, 1, offset)
                    if len(original) != 1:
                        raise FioError('Hata enjeksiyonu adresi okunamadı.')
                    if os.pwrite(device.fd, bytes([original[0] ^ 255]), offset) != 1:
                        raise FioError('Hata enjeksiyonu yazılamadı.')
                    os.fsync(device.fd)
                    session['injected_fault'] = {'kind': 'controlled-data-mismatch', 'offset_bytes': offset}
                    session['warnings'].append('LAB: Kontrollü veri bozulması özellikle uygulandı; gerçek cihaz arızası değildir.')
                verify = ['--rw=write', '--verify=sha256', '--verify_only=1', '--do_verify=1']
                capacity_stage('Tam kapasite geri okuma doğrulaması', verify, verify_only=True)
                # Keep this bounded workload within one address-space pass. fio
                # stops at the device range boundary on small targets even when
                # number_ios requests more operations.
                mixed_operations = min(settings.mixed_operations, ranges[0]['size'] // block)
                mixed_bytes = mixed_operations * block
                session['effective_mixed_operations'] = mixed_operations
                stage('Karışık okuma/yazma', ['--rw=randrw', '--rwmixread=50', '--verify=sha256',
                      '--do_verify=0', '--verify_header_seed=0', '--verify_write_sequence=0', '--verify_interval=65536',
                      f'--number_ios={mixed_operations}', f'--io_size={mixed_bytes}'],
                      workload_size=ranges[0]['size'], require_bytes=mixed_bytes)
                capacity_stage('Karışık test sonrası tam doğrulama', verify, verify_only=True)
                session['full_capacity_verified'] = True
            if settings.cooling_seconds and session.get('temperature_c') is not None:
                end = time.monotonic()+settings.cooling_seconds
                while True:
                    smart(device,'soğuma')
                    left=max(0,end-time.monotonic())
                    publish(phase=f'Soğuma ölçümü • {math.ceil(left)} sn',event_kind='begin',mib_per_s=0)
                    if not left:break
                    time.sleep(min(5,left))
            publish(phase='Son sağlık kontrolleri', event_kind='begin', mib_per_s=0)
            after = smart(device)
            session['smart_after'] = after
            session['smart_changes'], warnings = smart_delta(before, after)
            session['warnings'].extend(warnings)
            if any(c['delta'] > 0 for name, c in session['smart_changes'].items()
                   if name in {'media_errors', 'critical_warning', 'ata_5', 'ata_187', 'ata_188', 'ata_197', 'ata_198'}):
                raise FioError('Test sırasında kritik SMART sayacı yükseldi.')
            if session['smart_changes'].get('ata_199',{}).get('delta',0)>=3:
                raise FioError('En az üç yeni CRC hatası. Bağlantıyı inceleyin.')
            if before['health'] != 'PASS' or after['health'] != 'PASS':
                session['warnings'].extend(dict.fromkeys(before.get('messages',[])+after.get('messages',[])))
            if any(session['smart_changes'].get(k,{}).get('after',0)>0 for k in ('ata_5','ata_187','ata_188','ata_197','ata_198','media_errors','critical_warning')):
                warnings.append('Önceden kaydedilmiş sağlık uyarısı.')
                session['warnings'].append(warnings[-1])
            session['status'] = 'WARNING' if (settings.laboratory or before['health']!='PASS' or after['health']!='PASS'
                or warnings or any(x['delta'] for x in session['smart_changes'].values())) else 'PASS'
    except KeyboardInterrupt:
        session['status'] = 'CANCELLED'
        session['error'] = {'kind': 'cancelled', 'message': 'Operatör durdurdu.'}
    except (SafetyError, DeadlineExceeded, ThermalLimit, FioError, OSError, subprocess.SubprocessError) as exc:
        session['status'] = 'INCOMPLETE' if isinstance(exc, DeadlineExceeded) and 'I/O' not in str(exc) else 'FAIL'
        session['error'] = {'kind': type(exc).__name__, 'message': str(exc)}
    if settings.read_only and len(session['stages'])==3:
        session['stages'][-1]['name']='Tam yüzey okuma (salt okunur)'
    session['live_summary']=live.snapshot(time.monotonic()-started)
    session['performance'] = meter.summary()
    session['elapsed_seconds'] = time.monotonic() - started
    from .temperature import summarize
    session['temperature_samples'] = temperature_samples
    session['temperature_summary'] = summarize(temperature_samples)
    from .installation_policy import installation_decision
    session['installation_decision'] = installation_decision(session)
    session['finished_at'] = datetime.now(timezone.utc).isoformat()
    return session
