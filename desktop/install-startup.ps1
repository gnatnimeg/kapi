# Puts a "Kapi" shortcut in the Windows Startup folder, so Kapi's desktop window
# appears every time you sign in to Windows. Undo with remove-startup.ps1.
$startup = [Environment]::GetFolderPath('Startup')
$pythonw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    $pythonw = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\pythonw.exe'
}
$script = Join-Path $PSScriptRoot 'kapi_desktop.pyw'
$link = Join-Path $startup 'Kapi.lnk'

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"' + $script + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Kapi, the floating capybara'
$shortcut.Save()

if (Test-Path $link) {
    Write-Output "OK: Kapi will appear every time Windows starts."
    Write-Output "Shortcut: $link"
    Write-Output "Runs: $pythonw `"$script`""
} else {
    Write-Output "FAILED: no shortcut was created at $link"
}
