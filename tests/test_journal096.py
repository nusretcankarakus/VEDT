from disktest import journal,menu
from disktest.rest import prepare
from types import SimpleNamespace
import pytest


def test_recovery_and_corrupt_snapshot(tmp_path):
    s=dict(id='e'*24,version='0.9.6.dev0',mode='raw-device',profile='NUMUNE',account_name='VEDT1',
           started_at='2026-12-16',elapsed_seconds=30,status='RUNNING',error=None,warnings=[],
           target=dict(identity=dict(model='SSD',serial='TEST'),bytes=10**9),
           full_capacity_verified=False,stages=[])
    journal.checkpoint(tmp_path,s)
    s['stages'].append(dict(name='test',bytes=20,seconds=1,status='PASS',mib_per_s=2))
    journal.checkpoint(tmp_path,s)
    folder=tmp_path/'ara-kayit'/s['id']
    (folder/'adim-1.vedt').write_bytes(b'broken')
    journal.recover(tmp_path)
    path,data=next(menu.sessions(tmp_path))
    assert data['status']=='INCOMPLETE' and not data['stages'] and not menu.verify_manifest(path)
    s.update(finished_at='2026',status='FAIL')
    journal.checkpoint(tmp_path,s)
    journal.recover(tmp_path)
    assert not menu.verify_manifest(tmp_path/'tam-kayit'/s['id'])


def test_r1_r5(monkeypatch):
    from disktest.nand_transport import Reader
    reader=Reader(SimpleNamespace(read_only=False,logical_sector=512))
    monkeypatch.setattr(reader,'require_native_sata',lambda:None)
    data=bytes.fromhex('2CD30832E8340000')*2+bytes(496)
    monkeypatch.setattr(reader,'ata',lambda *args:data)
    base={'banks':[]}
    reader.smi_after_trim(base)
    assert base['banks'][0]['nand_model']=='B68S'
    data=bytes(512)
    with pytest.raises(ValueError):reader.smi_after_trim(base)
    reader.device.read_only=True
    with pytest.raises(ValueError):reader.smi_after_trim(base)


def test_date_order(tmp_path):
    import json
    from disktest.archive import display_name
    for key,day in [('a',17),('b',15)]:
        d=tmp_path/key
        d.mkdir()
        (d/'session.json').write_text(json.dumps(dict(started_at=f'2026-12-{day}T13:15:17+00:00',
            status='WARNING',target=dict(identity=dict(serial='123')))))
    assert display_name(next(menu.sessions(tmp_path))[1])=='123_2026-12-17_16-15-17_W'


def test_no_discard():
    with pytest.raises(ValueError):
        prepare(SimpleNamespace(read_only=True),{},None,None)


def test_migrate(tmp_path):
    (tmp_path/'VEDT-AYARLAR.ini').write_text('\n'.join(x for x in menu.DEFAULT.splitlines() if 'DINLENDIRME' not in x).replace('DONGU_SAYISI=3','DONGU_SAYISI=7'))
    cfg=menu.config(tmp_path)
    assert cfg['NUMUNE']['SSD_DINLENDIRME_DAKIKA']=='15'
    assert cfg['DAYANIKLILIK']['DONGU_SAYISI']=='7'

def test_smi_multiple_ids(monkeypatch):
    from disktest.nand_transport import Reader
    reader=Reader(object())
    monkeypatch.setattr(reader,'require_native_sata',lambda:None)
    data=bytes.fromhex('2CD30832E8340000')*2+bytes(496)
    monkeypatch.setattr(reader,'ata',lambda *a,**kw:data)
    base=dict(banks=[],responses=[])
    reader.smi_smart(base)
    assert len(base['responses'])==2
    assert [b['nand_model'] for b in base['banks']]==['B68S','B68S']
