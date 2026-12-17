# VEDT — Vektron Elektronik Disk Test

Türkçe arayüz ve raporlarla HDD/SSD testi için geliştirilen açık kaynak teknik servis aracı. Önceki adı DiskTest86 idi; GitHub deposu VEDT olarak yeniden adlandırıldı; dahili `disktest` paket adı uyumluluk için korunuyor.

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

## Önceki sürümler

## 0.9.4 — renkli metin ekranı

**Yalnızca 0.9.3 yüklü USB için.** [Drive klasöründen](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing) `VEDT-0.9.4-USB-GUNCELLEME.zip` dosyasını indirin. [Kurulum ve doğrulama](docs/GUNCELLEME-0.9.4.md)

Test ekranı aktif adımı, sonrasında kaç adım kaldığını, hız ve sıcaklığı gösterir. Aşama ve toplam süre tahminleri ayrı sunulur. Metin panelinin fiziksel test bilgisayarındaki görüntüsü henüz doğrulanmadı.

## 0.9.3 — çıkarılabilir USB’de güncelleme düzeltmesi

DTESP’ye sürücü harfi atama gereği kaldırıldı. Windows dosyayı aynı USB’deki DTPAYLOAD’a hazırlar; Linux açılışında doğrulanmış eski WinPE yedeği alınır ve EFI güncellenir. Bölüm türü değiştirilmez. [0.9.2 klasörüne uygulanacak düzeltme ve adımlar](docs/GUNCELLEME-0.9.3.md).

## 0.9.2 — WWN isteğe bağlı; NAND bilgileri rapor içindir

WWN okunamaması tek başına test engeli değildir. TLC/QLC, NAND ve kontrolcü bilgileri okunursa raporlanır; belirsiz/kısmi/uyuşmayan sonuçlar test veya Windows kurulumunu tek başına engellemez. Veri testi ve SMART sağlık kontrolleri korunur. [0.9/0.9.1 USB güncellemesi — Linux + WinPE](docs/GUNCELLEME-0.9.2.md). Her SSD’de NAND tespiti garanti değildir.

## 0.9.1 — disk keşfi ve boş test düzeltmesi

Eksik kimlik alanları (seri/model/WWN/kapasite) ekranda ve kayıtta açıkça gösterilir. Uygun hedef yoksa test başlatılmadı olarak kaydedilir; boş kuyruk tamamlandı sayılmaz. Yarım işte hedef bulunmazsa yeniden silme onayı istenmez, keşif ayrıntıları USB’ye kaydedilir. **Mevcut USB güncellemesidir; Rufus ile yeniden yazmayın.** [İndirme ve kurulum](docs/GUNCELLEME-0.9.1.md).

## 0.9 — NAND / TLC–QLC incelemesi

Yerel seri numaralı numune profiline göre, desteklenen MAP1202 / MAS1102 / SMI tanı yanıtlarından NAND kimliği okuma ve TLC/QLC çözümleme eklendi. Beklenen beyan ile okunan kimlikler ayrı raporlanır; eksik/kısmi kimlikler başarılı uygunluk sayılmaz. İlk fiziksel numune doğrulaması henüz yapılmadı. SMI yolu kısmi; BiCS nesli ve kesin kontrolcü revizyonu her durumda okunamaz. [Yöntemler, güncelleme ve kapsam](docs/NAND-TESPITI.md). Genel kaynak dağıtımında müşteri numune profili bulunmaz; örnek profil vardır.

209 kaynak testi ve Linux’ta 48 hedefli kontrol geçti. [0.9 doğrulama kapsamı](docs/validation-0.9/acceptance.json). USB güncelleme paketi SHA-256: `7205464bab53517bae89b207911362673f005952766ba70ed0922b6659ed9b82`.

## 0.8 güncellemesi — 9 Kasım 2026

Hız ve sıcaklık grafikleri, SMART önce/sonra tablosu, sıkı Windows sağlık kapısı, çevrimdışı aranabilir USB rapor arşivi ve disk bağlantı bilgileri eklendi. [Güncelleme ve kullanım](docs/GUNCELLEME-0.8.md). Mevcut 0.5/0.6/0.7 USB doğrudan güncellenebilir; raporlar ve numaratör korunur. `VEDT-0.8-USB-GUNCELLEME.zip` paketi Drive arşivine yüklendiğinde aynı indirme klasöründen erişilebilir.

183 kaynak testi geçti; PDF grafik ve tabloları görsel olarak incelendi. [0.8 doğrulama kapsamı](docs/validation-0.8/acceptance.json).

0.8 USB güncelleme paketi SHA-256: `141cce93f0509aff94713b15a3b9d61979f958b5ca4965879bcef5750db76fbb`.

## 0.7 güncellemesi — 9 Kasım 2026

Koyu lacivert grafik panel, altı aşamanın tamamını gösteren durum listesi, aktif aşama ve bu diskteki tüm test için ayrı geçen/kalan süreler eklendi. Desteklenen ekranda 1080p tercih edilir; grafik ekran kullanılamazsa büyük yazılı metin görünümü korunur. [0.5/0.6 USB’yi 0.7’ye güncelleme](docs/GUNCELLEME-0.7.md).

169 Windows kaynak testi ve Linux'ta gerçek fio/ilerleme için 13 hedefli kontrol geçti. Gerçek donanımda ekran uyumluluğu ve hızlanma kabulü henüz yapılmadı. [0.7 doğrulama kapsamı](docs/validation-0.7/acceptance.json).

![VEDT 0.7 — sanal testte çalışan koyu ekran](docs/images/VEDT-0.7-koyu-ekran.png)

0.7 USB güncelleme paketinin SHA-256 değeri:

```text
0431f83e2d8d1eedb1d8d6a72b98e2e31196e2c7b7eb7a248b0f24dbd75d3361  VEDT-0.7-USB-GUNCELLEME.zip
```

## 0.6 güncellemesi — 9 Kasım 2026

Yarım kalan işlerde `R` + Enter, ardından `SIL` + Enter ile açık onay vererek baştan test başlatılabilir. Eski raporlar ve numaratör korunur. Tam kapasite yazma, SHA-256 ve iki tam okuma korunarak büyük bloklu sıralı I/O eklendi; son parça ayrıca doğrulanır. [Mevcut USB’yi güncelleme ve süre açıklaması](docs/GUNCELLEME-0.6.md).

## İndirmeler — tüm sürümler ve güncellemeler

**[VEDT sürüm ve güncelleme arşivini aç — Google Drive](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing)**

Birleşik USB imajları, önceki sürümler ve güncelleme paketleri bu klasörde paylaşılır. 0.7 grafik ekran paketi için yayımlandığında `VEDT-0.7-USB-GUNCELLEME.zip` dosyasını seçin; sürümünü kontrol edin. Yeni USB hazırlamak için istediğiniz sürümün `.img` dosyasını; mevcut 0.5 USB’yi raporları ve numaratörü koruyarak güncellemek için `VEDT-0.6-USB-GUNCELLEME.zip` paketini seçin. Dosyayı bilgisayara indirin; klasörün tamamını indirmeniz gerekmez.

0.6 dosyaları için beklenen SHA-256 değerleri:

```text
533e5bfd5da7cbbab4f80baa272953bb56f68aba49d15cc74b81bff6126107d9  VEDT-combined-0.6-dev.img
8ff7b291d9138124bd99201160631ce8fefe7c9e3156d06f90b98e51a941db79  VEDT-0.6-USB-GUNCELLEME.zip
```

Her sürümün kendi dosya adı ve SHA-256 kaydını esas alın; farklı sürümlerin özetleri birbirinin yerine kullanılamaz. [0.6 güncelleme adımları](docs/GUNCELLEME-0.6.md) · [USB hazırlama ve kullanım](docs/KULLANIM.md) · [0.6 doğrulama kaydı](docs/validation-0.6/acceptance.json).

**Geliştirme sürümüdür; uygun dahili disklerin bütün verileri silinir.** Windows ilk oturumu, fiziksel donanım ve Secure Boot kabul sınırları doğrulama kaydında belirtilir.

## Mevcut durum — 6 Kasım 2026

- SATA/NVMe kimlik denetimi ve açılış/rapor USB'sini koruma kontrolleri.
- Altı aşama: örnek sıralı okuma, rastgele okuma, tam kapasite yazma, tam kapasite doğrulama, karma erişim ve son tam kapasite doğrulama.
- SMART, desteklenen sensörlerden sıcaklık; boşta/yükte/aşama bazlı ortalama, en düşük ve en yüksek değerler.
- Renkli Türkçe konsol, genel özetin ardından teknik ayrıntılar içeren Türkçe PDF/HTML/JSON, SHA-256 manifesti ve verisi dahil hazır yapay zekâ yorumlama alıntısı.
- VEDT adı, Vektron logosu ve mavi-beyaz duvar kâğıdı/rapor tasarımı.
- USB'de saklanan numaratör: yeni disk testlerinde `VEDT1`, `VEDT2`, …; aynı rapor kimliğine aynı numara. Farklı USB'lerin sayaçları bağımsızdır; bu numara gerçek müşteri kaydı değildir.
- Oturum `VEDT54` ise rapor `VEDT54_SERI-NUMARASI.pdf`, masaüstü klasörü `VEDT54` olur.
- Windows hazırlık kodu: Türkçe Windows 11 Pro, numaralı yerel VEDT hesabı, masaüstüne rapor ve geçici kullanım uyarılı duvar kâğıdı.

**Birleşik akış Linux testlerini WinPE kurulumuna bağlar; üretim kabulü henüz verilmemiştir.** Ayrı QEMU laboratuvarında önceki `test` hesabıyla ilk oturum ve rapor kopyası doğrulandı. Yeni VEDT hesabı/numaratörü kod kontrollerinden geçti; yeni Windows ilk oturum kabulü yapılmadı. Windows laboratuvarında uygulama hizmeti çökme uyarıları da kaydedildi; sorun çözülmüş sayılmıyor.

Son Windows kaynak kontrolü: **151 başarılı, 3 Linux'a özgü test atlandı**. Yeni 0.5 birleşik imajında 64 MiB sanal SATA ve NVMe disklerinde altı aşama doğrulandı; Linux → WinPE geçişi ve geçersiz işin yazmadan reddedilmesi de kontrol edildi. Bunlar fiziksel disk veya son Linux → Windows zinciri kabulü yerine geçmez. ATTO dahil değildir.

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
