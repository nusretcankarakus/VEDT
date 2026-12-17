"""Bounded console history; no extra device requests."""
from collections import deque
import time


class Live:
    def __init__(self):
        self.low=self.high=None
        self.health='UNKNOWN'
        self.changed=set()
        self.events=deque(maxlen=3)
        self.stage=None
        self.history=deque(maxlen=512)
        self.minimum=self.maximum=None
        self.total=self.seconds=0
        self.drop=None

    def note(self,msg):
        self.events.append((time.strftime('%H:%M:%S',time.gmtime(time.time()+10800)),msg))

    def smart(self,data,changes):
        temp=data.get('temperature_c')
        if temp is not None:
            self.low=temp if self.low is None else min(self.low,temp)
            self.high=temp if self.high is None else max(self.high,temp)
        if self.health!=data['health']:
            self.health=data['health']
            self.note('SMART • '+self.label())
        for key,value in changes.items():
            if value['delta']>0 and key not in self.changed:
                self.changed.add(key)
                self.note('SMART artışı • '+key.upper())

    def label(self):
        return {'PASS':'Normal','FAIL':'Arıza','WARNING':'Uyarı'}.get(self.health,'Okunamadı')

    def sample(self,name,elapsed,speed,dt,drop):
        if self.stage!=name:
            self.stage=name
            self.note(name)
            self.history.clear()
            self.minimum=self.maximum=None
            self.total=self.seconds=0
        if speed is not None and dt>0:
            self.minimum=speed if self.minimum is None else min(speed,self.minimum)
            self.maximum=speed if self.maximum is None else max(speed,self.maximum)
            self.total+=dt*speed
            self.seconds+=dt
            self.history.append((elapsed,speed,dt))
        if drop and self.drop is None:
            self.drop=drop['low_gb']
            self.note(f'Yazma hızı düştü • {self.drop:.2f} GB')

    def snapshot(self,elapsed):
        # Average all intervals overlapping each complete one-second window.
        end=int(elapsed)
        totals=[0.0]*200
        weights=[0.0]*200
        for t,v,dt in self.history:
            for sec in range(max(end-200,int(t-dt)),min(end,int(t)+1)):
                overlap=max(0,min(t,sec+1)-max(t-dt,sec))
                totals[sec-end]+=overlap*v
                weights[sec-end]+=overlap
        rates=[v/w if w else None for v,w in zip(totals,weights)]
        buckets=rates[-60:]
        peak=max((v for v in buckets if v is not None),default=0)
        chart=''.join(' ' if v is None else '·░▒█'[round(3*v/(peak or 1))] for v in buckets)
        return dict(low=self.low,high=self.high,health=self.label(),alerts=len(self.changed),
            events=list(self.events),speed_min=self.minimum,speed_max=self.maximum,
            avg=self.total/self.seconds if self.seconds else None,rates=rates,chart=chart,drop=self.drop)


def banner(status):
    words={'PASS':('PASS','BAŞARILI','1;32'),'FAIL':('FAIL','BAŞARISIZ','1;31'),
           'WARNING':('WARN','UYARILI','1;33')}
    word,label,color=words.get(status,('STOP','TAMAMLANMADI','1;33'))
    letters={'P':'#### /#   #/#### /#    /#    ','A':' ### /#   #/#####/#   #/#   #',
      'S':' ####/#    / ### /    #/#### ','E':'#####/#    /#### /#    /#####',
      'D':'#### /#   #/#   #/#   #/#### ','F':'#####/#    /#### /#    /#    ',
      'I':'#####/  #  /  #  /  #  /#####','L':'#    /#    /#    /#    /#####',
      'W':'#   #/#   #/# # #/# # #/ # # ','R':'#### /#   #/#### /#  # /#   #',
      'N':'#   #/##  #/# # #/#  ##/#   #','T':'#####/  #  /  #  /  #  /  #  ',
      'O':' ### /#   #/#   #/#   #/ ### '}
    return ['  '.join(letters[c].split('/')[i] for c in word) for i in range(5)]+[label],color
