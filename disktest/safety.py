"""Pure identity rules, supplemented by Linux ownership checks in device.py."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    serial: str
    model: str
    size_bytes: int
    wwn: str


@dataclass(frozen=True)
class Authorization:
    target: Identity
    allow_destroy: bool = False
    read_only: bool = False


def missing_identity_fields(target: Identity) -> list[str]:
    missing = [label for name, label in (('serial', 'seri numarası'), ('model', 'model'), ('wwn', 'WWN'))
               if not isinstance(getattr(target, name), str) or not getattr(target, name).strip()]
    if type(target.size_bytes) is not int or target.size_bytes <= 0:
        missing.append('kapasite')
    return missing


def validate_identity(auth: Authorization, candidates: list[Identity], *,
                      protected: list[Identity], in_use: bool, inventory_complete: bool) -> Identity:
    if not inventory_complete:
        raise ValueError("Disk/topoloji keşfi eksik; işlem kilitli.")
    if not auth.allow_destroy and auth.read_only is not True:
        raise ValueError("Veri silme yetkisi yok.")
    wanted = auth.target
    missing = [name for name in missing_identity_fields(wanted) if name != 'WWN']
    if missing:
        raise ValueError('Otomatik mod için eksik/geçersiz kimlik alanları: ' + ', '.join(missing) + '.')
    # Matching duplicate serials are ambiguous even if other fields differ.
    same_serial = [c for c in candidates if c.serial.strip() == wanted.serial.strip()]
    if len(same_serial) != 1 or same_serial[0] != wanted:
        raise ValueError("Hedef kimliği eksik, belirsiz veya uyuşmuyor.")
    if any(c.serial == wanted.serial or (wanted.wwn and c.wwn == wanted.wwn) for c in protected):
        raise ValueError("Açılış/rapor diski test hedefi olamaz.")
    if in_use:
        raise ValueError("Hedef kullanımda; işlem kilitli.")
    return same_serial[0]
