"""Apply a staged WinPE file on the verified boot USB, never an internal disk."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

NEW_WIM = 'c03bba600597e963c376be0731c66e0aaed45690647bc575ccb952e9ea0189a2'
OLD_WIM = 'd2a500e50fc470145c514a27143570474e338a25213a8eb0ad3b2ff4ac5d46c8'
STAGE = 'VEDT-UPDATE-0.9.3'


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('WinPE dosyası eksik veya bağlantı yolu geçersiz.')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def select_partitions(data, boot_source):
    matches = []
    def walk(node, root):
        if node.get('path') == boot_source:matches.append(root)
        for child in node.get('children') or []:walk(child, root)
    for root in data.get('blockdevices', []):walk(root, root)
    if len(matches) != 1 or matches[0].get('type') != 'disk' or matches[0].get('tran') != 'usb':
        raise ValueError('Güncelleme için açılış USB topolojisi doğrulanamadı.')
    root = matches[0]
    parts = {}
    for label, fs in [('DTESP', 'vfat'), ('DTPAYLOAD', 'ntfs'), ('DTREPORTS', 'vfat')]:
        found = [n for n in root.get('children', []) if n.get('label') == label]
        if len(found) != 1:
            raise ValueError('Aynı açılış USB’sinde bölüm eksik/belirsiz: ' + label)
        node = found[0]
        if node.get('type') != 'part' or node.get('fstype') != fs or node.get('ro') not in (False, 0):
            raise ValueError('USB bölüm türü veya yazılabilirliği doğrulanamadı: ' + label)
        if not re.fullmatch(r'/dev/[A-Za-z0-9_-]+', node.get('path', '')):
            raise ValueError('USB bölüm yolu geçersiz.')
        parts[label] = node
    if parts['DTESP'].get('parttype', '').lower() != 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b':
        raise ValueError('USB EFI bölüm türü doğrulanamadı.')
    return parts


def marker(root, media_id, role):
    path = root / 'VEDT-MEDIA.json'
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError('USB medya kaydı geçersiz.')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema_version') != 1 or data.get('media_id') != media_id or data.get('role') != role:
        raise ValueError('USB medya kimliği/rolü eşleşmiyor: ' + role)


def copy_verified(source, target, expected):
    if target.is_symlink():raise ValueError('Güncelleme hedefi bağlantı olamaz.')
    with source.open('rb') as src, target.open('wb') as dst:
        shutil.copyfileobj(src, dst, 4 * 1024**2)
        dst.flush();os.fsync(dst.fileno())
    if digest(target) != expected:raise ValueError('USB WinPE kopyası doğrulanamadı.')


def apply_files(payload, esp, media_id):
    """File-level transaction; a verified backup permits retry after power loss."""
    marker(payload, media_id, 'payload');marker(esp, media_id, 'boot')
    stage = payload / STAGE
    target = esp / 'sources/boot.wim'
    if (esp / 'sources').is_symlink():raise ValueError('EFI kaynak yolu geçersiz.')
    print('USB WinPE sürümü denetleniyor...', flush=True)
    current = digest(target)
    if current == NEW_WIM:return False
    if stage.is_symlink() or not stage.is_dir():
        raise ValueError('WinPE güncelleme dosyası USB’ye hazırlanmamış; Windows güncelleyicisini yeniden çalıştırın.')
    request = stage / 'request.json'
    if request.is_symlink() or request.stat().st_size > 65536:raise ValueError('WinPE güncelleme isteği geçersiz.')
    intent = json.loads(request.read_text(encoding='utf-8-sig'))
    if intent.get('media_id') != media_id or intent.get('sha256') != NEW_WIM or intent.get('schema_version') != 1:
        raise ValueError('WinPE güncelleme isteği USB veya yazılım ile eşleşmiyor.')
    source = stage / 'boot.wim'
    if digest(source) != NEW_WIM:raise ValueError('Hazırlanan WinPE dosyası bozuk; EFI değiştirilmedi.')
    if shutil.disk_usage(esp).free + target.stat().st_size < source.stat().st_size + 8*1024**2:
        raise ValueError('WinPE güncellemesi için EFI bölümünde yer yok.')
    backup = stage / 'boot-before-0.9.3.wim'
    if backup.exists() or backup.is_symlink():
        if digest(backup) != OLD_WIM:raise ValueError('WinPE yedeği doğrulanamadı; EFI değiştirilmedi.')
    else:
        if current != OLD_WIM:raise ValueError('Mevcut WinPE sürümü tanınmıyor; EFI değiştirilmedi.')
        if shutil.disk_usage(stage).free < target.stat().st_size + 8*1024**2:
            raise ValueError('WinPE yedeği için USB kaynak bölümünde yer yok.')
        temporary = stage / 'boot-backup.new'
        copy_verified(target, temporary, OLD_WIM)
        os.replace(temporary, backup)
        # Commit the backup directory entry before touching the EFI copy.
        if hasattr(os, 'sync'):os.sync()
    print('USB WinPE güncelleniyor; işlem bitene kadar bilgisayarı kapatmayın.', flush=True)
    try:
        copy_verified(source, target, NEW_WIM)
    except Exception:
        copy_verified(backup, target, OLD_WIM)
        if hasattr(os, 'sync'):os.sync()
        raise
    if hasattr(os, 'sync'):os.sync()
    print('USB WinPE güncellemesi doğrulandı. Disk testlerine geçiliyor.', flush=True)
    return True


def apply_staged(reports):
    root = Path(reports).parent
    metadata = root / 'VEDT-MEDIA.json'
    if not metadata.is_file():return False  # Linux-only development medium.
    media_id = json.loads(metadata.read_text(encoding='utf-8')).get('media_id', '')
    if not re.fullmatch('[0-9a-f]{32}', media_id):raise ValueError('USB medya kimliği geçersiz.')
    marker(root, media_id, 'reports')
    boot = subprocess.run(['findmnt', '--json', '--evaluate', '--mountpoint', '/run/live/medium', '--output', 'SOURCE'],
                          capture_output=True, text=True, check=True, timeout=10)
    source = json.loads(boot.stdout)['filesystems'][0]['source']
    query = subprocess.run(['lsblk', '--json', '--tree', '--paths', '--output',
                            'PATH,TYPE,LABEL,FSTYPE,RO,MOUNTPOINTS,PARTTYPE,TRAN'], capture_output=True, text=True, check=True, timeout=15)
    parts = select_partitions(json.loads(query.stdout), source)
    if parts['DTREPORTS'].get('mountpoints') != [str(root)]:
        raise ValueError('Rapor alanı açılış USB bölümüyle eşleşmedi.')
    mounted = []
    try:
        for label in ('DTPAYLOAD', 'DTESP'):
            node = parts[label]
            if any(node.get('mountpoints') or []):raise ValueError('Güncelleme USB bölümü önceden bağlı: ' + label)
            if not stat.S_ISBLK(Path(node['path']).stat().st_mode):raise ValueError('USB hedefi blok bölümü değil.')
            point = Path('/run/vedt-update') / label
            point.mkdir(parents=True, exist_ok=True)
            fs = 'ntfs3' if label == 'DTPAYLOAD' else 'vfat'
            subprocess.run(['mount', '-t', fs, '-o', 'rw,nosuid,nodev,noexec', node['path'], str(point)],
                           capture_output=True, check=True, timeout=30)
            mounted.append(point)
        return apply_files(mounted[0], mounted[1], media_id)
    finally:
        for point in reversed(mounted):
            subprocess.run(['umount', str(point)], capture_output=True, check=True, timeout=30)
