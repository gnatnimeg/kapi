# Removes the "Kapi" shortcut from the Windows Startup folder that
# install-startup.ps1 made. Kapi no longer appears when Windows starts.
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Kapi.lnk'
if (Test-Path $link) {
    Remove-Item $link
    Write-Output "OK: Kapi no longer appears when Windows starts."
} else {
    Write-Output "There is no Kapi shortcut in the Startup folder."
}
