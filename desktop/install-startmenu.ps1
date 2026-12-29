# Puts a "Kapi" shortcut in the Start menu, with Kapi's own icon: press the Windows
# key, type Kapi, press Enter, and she appears (and says hello). Undo with
# remove-startmenu.ps1.
$programs = [Environment]::GetFolderPath('Programs')
$pythonw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    $pythonw = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\pythonw.exe'
}
$script = Join-Path $PSScriptRoot 'kapi_desktop.pyw'
$icon = Join-Path $PSScriptRoot 'kapi.ico'
$link = Join-Path $programs 'Kapi.lnk'

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"' + $script + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Kapi, the floating capybara'
if (Test-Path $icon) { $shortcut.IconLocation = $icon + ',0' }
$shortcut.Save()

if (Test-Path $link) {
    $check = $shell.CreateShortcut($link)
    Write-Output "OK: Kapi is in the Start menu. Press the Windows key, type Kapi, then Enter."
    Write-Output "Shortcut: $link"
    Write-Output "Runs: $($check.TargetPath) $($check.Arguments)"
    Write-Output "Icon: $($check.IconLocation)"
    Write-Output "Kapi file exists: $(Test-Path $script)  Python exists: $(Test-Path $pythonw)"
} else {
    Write-Output "FAILED: no shortcut was created at $link"
}
