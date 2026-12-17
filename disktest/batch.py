"""Unattended sequential testing of a frozen inventory of internal disks."""
from dataclasses import asdict
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import subprocess

from .naming import report_stem
from .numbering import reserve_account
from .dashboard import Dashboard, clean
from .device import SafetyError, active_users, descendants, identity, inventory, select_target, settle
from .language import status_text
from .raw import RawSettings, persistent_reports, run_raw
from .report import write_report
from .safety import Authorization, Identity, missing_identity_fields


def plan(data, physical_paths=None):
    candidates, skipped, seen = [], [], set()
    for root in data.get('blockdevices', []):
        for node in descendants(root):
            path = node.get('path')
            if node.get('type') != 'disk' or path in seen:
                continue
            seen.add(path)
            try:
                if node.get('rm') not in (False, 0) or node.get('tran') not in {'ata', 'sata', 'nvme', 'sas', 'scsi'}:
                    raise SafetyError('USB, çıkarılabilir veya dahili olduğu doğrulanamayan aygıt korunuyor.')
                physical = (physical_paths[path] if physical_paths is not None else
                            str((Path('/sys/dev/block') / node['maj:min']).resolve(strict=True)))
                if not physical.startswith('/sys/devices/pci') or any(p.startswith('usb') for p in physical.split('/')):
                    raise SafetyError('Dahili bağlantı yolu doğrulanamadı; aygıt korunuyor.')
                target = identity(node)
                if target.size_bytes < 64 * 1024**2:
                    raise SafetyError('Hedef kapasitesi desteklenmiyor.')
                select_target(data, Authorization(target, True))
                candidates.append(target)
            except (SafetyError, ValueError, KeyError, OSError) as exc:
                details = {'serial': str(node.get('serial') or '').strip(),
                           'model': str(node.get('model') or '').strip(),
                           'size_bytes': node.get('size'), 'wwn': str(node.get('wwn') or '').strip()}
                skipped.append({'path': path, 'reason': str(exc), 'identity': details,
                                'missing_identity_fields': missing_identity_fields(Identity(**details))})
    # Duplicate world-wide identities can denote aliases/multipath: fail closed.
    accepted = []
    for target in candidates:
        if target.wwn and sum(other.wwn == target.wwn for other in candidates) != 1:
            skipped.append({'serial': target.serial, 'reason': 'Aynı aygıt kimliği birden fazla hedefte görünüyor.'})
        else:
            accepted.append(target)
    return sorted(accepted, key=lambda t: (t.serial, t.wwn)), skipped


def show_skipped(skipped):
    print('\033[1;33mTESTE ALINMAYAN AYGITLAR\033[0m', flush=True)
    for row in skipped:
        print(f"  {clean(row.get('path', row.get('serial', 'Aygıt')))}: {clean(row['reason'])}", flush=True)
        details = row.get('identity')
        if details:
            print('    ' + ' | '.join(label + ': ' + clean(str(details.get(key) or 'OKUNAMADI'))
                  for key, label in (('model', 'Model'), ('serial', 'Seri'), ('wwn', 'WWN'), ('size_bytes', 'Kapasite (bayt)'))), flush=True)


def checkpoint(reports, record):
    temporary = reports / 'toplu-sonuc.json.new'
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(record, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, reports / 'toplu-sonuc.json')
    rows = ''.join('<tr><td>' + escape(row['serial']) + '</td><td>' + escape(status_text(row['status'])) +
                   '</td><td><a href="' + escape(row['report'], quote=True) + '/' + escape(row.get('report_file_stem', 'report'), quote=True) + '.html">Raporu aç</a></td><td>' +
                   ('Doğrulandı' if row.get('target_copy', {}).get('verified') else
                    'Windows aşaması bekleniyor' if row.get('windows_eligible_test_result') else 'Windows kurulmayacak') + '</td></tr>'
                   for row in record['results'])
    skipped = ''.join('<li>' + escape(str(r.get('path', r.get('serial', 'Aygıt')))) + ': ' +
                      escape(r['reason']) + '</li>' for r in record['skipped'])
    (reports / 'toplu-sonuc.html').write_text('<!doctype html><html lang="tr"><meta charset="utf-8">'
        '<title>VEDT toplu sonuç</title><style>body{font:18px system-ui;background:#0c1e32;color:#e3eef7;padding:30px}'
        'td{padding:12px;border-bottom:1px solid #3b5877}a{color:#51d6f5}h1{color:#73e7a3}</style>'
        '<h1>VEDT — Toplu test sonucu</h1><p>' +
        ('Test başlatılmadı: uygun dahili hedef yok.' if record.get('status') == 'NOT_STARTED' else
         'Toplu işlem tamamlandı.' if record.get('complete') else 'Toplu işlem tamamlanmadı.') +
        '</p><table><tr><th>Seri numarası</th><th>Test sonucu</th>'
        '<th>USB raporu</th><th>Hedefteki rapor</th></tr>' + rows + '</table><h2>Korunan / atlanan aygıtlar</h2>' +
        '<ul>' + skipped + '</ul></html>', encoding='utf-8')
    from .archive import build_index
    build_index(reports)
    if reports.parent.name == 'jobs':
        build_index(reports.parent.parent)
    os.sync()


def run_batch(reports, *, boot_usb_verified=False, numbering_reports=None, options=None, cycle=1):
    if boot_usb_verified is not True:
        raise SafetyError('Kalıcı rapor alanının açılış USB’sinde olduğu doğrulanmalı.')
    import reportlab
    reports = Path(reports)
    persistent_reports(reports)
    for command in ('fio', 'smartctl'):
        import shutil
        if not shutil.which(command):
            raise SafetyError('Gerekli araç bulunamadı: ' + command)
    settle()
    queue, skipped = plan(inventory())
    readonly = bool(options and options['profile']=='OKUMA')
    if options:
        from .menu import discover
        if [asdict(t) for t in queue]!=options['targets'] or discover(readonly)!=options['targets']:
            raise SafetyError('Seçimden sonra disk listesi değişti.')
    record = {'started_at': datetime.now(timezone.utc).isoformat(), 'policy': options['profile'] if options else 'all-internal-destroy',
              'queue': [asdict(t) for t in queue], 'skipped': skipped, 'results': [], 'complete': False,
              'status': 'RUNNING' if queue else 'NOT_STARTED'}
    checkpoint(reports, record)
    if skipped:
        show_skipped(skipped)
    for index, target in enumerate(queue, 1):
        print(f'\033[1;97;44m DİSK {index} / {len(queue)} — {clean(target.serial)} \033[0m', flush=True)
        persistent_reports(reports)  # Stop rather than erase without USB report capacity.
        settings = RawSettings(target, allow_destroy=not readonly, read_only=readonly, laboratory=False, timeout_seconds=604800,
                               mixed_operations=4096, idle_observation_seconds=60, cooling_seconds=60, monitor_only=True)
        screen = Dashboard(target, laboratory=False, keep_result=True)
        screen.read_only = readonly
        screen.job = reports
        try:
            session = run_raw(settings, target.serial, reports, screen, accept_data_loss=not readonly, **({"options":options} if options else {}))
        finally:
            if hasattr(screen,'stop_clock'):screen.stop_clock()
        session['report_copy_plan'] = ('Bu raporun USB nüshası kaydedildi. Hedefte ayrı rapor bölümü oluşturulmaz. '
            'Windows kurulum aşaması hazır olduğunda ikinci nüsha test kullanıcısının masaüstüne bırakılacaktır. '
            'Masaüstü nüshası Windows hazırlığı ve ilk oturum tamamlandıktan sonra kullanılabilir.')
        if options:
            session.update(profile=options['profile'], cycle=cycle)
        if readonly:
            session['report_copy_plan']='Salt okunur test raporu yalnız USB üzerinde saklanır.'
        session['account_name'] = (options or {}).get('form') or reserve_account(numbering_reports or reports, session['id'])
        if options:
            from .journal import checkpoint as persist_session
            persist_session(reports,session)
        directory = write_report(session, reports)
        from .report import verify_manifest
        if options and verify_manifest(directory):
            raise OSError('USB rapor bütünlüğü doğrulanamadı.')
        if options:
            from .archive import readable_copy
            readable_copy(directory,session)
        os.sync()
        row = {'serial': target.serial, 'status': session['status'], 'report': directory.name,
               'full_capacity_verified': session['full_capacity_verified'], 'account_name': session['account_name'], 'report_file_stem': report_stem(session)}
        from .installation_policy import installation_decision
        decision = installation_decision(session)
        row['windows_eligible_test_result'] = decision['eligible']
        row['installation_decision'] = decision
        row['target_copy'] = {'verified': False, 'state': 'windows-pending' if row['windows_eligible_test_result'] else 'not-eligible'}
        record['results'].append(row)
        checkpoint(reports, record)
        screen.finish(session, directory)
        print('\033[33mUSB raporu kaydedildi.\033[0m', flush=True)
        if session['status'] == 'CANCELLED' or session.get('worker_may_still_be_running'):
            record['stopped'] = True
            break
    record['complete'] = bool(queue) and len(record['results']) == len(queue) and not record.get('stopped', False)
    record['status'] = 'COMPLETED' if record['complete'] else 'INCOMPLETE' if queue else 'NOT_STARTED'
    from .deployment import prepare_plan
    prepare_plan(reports, record)
    checkpoint(reports, record)
    print('\033[1;36mTOPLU TEST BİTTİ — USB’de index.html dosyasından bütün raporları açabilirsiniz.\033[0m' if queue else
          '\033[1;33mTeste uygun dahili disk bulunamadı; hiçbir diske test uygulanmadı.\033[0m')
    return record
