# VEDT 0.9 — Numunelerde NAND / TLC–QLC tespiti

## Güncelleme

`VEDT-0.9-USB-GUNCELLEME.zip` dosyasını bilgisayara çıkarın, USB’yi takın, `GUNCELLE.cmd` çalıştırın; DTLIVE harfini seçip EVET yazın. Mevcut 0.5/0.6/0.7/0.8 USB doğrudan güncellenebilir. Önceki raporlar, VEDT numaratörü ve Windows dosyaları korunur. Bu paket genel USB test yazılımını ve yerel numune profilini günceller. Rufus ile yeniden yazılmaz.

## Ne ekleniyor?

Bu özel USB derlemesi Vektron’un sağladığı 10 numunenin seri numarasıyla eşleşen beklenen bileşen profilini içerir. Ürün/iç ürün kodları donanımdan okunmaz. Önce NAND kimliği sorgulanır, ardından mevcut altı aşamalı tam kapasite testi yürütülür. Eski test kayıtlarının içeriği değişmez.

- MAP1202: donanımdan PCI üretici/aygıt kimliği ve yanıt imzası kontrol edilir; Maxio C1/C2 tanı protokolüyle kanal/CE kimlikleri sorgulanır. Tek NVMe ad alanı gerekir.
- MAS1102 ailesi: doğrudan dahili SATA’da yanıt imzası ve kanal tablosu kontrol edilerek NAND kimlikleri okunmaya çalışılır. MAS1102 ailesi okunması, MAS1102B revizyonunun kanıtı sayılmaz.
- SM2259XT2/XT3 beklenen numuneler: F0/20 Read Flash ID yanıtındaki bilinen üretim modu ve tek kimlik alanı kullanılır. XT2/XT3 üzerinde tam per-die harita düzeni fiziksel olarak doğrulanmadığı için kapsam daima KISMİ’dir; kontrolcü modeli beklenen listeden tespit alanına kopyalanmaz.
- Bu ilk sürüm yalnız yerel profille eşleşen numunelerde özel komut çalıştırır. Başka bir diskte körlemesine kontrolcü ailesi denenmez. Normal kullanıcı sektörleri NAND kimliği diye taranmaz. SMI SMART/raw-LBA fallback yolları ve genel ATA IDENTIFY vendor-word araması özellikle eklenmedi.

## Sonucun anlamı

`nand.expected` kullanıcı/tedarikçi beyanıdır; `nand.banks` yalnız cihazdan alınan yanıtların çözümlemesidir. Rapor; beklenen türü, okunan kimliklerdeki türü, ham 6–8 bayt Flash ID’leri, üreticiyi, okunabilirse NAND modelini, yöntemi, kısmi kapsamı ve hataları gösterir. Ham özel komut yanıtları `session.json` içindeki `nand.responses` alanında bulunur ve rapor dosya özetine dahildir.

- MATCH: tamamlanan planlı sorgularda okunan ve çözümlenebilen kimlikler beklenen hücre türüyle uyumlu.
- MISMATCH: okunan kimliklerden en az biri farklı hücre türü gösteriyor. Karma türler ayrıca belirtilir.
- PARTIAL: okunan kimlik uyumlu, fakat sorgu kapsamı eksik.
- UNKNOWN: kimlik alınamadı veya çözümlenemeyen kimlik var.

Bütün sonuçlar bu ilk entegrasyonda DENEYSELDİR. Bunlar üretici onayı veya çip üstü fiziksel ölçüm sertifikası değildir. Numuneler henüz bu geliştirme ortamına bağlı olmadığından gerçek 10 diskte başarı oranı ölçülmedi. Tarama tamamlandı ifadesi planlanan kimlik sorgularının bitmesini anlatır; fiziksel die sayısının bağımsız doğrulanması değildir. Kısmi kayıtta okunan bankın TLC/QLC bilgisi gösterilir ama bütün disk doğrulanmış sayılmaz.

## Kimlik çözümleme

Micron N48R (QLC), B68S (TLC), B47R/B58R (TLC), N58R (QLC) için tanımlı tam altı bayt eşleşmeleri kullanılır. Bilinmeyen Micron kimliği varsayılan TLC yapılmaz. Desteklenen modern SanDisk/Kioxia kimlik düzeninde hücre türü Flash ID’nin hücre alanından çözümlenir. Desteklenen YMTC kimlikleri için tanımlı düzen/istisna kullanılır. Beklenen BiCS nesli veya TAS adı tespit sonucu gibi yazılmaz; nesil/model bilinmiyorsa doğrulanamadı denir. SanDisk/Kioxia hücre türünün okunması tek başına BiCS5/BiCS6/BiCS8 neslini doğrulamaz. Hiçbir hücre türü hızdan, firmware adından, ürün kodundan veya beklenen türden üretilmez.

Çevrimdışı kontrol: `python -m disktest decode-nand-id "2C D3 0C 32 EA 30"`. Bu komut verilen baytları çözümler; bağlı diskten bilgi okuduğunu kanıtlamaz.

## Rapor ve Windows

PDF/HTML raporlarına NAND bölümü, USB rapor indeksine NAND türü ve bileşen kontrolü sütunları eklenmiştir. Test sonuçları ile bileşen bilgileri ayrı gösterilir. **0.9.2’den itibaren NAND, TLC/QLC, kontrolcü ve beyan karşılaştırması yalnız bilgilendirmedir:** okunamayan, kısmi veya uyuşmayan bileşen verisi testi veya Windows kurulumunu tek başına engellemez. Okunamayan bilgiler belirsiz olarak kalır; beyan ölçüm yerine geçirilmez. Veri testi ve SMART sağlık koşulları korunur. [0.9.2 güncellemesi](GUNCELLEME-0.9.2.md) Linux ve WinPE uygulamasını birlikte günceller; Windows kurulum kaynağı değişmez.

## Numune listesi ve kaynak dağıtımı

Müşteriye özgü seri numaralı profil `disktest/data/samples-20261127.json` yerel USB derlemesine dahildir ve genel GitHub kaynak koduna eklenmez. Açık kaynak sürümde `disktest/data/samples.example.json` şablonunu kendi seri numaralarınız ve BEKLENEN bilgilerinizle düzenleyip yerel profil adıyla kaydedin; sonra USB derlemesi yapın. Liste yoksa otomatik özel NAND sorguları yapılmaz. Profilin bulunması, içeriğinin cihazdan okunmuş olduğu anlamına gelmez.

## Kaynak ve inceleme

- [ssd-flash-id sabit kaynak revizyonu](https://github.com/pseudolabel/ssd-flash-id/tree/6f2669eda74ad414669a57f16023a84b6c170ff2): MIT; Maxio protokol sabitleri ve NAND eşleşmeleri. Program bütünüyle çalıştırılmıyor; daraltılmış kendi sorgu modülü kullanılıyor. Geniş/yanlış pozitif üretebilen SATA otomatik taraması taşınmadı.
- [SM2259 protokol araştırması](https://github.com/privatecoder/ts4tssd230s-firmware-toolkit/blob/main/TS-SSD230S-Firmware-Update.md): Read Flash ID F0/20 açıklaması. Yalnız tanı isteği kullanılır; updater, firmware, ROM’a giriş ve üretim akışı kullanılmaz.
- [Kioxia üretici veri sayfası, ID alanları](https://www.kioxia.com/content/dam/kioxia/newidr/productinfo/datasheet/202502/DST_TC58BVG0S3HTAI0-TDE_EN_31469.pdf): üçüncü ID baytının hücre türü bitleri; modern düzen eşleşmesi ayrıca sınırlandırılmıştır.
- [Micron N48R QLC ürün bilgisi](https://tw.micron.com/products/storage/nand-flash/qlc-nand/part-catalog/part-detail/mt29f16t08gwlcem5-c).

Özel tanı protokolleri aygıta sabit komut tanımlayıcısı göndermeyi de içerir; “yalnız standart okuma komutları” olarak tanımlanmaz. İzin listesinde LBA yazma, silme, format, firmware yükleme, jump/ROM/MPISP veya SET FEATURES komutu yoktur. Aynı sabitlenmiş, kimliği doğrulanmış hedef dosya tanımlayıcısı kullanılır; işlem başına zaman aşımı ve toplam okuma bütçesi vardır. Yeni bir firmware varyantının bu komutları kabul edeceği garanti edilmez.
