# VEDT • NAND ve TLC/QLC tespiti

[Kurulum](KULLANIM.md) · [F2 tanılama ekranı](0100.md)

Seri numarası uygun sorgu yöntemini seçmeye yardımcı olur. Beyan edilen bileşenler donanımdan okunmuş sonuç olarak sunulmaz. Kontrolcü ve NAND bilgileri deneysel olduğundan desteklenmeyen aygıtlarda sonuç belirsiz kalabilir.

SM2259XT3 numunelerinde ilk sorgular sonuç vermezse R1/R5 denemesi için [TRIM ve dinlendirme koşullarına](096.md) bakın. Bekleme sırasında görülen “henüz denenmedi” ifadesi nihai sonuç değildir.

## Kimlik çözümleme

Micron N48R (QLC), B68S (TLC), B47R/B58R (TLC), N58R (QLC) için tanımlı tam altı bayt eşleşmeleri kullanılır. Bilinmeyen Micron kimliği varsayılan TLC yapılmaz. Desteklenen modern SanDisk/Kioxia kimlik düzeninde hücre türü Flash ID’nin hücre alanından çözümlenir. Desteklenen YMTC kimlikleri için tanımlı düzen/istisna kullanılır. Beklenen BiCS nesli veya TAS adı tespit sonucu gibi yazılmaz; nesil/model bilinmiyorsa doğrulanamadı denir. SanDisk/Kioxia hücre türünün okunması tek başına BiCS5/BiCS6/BiCS8 neslini doğrulamaz. Hiçbir hücre türü hızdan, firmware adından, ürün kodundan veya beklenen türden üretilmez.

Çevrimdışı kontrol: `python -m disktest decode-nand-id "2C D3 0C 32 EA 30"`. Bu komut verilen baytları çözümler; bağlı diskten bilgi okuduğunu kanıtlamaz.

## Numune listesi ve kaynak dağıtımı

Müşteriye özgü seri numaralı profil `disktest/data/samples-20261127.json` yerel USB derlemesine dahildir ve genel GitHub kaynak koduna eklenmez. Açık kaynak sürümde `disktest/data/samples.example.json` şablonunu kendi seri numaralarınız ve BEKLENEN bilgilerinizle düzenleyip yerel profil adıyla kaydedin; sonra USB derlemesi yapın. Liste yoksa otomatik özel NAND sorguları yapılmaz. Profilin bulunması, içeriğinin cihazdan okunmuş olduğu anlamına gelmez.

## Kaynak ve inceleme

- [ssd-flash-id sabit kaynak revizyonu](https://github.com/pseudolabel/ssd-flash-id/tree/6f2669eda74ad414669a57f16023a84b6c170ff2): MIT; Maxio protokol sabitleri ve NAND eşleşmeleri. Program bütünüyle çalıştırılmıyor; daraltılmış kendi sorgu modülü kullanılıyor. Geniş/yanlış pozitif üretebilen SATA otomatik taraması taşınmadı.
- [SM2259 protokol araştırması](https://github.com/privatecoder/ts4tssd230s-firmware-toolkit/blob/main/TS-SSD230S-Firmware-Update.md): Read Flash ID F0/20 açıklaması. Yalnız tanı isteği kullanılır; updater, firmware, ROM’a giriş ve üretim akışı kullanılmaz.
- [Kioxia üretici veri sayfası, ID alanları](https://www.kioxia.com/content/dam/kioxia/newidr/productinfo/datasheet/202502/DST_TC58BVG0S3HTAI0-TDE_EN_31469.pdf): üçüncü ID baytının hücre türü bitleri; modern düzen eşleşmesi ayrıca sınırlandırılmıştır.
- [Micron N48R QLC ürün bilgisi](https://tw.micron.com/products/storage/nand-flash/qlc-nand/part-catalog/part-detail/mt29f16t08gwlcem5-c).

Özel tanı protokolleri aygıta sabit komut tanımlayıcısı göndermeyi de içerir; “yalnız standart okuma komutları” olarak tanımlanmaz. İzin listesinde LBA yazma, silme, format, firmware yükleme, jump/ROM/MPISP veya SET FEATURES komutu yoktur. Aynı sabitlenmiş, kimliği doğrulanmış hedef dosya tanımlayıcısı kullanılır; işlem başına zaman aşımı ve toplam okuma bütçesi vardır. Yeni bir firmware varyantının bu komutları kabul edeceği garanti edilmez.
