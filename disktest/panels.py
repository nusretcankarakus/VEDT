"""Read-only console panels based on existing measurements."""
from pathlib import Path
from .measure import smart_table


def smart(before,now):
    rows=smart_table(dict(smart_before=before,smart_after=now))
    result=['Firmware   '+str(now.get('firmware') or '—')]
    result.extend(now.get('messages') or [])
    result.append('SMART / ID                           Önce        Şimdi      Fark   Güncel / En kötü / Eşik')
    for label,a,_,c,delta,norm in rows[1:]:
        result.append(f'{label[:30]:30} {a:>10} {c:>12} {delta:>9}   {norm}')
    if len(rows)==1:result.append('SMART sayaçları okunamadı.')
    return result


def sensors():
    rows=[]
    for d in sorted(Path('/sys/class/hwmon').glob('hwmon*')):
        try:name=(d/'name').read_text().strip()
        except OSError:continue
        for kind,scale,unit in [('temp',1000,'°C'),('fan',1,'dev/dk')]:
            for path in sorted(d.glob(kind+'*_input')):
                try:
                    label=path.name.split('_')[0]
                    try:label=(d/(label+'_label')).read_text().strip()
                    except OSError:pass
                    value=int(path.read_text())/scale
                    if kind=='temp' and not -60<=value<=160:continue
                    rows.append(f'{name:16} {label:28} {value:7.1f} {unit}')
                except (OSError,ValueError):continue
    return rows or ['Sistem sensörleri okunamadı.']


def page(key,number,serial,rows,height):
    count=max(1,height-6)
    pages=max(1,(len(rows)+count-1)//count)
    n=min(number,pages-1)
    title='SMART VERİLERİ' if key==1 else 'SİSTEM VE SICAKLIKLAR'
    return ([f' VEDT    /    F{key}   {title}    /    {n+1} · {pages}',
             'Seri   '+serial,'']+rows[n*count:(n+1)*count]+['',
             f'F{key}  Ana ekrana dön    PgUp / PgDn  Sayfa    Ctrl+C  Durdur']),n


def bars(values,width,height):
    window=values[-width:]
    peak=max((v for v in window if v is not None),default=0)
    levels=[None if v is None else max(1,round(height*v/peak)) if v and peak else 0 for v in window]
    return peak,[''.join('│' if v is not None and v>=i else '·' if i==1 and v==0 else ' ' for v in levels).rjust(width)
                 for i in range(height,0,-1)]
