# VEDT 0.9.3 — çıkarılabilir USB’de DTESP harfi gerektirmeyen düzeltme

Windows, çıkarılabilir USB’nin EFI bölümüne harf atamayı reddedebilir. Önceki 0.9.2 güncelleyicisinin DTESP harfi istemesi bu medyalarda kullanılamıyordu. Bölüm türünü değiştirmek veya biçimlendirmek gerekmez.

[0.9.3 düzeltmesini indir — yaklaşık 850 MiB](https://drive.google.com/file/d/1Q9JcgwvxbrWvQj8ThKd2iMBeaBu108q-/view?usp=drivesdk)

## İndirme ve kurulum

**Bu düzeltme, bilgisayarınızda çıkartılmış 0.9.2 güncelleme klasöründeki `boot.wim` dosyasını yeniden kullanır.** Windows kurulum ISO’sunu, USB’nin içini veya tam imajı yeniden indirmeniz gerekmez. 0.9.3 ZIP’inde aynı WinPE dosyası tekrar bulunmaz; yeni Linux dosyası ve güncelleyiciler bulunur.

1. [Drive sürüm klasöründen](https://drive.google.com/drive/folders/1jhm70ZRFvDzygHyTDAkBl_MCeJ69FVtC?usp=sharing) `VEDT-0.9.3-DUZELTME.zip` dosyasını indirin.
2. İçeriğini, **bilgisayarınızdaki 0.9.2 paketini çıkarttığınız klasöre** çıkartın. `GUNCELLE.cmd`, PowerShell dosyaları, manifestler ve `filesystem.squashfs` için değiştirme/üzerine yazma onayı verin. Eski `boot.wim` aynı klasörde kalmalı.
3. VEDT USB’yi takıp bu klasördeki `GUNCELLE.cmd` dosyasını çalıştırın. Yalnız **DTLIVE** harfini girin ve `EVET` yazın. DTESP harfi istenmez. Aynı USB’deki **DTPAYLOAD** bölümünde WinPE ve eski WinPE yedeği için yaklaşık 1,3 GB boş alan gerekir.
4. Windows tarafındaki işlem bitince USB’yi güvenle çıkartın. Test bilgisayarını USB’den açın. İlk açılış Linux olur; “USB WinPE sürümü denetleniyor” ve gerekiyorsa güncelleme mesajları görünür. Bu aşamada USB’yi çekmeyin veya elektriği kesmeyin.
5. WinPE doğrulandıktan sonra normal disk testi akışına geçilir. Önceki yarım iş korunur; gerekiyorsa `R` ve `SIL` ile tekrar test onayı istenir. Sürüm `0.9.3.dev0` görünür.

Rufus kullanılmaz. Bölüm türleri, raporlar, numaratör ve Windows `install.wim` kaynağı değiştirilmez. WinPE kaynak dosyası USB’nin `DTPAYLOAD/VEDT-UPDATE-0.9.3` klasörüne hazırlanır; eski WinPE yedeği de burada tutulur. Güncelleme yalnız açılış USB’sindeki, medya kimliği eşleşen EFI bölümüne uygulanır. Yedek ve dosya özetleri doğrulanmadan EFI’ye yazılmaz. Kopyalama hatasında eski dosya geri yüklenir; elektrik kesilmesinden sonra yalnız doğrulanmış yedek varsa yeniden denenir. Dosya veya medya uyuşmazsa iç disklere test başlatılmadan durulur.

WWN isteğe bağlı kalır; NAND/TLC–QLC bilgileri rapor içindir ve okunamaması tek başına test/Windows engeli değildir. NAND tespiti her SSD’de garanti değildir. Fiziksel USB/SATA, Secure Boot ve Windows ilk oturum kabulü henüz tamamlanmadı.

Windows komut kapsamı: [Microsoft assign belgesi](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/assign).

## Doğrulama

228 kaynak testi ve Windows güncelleyicilerinde toplam 16 dosya tabanlı senaryo geçti. Bu sürüm fiziksel SATA üzerinde denenmedi.

Paket SHA-256: `f5e68ee1cd4fa544e8014e6d226bccf5429548a2bda73ba54e9d9d766143fceb`.
