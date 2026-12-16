# VEDT 0.9.4 • Renkli konsol

[Drive klasöründeki](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing) `VEDT-0.9.4-USB-GUNCELLEME.zip` dosyasının SHA-256 özeti aşağıdadır.

```
806f57ff72e66eb2bfe00b57e4886691a940eaee086ef8f3f704c4441b596570
```

Yalnız 0.9.3 kurulu USB içindir. ZIP'i bilgisayarda ayrı bir klasöre çıkarın. GUNCELLE.cmd'yi çalıştırın, DTLIVE etiketli USB bölümünün harfini girin ve EVET ile güncellemeyi onaylayın. Doğrulama bitince USB'yi güvenle çıkarın. Rufus, DTESP harfi ve boot.wim gerekmez.

**Test bilgisayarında yalnız silinecek dahili diskleri bağlı bırakın.** USB'den açılışta uygun dahili disklerin verileri silinir. Yarım iş uyarısında R ve Enter, ardından SIL ve Enter tüm uygun dahili diskleri baştan test eder. N ve Enter işlemi durdurur.

Canlı testte renkli metin paneli kullanılır. Adım 3/6 sırasında sonraki adım sayısı 3'tür. Aktif adım ve altı adımın toplamı için ilerleme, geçen süre ve tahmini kalan süre gösterilir. İlk tam okuma hızına göre son doğrulama için yaklaşık süre hesaplanabilir. Toplam tahmin ilk ölçümlerde değişebilir. Windows kurulumu süreye dahil değildir.

DTREPORTS içindeki reports/jobs klasöründe her işin ilerleme.json dosyası son gözlemi tutar. Aşama değişiminde ve veri geldikçe yaklaşık 30 saniyede bir yenilenir. Bu kayıt tamamlanma kanıtı değildir. Ctrl+C ile durdurulduğunda varsa kısmi aygıt sayacı raporda ayrı belirtilir. Tam kapasite doğrulaması ve SMART koşulları korunur.
