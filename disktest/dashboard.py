"""Navy graphical screen with a readable terminal fallback."""
from __future__ import annotations
import os
import json
import shutil
import threading
import sys
import time
from .language import status_text, error_text
from .progress import Progress, STAGES, duration

_latest = None


def clean(value):
    return ''.join(c if c.isprintable() else ' ' for c in str(value))


class Dashboard:
    def __init__(self, target, stream=None, *, laboratory=True, keep_result=False):
        self.target = target
        self.laboratory = laboratory
        self.keep_result = keep_result
        self.stream = stream if stream is not None else sys.stdout
        self.terminal = self.stream.isatty()
        self.last = None
        self.last_paint = -1e30
        self.display = self.renderer = None
        self.graphics_attempted = False
        from .f2 import Keys
        self.keys=Keys()
        self.stop = threading.Event()
        self.worker = None
        self.lock = threading.Lock()
        self.job = None
        self.saved_at = -1e30
        self.saved_phase = None
        self.smart_lines=['SMART ölçümü bekleniyor']
        self.sensor_lines=[]
        self.system_line='Sistem ölçümü bekleniyor'
        self.save_error = False
        global _latest
        if _latest is not None:
            _latest.close()
        _latest = self

    def color(self, text, code):
        return f'\x1b[{code}m{text}\x1b[0m' if self.terminal else text

    def smart_panel(self,before,now):
        from .panels import smart
        try:self.smart_lines=smart(before,now)
        except (TypeError,ValueError,AttributeError,KeyError):self.smart_lines=['SMART verileri ayrıştırılamadı.']

    def stop_clock(self):
        self.stop.set()
        if self.worker:
            self.worker.join()
            self.worker=None
        self.keys.close()

    def clock(self):
        while not self.stop.wait(.25):
            with self.lock:
                row=self.frame.copy()
                try:self.keys.poll(row.get('wait_enter',False))
                except OSError:self.keys.close()
                age=time.monotonic()-self.sample_at
                row['age']=age
                row['elapsed_seconds']=row.get('elapsed_seconds',0)+age
                if row.get('stage_index') is not None and row.get('event_kind')!='end':
                    row['stage_elapsed_seconds']=row.get('stage_elapsed_seconds',0)+age
                for k in ('stage_eta_seconds','overall_eta_seconds'):
                    if row.get(k) is not None:row[k]=max(0,row[k]-age) if age<5 else None
                if age>=5:row['mib_per_s']=None
                try:self._text(row)
                except OSError:return

    def close(self):
        self.stop_clock()
        if self.display is not None:
            self.display.close()
            self.display = None

    def __call__(self, row):
        self.last = row
        now = time.monotonic()
        if row.get('event_kind') == 'update' and now-self.last_paint < 1 and self.saved_phase==row.get('stage') and now-self.saved_at<10:
            return
        self.last_paint = now
        if self.job and (now-self.saved_at >= 10 or self.saved_phase != row.get('stage') or row.get('final_status')):
            self.saved_at, self.saved_phase = now, row.get('stage')
            try:
                from .journal import diagnostics,write
                data=dict(row,serial=self.target.serial,timestamp=time.time(),**diagnostics())
                metrics=data['system']
                if 'stat' in metrics:
                    ticks=list(map(int,metrics['stat'].split()[1:9]))
                    total,idle=sum(ticks),sum(ticks[3:5])
                    a,b=getattr(self,'cpu_ticks',(total,idle))
                    if total>a:metrics['cpu_pct']=round(100*(1-(idle-b)/(total-a)),1)
                    self.cpu_ticks=total,idle
                if 'meminfo' in metrics:
                    mem={x.split(':')[0]:int(x.split()[1]) for x in metrics['meminfo']}
                    if mem.get('MemTotal') and 'MemAvailable' in mem:
                        metrics['ram_pct']=round(100*(1-mem['MemAvailable']/mem['MemTotal']),1)
                from .panels import sensors
                self.sensor_lines=sensors()
                def pct(key):return f"%{metrics[key]:.0f}" if key in metrics else '—'
                cpu=max((data.get('cpu_c') or {}).values(),default=None)
                self.system_line=f"CPU {pct('cpu_pct')}   "+(f"{cpu:.0f} °C" if cpu is not None else '—')+f"   RAM {pct('ram_pct')}"
                write(self.job/'ilerleme.json',json.dumps(data,ensure_ascii=False).encode())
                self.save_error = False
            except OSError:
                self.save_error = True
                print("\033[1;97;41m USB ara kaydı yazılamadı! \033[0m",flush=True)
                if not row.get('final_status'):raise
        if not self.graphics_attempted:
            self.graphics_attempted = True
            if self.terminal and sys.platform == 'linux' and os.environ.get('VEDT_FRAMEBUFFER') == '1':
                try:
                    from .graphics import PanelRenderer
                    from .framebuffer import Framebuffer
                    self.renderer = PanelRenderer(self.target, laboratory=self.laboratory)
                    self.display = Framebuffer()
                except Exception:
                    self.close()
        if self.display is not None:
            try:
                self.display.present(self.renderer.frame(row))
                return
            except Exception:
                self.close()  # A display failure must not abort the disk worker.
        if self.terminal and not self.laboratory and not row.get('final_status') and not self.stop.is_set():
            with self.lock:
                if self.worker is None and sys.platform=='linux' and sys.stdin.isatty():
                    self.keys.start(sys.stdin)
                self.frame=row.copy()
                self.sample_at=now
                self._text(row)
            if not self.worker:
                self.worker=threading.Thread(target=self.clock,daemon=True)
                self.worker.start()
        else:
            if row.get('final_status'):self.stop_clock()
            self._text(row)

    def _text(self, row):
        stage = clean(row.get('stage', 'Başlangıç kontrolleri'))
        percent = row.get('percent')
        progress = f'%{percent:.1f}' if percent is not None else 'Ölçülüyor'
        elapsed = duration(row.get('elapsed_seconds', 0))
        stage_time = duration(row.get('stage_elapsed_seconds', 0))
        stage_eta = duration(row.get('stage_eta_seconds'))
        total_eta = duration(row.get('overall_eta_seconds'))
        speed = max(0, row.get('mib_per_s') or 0)
        temp = row.get('temperature_c')
        temperature = f'{temp:g} °C' if temp is not None else 'Alınamadı'
        if not self.terminal:
            self.stream.write(f'{elapsed} | {stage} | {progress} | {speed:.2f} MiB/sn | '
                              f'Aşama {stage_time} / kalan {stage_eta} | Toplam kalan {total_eta}\n')
            self.stream.flush()
            return
        size = shutil.get_terminal_size((100, 33))
        width = max(32, min(204, size.columns-1))
        if self.keys.visible and not row.get('final_status'):
            from .f2 import lines
            if self.keys.panel in (1,3):
                from .panels import page
                info=self.smart_lines if self.keys.panel==1 else [self.system_line,'Test diski   '+temperature]+self.sensor_lines
                panel,self.keys.page=page(self.keys.panel,self.keys.page,self.target.serial,info,size.lines)
                panel=[clean(x)[:width] for x in panel]
            else:panel=lines(self.target,row,width,size.lines)
            panel[0]=panel[0].ljust(width)
            rendered=[self.color(x,'1;97;44' if i==0 else '1;36' if i==len(panel)-1 else '1;33' if i==3 else '37') for i,x in enumerate(panel)]
            self.stream.write('\x1b[H'+'\x1b[K\n'.join(rendered)+'\x1b[K\x1b[J')
            self.stream.flush()
            return
        line = lambda value: clean(value)[:width]
        states = row.get('stage_states') or [{'name': name, 'status': 'PENDING'} for name in STAGES]
        labels = {'PENDING':'Bekliyor', 'RUNNING':'Çalışıyor', 'PASS':'Tamamlandı',
                  'FAIL':'Başarısız', 'STOPPED':'Durduruldu'}
        def bar(title, value):
            length = max(8, min(60, width-20))
            done = int(length * min(100, max(0, value or 0)) / 100)
            amount = f'%{value:.2f}' if value is not None else '...'
            return self.color(line(f'{title:7} ['+'#'*done+'-'*(length-done)+'] '+amount), '1;36')

        final = row.get('final_status')
        index = row.get('stage_index')
        if getattr(self,'read_only',False):
            states = [dict(states[i]) for i in (0,1,3)]
            states[2]['name']='Tam yüzey okuma (salt okunur)'
            index = {0:0,1:1,3:2}.get(index)
            if index==2:
                stage=states[2]['name']
            passed = sum(x['status']=='PASS' for x in states)
            total_eta = stage_eta if index==2 else 'Ölçülüyor'
            row=dict(row,overall_percent=min(100,(100*passed+((percent or 0) if index==passed else 0))/3))
        if index is None:
            count = sum(s['status']=='PASS' for s in states)
            heading = f'{count}/{len(states)} tamamlandı'
        else:
            heading = f'Adım {index+1}/{len(states)}  |  Sonraki adım sayısı: {len(states)-index-1}'
        pulse = status_text(final) if final else 'CANLI ' + '|/-\\'[int(row.get('elapsed_seconds', 0)) % 4]
        if not final:
            idx=int(time.monotonic()*4)%12
            pos=min(idx,12-idx)
            pulse='['+' '*pos+'O'+' '*(6-pos)+']  Son veri: '+str(int(row.get('age',0)))+' sn önce'
        volume = row.get('stage_bytes', 0)/1e9
        lines = [self.color(line(f' VEDT  |  Vektron Elektronik Disk Test    {pulse}'), '1;97;44'),
                 line(f'Seri: {self.target.serial}   Kapasite: {self.target.size_bytes/1e9:.2f} GB'),
                 line('Model: '+self.target.model+'  |  NAND: '+str(row.get('nand_label','—'))),
                 self.color(line(heading), '1;33'),
                 self.color(line(stage), '1;37'),
                 bar('Aşama', percent),
                 line(f'Geçen: {stage_time}    Tahmini kalan: {stage_eta}'),
                 line(f'Hız: {speed:.1f} MiB/sn    Sıcaklık: {temperature}    İşlenen: {volume:.3f} GB'),
                 bar('Toplam', row.get('overall_percent')),
                 line(f'{len(states)} aşama geçen: {elapsed}    Tahmini kalan: {total_eta}')]
        for i, item in enumerate(states):
            status = item['status']
            color = {'PASS':'1;32','RUNNING':'1;36','FAIL':'1;31','STOPPED':'1;33'}.get(status,'90')
            eta = item.get('estimated_seconds')
            suffix = '  ~'+duration(eta) if eta is not None else ''
            lines.append(self.color(line(f"{i+1:02}  {labels.get(status,status):12} {item['name']}"+suffix), color))
        if row.get('age',0)>=5:
            lines[7]=line(f"Yeni ölçüm bekleniyor • Son işlenen: {volume:.3f} GB")
        if size.lines>=30 and width>=79:
            w=width
            pad=' '*max(0,(size.columns-w)//2)
            def ink(text,code='37'):
                return self.color(clean(text),code)
            def pair(left,right,code='37',accent='1;37'):
                right=clean(right)[:w-6]
                room=w-4-len(right)
                return '  '+ink(clean(left)[:room-1].ljust(room),code)+ink(right,accent)
            def section(title):
                return ink('  '+title+'  ','1;36')+ink('─'*(w-len(title)-4),'90')
            def gauge(title,value,code):
                n=w-24
                ratio=max(0,min(100,value or 0))
                full=int(n*ratio/100)
                text=f'%{ratio:.2f}' if value is not None else '...'
                return ('  '+ink(f'{title:<10}','1;37')+ink('█'*full,code)+
                        ink('░'*(n-full),'90')+ink(text.rjust(10),code))
            live=row.get('live',{})
            mode={'NUMUNE':'NUMUNE','SERVIS':'TEKNİK SERVİS','OKUMA':'SALT OKUNUR','DAYANIKLILIK':'DAYANIKLILIK'}.get(row.get('profile'),'TEST')
            header='  VEDT  0.10.0   /   '+mode
            def num(key):
                v=live.get(key)
                return f'{v:.1f}' if v is not None else '—'
            health=live.get('health','Bekleniyor')
            if live.get('alerts'):health+=f"   +{live['alerts']} sayaç"
            smart_color='1;31' if health.startswith('Arıza') else '1;32' if health=='Normal' else '1;33'
            eta=row.get('overall_eta_seconds')
            finish=time.strftime('%H.%M',time.gmtime(time.time()+10800+eta)) if eta is not None and not final else '—'
            n=max(0,min(10,round(temp/10))) if temp is not None else 0
            thermal='90' if temp is None else '1;31' if temp>=70 else '1;33' if temp>=55 else '1;36'
            drop=live.get('drop')
            cache=f'Yazma düşüşü ~{drop:.2f} GB' if drop is not None else 'Yazma düşüşü gözlenmedi'
            if getattr(self,'read_only',False):cache='Salt okunur'
            lines=[ink(header.ljust(w-len(pulse)-2)+pulse+'  ','1;97;44'),'',
                   section('DİSK BİLGİLERİ'),
                   pair('Seri no   '+self.target.serial,f'{self.target.size_bytes/1e9:.2f} GB'),
                   pair('Model     '+self.target.model,'NAND   '+str(row.get('nand_label','—'))),
                   pair(self.system_line,'SMART   '+health,'37',smart_color),
                   '',section('TEST İLERLEMESİ'),
                   pair(stage,heading,'1;37','1;36'),
                   gauge('Aşama',percent,'1;36'),
                   pair('Geçen   '+stage_time,'Tahmini kalan   '+stage_eta),
                   '',gauge('Toplam',row.get('overall_percent'),'1;37'),
                   pair('Geçen   '+elapsed+'     Bitiş (TR) ~'+finish,'Tahmini kalan   '+total_eta),
                   '',section('ANLIK ÖLÇÜMLER'),
                   pair((f'Hız   {speed:.1f} MiB/sn' if row.get('age',0)<5 else 'Yeni ölçüm bekleniyor'),
                        f'İşlenen   {volume:.3f} GB'),
                   pair("Aşama MiB/sn   Min "+num('speed_min')+"   Ort "+num('avg')+"   Maks "+num('speed_max'),''), 
                   pair('Disk  ['+'█'*n+'░'*(10-n)+']  '+temperature,'Test °C   Min '+num('low')+'   Maks '+num('high'),thermal,'1;37')]
            from .panels import bars
            h=max(2,min(8,size.lines-35))
            peak,graph=bars(live.get('rates',[]),w-4,h)
            lines.append(pair(f'Hız   1 sn/sütun   Tepe {peak:.1f} MiB/sn',cache,'1;36','1;33' if drop is not None else '37'))
            lines.extend('  '+ink(r,'1;36') for r in graph)
            lines+=['',section('TEST AŞAMALARI')]
            for i,item in enumerate(states):
                status=item['status']
                symbol,code={'PASS':('[+]','1;32'),'RUNNING':('[>]','1;36'),'FAIL':('[!]','1;31'),
                             'STOPPED':('[!]','1;33')}.get(status,('[ ]','90'))
                eta=item.get('estimated_seconds')
                hint='  ~'+duration(eta) if eta is not None else ''
                lines.append(pair(f"{symbol}  {i+1:02}   {item['name']}",labels.get(status,status)+hint,code,code))
            if size.lines>=36:
                lines+=['',section('SON OLAYLAR')]
                lines.extend(pair(t+'   '+msg,'') for t,msg in live.get('events',[])[-3:])
            if size.lines<33:lines=[x for x in lines if x]
            if size.lines>=40:lines+=['',ink('─'*w,'90')]
            if not final:
                lines.append(pair('F1  SMART    F2  NAND    F3  Sistem' if self.keys.fd is not None else 'VEDT','Ctrl+C   Testi durdur','1;37','37'))
            while len(lines)>size.lines-1 and '' in lines:lines.remove('')
            if self.save_error and len(lines)>=size.lines-1 and '' in lines:lines.remove('')
            lines=[pad+x for x in lines]
            if size.lines>=35:lines=['']*min(4,(size.lines-len(lines)-3)//2)+lines
        elif row.get('live'):
            info=row['live']
            def degree(k):return str(info[k]) if info.get(k) is not None else '—'
            lines.append(line("Test °C   Min "+degree('low')+"   Maks "+degree('high')+"   SMART "+info.get('health','—')))
        if final:
            from .live_stats import banner
            art,code=banner(final)
            lines=[self.color(x.center(width),code) for x in art]+['',line('Seri: '+self.target.serial+'   '+self.target.model),
                line('Toplam '+(f"%{row['overall_percent']:.2f}" if row.get('overall_percent') is not None else '—')+'   Süre: '+elapsed+'   Disk sıcaklığı (°C)   Min '+str(row.get('live',{}).get('low') if row.get('live',{}).get('low') is not None else '—')+'   Maks '+str(row.get('live',{}).get('high') if row.get('live',{}).get('high') is not None else '—'))]
            lines.extend(line(labels.get(item['status'],item['status'])+'   '+item['name']) for item in states)
        if self.save_error:
            lines.append(self.color('USB ara kaydı yazılamadı.', '1;31'))
        if not final and (size.lines<30 or width<79):
            lines.append(self.color(line(('F1 SMART  F2 NAND  F3 Sistem  |  ' if self.keys.fd is not None else '')+'Ctrl+C: testi durdur   |   Süre bu diske aittir.'), '33'))
        self.stream.write('\x1b[H'+'\x1b[K\n'.join(lines)+'\x1b[K\x1b[J')
        self.stream.flush()

    def finish(self, session, directory):
        tracker = Progress(self.target.size_bytes, session.get('settings',{}).get('mixed_operations',4096))
        rows = session.get('stages',[])
        if getattr(self,'read_only',False) and len(rows)==3:
            rows=[*rows[:2],dict(rows[2],name=STAGES[3])]
        current = rows[-1]['name'] if rows else None
        state = tracker.snapshot(rows, session.get('elapsed_seconds',0), current,
            rows[-1].get('bytes',0) if rows else 0,
            rows[-1].get('seconds',0) if rows else 0, final_status=session['status'])
        completed = session.get('full_capacity_verified') and not session.get('error') and session['status'] in ('PASS','WARNING')
        if completed:
            state.update(percent=100, overall_percent=100, stage_eta_seconds=0, overall_eta_seconds=0)
        state['nand_label']=session.get('nand',{}).get('cell_type') or 'Belirsiz'
        state.update(live=session.get('live_summary',{}),temperature_c=session.get('temperature_c'), mib_per_s=0,
                     error_message=error_text(session) if session.get('error') else None,
                     event_kind='end')
        self(state)
        if not self.keep_result:
            self.close()
        label = self.color(status_text(session['status']),
                           {'FAIL':'31','WARNING':'33','PASS':'32'}.get(session['status'],'33'))
        self.stream.write(f'\nSonuç: {label}\n')
        if session.get('error'):
            self.stream.write('Hata: '+error_text(session)+'\n')
        self.stream.write('USB raporu: '+clean(directory.resolve())+'\n')
        self.stream.flush()


def wait_for_result():
    """Keep the final panel visible; an already queued Windows reboot still proceeds."""
    screen = _latest
    if screen is None or screen.display is None or not screen.last or not screen.last.get('final_status'):
        return
    try:
        final_image = screen.renderer.frame(screen.last)
        while True:
            screen.display.present(final_image)
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    except Exception:
        pass
    finally:
        screen.close()
