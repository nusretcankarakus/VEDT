# VEDT kullanım kılavuzu

[İndirme klasörü](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC) · [Dosya adları ve SHA-256 değerleri](../README.md)

| Başlangıç | İzlenecek sıra |
|---|---|
| Yeni USB | [0.9.5 tam imajı](095.md) → [0.9.6](096.md) → [0.10.0](0100.md) |
| 0.9.5 | [0.9.6](096.md) → [0.10.0](0100.md) |
| 0.9.6 | [0.10.0](0100.md) |
| 0.10.0 | Güncel |

0.9.6 sonrasında USB’den bir kez başlatıp WinPE doğrulamasını tamamlayın. Menüden kapatın. Yeni test başlatmanız gerekmez. Güncelleme ZIP’lerini bilgisayarda çıkarıp kendi yönergeleriyle uygulayın.

## Yeni USB hazırlama

**Tam imaj USB’nin tüm içeriğini siler.** Önce raporları, sayaçları ve ayarları yedekleyin.

1. Yayımlanan dosyanın tam adı ve SHA-256 değerini kaydedin. Windows PowerShell'de `Get-FileHash -Algorithm SHA256 -LiteralPath 'D:\VEDT-combined-0.9.5-dev.img'` komutunun çıktısını verilen değerle karşılaştırın. Yol örnektir.
2. Rufus'u açın. **Aygıt** alanında doğru USB'yi seçin.
3. **SEÇ** ile `.img` dosyasını açın. Dosya görünmüyorsa dosya türünü tüm dosyalar yapın.
4. **BAŞLAT** düğmesine basın. ISO/DD seçimi gösterilirse **DD imaj modu** kullanın. İmaj kendi GPT bölüm tablosunu ve dosya sistemlerini içerir; sonradan biçimlendirmeyin. USB'nin kalan kapasitesi ayrılmamış görünebilir.
5. Yazma tamamlanınca USB'yi güvenli çıkarın. Windows bazı bölümleri biçimlendirmeyi önerirse **iptal edin**; VEDT'nin Linux/EFI bölümlerini biçimlendirmeyin.

## Kullanım

UEFI üzerinden USB’yi başlatın. **1, 2, 4 ve 6 hedef diskteki tüm verileri siler.** Yalnızca işlem yapılacak dahili diski bağlayın. Birden fazla diskte salt okunur test için 3, rapor arşivi için 5 kullanın.

[Modlar ve form numarası](095.md) · [TRIM ve kurtarma](096.md) · [Canlı izleme ve kısayollar](0100.md) · [NAND tanılama](NAND-TESPITI.md)

Test sırasında USB’yi çıkarmayın. Ctrl+C ile durdurulan test tamamlanmış sayılmaz. DTREPORTS bölümünde reports/index.html dosyasını açın. Önceki rapordan Windows kurulumu için reports/jobs dizinindeki iş klasörünü tüm içeriğiyle saklayın.
