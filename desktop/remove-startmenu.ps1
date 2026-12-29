# Removes the "Kapi" shortcut that install-startmenu.ps1 put in the Start menu.
$link = Join-Path ([Environment]::GetFolderPath('Programs')) 'Kapi.lnk'
if (Test-Path $link) {
    Remove-Item $link
    Write-Output "OK: Kapi is no longer in the Start menu."
} else {
    Write-Output "There is no Kapi shortcut in the Start menu."
}
