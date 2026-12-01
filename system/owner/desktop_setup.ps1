$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.UTF8Encoding]::new($false, $true)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false, $true)
function Require([bool]$Condition, [string]$Reason) { if (-not $Condition) { throw $Reason } }
function Full([string]$Value) { [IO.Path]::GetFullPath($Value) }
function SamePath([string]$Left, [string]$Right) { [string]::Equals((Full $Left), (Full $Right), [StringComparison]::OrdinalIgnoreCase) }
function ExistingLink([string]$Name) {
    Require ([IO.Path]::GetFileName($Name) -eq $Name -and $Name.EndsWith('.lnk')) 'DESKTOP_SHORTCUT_LEAF_REQUIRED'
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    Require ([IO.Directory]::Exists($desktop)) 'WINDOWS_DESKTOP_DIRECTORY_REQUIRED'
    $file = Join-Path $desktop $Name
    if (-not [IO.File]::Exists($file)) { return @{path=$file; exists=$false; sha256=$null} }
    Require (-not ((Get-Item -LiteralPath $file).Attributes -band [IO.FileAttributes]::ReparsePoint)) 'DESKTOP_SHORTCUT_REPARSE_POINT_REFUSED'
    $shell = New-Object -ComObject WScript.Shell
    try {
        $link = $shell.CreateShortcut($file)
        return @{path=$file; exists=$true; sha256=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower(); target=$link.TargetPath; arguments=$link.Arguments; working_directory=$link.WorkingDirectory; description=$link.Description}
    } finally { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($shell) }
}
try {
    if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
    $request = [Console]::In.ReadToEnd() | ConvertFrom-Json -AsHashtable -Depth 30
    switch ($request.action) {
        'detect' {
            $minimum = [version]$request.minimum_desktop_runtime
            $runtimeRoot = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'dotnet/shared/Microsoft.WindowsDesktop.App'
            $versions = @()
            if ([IO.Directory]::Exists($runtimeRoot)) {
                $versions = @(Get-ChildItem -LiteralPath $runtimeRoot -Directory | Where-Object {$_.Name -match '^10\.0\.\d+$' -and [version]$_.Name -ge $minimum} | ForEach-Object {$_.Name})
            }
            $webVersions = @()
            foreach ($key in @('HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'HKEY_CURRENT_USER\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}')) {
                $value = [Microsoft.Win32.Registry]::GetValue($key, 'pv', $null)
                if ($value -match '^\d+\.\d+\.\d+\.\d+$' -and [version]$value -gt [version]'0.0.0.0') {$webVersions += $value}
            }
            $result = @{status='observed'; dotnet=@{available=($versions.Count -gt 0); versions=$versions}; webview2=@{available=($webVersions.Count -gt 0); versions=@($webVersions|Select-Object -Unique)}}
        }
        'install-prerequisite' {
            Require ($request.kind -in @('dotnet','webview2')) 'DECLARED_DESKTOP_PREREQUISITE_REQUIRED'
            $signature = Get-AuthenticodeSignature -LiteralPath $request.path
            Require ($signature.Status -eq 'Valid' -and $signature.SignerCertificate.Subject -match 'O=Microsoft Corporation') 'VALID_MICROSOFT_PREREQUISITE_SIGNATURE_REQUIRED'
            Require ((Get-FileHash -LiteralPath $request.path -Algorithm SHA256).Hash.ToLower() -eq $request.sha256) 'DESKTOP_PREREQUISITE_BYTES_CHANGED'
            $arguments = if ($request.kind -eq 'dotnet') {@('/install','/passive','/norestart')} else {@('/silent','/install')}
            try {
                $process = Start-Process -FilePath $request.path -ArgumentList $arguments -PassThru -Wait -WindowStyle Hidden
            } catch {
                if ($_.Exception.InnerException.NativeErrorCode -ne 740 -and $_.Exception.NativeErrorCode -ne 740) {throw}
                $process = Start-Process -FilePath $request.path -ArgumentList $arguments -Verb RunAs -PassThru -Wait -WindowStyle Hidden
            }
            $result = @{status='returned'; exit_code=$process.ExitCode; process_id=$process.Id; reboot_requested=($process.ExitCode -eq 3010)}
        }
        'inspect-shortcut' { $result = ExistingLink $request.name }
        'write-shortcut' {
            $before = ExistingLink $request.name
            Require ($before.sha256 -eq $request.before_sha256) 'DESKTOP_SHORTCUT_CHANGED_SINCE_PREVIEW'
            $target = Full $request.target
            $app = Full $request.app_root
            Require ($target.StartsWith($app.TrimEnd('\')+'\', [StringComparison]::OrdinalIgnoreCase) -and [IO.File]::Exists($target)) 'INSTALLED_DESKTOP_EXECUTABLE_REQUIRED'
            $backup = $null
            if ($before.exists) {
                Require (SamePath $before.target $target) 'UNRELATED_DESKTOP_SHORTCUT_REFUSED'
                $backupRoot = Full $request.backup_root
                Require ($backupRoot.StartsWith($app.TrimEnd('\')+'\', [StringComparison]::OrdinalIgnoreCase)) 'INSTALLER_SHORTCUT_BACKUP_SCOPE_REQUIRED'
                [void][IO.Directory]::CreateDirectory($backupRoot)
                $backup = Join-Path $backupRoot ($before.sha256+'.lnk')
                if ([IO.File]::Exists($backup)) {Require ((Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash.ToLower() -eq $before.sha256) 'SHORTCUT_BACKUP_BYTES_CHANGED'}
                else {[IO.File]::Copy($before.path, $backup, $false)}
                Require ((Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash.ToLower() -eq $before.sha256) 'SHORTCUT_BACKUP_READBACK_FAILED'
            }
            $shell = New-Object -ComObject WScript.Shell
            try {
                $link = $shell.CreateShortcut($before.path)
                $link.TargetPath = $target
                $link.Arguments = ''
                $link.WorkingDirectory = $app
                $link.Description = 'MAS sustainability assessment'
                $link.IconLocation = $target+',0'
                $link.WindowStyle = 1
                $link.Save()
                $after = ExistingLink $request.name
                Require ((SamePath $after.target $target) -and (SamePath $after.working_directory $app) -and $after.arguments -eq '') 'DESKTOP_SHORTCUT_READBACK_FAILED'
                $result = @{status='saved'; shortcut=$after; recoverable_preimage=$backup}
            } finally {[void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($shell)}
        }
        default {throw 'DESKTOP_SETUP_ACTION_NOT_SUPPORTED'}
    }
    [Console]::Out.Write(($result|ConvertTo-Json -Compress -Depth 20))
} catch {
    [Console]::Out.Write((@{status='failed_or_unknown'; reason=$_.Exception.Message; exception_type=$_.Exception.GetType().FullName}|ConvertTo-Json -Compress))
    exit 1
}
