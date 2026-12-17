"""Crash evidence. Never use a snapshot as authorization to deploy."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


def write(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    if os.name=='posix':
        fd=os.open(path.parent,os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    if path.read_bytes()!=data:
        raise OSError('USB ara kaydı geri okuma hatası')


def diagnostics():
    cpu={}
    for name in ('meminfo','stat'):
        try:
            lines=(Path('/proc')/name).read_text().splitlines()
            cpu[name]=lines[:3] if name=='meminfo' else lines[0]
        except (OSError,IndexError):pass
    try:
        cpu['MHz']=[x.split(':')[-1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('cpu MHz')]
        cpu['thermal_throttle']={str(x):x.read_text().strip() for x in Path('/sys/devices/system/cpu/cpu0/thermal_throttle').glob('*_throttle_count')}
    except OSError:pass
    system,cpu=cpu,{}
    for d in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (d/'name').read_text().strip()!='coretemp':continue
            for f in d.glob('temp*_input'):
                label=f.with_name(f.name.replace('_input','_label')).read_text().strip()
                cpu[label]=float(f.read_text())/1000
        except (OSError,ValueError):continue
    try:
        log=subprocess.run(['dmesg','--level=err,warn,crit,alert,emerg','--color=never'],
                           capture_output=True,text=True,errors='replace',timeout=2,check=True)
        lines=[x for x in log.stdout.splitlines() if re.search(r'ata\d|sata|nvme|i/o error|thermal|mce|hardware error|usb|fat-fs|watchdog|reset|timeout',x,re.I)]
        return dict(system=system,cpu_c=cpu,kernel=lines[-40:])
    except (OSError,subprocess.SubprocessError):
        return dict(system=system,cpu_c=cpu,kernel=None)


def checkpoint(root,s):
    folder=root/'ara-kayit'/s['id']
    folder.mkdir(parents=True,exist_ok=True)
    data=json.dumps(s,ensure_ascii=False).encode()
    record=hashlib.sha256(data).hexdigest().encode()+b'\n'+data
    slot=7 if s.get('finished_at') else len(s['stages'])
    write(folder/f'adim-{slot}.vedt',record)


def recover(job):
    from .report import write_report,verify_manifest
    from .archive import readable_copy
    for folder in job.glob('ara-kayit/*'):
        if not re.fullmatch('[a-f0-9]{24}',folder.name):continue
        try:
            if not verify_manifest(job/folder.name):continue
        except (OSError,ValueError,KeyError,TypeError):pass
        for path in sorted(folder.glob('adim-?.vedt'),reverse=True):
            try:
                if path.stat().st_size>64*1024**2:continue
                sha,data=path.read_bytes().split(b'\n',1)
                if hashlib.sha256(data).hexdigest().encode()!=sha:continue
                s=json.loads(data)
                if s['id']!=folder.name:continue
                if path.stem=='adim-7' and s.get('finished_at') and s.get('version')=='0.9.6.dev0':
                    dest=job/'tam-kayit'
                    if not (dest/s['id']).exists():
                        write_report(s,dest)
                    if verify_manifest(dest/s['id']):raise ValueError('Kurtarma doğrulanamadı.')
                    readable_copy(dest/s['id'],s)
                    print('Tamamlanan test raporu yeniden oluşturuldu.',dest)
                    break
                s.update(status='INCOMPLETE',full_capacity_verified=False,
                         error=dict(kind='interrupted',message='Kesintiden kurtarılan ön rapor. Son kontroller doğrulanmadı.'))
                s['warnings'].append('ÖN RAPOR • Windows kurulumu için geçersiz.')
                dest=job/'kurtarilan'
                if not (dest/s['id']).exists():
                    write_report(s,dest)
                    readable_copy(dest/s['id'],s)
                    print('Ön rapor kurtarıldı.',len(s['stages']),'aşama',dest)
                break
            except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
                print('Ara kayıt okunamadı',path.name,str(exc)[:120])
