"""Online device-counter windows, independent of display and chart decimation."""
from collections import deque
from statistics import median
from pathlib import Path
from .progress import STAGES


class Meter:
    def __init__(self, size):
        self.size = size
        self.runs = {}
        self.recent = deque(maxlen=5)
        self.base = self.low = 0
        self.pending = []
        self.drop = None

    def feed(self, stage, seconds, count, temp=None):
        if stage not in (STAGES[2], STAGES[3], STAGES[5]):
            return
        r = self.runs.setdefault(stage, dict(seconds=0, bytes=0, windows=0, zones=[0.0]*5,
                                              pauses=0, longest=0, inactivity=0))
        dt, delta = seconds-r['seconds'], count-r['bytes']
        if dt < .49 or delta < 0:
            return
        start = r['bytes']
        r.update(seconds=seconds, bytes=count)
        rate = delta/dt/1e6
        if delta:
            r['inactivity'] = 0
        else:
            if r['inactivity'] < 5 <= r['inactivity']+dt:
                r['pauses'] += 1
            r['inactivity'] += dt
            r['longest'] = max(r['longest'], r['inactivity'])
        for i in range(5):
            left, right = self.size*i/5, self.size*(i+1)/5
            fraction = max(0, min(count,right)-max(start,left))/delta if delta else int(left<=start<right)
            r['zones'][i] += dt*fraction
        r['windows'] += 1
        for key, better in [('min', rate < r.get('min',float('inf'))), ('max', rate > r.get('max',-1))]:
            if better:
                r[key] = rate
                r[key+'_window_s'] = dt
                r[key+'_at_gb'] = start/1e9
        if stage != STAGES[2]:
            return
        if self.drop:
            self.drop['after'] = (count-self.drop['start_bytes'])/1e6/(seconds-self.drop['start_s'])
            return
        if self.base and rate <= .6*self.base:
            if not self.pending:
                self.pending = [start, count, seconds-dt, temp]
            if seconds-self.pending[2] >= 5:
                a,b,t,c = self.pending
                self.drop = dict(start_bytes=a, start_s=t, low_gb=a/1e9, high_gb=b/1e9,
                                 before=self.base, temperature_c=c, after=(count-a)/1e6/(seconds-t))
        else:
            self.pending = []
            self.recent.append(rate)
            if len(self.recent)>=3:
                self.base = max(self.base, median(self.recent))

    def summary(self):
        return dict(runs=self.runs, drop=self.drop, threshold_pct=40, hold_s=5)


def system_info():
    def read(file, field=None):
        try:
            data = Path(file).read_text(errors='replace').strip()
            return data if not field else next(x.split(':',1)[1].strip() for x in data.splitlines()
                                               if x.startswith(field) and ':' in x)
        except (StopIteration, OSError):
            return 'Bilinmiyor'
    return {'İşlemci':read('/proc/cpuinfo','model name'), 'RAM':read('/proc/meminfo','MemTotal'),
            'Anakart':read('/sys/class/dmi/id/board_name'), 'BIOS':read('/sys/class/dmi/id/bios_version')}


def analysis(s):
    m=s.get('performance',{})
    peaks=[]
    detail=[]
    for stage,r in m.get('runs',{}).items():
        name = {STAGES[2]:'Yazma',STAGES[3]:'Okuma 1',STAGES[5]:'Okuma 2'}.get(stage,stage)
        if not r['windows']:
            continue
        avg=r['bytes']/1e6/r['seconds']
        peaks.append(f"{name} • En düşük {r['min']:.2f} / ortalama {avg:.2f} / en yüksek {r['max']:.2f} MB/sn")
        zones=[s['target']['bytes']/5/t/1e6 if t and r['bytes']>=s['target']['bytes']*(i+1)/5 else None
               for i,t in enumerate(r['zones'])]
        detail.append(name+' • '+ ' | '.join(f'%{i*20}–{(i+1)*20} '+(f'{v:.1f}' if v is not None else '—') for i,v in enumerate(zones))+' MB/sn')
        detail.append(f"En az 5 sn ilerlemeyen aralıklar {r['pauses']} • En uzun {r['longest']:.1f} sn")
    drop=m.get('drop')
    if drop:
        peaks.append(f"Yazma hızı düşüşü yaklaşık {drop['low_gb']:.3f}–{drop['high_gb']:.3f} GB aralığında başladı. "
                     f"Önce {drop['before']:.1f}, sonrasında ortalama {drop['after']:.1f} MB/sn. "
                     f"O sırada sıcaklık {drop['temperature_c'] if drop['temperature_c'] is not None else 'bilinmiyor'} °C.")
    elif STAGES[2] in m.get('runs',{}):
        peaks.append('Kalıcı yazma hızı düşüş noktası belirlenemedi.')
    if peaks:
        detail.append('Tam geçişlerde yaklaşık 0,5 sn ve üzeri aygıt sayacı aralıkları kullanılır. Sıfır hızlar dahildir. '
                      'İlk 3 ölçümden itibaren en yüksek hareketli medyana göre en az %40 düşüş 5 sn sürerse ilk aralık işaretlenir. '
                      'Düşüş, önbellek boyutu veya NAND türü kanıtı değildir. Çok erken düşüş gözden kaçabilir.')
    for f in s.get('fio_results',[]):
        for job in f.get('result',{}).get('jobs',[]):
            for key,label in [('read','Okuma'),('write','Yazma')]:
                if key=='write' and f.get('phantom_writes_excluded'):
                    continue
                a=job.get(key,{})
                if not a.get('runtime') or not a.get('io_bytes'):
                    continue
                c=a.get('clat_ns',{})
                vals=[c.get('min'),c.get('mean'),*[c.get('percentile',{}).get(f'{p:.6f}') for p in (95,99,99.9)],c.get('max')]
                detail.append(f"{f['stage']} • {label} • {a.get('iops',0):.1f} IOPS • "
                              'Gecikme (ms) min / ort / P95 / P99 / P99,9 / maks  '+
                              ' / '.join('—' if x is None else f'{x/1e6:.2f}' for x in vals))
    return peaks,detail


def smart_table(s):
    snapshots=[]
    names={'unsafe_shutdowns':'Güvensiz kapanma','power_cycles':'Açılış sayısı','power_on_hours':'Çalışma saati',
           'percentage_used':'Kullanılan ömür (%)','available_spare':'Yedek alan (%)','data_units_read':'Okunan veri birimi',
           'data_units_written':'Yazılan veri birimi','temperature':'Sıcaklık (°C)','media_errors':'Ortam hataları',
           'critical_warning':'Kritik uyarı','num_err_log_entries':'Hata günlüğü sayısı'}
    for step in ('smart_before','smart_post_nand','smart_after'):
        raw=s.get(step,{}).get('raw',{})
        values={}
        for a in raw.get('ata_smart_attributes',{}).get('table',[]):
            n=a['id']
            label={9:'Çalışma saati',12:'Açılış sayısı',194:'Sıcaklık',199:'CRC hataları',197:'Bekleyen sektör',
                   198:'Düzeltilemeyen sektör',5:'Yeniden eşlenen sektör'}.get(n,a.get('name','Bilinmiyor').replace('_',' '))
            values[f'{n:02X} • {label}']=(a.get('raw',{}).get('value'),'/'.join(str(a.get(k,'—')) for k in ('value','worst','thresh')))
        for k,v in raw.get('nvme_smart_health_information_log',{}).items():
            values[names.get(k,k.replace('_',' '))]=(v,'—')
        error=raw.get('ata_smart_error_log',{}).get('summary',{}).get('count')
        if error is not None:
            values['ATA hata günlüğü']=(error,'—')
        snapshots.append(values)
    rows=[['SMART / ID','Önce','NAND sonrası','Sonra','Fark','Son / en kötü / eşik']]
    for key in dict.fromkeys(k for snap in snapshots for k in snap):
        a,b,c=[snap.get(key,(None,None))[0] for snap in snapshots]
        delta=c-a if type(a) is int and type(c) is int else None
        rows.append([key,*['—' if x is None else str(x) for x in (a,b,c,delta)],snapshots[-1].get(key,(None,'—'))[1]])
    return rows
