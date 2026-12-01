$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$env:MAS_PWSH_EXE = Join-Path $PSHOME 'pwsh.exe'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$taskBase = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'MAS'
$taskRequests = Join-Path $taskBase 'SetupRequests'
$taskPython = Join-Path $PSScriptRoot 'payload/standalone_runtime_r1/python.3.13.5/tools/python.exe'
$taskCaller = Join-Path $PSScriptRoot 'setup.py'
$taskForm = [Windows.Forms.Form]::new()
$taskForm.Text = 'MAS Setup'
$taskForm.ClientSize = [Drawing.Size]::new(720, 370)
$taskForm.StartPosition = 'CenterScreen'
$taskForm.Font = [Drawing.Font]::new('Segoe UI', 10)
$taskForm.AutoScaleMode = 'Dpi'

function Add-SetupLabel([string]$Text, [int]$Top) {
    $taskControl = [Windows.Forms.Label]::new()
    $taskControl.Text = $Text
    $taskControl.Location = [Drawing.Point]::new(24, $Top)
    $taskControl.AutoSize = $true
    $taskForm.Controls.Add($taskControl)
}
function Add-SetupPath([string]$Value, [int]$Top) {
    $taskBox = [Windows.Forms.TextBox]::new()
    $taskBox.Text = $Value
    $taskBox.Location = [Drawing.Point]::new(24, $Top)
    $taskBox.Size = [Drawing.Size]::new(562, 28)
    $taskForm.Controls.Add($taskBox)
    $taskBrowse = [Windows.Forms.Button]::new()
    $taskBrowse.Text = 'Browse'
    $taskBrowse.Location = [Drawing.Point]::new(598, $Top - 1)
    $taskBrowse.Size = [Drawing.Size]::new(96, 30)
    $taskBrowse.Tag = $taskBox
    $taskBrowse.Add_Click({
        $taskPicker = [Windows.Forms.FolderBrowserDialog]::new()
        $taskPicker.Description = 'Choose the MAS directory'
        if (Test-Path -LiteralPath $this.Tag.Text -PathType Container) { $taskPicker.SelectedPath = $this.Tag.Text }
        try {
            if ($taskPicker.ShowDialog($taskForm) -eq 'OK') { $this.Tag.Text = $taskPicker.SelectedPath }
        } finally { $taskPicker.Dispose() }
    })
    $taskForm.Controls.Add($taskBrowse)
    return $taskBox
}
Add-SetupLabel 'Application files' 20
$taskApp = Add-SetupPath (Join-Path $taskBase 'App') 48
Add-SetupLabel 'Projects and shared material data' 92
$taskData = Add-SetupPath (Join-Path $taskBase 'Data') 120
$taskStatus = [Windows.Forms.TextBox]::new()
$taskStatus.ReadOnly = $true
$taskStatus.Multiline = $true
$taskStatus.ScrollBars = 'Vertical'
$taskStatus.BorderStyle = 'None'
$taskStatus.Text = 'Choose two directories. Existing project data is not replaced.'
$taskStatus.Location = [Drawing.Point]::new(24, 174)
$taskStatus.Size = [Drawing.Size]::new(670, 116)
$taskForm.Controls.Add($taskStatus)
$taskInstall = [Windows.Forms.Button]::new()
$taskInstall.Text = 'Install'
$taskInstall.Location = [Drawing.Point]::new(24, 314)
$taskInstall.Size = [Drawing.Size]::new(128, 34)
$taskForm.Controls.Add($taskInstall)
$taskRecover = [Windows.Forms.Button]::new()
$taskRecover.Text = 'Continue installation'
$taskRecover.Location = [Drawing.Point]::new(168, 314)
$taskRecover.Size = [Drawing.Size]::new(190, 34)
$taskForm.Controls.Add($taskRecover)
$script:taskProcess = $null
$script:taskOut = $null
$script:taskErr = $null

function Start-SetupOperation([string[]]$Arguments) {
    if ($script:taskProcess -and -not $script:taskProcess.HasExited) { return }
    if (-not (Test-Path -LiteralPath $taskPython -PathType Leaf)) { throw 'The bundled Python runtime is missing. Extract the complete MAS software package.' }
    $taskStart = [Diagnostics.ProcessStartInfo]::new()
    $taskStart.FileName = $taskPython
    $taskStart.WorkingDirectory = $PSScriptRoot
    $taskStart.UseShellExecute = $false
    $taskStart.CreateNoWindow = $true
    $taskStart.WindowStyle = 'Hidden'
    $taskStart.RedirectStandardOutput = $true
    $taskStart.RedirectStandardError = $true
    $taskStart.StandardOutputEncoding = [Text.UTF8Encoding]::new($false, $true)
    $taskStart.StandardErrorEncoding = [Text.UTF8Encoding]::new($false, $true)
    foreach ($taskArg in (@('-I', '-B', '-X', 'utf8', $taskCaller) + $Arguments)) { $taskStart.ArgumentList.Add($taskArg) }
    $script:taskProcess = [Diagnostics.Process]::Start($taskStart)
    $script:taskOut = $script:taskProcess.StandardOutput.ReadToEndAsync()
    $script:taskErr = $script:taskProcess.StandardError.ReadToEndAsync()
    $taskInstall.Enabled = $false
    $taskRecover.Enabled = $false
    $taskStatus.Text = 'Installing from the selected software package. Keep this window open.'
    $taskTimer.Start()
}
$taskInstall.Add_Click({
    try { Start-SetupOperation -Arguments @('install', '--app-root', $taskApp.Text, '--data-root', $taskData.Text, '--requests-root', $taskRequests) }
    catch { $taskStatus.Text = $_.Exception.Message }
})
$taskRecover.Add_Click({
    $taskPicker = [Windows.Forms.OpenFileDialog]::new()
    $taskPicker.Title = 'Continue the original MAS installation request'
    $taskPicker.Filter = 'Installation request (*.json)|*.json'
    if (Test-Path -LiteralPath $taskRequests -PathType Container) { $taskPicker.InitialDirectory = $taskRequests }
    try {
        if ($taskPicker.ShowDialog($taskForm) -eq 'OK') { Start-SetupOperation -Arguments @('recover', '--request', $taskPicker.FileName) }
    } catch { $taskStatus.Text = $_.Exception.Message }
    finally { $taskPicker.Dispose() }
})
$taskTimer = [Windows.Forms.Timer]::new()
$taskTimer.Interval = 150
$taskTimer.Add_Tick({
    if (-not $script:taskProcess.HasExited) { return }
    $taskTimer.Stop()
    try {
        $taskStdout = $script:taskOut.GetAwaiter().GetResult()
        $taskStderr = $script:taskErr.GetAwaiter().GetResult()
        [IO.Directory]::CreateDirectory($taskRequests) | Out-Null
        $taskLog = Join-Path $taskRequests (([Guid]::NewGuid().ToString('N')) + '.log')
        $taskWriter = [IO.StreamWriter]::new([IO.File]::Open($taskLog, 'CreateNew', 'Write', 'Read'), [Text.UTF8Encoding]::new($false))
        try { $taskWriter.Write($taskStdout); $taskWriter.Write($taskStderr) } finally { $taskWriter.Dispose() }
        $taskLastLine = $taskStdout.Trim() -split '\r?\n' | Select-Object -Last 1
        $taskResult = $null
        try { $taskResult = $taskLastLine | ConvertFrom-Json -AsHashtable -Depth 100 } catch { }
        if ($taskResult -and $taskResult.original_installer_result.status) {
            $taskStatus.Text = 'Installation status: ' + ($taskResult.original_installer_result.status -replace '_', ' ')
            if ($taskResult.original_installer_result.status -eq 'COMMITTED_READ_BACK_CLOSED') {
                $taskInstalledRoot = $taskResult.original_installer_result.app_root
                $taskDesktop = $taskResult.original_installer_result.desktop_setup
                if ($taskDesktop.status -eq 'available') {
                    $taskShortcut = if ($taskDesktop.shortcut) {$taskDesktop.shortcut.path} else {$taskDesktop.shortcut_receipt.shortcut.path}
                    $taskStatus.AppendText([Environment]::NewLine + 'Desktop shortcut: ' + $taskShortcut)
                    $taskStatus.AppendText([Environment]::NewLine + 'Next: open the MAS desktop shortcut.')
                } else {
                    $taskStatus.AppendText([Environment]::NewLine + 'Desktop setup requires attention: ' + $taskDesktop.reason)
                    $taskStatus.AppendText([Environment]::NewLine + 'Resolve the prerequisite or restart requirement, then continue this original installation request. Software installation remains committed.')
                }
                $taskStatus.AppendText([Environment]::NewLine + 'Dynamo setup: ' + (Join-Path $taskInstalledRoot 'docs/DYNAMO_HOST_SETUP.md'))
            }
            $taskStatus.AppendText([Environment]::NewLine + 'Original request: ' + $taskResult.request_path)
        } else {
            $taskStatus.Text = 'Installation has not returned a confirmed result. Continue the original request.'
            if ($taskStderr.Trim()) { $taskStatus.AppendText([Environment]::NewLine + ($taskStderr.Trim() -split '\r?\n' | Select-Object -Last 1)) }
        }
        $taskStatus.AppendText([Environment]::NewLine + 'Details: ' + $taskLog)
    } catch { $taskStatus.Text = 'The installation outcome is not confirmed. Continue the original request. ' + $_.Exception.Message }
    finally {
        $script:taskProcess.Dispose()
        $script:taskProcess = $null
        $taskInstall.Enabled = $true
        $taskRecover.Enabled = $true
    }
})
$taskForm.Add_FormClosing({
    if ($script:taskProcess -and -not $script:taskProcess.HasExited) {
        $_.Cancel = $true
        $taskStatus.Text = 'The original installation is still running. Wait for its result; it will not be restarted.'
    }
})
try { [void]$taskForm.ShowDialog() }
finally { $taskTimer.Dispose(); $taskForm.Dispose() }
