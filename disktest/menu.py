"""Offline console and explicit, one-disk deployment from verified evidence."""
import configparser
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from .combined import machine_id, next_boot, save
from .device import inventory, settle
from .batch import plan, run_batch, show_skipped
from .dashboard import clean
from .report import verify_manifest, digest
from .installation_policy import installation_decision
from .deployment import prepare_plan, validate_installation_targets
from .language import status_text

MODES = ('SERVIS','NUMUNE','OKUMA','DAYANIKLILIK','ARSIV','KURULUM')
DEFAULT = """[GENEL]
VARSAYILAN_MOD=MENU
OTOMATIK_BASLAMA_SURESI=15

[SERVIS]
SILME_ONAYI=EVET

[NUMUNE]
SSD_DINLENDIRME_DAKIKA=15
DINLENDIRME_ATLANABILIR=EVET
SILME_ONAYI=EVET

[DAYANIKLILIK]
SSD_DINLENDIRME_DAKIKA=15
DINLENDIRME_ATLANABILIR=EVET
SILME_ONAYI=EVET
DONGU_SAYISI=3
"""


def config(root):
    path=root/'VEDT-AYARLAR.ini'
    def parse(text):
        cfg=configparser.ConfigParser(interpolation=None)
        cfg.read_string(text)
        return cfg
    base=parse(DEFAULT)
    try:
        if path.stat().st_size>16384:
            raise ValueError
        cfg=parse(path.read_text(encoding='utf-8-sig'))
        migrated=False
        for m in ('NUMUNE','DAYANIKLILIK'):
            for k in ('SSD_DINLENDIRME_DAKIKA','DINLENDIRME_ATLANABILIR'):
                if k not in cfg[m]:
                    cfg[m][k]=base[m][k]
                    migrated=True
            if not 0<=int(cfg[m]['SSD_DINLENDIRME_DAKIKA'])<=180 or cfg[m]['DINLENDIRME_ATLANABILIR'] not in ('EVET','HAYIR'):
                raise ValueError
        if cfg.defaults() or set(cfg)!=set(base) or any(set(cfg[k])!=set(base[k]) for k in base):
            raise ValueError
        if cfg['GENEL']['VARSAYILAN_MOD'] not in ('MENU',*MODES[:4]):
            raise ValueError
        if not 5<=int(cfg['GENEL']['OTOMATIK_BASLAMA_SURESI'])<=600 or not 1<=int(cfg['DAYANIKLILIK']['DONGU_SAYISI'])<=100:
            raise ValueError
        if any(cfg[m]['SILME_ONAYI'] not in ('EVET','HAYIR') for m in ('SERVIS','NUMUNE','DAYANIKLILIK')):
            raise ValueError
        if migrated:
            with path.open('w',encoding='utf8') as out:cfg.write(out)
        return cfg
    except (FileNotFoundError, configparser.Error, ValueError, KeyError):
        if path.exists():
            path.rename(root/('ayar-yedek-'+secrets.token_hex(5)+'.ini'))
        path.write_text(DEFAULT,encoding='utf-8')
        print('Ayarlar varsayılan menüye döndürüldü.')
        return base


def discover(readonly=False):
    settle()
    data=inventory()
    targets, skipped=plan(data)
    physical=[n for n in data['blockdevices'] if n.get('type')=='disk' and n.get('tran')!='usb']
    if not targets or (not readonly and (len(physical)!=1 or len(targets)!=1)):
        show_skipped(skipped)
        raise ValueError('Yazmalı modda yalnız bir dahili disk, okumada en az bir uygun disk gerekli.')
    for disk in targets:
        print(clean(f'{disk.model}  |  {disk.serial}  |  {disk.size_bytes/1e9:.2f} GB'))
    return [asdict(t) for t in targets]


def unsorted_sessions(root):
    for path in sorted(root.rglob('session.json'),reverse=True):
        try:
            if path.is_symlink() or path.stat().st_size>64*1024**2 or not path.resolve().is_relative_to(root.resolve()):
                continue
            data=json.loads(path.read_text(encoding='utf-8'))
            if isinstance(data,dict) and isinstance(data.get('target'),dict) and isinstance(data['target'].get('identity'),dict):
                yield path.parent,data
        except (OSError,ValueError):
            continue


def sessions(root):
    # Keep only dates and paths while sorting large archives.
    ordered=sorted(((str(s.get('started_at') or ''),path) for path,s in unsorted_sessions(root)),reverse=True)
    for _,path in ordered:
        try:
            data=json.loads((path/'session.json').read_text(encoding='utf-8'))
            if isinstance(data['target']['identity'],dict):yield path,data
        except (OSError,ValueError,TypeError,KeyError):continue


def validated_copy(source, job, identity):
    if (source/'manifest.json').stat().st_size>65536 or (source/'manifest.json').is_symlink():
        raise ValueError('Rapor özeti geçersiz.')
    manifest=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    files=manifest['files']
    if manifest.get('algorithm')!='SHA-256' or not isinstance(files,dict) or not 3<=len(files)<=16:
        raise ValueError('Geçersiz rapor özeti.')
    if 'session.json' not in files or len({n.casefold() for n in files})!=len(files):
        raise ValueError('Oturum dosyası eksik veya dosya isimleri belirsiz.')
    for name in files:
        if not re.fullmatch(r'[a-zA-Z0-9_.-]{1,80}',name) or name in ('.','..','manifest.json'):
            raise ValueError('Geçersiz dosya adı.')
        f=source/name
        if not f.is_file() or f.is_symlink() or f.stat().st_size>64*1024**2:
            raise ValueError('Geçersiz rapor dosyası.')
    if verify_manifest(source):
        raise ValueError('Rapor dosyaları değişmiş.')
    s=json.loads((source/'session.json').read_text(encoding='utf-8'))
    from .naming import report_stem
    from .progress import STAGES
    if (not re.fullmatch('[0-9a-f]{24}',s.get('id','')) or s.get('id')!=source.name
            or s.get('target',{}).get('identity')!=identity or s['target'].get('bytes')!=identity['size_bytes']
            or s.get('version') not in ('0.9.4.dev0','0.9.5.dev0','0.9.6.dev0') or not re.fullmatch(r'(?:VEDT[1-9][0-9]{0,14}|FormNo[0-9]{1,14})',s.get('account_name',''))
            or s.get('report_file_stem')!=report_stem(s) or not {report_stem(s)+'.pdf',report_stem(s)+'.html'}.issubset(files)
            or not installation_decision(s)['eligible'] or tuple(x['name'] for x in s['stages'])!=STAGES):
        raise ValueError('Rapor eksik, uygun değil veya hedefle eşleşmiyor.')
    folder=job/s['id']
    folder.mkdir()
    for name in [*files,'manifest.json']:
        shutil.copyfile(source/name,folder/name)
    if verify_manifest(folder) or json.loads((folder/'session.json').read_text(encoding='utf-8'))!=s:
        raise ValueError('Rapor aktarımı doğrulanamadı.')
    return s


def archived_job(root, job, target):
    options=[]
    seen=set()
    for file in root.glob('jobs/*/toplu-sonuc.json'):
        try:
            data=json.loads(file.read_text(encoding='utf8'))
            if target in data.get('queue',[]) and not data.get('results') and not any(file.parent.glob('*/session.json')):
                print('Sonuç kaydı olmayan deneme',file.parent.name,'• Windows için tam rapor gerekli.')
        except (OSError,ValueError,AttributeError,TypeError):pass
    for path,s in sessions(root):
        if s['target']['identity']==target and not s.get('full_capacity_verified'):
            print('Kuruluma uygun olmayan eksik veya salt okunur kayıt',path.name)
        if s.get('id') in seen:
            continue
        if s['target']['identity']==target and s.get('status') in ('PASS','WARNING') and s.get('full_capacity_verified'):
            try:
                errors=verify_manifest(path)
            except (OSError,ValueError,KeyError,TypeError):
                errors=True
            if errors:
                print('Rapor bütünlüğü doğrulanamadı',path.name)
                continue
            seen.add(s.get('id'))
            options.append(path)
            from .archive import display_name
            print(len(options),display_name(s),clean(str(s.get('account_name'))),status_text(s['status']))
    if not options:
        raise ValueError('Eşleşen tam test bulunamadı. Eski iş klasörünü DTREPORTS/reports altına çıkarın.')
    pick=int(input('Rapor sıra numarası (0 vazgeç): '))
    if not 1<=pick<=len(options):
        return False
    print('Eski rapor güncel sağlık garantisi vermez. Kurulum diskteki tüm verileri siler.')
    if input('Devam etmek için SIL yazın: ').strip()!='SIL':
        return False
    s=validated_copy(options[pick-1],job,target)
    record={'queue':[target],'results':[dict(serial=target['serial'],report=s['id'],account_name=s['account_name'],
                                             windows_eligible_test_result=True)]}
    prepare_plan(job,record)
    return True


def launch(job,root,media,targets):
    plan=validate_installation_targets(job)
    if len(targets)!=1 or targets!=[x['identity'] for x in plan['targets']] or discover()!=targets:
        raise ValueError('Kurulum öncesi disk değişti.')
    keys=dict(machine_uuid=machine_id(),media_id=media,job_id=job.name)
    plan.update(**keys,enabled=True,single_disk=True)
    save(job/'windows-hazirlik.json',plan)
    save(root/'VEDT-ACTIVE.json',dict(**keys,schema_version=1,phase='windows-ready',target_identities=targets))
    next_boot('winpe')


def archive(root):
    from .archive import build_index
    build_index(root)
    query=input('Seri, form, mod veya tarih (tümü için Enter): ').strip().lower()
    for path,s in sessions(root):
        from .archive import display_name
        line=display_name(s)+' '+clean(f"{s.get('profile','Eski')}  {s.get('account_name')}  {s['target']['identity'].get('serial')}  {s.get('started_at')}  {status_text(s.get('status'))}")
        if query in line.lower():
            print(line)
    print('PDF ve HTML raporlarına DTREPORTS/reports/index.html üzerinden ulaşabilirsiniz.')


def run(root):
    root=Path(root)
    marker=json.loads((root.parent/'VEDT-MEDIA.json').read_text())
    media=marker['media_id']
    if marker['role']!='reports' or not re.fullmatch('[0-9a-f]{32}',media):
        raise ValueError('Rapor medyası geçersiz.')
    active=root.parent/'VEDT-ACTIVE.json'
    cfg=config(root.parent)
    mode=cfg['GENEL']['VARSAYILAN_MOD']
    if active.exists():
        a=json.loads(active.read_text(encoding='utf-8'))
        mode='MENU'
        if a.get('media_id')==media and a.get('machine_uuid')==machine_id() and re.fullmatch('[a-f0-9]{24}',a.get('job_id','')):
            job=root/'jobs'/a['job_id']
            journal=job/'windows-install.json'
            if a['phase']=='windows-ready' and journal.is_file():
                data=json.loads(journal.read_text(encoding='utf-8-sig'))
                if data.get('complete') and len(data['targets'])==1 and data['targets'][0]['phase']=='complete' and data['targets'][0]['identity']==a['target_identities'][0]:
                    if discover()==a['target_identities']:
                        a['phase']='windows-started'
                        save(active,a)
                        next_boot('windows',data['targets'][0]['esp_uuid'])
                        return
            elif a['phase']=='windows-ready' and not journal.exists():
                if input('Bekleyen Windows kurulumu için DEVAM yazın, menü için Enter: ')=='DEVAM':
                    if input('Hedef silinecek. SIL yazın: ')=='SIL':
                        launch(job,root.parent,media,a['target_identities'])
                        return
            elif a['phase']=='testing':
                from .journal import recover
                recover(job)
                print('Önceki iş yarım kaldı. Tam rapor varsa 6 ile devam edin. Aksi halde yeniden test gerekir.')
    while True:
        try:
            print('\n\033[1;97;44m VEDT   /   Vektron Elektronik Disk Test   /   0.10.0 • Canlı İzleme \033[0m')
            print('1  Teknik servis      2  Numune / kalite kontrol\n3  Salt okunur        4  Dayanıklılık\n5  Rapor arşivi       6  Önceki test raporundan Windows kurulumu\n0  Kapat')
            print('\033[1;33m1, 2, 4 ve 6 hedefteki TÜM VERİLERİ SİLER.\033[0m')
            if mode!='MENU':
                wait=int(cfg['GENEL']['OTOMATIK_BASLAMA_SURESI'])
                print(f'{mode} • {wait} sn sonra başlar. Menü için Enter.',flush=True)
                if select.select([sys.stdin],[],[],wait)[0]:
                    input()
                    mode='MENU'
            if mode=='MENU':
                answer=input('Seçim: ').strip()
                if answer=='0':
                    subprocess.run(['systemctl','poweroff'],check=True)
                    return
                if answer not in list('123456'):
                    continue
                mode=MODES[int(answer)-1]
            selected,mode=mode,'MENU'
            if selected=='ARSIV':
                archive(root)
                continue
            targets=discover(selected=='OKUMA')
            options=dict(profile=selected,targets=targets,form=None,cycles=1,hours=0)
            if selected in ('NUMUNE','DAYANIKLILIK'):
                options.update(minutes=int(cfg[selected]['SSD_DINLENDIRME_DAKIKA']),skip=cfg[selected]['DINLENDIRME_ATLANABILIR']=='EVET')
                print('Destekleyen SSD üzerinde test öncesi TRIM tüm verileri siler.')
            if selected=='SERVIS':
                num=input('Form numarası (yalnız 1–14 rakam): ').strip()
                if not re.fullmatch('[0-9]{1,14}',num):
                    raise ValueError('Form numarası zorunlu.')
                options['form']='FormNo'+num
            if selected=='DAYANIKLILIK':
                value=input('Döngü sayısı veya saat (ör. 3 veya 6s): ').strip() or cfg[selected]['DONGU_SAYISI']
                if not re.fullmatch('[1-9][0-9]{0,2}s?',value) or int(value.rstrip('s'))>100:
                    raise ValueError('1–100 döngü veya saat girin.')
                options['hours']=int(value[:-1]) if value.endswith('s') else 0
                options['cycles']=0 if options['hours'] else int(value)
            if selected in ('SERVIS','NUMUNE','DAYANIKLILIK') and cfg[selected]['SILME_ONAYI']=='EVET':
                if input('Disk tamamen silinecek. Onay için SIL yazın: ').strip()!='SIL':
                    continue
            job=root/'jobs'/secrets.token_hex(12)
            job.mkdir(parents=True)
            if selected=='KURULUM':
                if archived_job(root,job,targets[0]):
                    launch(job,root.parent,media,targets)
                    return
                continue
            state=dict(schema_version=1,media_id=media,machine_uuid=machine_id(),job_id=job.name,phase='testing',target_identities=targets)
            save(active,state)
            start=time.monotonic()
            cycle=0
            while True:
                cycle+=1
                if cycle>1:
                    job=root/'jobs'/secrets.token_hex(12)
                    job.mkdir()
                    state['job_id']=job.name
                    save(active,state)
                options['trim']=cycle==1
                record=run_batch(job,boot_usb_verified=True,numbering_reports=root,options=options,cycle=cycle)
                if selected=='OKUMA':
                    state['phase']='stopped'
                    save(active,state)
                    for row in record['results']:
                        print(clean(row['serial']),status_text(row['status']))
                    while True:
                        time.sleep(60)
                if not record['complete']:
                    break
                row=record['results'][0]
                if row['status']=='FAIL':
                    print('\033[1;97;41m     FAIL    •    TEST BAŞARISIZ     \033[0m')
                    while True:
                        action=input('1 Kapat   2 Windows yükle (tüm veriler silinir): ')
                        if action in ('1','2'):break
                    if action=='1':
                        subprocess.run(['systemctl','poweroff'],check=True)
                        return
                    row.update(confirmed_failure=True,windows_eligible_test_result=True)
                    prepare_plan(job,record)
                elif row['status'] not in ('PASS','WARNING'):
                    break
                elif cycle<options['cycles'] or time.monotonic()-start<options['hours']*3600:
                    continue
                plan=json.loads((job/'windows-hazirlik.json').read_text(encoding='utf-8'))
                if not plan['targets']:
                    print('Windows başlatılamadı:',plan['skipped'])
                    break
                launch(job,root.parent,media,targets)
                return
            state['phase']='stopped'
            save(active,state)
        except (KeyboardInterrupt,TypeError,AttributeError,IndexError,ValueError,OSError,RuntimeError,KeyError,subprocess.SubprocessError) as exc:
            mode='MENU'
            print('\033[1;97;41m Kayıt veya işlem hatası \033[0m')
            print('İşlem durdu. Kurulum başlatılmadı.',clean(str(exc)),flush=True)
