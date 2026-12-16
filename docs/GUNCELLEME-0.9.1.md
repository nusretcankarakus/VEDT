# VEDT 0.9.1 — eksik disk kimliği ve boş test düzeltmesi

Bu paket mevcut USB için güncellemedir. Birleşik imaj değildir; Rufus kullanılmaz. 0.5–0.9 USB’lerden doğrudan uygulanabilir.

[0.9.1 güncellemesini indir — yaklaşık 850 MiB](https://drive.google.com/file/d/1jyX51XE3wVBusmSuDtlOwTdCWY0tPm2T/view?usp=drivesdk)

## Kurulum

1. [Drive sürüm klasöründen](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing) `VEDT-0.9.1-USB-GUNCELLEME.zip` dosyasını indirin.
2. ZIP’in tamamını bilgisayarınızdaki bir klasöre çıkartın. VEDT USB’sini takın.
3. `GUNCELLE.cmd` dosyasını çalıştırın; listelenen **DTLIVE** bölümünün harfini girin ve `EVET` ile onaylayın. Yetki gerekiyorsa yönetici olarak çalıştırın.
4. Başarılı güncellemeden sonra USB’yi güvenle çıkartın. Sonraki açılışta sürüm `0.9.1.dev0` görünür.

Mevcut raporlar, numaratör, yarım iş kayıtları ve Windows dosyaları korunur. Eski Linux dosyaları bilgisayarda `Belgeler/VEDT-USB-Yedekleri` altına yedeklenir. Paket Windows WIM’ini değiştirmez.

## Düzeltilenler

- Kimlik kontrolü hangi alanın eksik/geçersiz olduğunu belirtir: seri numarası, model, WWN ve/veya kapasite. Atlanan diskin okunan değerleri ekranda ve `toplu-sonuc.json` içinde gösterilir; boş bilgi `OKUNAMADI` olarak görünür.
- Hiç uygun hedef yoksa `complete: false`, `status: NOT_STARTED` kaydedilir. Boş kuyruk tamamlanan veya başarılı test sayılmaz; ham disk işlemi ve Windows kurulumu başlatılmaz.
- Yarım işi yeniden başlatırken uygun disk yoksa `R` / `SIL` onayı istenmez. Keşif nedenleri ekranda gösterilir ve `reports/disk-kesif.json` dosyasına kaydedilir. Eski iş korunur.
- USB arşivinde başlatılamayan işler ve atlanma nedenleri görünür. İş klasöründeki `toplu-sonuc.html` ayrıntıları arşiv sayfası tarafından ezilmez. Eski boş kuyruk kayıtları da başarılı test gibi sunulmaz; eski JSON değiştirilmez.

Bu güncelleme eksik WWN veya seri numarası üretmez ve kimlik güvenlik kuralını gevşetmez. Disk hâlâ engelleniyorsa ekrandaki açık nedenin fotoğrafını veya `disk-kesif.json` / yeni `toplu-sonuc.json` dosyasını incelemeye alın. NAND tespiti, fiziksel donanım, Secure Boot ve Windows ilk oturumu için önceki geliştirme sürümü sınırları sürer.

## Doğrulama

213 kaynak testi, Linux’ta 46 hedefli kontrol ve güncelleyicinin 8 dosya tabanlı senaryosu geçti. Bu sürüm fiziksel SATA üzerinde denenmedi.

Paket SHA-256: `3aee7c1114b73c38ec64d5509b3b1823fff100c85dfcf6ed3816a9b28068a9a6`.
