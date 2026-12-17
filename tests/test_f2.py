import os
from types import SimpleNamespace
import pytest
from disktest.f2 import Keys, lines, view


def test_fragments_and_enter():
    k=Keys()
    for seq in (b'\x1b[[B',b'\x1bOQ',b'\x1b[12~'):
        for c in seq:k.feed(bytes([c]),True)
        assert k.visible and not k.enter.is_set()
        k.feed(seq,True)
        assert not k.visible
    k.feed(b'\n',False)
    assert not k.enter.is_set()
    k.feed(b'\n',True)
    assert k.enter.is_set()


def test_photo():
    data=view(dict(checks={'R1':'yok','R5':'yok'},errors=['SMART • ATA B0/00','SMI F0 • ATA F0/55']), 'SM2259XT3')
    panel=lines(SimpleNamespace(serial='SN123',model='SSD'),dict(nand_view=data,nand_label='Belirsiz'),80,25)
    assert all(any(x in line for line in panel) for x in ('SN123','Beyan: SM2259XT3','B0/00','F0/55','R1','R5','Belirsiz'))
    assert len(panel)<25 and max(map(len,panel))<=80


@pytest.mark.skipif(os.name!='posix',reason='Linux console')
def test_console():
    import pty,termios
    a,b=pty.openpty()
    k=Keys()
    with os.fdopen(b,'r') as stdin,os.fdopen(a,'wb',buffering=0) as keyboard:
        old=termios.tcgetattr(b)
        k.start(stdin)
        assert termios.tcgetattr(b)[3]&termios.ISIG
        keyboard.write(b'\x1b[[B')
        k.poll(True)
        assert k.visible and not k.enter.is_set()
        keyboard.write(b'\x1b[[B\r')
        k.poll(True)
        assert not k.visible and k.enter.is_set()
        k.close()
        assert termios.tcgetattr(b)==old

@pytest.mark.parametrize('cols,rows',[(80,25),(80,30),(137,38)])
def test_layout(monkeypatch,cols,rows):
    import io,re
    from disktest.dashboard import Dashboard
    monkeypatch.setattr('shutil.get_terminal_size',lambda _:os.terminal_size((cols,rows)))
    stream=io.StringIO()
    screen=Dashboard(SimpleNamespace(serial='S',model='SSD',size_bytes=10**9),stream)
    screen.terminal=True
    screen._text(dict(stage_index=2,stage='Yazma'))
    text=re.sub(r'\x1b\[[0-9;]*[A-Za-z]','',stream.getvalue())
    assert text.count('Ctrl+C')==1 and 'Adım 3/6' in text
    assert len(text.splitlines())<rows and all(len(line)<cols for line in text.splitlines())
    if rows>=30:assert 'DİSK BİLGİLERİ' in text and 'ANLIK ÖLÇÜMLER' in text

def test_switches():
    k=Keys()
    for code,n in [(b'\x1b[[A',1),(b'\x1bOQ',2),(b'\x1b[13~',3),(b'\x1b[[C',0)]:
        k.feed(code,True)
        assert k.panel==n and k.visible==bool(n) and not k.enter.is_set()


def test_vertical():
    from disktest.panels import bars,smart,page
    from disktest.live_stats import Live
    l=Live()
    for t,r in [(.5,10),(1,20),(1.5,30),(2,30)]:l.sample('test',t,r,.5,None)
    rates=l.snapshot(2)['rates']
    assert rates[-2:]==[15,30]
    assert bars(rates,3,2)==(30,['  │',' ││'])
    assert page(1,99,'SN',list(map(str,range(50))),25)[1]==2
    assert 'Güvensiz kapanma' in smart({},dict(raw=dict(nvme_smart_health_information_log=dict(unsafe_shutdowns=8))))[-1]


def test_stats():
    from disktest.live_stats import Live,banner
    l=Live()
    for t in (None,41,38,49,None):
        l.smart(dict(temperature_c=t,health='PASS'),dict(ata_199=dict(delta=1)))
    l.sample('A',1,10,1,None)
    l.sample('A',2,30,3,dict(low_gb=15))
    r=l.snapshot(2)
    assert (r['low'],r['high'],r['alerts'],r['avg'],r['drop'])==(38,49,1,25,15)
    assert len(r['chart'])==60 and len(r['events'])==3
    l.sample('B',65,4,1,None)
    assert l.snapshot(65)['speed_max']==4 and l.snapshot(65)['high']==49
    for status in ('PASS','FAIL','WARNING','CANCELLED'):
        assert len(banner(status)[0])==6
