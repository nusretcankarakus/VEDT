"""Optional Linux integration on fresh file-backed loop devices only."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import pytest
from disktest import usb_update as update


@pytest.mark.skipif(sys.platform != 'linux' or not hasattr(os,'geteuid') or os.geteuid()!=0,
                    reason='Root Linux and fresh disposable loop-device filesystem fixtures')
def test_winpe_transaction_on_actual_vfat_and_ntfs3(tmp_path, monkeypatch):
    if not all(shutil.which(x) for x in ('losetup','mkfs.vfat','mkfs.ntfs','mount','umount')):
        pytest.skip('Filesystem fixture tools unavailable')
    mounted=[];loops=[]
    def run(*args):
        return subprocess.check_output(args,text=True,stderr=subprocess.PIPE).strip()
    try:
        for name,fs,command in [('payload','ntfs3','mkfs.ntfs'),('esp','vfat','mkfs.vfat')]:
            image=tmp_path/(name+'.img')
            with image.open('xb') as stream:stream.truncate(64*1024**2)
            loop=run('losetup','--find','--show',str(image));loops.append(loop)
            assert run('losetup','--noheadings','--output','BACK-FILE',loop)==str(image)
            if fs=='ntfs3':run(command,'-Q','-F',loop)
            else:run(command,loop)
            point=tmp_path/name;point.mkdir()
            run('mount','-t',fs,'-o','rw,nosuid,nodev,noexec',loop,str(point));mounted.append(point)
            (point/'VEDT-MEDIA.json').write_text(json.dumps({'schema_version':1,'role':'payload' if name=='payload' else 'boot','media_id':'a'*32}))
        payload,esp=mounted;stage=payload/update.STAGE;stage.mkdir();(esp/'sources').mkdir()
        old=b'old WIM fixture';new=b'new WIM fixture'
        target=esp/'sources/boot.wim';target.write_bytes(old);(stage/'boot.wim').write_bytes(new)
        monkeypatch.setattr(update,'OLD_WIM',hashlib.sha256(old).hexdigest())
        monkeypatch.setattr(update,'NEW_WIM',hashlib.sha256(new).hexdigest())
        (stage/'request.json').write_text(json.dumps({'schema_version':1,'media_id':'a'*32,'sha256':update.NEW_WIM}))
        assert update.apply_files(payload,esp,'a'*32)
        assert target.read_bytes()==new and (stage/'boot-before-0.9.3.wim').read_bytes()==old
        assert not update.apply_files(payload,esp,'a'*32)
    finally:
        for point in reversed(mounted):run('umount',str(point))
        for loop in reversed(loops):run('losetup','-d',loop)
