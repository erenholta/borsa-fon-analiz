param([string]$Hedef, [string]$Klasor, [switch]$Sil)
# Masaüstü ve Başlat menüsü kısayolu oluşturur (ya da -Sil ile kaldırır).
$yerler = @([Environment]::GetFolderPath('Desktop'),
            (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))
foreach ($yer in $yerler) {
    $lnk = Join-Path $yer 'Borsa ve Fon Analiz.lnk'
    if ($Sil) { if (Test-Path $lnk) { Remove-Item $lnk -Force }; continue }
    $w = New-Object -ComObject WScript.Shell
    $s = $w.CreateShortcut($lnk)
    $s.TargetPath = Join-Path $Hedef 'venv\Scripts\pythonw.exe'
    $s.Arguments = '"' + (Join-Path $Klasor 'uygulama.pyw') + '"'
    $s.WorkingDirectory = $Klasor
    $s.IconLocation = (Join-Path $Klasor 'simge.ico')
    $s.Description = 'Borsa ve Fon Analiz'
    $s.Save()
}
