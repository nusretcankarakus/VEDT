import hashlib
import json
from copy import deepcopy
import pytest
from disktest import usb_update as update


def setup_files(tmp_path, monkeypatch):
    payload=tmp_path/'payload';esp=tmp_path/'esp'
    for root,role in ((payload,'payload'),(esp,'boot')):
        root.mkdir();(root/'VEDT-MEDIA.json').write_text(json.dumps({'schema_version':1,'role':role,'media_id':'a'*32}))
    (esp/'sources').mkdir();target=esp/'sources/boot.wim';target.write_bytes(b'old unit fixture')
    stage=payload/update.STAGE;stage.mkdir();source=stage/'boot.wim';source.write_bytes(b'new unit fixture')
    monkeypatch.setattr(update,'OLD_WIM',hashlib.sha256(target.read_bytes()).hexdigest())
    monkeypatch.setattr(update,'NEW_WIM',hashlib.sha256(source.read_bytes()).hexdigest())
    (stage/'request.json').write_text(json.dumps({'schema_version':1,'media_id':'a'*32,'sha256':update.NEW_WIM}))
    return payload,esp,target,source


def test_staged_update_and_repeated_boot_preserve_backup(tmp_path,monkeypatch):
    payload,esp,target,source=setup_files(tmp_path,monkeypatch)
    assert update.apply_files(payload,esp,'a'*32)
    assert target.read_bytes()==source.read_bytes()
    backup=payload/update.STAGE/'boot-before-0.9.6.wim'
    assert backup.read_bytes()==b'old unit fixture'
    assert not update.apply_files(payload,esp,'a'*32)
    assert backup.read_bytes()==b'old unit fixture'


@pytest.mark.parametrize('case',['bad-source','unknown-target','wrong-media','missing-request','missing-stage'])
def test_invalid_staging_never_changes_efi(tmp_path,monkeypatch,case):
    payload,esp,target,source=setup_files(tmp_path,monkeypatch)
    if case=='bad-source':source.write_bytes(b'corrupt')
    if case=='unknown-target':target.write_bytes(b'unknown existing WIM')
    if case=='wrong-media':(esp/'VEDT-MEDIA.json').write_text('{}')
    if case=='missing-request':(payload/update.STAGE/'request.json').unlink()
    if case=='missing-stage':source.unlink();(payload/update.STAGE/'request.json').unlink();(payload/update.STAGE).rmdir()
    before=target.read_bytes()
    with pytest.raises((ValueError,OSError)):update.apply_files(payload,esp,'a'*32)
    assert target.read_bytes()==before


def test_copy_failure_restores_efi_before_propagating_error(tmp_path,monkeypatch):
    payload,esp,target,source=setup_files(tmp_path,monkeypatch)
    real=update.copy_verified;failed=[]
    def copy(src,dst,sha):
        if src==source and not failed:
            failed.append(True);dst.write_bytes(b'partial');raise OSError('injected write error')
        real(src,dst,sha)
    monkeypatch.setattr(update,'copy_verified',copy)
    with pytest.raises(OSError):update.apply_files(payload,esp,'a'*32)
    assert target.read_bytes()==b'old unit fixture'


def test_power_loss_retry_uses_only_verified_backup(tmp_path,monkeypatch):
    payload,esp,target,source=setup_files(tmp_path,monkeypatch)
    real=update.copy_verified
    def interrupted(src,dst,sha):
        if src==source:dst.write_bytes(b'power loss partial');raise KeyboardInterrupt
        real(src,dst,sha)
    monkeypatch.setattr(update,'copy_verified',interrupted)
    with pytest.raises(KeyboardInterrupt):update.apply_files(payload,esp,'a'*32)
    monkeypatch.setattr(update,'copy_verified',real)
    assert update.apply_files(payload,esp,'a'*32)
    assert target.read_bytes()==source.read_bytes()


def topology():
    children=[{'path':'/dev/sdb'+str(i),'label':label,'type':'part','fstype':fs,'ro':False,
               'parttype':'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'}
              for i,(label,fs) in enumerate([('DTLIVE','vfat'),('DTESP','vfat'),('DTPAYLOAD','ntfs'),('DTREPORTS','vfat')],1)]
    return {'blockdevices':[{'path':'/dev/sdb','type':'disk','tran':'usb','children':children}]}


def test_update_partitions_must_belong_to_boot_usb():
    data=topology()
    assert update.select_partitions(data,'/dev/sdb1')['DTESP']['path']=='/dev/sdb2'
    foreign=deepcopy(data['blockdevices'][0]);foreign['path']='/dev/sda'
    data['blockdevices'][0]['children'].pop(1);data['blockdevices'].append(foreign)
    with pytest.raises(ValueError):update.select_partitions(data,'/dev/sdb1')


def test_non_efi_partition_is_never_used(tmp_path):
    data=topology();data['blockdevices'][0]['children'][1]['parttype']='basic-data'
    with pytest.raises(ValueError):update.select_partitions(data,'/dev/sdb1')
