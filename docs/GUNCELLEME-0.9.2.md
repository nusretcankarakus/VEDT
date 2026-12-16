# VEDT 0.9.2 — WWN isteğe bağlı, NAND bilgisi rapor içindir

**Çıkarılabilir USB’de DTESP harfi atanamıyorsa bu eski yönergeyi zorlamayın; [0.9.3 düzeltmesini](GUNCELLEME-0.9.3.md) uygulayın.**

Bu paket, 0.9 tam imajından hazırlanmış USB’ye veya onun 0.9.1 güncellemesine uygulanır. Full imaj değildir; Rufus ile yeniden yazılmaz. Linux ve WinPE uygulama kuralları birlikte güncellenir. Raporlar, numaratör, eski işler ve Windows kurulum kaynağı korunur.

## Değişiklikler

- WWN okunamaması tek başına disk testini engellemez. Hedefi yanlış diske yazmamak için benzersiz seri numarası, model, kapasite, dahili bağlantı, kullanım durumu ve açılış USB’sini koruma kontrolleri sürer. WWN veya NVMe ad alanı kimliği mevcutsa değişmesi/uyuşmaması göz ardı edilmez. Eksik seri numarası ya da belirsiz birden fazla hedef hâlâ engellenir.
- NAND türü (TLC/QLC), kontrolcü ve NAND modeli okunabildiği ölçüde raporlanır. Okunamayan değerler belirsiz kalır. Bu bilgiler veya beyan karşılaştırması Windows kararını belirlemez; test ve SMART sağlık koşulları sürer.
- Bilinmeyen SSD’de özel komutlar körlemesine denenmez. Mevcut deneysel yöntemler desteklenen yerel numune profiline göre çalışır; diğer aygıtlarda okuma desteklenmiyorsa raporda belirtilir. Hızdan/ürün adından TLC/QLC tahmini yapılmaz. SMI yöntemi kısmi kanıt sağlayabilir; her çipin doğrulandığı anlamına gelmez.
- 0.9.1’deki eksik alan teşhisi ve boş testi tamamlandı saymama düzeltmeleri korunur. WWN raporda boş bırakılmak yerine “Okunamadı / belirsiz” yazılır.

[0.9.2 güncellemesini indir — 1,52 GB](https://drive.google.com/file/d/1AVtuRFrteNUSENXx0-R_AzXym8K8DVvV/view?usp=drivesdk)

## Kurulum

1. [Drive sürüm klasöründen](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing) `VEDT-0.9.2-USB-GUNCELLEME.zip` dosyasını indirin ve bilgisayara tamamen çıkartın.
2. VEDT USB’yi takıp `GUNCELLE.cmd` çalıştırın. DTLIVE bölümünün harfini seçin.
3. Güncelleyici aynı USB’deki **DTESP** bölümünü de doğrular. Bu bölümün harfi yoksa Disk Yönetimi’nde DTESP’ye harf atayıp güncelleyiciyi tekrar çalıştırın. Başka diskteki aynı etiketli bölüm kabul edilmez.
4. `EVET` ile onaylayın. Eski Linux ve WinPE dosyaları bilgisayardaki `Belgeler/VEDT-USB-Yedekleri` altına alınır. Güncelleyici kopyalama hatasında ikisini de geri yüklemeyi dener.
5. Başarı mesajından sonra USB’yi güvenle çıkartıp test bilgisayarını USB’den açın. Sürüm `0.9.2.dev0` görünür. Yarım iş kaydı varsa hedefler gösterildikten sonra `R` ve `SIL` onayı istenebilir.

**Bu sürümün fiziksel SATA/NAND ve Windows ilk oturum kabulü henüz yapılmadı.** Önceki AppXSvc, Secure Boot ve fiziksel uyumluluk sınırları sürer. Bu güncelleme TLC/QLC’nin her SSD’de okunacağını garanti etmez.

## Doğrulama

218 kaynak testi, Linux’ta 95 hedefli kontrol ve güncelleyicinin 11 dosya tabanlı senaryosu geçti. Bu sürüm fiziksel SATA üzerinde denenmedi.

Paket SHA-256: `518f7ddd8c49b9a2d38b7e681fd4e557131bb068a8db2cb27f46e45a5377073d`.
