from copy import deepcopy
from disktest.batch import plan


def graph():
    nodes = []
    for path, serial, tran, mounted in [('/dev/sda', 'BOOT', 'usb', ['/run/live/medium']),
          ('/dev/sdb', 'SATA', 'sata', []), ('/dev/nvme0n1', 'NVME', 'nvme', [])]:
        nodes.append({'path': path, 'serial': serial, 'model': 'Model', 'size': 67108864,
                      'wwn': 'wwn-' + serial, 'type': 'disk', 'maj:min': f'8:{len(nodes) * 16}',
                      'tran': tran, 'rm': False, 'ro': False, 'mountpoints': mounted})
    return {'blockdevices': nodes}


def paths(data):
    return {n['path']: '/sys/devices/pci0000:00/disk' for n in data['blockdevices']}


def test_unattended_queue_selects_all_internal_but_never_boot_usb():
    data = graph()
    queue, skipped = plan(data, paths(data))
    assert {x.serial for x in queue} == {'SATA', 'NVME'}
    assert skipped[0]['path'] == '/dev/sda'


def test_usb_ancestor_cannot_masquerade_as_sata():
    data = graph()
    mapping = paths(data)
    mapping['/dev/sdb'] = '/sys/devices/pci0000:00/usb2/2-1/disk'
    queue, _ = plan(data, mapping)
    assert [x.serial for x in queue] == ['NVME']


def test_mounted_internal_and_missing_transport_are_protected():
    data = graph()
    data['blockdevices'][1]['mountpoints'] = ['/mnt/used']
    data['blockdevices'][2]['tran'] = None
    queue, skipped = plan(data, paths(data))
    assert not queue and len(skipped) == 3


def test_duplicate_wwn_is_not_two_independent_targets():
    data = graph()
    data['blockdevices'][2]['wwn'] = data['blockdevices'][1]['wwn']
    queue, _ = plan(data, paths(data))
    assert queue == []


def test_missing_wwn_is_recorded_and_shown(capsys):
    from disktest.batch import show_skipped
    data = graph()
    data['blockdevices'][1]['wwn'] = ''
    data['blockdevices'][1]['serial'] = ''
    queue, skipped = plan(data, paths(data))
    assert [target.serial for target in queue] == ['NVME']
    row = next(row for row in skipped if row['path'] == '/dev/sdb')
    assert row['missing_identity_fields'] == ['seri numarası', 'WWN']
    assert row['identity']['model'] == 'Model'
    show_skipped([row])
    output = capsys.readouterr().out
    assert 'WWN: OKUNAMADI' in output and 'Seri: OKUNAMADI' in output


def test_two_internal_disks_without_wwn_are_selected_by_unique_serials():
    data = graph()
    for row in data['blockdevices']:row['wwn'] = ''
    queue, _ = plan(data, paths(data))
    assert {target.serial for target in queue} == {'SATA', 'NVME'}


def test_empty_batch_never_completes_or_starts_raw_io(tmp_path, monkeypatch):
    import json
    import shutil
    from disktest import batch
    monkeypatch.setattr(batch, 'persistent_reports', lambda _: None)
    monkeypatch.setattr(batch, 'settle', lambda: None)
    monkeypatch.setattr(batch, 'inventory', lambda: {'blockdevices': []})
    monkeypatch.setattr(shutil, 'which', lambda _: '/mock/tool')
    monkeypatch.setattr(batch.os, 'sync', lambda: None, raising=False)
    def forbidden(*args, **kwargs):
        raise AssertionError('No target may reach raw I/O or dashboard')
    monkeypatch.setattr(batch, 'run_raw', forbidden)
    monkeypatch.setattr(batch, 'Dashboard', forbidden)
    result = batch.run_batch(tmp_path, boot_usb_verified=True)
    assert result['complete'] is False and result['status'] == 'NOT_STARTED'
    assert result['results'] == []
    assert json.loads((tmp_path / 'toplu-sonuc.json').read_text(encoding='utf-8'))['complete'] is False
    assert 'Test başlatılmadı' in (tmp_path / 'index.html').read_text(encoding='utf-8')
    assert 'Test başlatılmadı' in (tmp_path / 'toplu-sonuc.html').read_text(encoding='utf-8')
    assert json.loads((tmp_path / 'windows-hazirlik.json').read_text(encoding='utf-8'))['targets'] == []
