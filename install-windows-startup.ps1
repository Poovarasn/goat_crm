# Registers a Windows Startup shortcut for Goat Farm CRM so the local reminder & backup scheduler runs on sign-in.
$StartupDir = [Environment]::GetFolderPath('Startup')
$ShortcutPath = Join-Path $StartupDir "GoatFarmCRM.lnk"
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "d:\crm\start-goat-farm-crm.bat"
$Shortcut.WorkingDirectory = "d:\crm"
$Shortcut.WindowStyle = 7  # Minimized
$Shortcut.Description = "Goat Farm CRM & ERP Local Server"
$Shortcut.Save()
Write-Output "Windows Startup shortcut created at: $ShortcutPath"
