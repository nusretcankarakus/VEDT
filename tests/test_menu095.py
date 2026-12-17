import json
from hashlib import sha256
import pytest
from disktest import menu
from disktest.progress import STAGES
from disktest.measure import Meter,analysis
from disktest.nand_transport import Reader


def test_sustained_drop():
    m=Meter(10**10)
    count=0
    for i,rate in enumerate([500]*5+[100]+[500]*4+[150]*6,1):
        count+=rate*10**6
        m.feed(STAGES[2],i,count,42)
        if i<15:assert m.drop is None
    assert m.drop['low_gb']==4.6 and m.drop['high_gb']==4.75
    assert m.drop['after']==150
    peaks,_=analysis(dict(performance=m.summary(),target={'bytes':10**10}))
    assert '100.00' in peaks[0] and '500.00' in peaks[0] and '4.600' in peaks[1]


def test_menu_reset(tmp_path):
    assert menu.config(tmp_path)['GENEL']['VARSAYILAN_MOD']=='MENU'
    (tmp_path/'VEDT-AYARLAR.ini').write_text('bad')
    assert menu.config(tmp_path)['GENEL']['VARSAYILAN_MOD']=='MENU'
    assert next(tmp_path.glob('ayar-yedek*')).read_text()=='bad'


def test_smi_multiple_reads(monkeypatch):
    r=Reader(object())
    monkeypatch.setattr(r,'require_native_sata',lambda:None)
    data=bytes.fromhex('45489803766C00')+bytes(505)
    replies=iter([data,data,data,bytes(512)])
    monkeypatch.setattr(r,'ata',lambda *a,**k:next(replies))
    b=dict(responses=[],banks=[])
    r.smi_smart(b)
    assert b['banks'][0]['cell_type']=='TLC'
    with pytest.raises(ValueError):r.smi_smart(b)


def test_archive_and_cancel(tmp_path,monkeypatch):
    identity=dict(serial='TEST',model='SSD',size_bytes=10**11,wwn='')
    source=tmp_path/('a'*24)
    source.mkdir()
    smart=dict(health='WARNING',acquisition_ok=True)
    s=dict(id=source.name,status='WARNING',mode='raw-device',version='0.9.4.dev0',
           target=dict(identity=identity,bytes=10**11),identity_authorized=True,
           full_capacity_verified=True,smart_before=smart,smart_after=smart,
           stages=[dict(name=n,status='PASS',bytes=10**11) for n in STAGES],
           account_name='VEDT2',report_file_stem='VEDT2_TEST')
    files={'session.json':json.dumps(s).encode(),'VEDT2_TEST.pdf':b'pdf','VEDT2_TEST.html':b'html'}
    for name,data in files.items():(source/name).write_bytes(data)
    (source/'manifest.json').write_text(json.dumps(dict(algorithm='SHA-256',files={n:sha256(d).hexdigest() for n,d in files.items()})))
    job=tmp_path/('b'*24)
    job.mkdir()
    answers=iter(['1','N','1','SIL'])
    monkeypatch.setattr('builtins.input',lambda prompt:next(answers))
    assert not menu.archived_job(tmp_path,job,identity)
    assert not list(job.iterdir())
    with pytest.raises(ValueError):menu.validated_copy(source,job,dict(identity,serial='other'))
    assert menu.archived_job(tmp_path,job,identity)
    assert menu.validate_installation_targets(job)['targets'][0]['account_name']=='VEDT2'
    (job/s['id']/'session.json').write_text('{}')
    with pytest.raises(ValueError):menu.validate_installation_targets(job)
    assert (source/'session.json').read_bytes()==files['session.json']

def test_readonly_report(tmp_path):
    from disktest.report import write_report,verify_manifest
    s=dict(id='d'*24,version='0.9.5.dev0',mode='read-only',profile='OKUMA',account_name='VEDT3',
           started_at='2026-12-16',elapsed_seconds=30,status='PASS',error=None,
           target=dict(identity=dict(model='SSD',serial='TEST'),bytes=10**9),
           surface_read_complete=True,full_capacity_verified=False,
           stages=[dict(name=n,status='PASS',bytes=10**9,seconds=10,mib_per_s=95)
                   for n in [STAGES[0],STAGES[1],'Tam yüzey okuma (salt okunur)']])
    path=write_report(s,tmp_path)
    assert not verify_manifest(path)
    html=(path/'VEDT3_TEST.html').read_text(encoding='utf8')
    assert 'Tüm yüzey okundu' in html and 'Windows kurulmaz' in html
    assert (path/'VEDT3_TEST.pdf').stat().st_size>1000
