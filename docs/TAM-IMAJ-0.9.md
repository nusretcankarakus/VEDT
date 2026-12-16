# VEDT 0.9 — tam birleşik USB imajı

[Tam 0.9 paketini indir — 9,4 GB](https://drive.google.com/file/d/1G55CeOUspOK-kgiyvawE6Rt1_eIcinob/view?usp=drivesdk)

[Sürüm arşivi — Google Drive](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing)

Dosya: `VEDT-combined-0.9-dev.img.zip` (9.396.591.152 bayt). Bu paket Linux test sistemi, güncel 0.9 WinPE uygulaması ve Türkçe Windows 11 Pro kurulum kaynağını içerir. Önceki sürümü kurmanız veya güncellemeleri sırayla uygulamanız gerekmez.

## USB hazırlama

1. ZIP dosyasını bilgisayarınıza indirin. Sıkıştırılmış dosyaya ek olarak çıkartılan imaj için yaklaşık 14 GB boş alan ayırın.
2. ZIP’i çıkartın; Rufus’a ZIP yerine `VEDT-combined-0.9-dev.img` dosyasını gösterin.
3. En az 16 GB USB’yi seçip imajı yazdırın. **USB’nin eski raporları, sayacı ve bütün dosyaları silinir; önce yedekleyin.**
4. Test bilgisayarını UEFI USB’den açın. Otomatik akış USB dışındaki uygun dahili diskleri sırayla test eder. **Hedef dahili disklerin bütün verileri silinir.**

Tam imaj, mevcut USB’nin kayıtlarını koruyan güncelleme paketinden farklıdır. Bu sürümde WinPE içindeki VEDT uygulaması da 0.9’a yenilenmiştir.

## Bütünlük kontrolü

ZIP SHA-256:

```text
476aa2d83308aed4272ec67aa5b9701d381616fcc63b30ad097e0d4bba257098
```

Çıkartılan IMG (13.692.305.408 bayt) SHA-256:

```text
0d5223922d5260b5eb3a3f1b92bc5497d4061351497e62af9ce5e905e50a452e
```

PowerShell’de `Get-FileHash .\VEDT-combined-0.9-dev.img.zip -Algorithm SHA256` kullanabilirsiniz. Yanındaki `.sha256` dosyalarıyla aynı değeri vermelidir.

## Doğrulama ve sınırlar

İmajın bölüm yapısı, 279 statik dosya özeti, Windows kaynağı ve güncellenen WinPE uygulaması kontrol edildi. ZIP CRC kontrolü geçti. UEFI sanal açılışında VEDT 0.9 çalıştı; dahili hedef bulunmayınca test başlatmadı. Bu kontrol Windows’un ilk oturuma kadar kurulmasını veya gerçek numunelerde NAND tespitini doğrulamaz.

NAND/TLC–QLC tespiti deneysel; SMI yöntemi kısmi sonuç verir. Okunamayan veya uyuşmayan bilgi başarılı uygunluk sayılmaz. [Yöntem ve sınırlar](NAND-TESPITI.md).

Windows 11 Pro Türkçe kaynak yapısı 26300.9457’dir. Önceki AppXSvc sorununun giderildiği, ilk Windows oturumu, fiziksel donanım ve Secure Boot kabulü henüz doğrulanmadı. Geliştirme sürümü olarak değerlendirin.
