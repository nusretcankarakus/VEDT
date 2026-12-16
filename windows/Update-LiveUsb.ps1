#Requires -Version 5.1
param([string]$DriveLetter, [string]$PackageRoot = $PSScriptRoot)
$ErrorActionPreference = 'Stop'
function Hash([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
$manifest = Get-Content -LiteralPath (Join-Path $PackageRoot 'update.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$linux = Get-Content -LiteralPath (Join-Path $PackageRoot 'linux-update.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($manifest.schema_version -ne 1 -or $manifest.stage_folder -ne 'VEDT-UPDATE-0.9.3' -or $manifest.winpe_file -ne 'boot.wim' -or
    $manifest.winpe_new_sha256 -ne 'c03bba600597e963c376be0731c66e0aaed45690647bc575ccb952e9ea0189a2') { throw 'Guncelleme manifesti gecersiz.' }
$source = Join-Path $PackageRoot 'boot.wim'
$linuxSource = Join-Path $PackageRoot 'filesystem.squashfs'
if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw 'boot.wim bulunamadi. 0.9.3 duzeltmesinin ICERIGINI, cikartilmis 0.9.2 paketinin klasorune kopyalayin ve dosyalari degistirin.' }
if ((Hash $source) -ne $manifest.winpe_new_sha256 -or (Hash $linuxSource) -ne $linux.new_sha256) { throw 'Paket bozuk; USB degistirilmedi.' }
Write-Host 'VEDT 0.9.3 - DTESP harfi gerektirmeyen USB guncellemesi' -ForegroundColor Cyan
Get-Volume | Where-Object FileSystemLabel -eq 'DTLIVE' | Format-Table DriveLetter,FileSystemLabel,SizeRemaining
if (-not $DriveLetter) { $DriveLetter = Read-Host 'DTLIVE bolumunun harfini yazin (ornek D)' }
$DriveLetter = $DriveLetter.Trim().TrimEnd(':').ToUpperInvariant()
if ($DriveLetter -notmatch '^[A-Z]$' -or ($DriveLetter + ':') -eq $env:SystemDrive) { throw 'Gecersiz surucu.' }
$volume = Get-Volume -DriveLetter $DriveLetter
$disk = Get-Disk -Number (Get-Partition -DriveLetter $DriveLetter).DiskNumber
if ($volume.FileSystemLabel -ne 'DTLIVE' -or $volume.FileSystem -ne 'FAT32' -or $disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem -or $disk.IsReadOnly) { throw 'VEDT USB dogrulanamadi.' }
$root = $DriveLetter + ':\'
$oldHash = Hash (Join-Path $root 'live\filesystem.squashfs')
if ($oldHash -notin (@($linux.old_sha256) + @($linux.accepted_old_sha256) + @($linux.new_sha256))) { throw 'USB Linux surumu desteklenmiyor.' }
$envPath = Join-Path $root 'boot\grub\grubenv'
$envBytes = [IO.File]::ReadAllBytes($envPath)
if ($envBytes.Length -ne 1024 -or -not [Text.Encoding]::ASCII.GetString($envBytes).StartsWith('# GRUB Environment Block')) { throw 'USB acilis kaydi gecersiz.' }
$payloads = @(Get-Volume | Where-Object { $_.FileSystemLabel -eq 'DTPAYLOAD' -and $_.DriveLetter -and (Get-Partition -DriveLetter $_.DriveLetter).DiskNumber -eq $disk.Number })
if ($payloads.Count -ne 1 -or $payloads[0].FileSystem -ne 'NTFS') { throw 'Ayni USB uzerindeki DTPAYLOAD bolumu tekil olarak bulunamadi.' }
$payloadRoot = [string]$payloads[0].DriveLetter + ':\'
$marker = Get-Content -LiteralPath (Join-Path $payloadRoot 'VEDT-MEDIA.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ($marker.schema_version -ne 1 -or $marker.role -ne 'payload' -or $marker.media_id -notmatch '^[a-f0-9]{32}$') { throw 'USB kaynak medya kimligi gecersiz.' }
$stage = Join-Path $payloadRoot 'VEDT-UPDATE-0.9.3'
$stagedWim = Join-Path $stage 'boot.wim'
if (Test-Path -LiteralPath $stage) {
    if ((Get-Item -LiteralPath $stage).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Hazirlama klasoru baglanti olamaz.' }
}
$stagedAlready = (Test-Path -LiteralPath $stagedWim) -and ((Hash $stagedWim) -eq $manifest.winpe_new_sha256)
if (-not $stagedAlready -and $payloads[0].SizeRemaining -lt (Get-Item -LiteralPath $source).Length * 2 + 32MB) { throw 'WinPE ve eski surum yedegi icin DTPAYLOAD alaninda en az 1.3 GB bos yer gerekli.' }
Write-Host "USB: $DriveLetter`: / Disk $($disk.Number). EFI bolumune Windows'ta erisilmeyecek." -ForegroundColor Yellow
if ((Read-Host 'Guncelleme icin EVET yazin').Trim().ToUpperInvariant() -ne 'EVET') { exit 0 }
New-Item -ItemType Directory -Path $stage -Force | Out-Null
if (-not $stagedAlready) {
    $temporary = Join-Path $stage 'boot.wim.new'
    if ((Test-Path -LiteralPath $temporary) -and ((Get-Item -LiteralPath $temporary).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Gecici dosya baglanti olamaz.' }
    Copy-Item -LiteralPath $source -Destination $temporary -Force
    if ((Hash $temporary) -ne $manifest.winpe_new_sha256) { throw 'Hazirlanan WinPE kopyasi bozuk; Linux degistirilmedi.' }
    Move-Item -LiteralPath $temporary -Destination $stagedWim -Force
}
$request = @{schema_version=1;media_id=$marker.media_id;sha256=$manifest.winpe_new_sha256} | ConvertTo-Json
$requestFile = Join-Path $stage 'request.json'
if ((Test-Path -LiteralPath $requestFile) -and ((Get-Item -LiteralPath $requestFile).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Istek dosyasi baglanti olamaz.' }
[IO.File]::WriteAllText($requestFile,$request,(New-Object Text.UTF8Encoding($false)))
& (Join-Path $PackageRoot 'Update-LinuxUsb.ps1') -DriveLetter $DriveLetter -PackageRoot $PackageRoot -Confirmed
$bootRecord = "# GRUB Environment Block`nnext_stage=linux`n"
$newEnv = [Text.Encoding]::ASCII.GetBytes($bootRecord.PadRight(1024,'#'))
$envAttributes = (Get-Item -LiteralPath $envPath).Attributes
try {
    (Get-Item -LiteralPath $envPath).IsReadOnly = $false
    [IO.File]::WriteAllBytes($envPath,$newEnv)
    if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($envPath)) -ne [Convert]::ToBase64String($newEnv)) { throw 'Linux acilis kaydi dogrulanamadi.' }
} finally { (Get-Item -LiteralPath $envPath).Attributes = $envAttributes }
Write-Host 'Windows hazirligi tamamlandi. USB guvenli cikarin ve test bilgisayarini USBden acin.' -ForegroundColor Green
Write-Host 'Sonraki Linux acilisinda WinPE EFIye aktarilacak; bu sirada USB veya elektrigi kesmeyin.'
