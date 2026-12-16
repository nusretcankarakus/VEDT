from io import StringIO
import json
from disktest.dashboard import Dashboard
from disktest.safety import Identity
from disktest.progress import Progress, STAGES


class Console(StringIO):
    def isatty(self):
        return True


def test_console(tmp_path, monkeypatch):
    monkeypatch.setenv('VEDT_FRAMEBUFFER', '0')
    track = Progress(10**9, 4096)
    for i, name in enumerate(STAGES):
        screen = Dashboard(Identity('SN', 'Model', 10**9, ''), Console())
        screen.job = tmp_path
        row = track.snapshot([dict(name=name, status='RUNNING')], 10, name, 100, 4)
        screen(row)
        text = screen.stream.getvalue()
        assert f'Adım {i+1}/6' in text and f'Sonraki adım sayısı: {5-i}' in text
        assert 'Toplam' in text and 'Çalışıyor' in text and screen.display is None
        assert json.loads((tmp_path/'ilerleme.json').read_text(encoding='utf-8'))['stage']==name


def test_estimate_only_from_similar_read():
    track = Progress(10**9, 4096)
    assert 'estimated_seconds' not in track.snapshot([], 1)['stage_states'][5]
    rows = [dict(name=STAGES[3], status='PASS', bytes=10**9, seconds=123)]
    assert round(track.snapshot(rows, 150, STAGES[3])['stage_states'][5]['estimated_seconds']) == 123
    assert 'estimated_seconds' not in track.snapshot(rows, 151, final_status='CANCELLED')['stage_states'][5]
