"""Local photo panel. Only the dashboard thread reads console keys."""
import os
import select
import threading
import textwrap
import time


class Keys:
    def __init__(self):
        self.fd=None
        self.visible=False
        self.panel=0
        self.page=0
        self.enter=threading.Event()
        self.buffer=b''
        self.last=0

    def start(self,stream):
        if self.fd is not None:return
        import termios
        try:
            fd=stream.fileno()
            old=termios.tcgetattr(fd)
            mode=termios.tcgetattr(fd)
            mode[3]&=~(termios.ICANON|termios.ECHO|termios.ECHONL)
            mode[6][termios.VMIN]=0
            mode[6][termios.VTIME]=0
            self.old=old
            self.fd=fd
            termios.tcsetattr(fd,termios.TCSANOW,mode)
        except (OSError,ValueError,AttributeError,termios.error):
            self.fd=None

    def close(self):
        if self.fd is not None:
            import termios
            termios.tcsetattr(self.fd,termios.TCSANOW,self.old)
            self.fd=None
        self.visible=False

    def poll(self,waiting):
        if self.fd is not None and select.select([self.fd],[],[],0)[0]:
            self.feed(os.read(self.fd,128),waiting)

    def feed(self,data,waiting):
        now=time.monotonic()
        if now-self.last>1:self.buffer=b''
        self.last=now
        data=self.buffer+data
        if waiting and (b'\n' in data or b'\r' in data):self.enter.set()
        tokens={b'\x1b[['+bytes([64+i]):i for i in (1,2,3)}
        tokens.update({b'\x1bO'+bytes([79+i]):i for i in (1,2,3)})
        tokens.update({f'\x1b[1{i}~'.encode():i for i in (1,2,3)})
        tokens.update({b'\x1b[5~':-1,b'\x1b[6~':-2})
        for suffix in data.split(b'\x1b')[1:]:
            for code,num in tokens.items():
                if not suffix.startswith(code[1:]):continue
                if num<0:
                    self.page=max(0,self.page+(1 if num==-2 else -1))
                else:
                    self.panel=0 if num==self.panel else num
                    self.visible=bool(self.panel)
                    self.page=0
                break
        self.buffer=data[data.rfind(b'\x1b'):] if b'\x1b' in data else b''
        if not any(t.startswith(self.buffer) and t!=self.buffer for t in tokens):self.buffer=b''


def lines(target,row,width,height):
    n=row.get('nand_view') or {}
    def clean(x):return ''.join(c if c.isprintable() else ' ' for c in str(x))
    title='VEDT  |  F2  NAND TANILAMA'
    bottom='F2: Test ekranına dön   |   Test duraklatılmadı'
    rows=[title,'Seri: '+clean(target.serial)+'   '+clean(target.model),
          'Kontrolcü: '+clean(n.get('controller') or 'Belirsiz')+'   Beyan: '+clean(n.get('declared') or 'Yok'),
          'NAND: '+clean(row.get('nand_label','Bekliyor'))+'   '+clean(n.get('method') or ''),
          'Aşama: '+clean(row.get('stage','Başlangıç'))]
    if n.get('ids'):
        rows.extend(clean(v) for v in n['ids'][:2])
    else:rows.append('Flash ID: Henüz doğrulanmadı')
    if n.get('declared')=='SM2259XT3' and not any(k in n['checks'] for k in ('R1','R5')):
        rows.append('R1/R5 • Henüz denenmedi veya gerekli koşullar sağlanmadı')
    if not n:rows.append('NAND sorgusu bekleniyor')
    for k,v in n.get('checks',{}).items():rows.append(clean(k+' • '+v))
    for msg in n.get('errors',[]):
        rows.extend(textwrap.wrap(clean(msg),width,break_on_hyphens=False))
    if len(rows)>height-2:
        rows=rows[:height-3]+['Ayrıntılar USB üzerindeki NAND kaydında']
    return [x[:width] for x in rows+[bottom]]


def view(n,declared):
    return dict(controller=n.get('controller'),declared=declared,method=n.get('method'),
                errors=list(n.get('errors',[])),checks=dict(n.get('checks',{})),
                ids=['Flash ID: '+str(b.get('flash_id',''))+' '+str(b.get('nand_model') or '')+' '+str(b.get('cell_type') or '')
                     for b in n.get('banks',[])[:2]])
