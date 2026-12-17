import errno
import os
from pathlib import Path
import select
import struct
import sys
import time


def prepare(device,options,publish,smart,keys=None):
    if (device.read_only or device.laboratory or not device.authorization.allow_destroy
            or options['profile'] not in ('NUMUNE','DAYANIKLILIK')):
        raise ValueError('TRIM yetkisi yok.')
    import fcntl
    device.boundary()
    queue=Path('/sys/dev/block')/f'{os.major(device.rdev)}:{os.minor(device.rdev)}'/'queue'
    if (queue/'rotational').read_text().strip()!='0' or int((queue/'discard_max_bytes').read_text())<=0:
        print('SSD TRIM desteği doğrulanamadı. Dinlendirme atlandı.')
        return 'unsupported'
    publish(phase='SSD TRIM uygulanıyor',event_kind='begin')
    try:
        fcntl.ioctl(device.fd,0x1277,struct.pack('=QQ',0,device.authorization.target.size_bytes))
    except OSError as exc:
        if exc.errno!=errno.EOPNOTSUPP:raise
        return 'unsupported'
    start=time.monotonic()
    end=start+options['minutes']*60
    skip=options['skip'] and sys.stdin.isatty()
    skipped=False
    if keys is not None:keys.enter.clear()
    while time.monotonic()<end:
        smart(device,'dinlenme')
        remain=max(0,end-time.monotonic())
        publish(phase=f'TRIM sonrası bekleme {int(remain)} sn'+(' • Enter ile atla' if skip else ''),event_kind='begin',wait_enter=skip)
        if not skip:time.sleep(min(5,remain))
        elif keys is not None and keys.fd is not None:
            if keys.enter.wait(min(5,remain)):
                skipped=True
                break
        elif select.select([sys.stdin],[],[],min(5,remain))[0]:
            if sys.stdin.readline()=='\n':
                skipped=True
                break
    device.boundary()
    return dict(seconds=time.monotonic()-start,skipped=skipped)
