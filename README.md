# VEDT — Vektron Elektronik Disk Test

Türkçe arayüz ve raporlarla HDD/SSD testi için geliştirilen açık kaynak teknik servis aracı. Önceki adı DiskTest86 idi; GitHub deposu VEDT olarak yeniden adlandırıldı; dahili `disktest` paket adı uyumluluk için korunuyor.

**Kurulum sırası**  [0.9.5 tam imajı](docs/095.md) → [0.9.6](docs/096.md) → [0.10.0](docs/0100.md). 0.9.6 sonrasında USB’den bir kez başlatıp WinPE doğrulamasını tamamlayın.

## 0.10.0 • Canlı İzleme (beta)

[USB güncellemesi](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC) · [Kurulum ve kısayollar](docs/0100.md)

0.9.6 USB üzerinde VEDT-0.10.0-USB-GUNCELLEME.zip paketini kullanın. F1 SMART, F2 NAND, F3 sistem sensörlerini gösterir. Ctrl+C testi durdurur. **1, 2, 4 ve 6 hedefteki verileri siler.**

SHA-256 `49e60feaf73733acc2d3ffe6bb122ea3b3ad26b7eb3d585e214ccc5bc5e6ba8d`

## 0.9.6 • USB güncellemesi (beta)

[İndirme klasörü](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC) · [Kurulum ve sürüm notları](docs/096.md)

Yalnızca 0.9.5 USB’si içindir. `VEDT-0.9.6-USB-GUNCELLEME.zip` dosyasını indirip bilgisayarda çıkarın. Birleşik ZIP SHA-256 değeri `2f08994773ed2fa8b99f67166bb5a8d405db50779d52df0525cd215dcd73fa09`. **1, 2, 4 ve 6 hedef diskteki tüm verileri siler.** Numune ve dayanıklılıkta TRIM uygulanabilir. Saha doğrulaması bekleniyor.

## 0.9.5 • Tam USB imajı

**1, 2, 4 ve 6 numaralı seçenekler hedef diskteki tüm verileri siler.** Yazmalı modlarda tek dahili disk takın. Salt okunur mod 3 birden fazla diski destekler. İmajı yazmadan önce USB raporlarını yedekleyin.

[0.9.5 kullanım ve kurulum rehberi](docs/095.md) · [Drive sürüm klasörü](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC)

Teknik servis form numarası, dayanıklılık döngüleri, 60 saniyelik boşta ve soğuma ölçümleri, ayrıntılı SMART tablosu ve hız düşüşünün başladığı GB aralığı eklendi. Menüde 6 ile uyumlu tam rapordan yeniden test yapmadan Windows kurulumu başlatılabilir.

`VEDT-combined-0.9.5-dev.img` SHA-256 `97732646d2125981a0d7d42b22a0c5052870c4edf98c858ead02c0867014cf3e`

UEFI menüsü ve salt okunur SATA/NVMe testleri sanal ortamda doğrulandı. Fiziksel Windows ilk oturumu, Secure Boot ve NAND tespiti henüz doğrulanmadı. Soğumada salt okunur sayaç geçici olarak 2/3 görünebilir. Rapor alanı 2 GiB, otomatik genişletme yok.

## Güvenli dosya demosu

Python 3.11+ ile depo kökünde:

```sh
python -m venv .venv
# Linux: source .venv/bin/activate
# Windows PowerShell: .venv/Scripts/Activate.ps1
python -m pip install -e ".[test]"
python -m disktest demo --reports reports
python -m pytest -q
```

`demo` yeni geçici normal dosya üzerinde çalışır; fiziksel disk sağlığını ölçmez. Ham aygıt/otomatik mod silme yetkisi gerektirir. Üretim bilgisayarında deneme amacıyla otomatik modu başlatmayın.

## Belgeler

- [USB hazırlama ve adım adım kullanım](docs/KULLANIM.md)

- [Türkçe rapor okuma kılavuzu — şema 1](docs/RAPOR-REHBERI-V1.md)
- [Yapay zekâ ile rapor yorumlama](docs/YAPAY-ZEKA-ILE-YORUMLAMA.md)
- [Derleme ve geliştirme](docs/GELISTIRME.md)
- [Kalan işler ve doğrulama sınırları](docs/DURUM.md)

Yapay zekânın bağlantıları kendiliğinden açacağı garanti edilmez. İnternet erişimi olan araca kılavuzu incelemesini isteyin; `session.json` sürümü ve belge bağlantılarını taşır. Paylaşmadan önce seri numarası gibi bilgileri gözden geçirin.

## Açık kaynak

Proje kodu [MIT lisanslıdır](LICENSE). Vektron logosu ve markası bu lisansla lisanslanmaz; haklar hak sahibinde kalır. [Üçüncü taraf notları](THIRD-PARTY-NOTICES.md).

Windows ISO/WIM ve üçüncü taraf ikilileri Git deposuna dahil değildir. Birleşik geliştirme imajı için yukarıdaki harici Google Drive bağlantısı kullanılır. Windows lisansı/etkinleştirme sağlanmaz; Windows ve diğer bileşenlerin kendi lisans koşulları geçerlidir.
