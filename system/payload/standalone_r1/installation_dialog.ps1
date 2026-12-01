param(
    [ValidateSet('uninitialized', 'ready', 'pending', 'notice')][string]$EntryState,
    [ValidateSet('', 'initialize_new_installation', 'create_new_project', 'select_existing_project')][string]$PendingAction = '',
    [string]$Notice = ''
)
$ErrorActionPreference = 'Stop'
$version = $PSVersionTable.PSVersion
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
if ($EntryState -eq 'notice') {
    [void][System.Windows.Forms.MessageBox]::Show($Notice, 'MAS', 'OK', 'Information')
    return
}
$form = [System.Windows.Forms.Form]::new()
$form.Text = 'MAS project setup'
$projectChoices = [Console]::In.ReadToEnd() | ConvertFrom-Json
$form.Size = [System.Drawing.Size]::new(550, 475)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.Font = [System.Drawing.Font]::new('Segoe UI', 10)
$text = [System.Windows.Forms.Label]::new()
$text.Location = [System.Drawing.Point]::new(24, 20)
$text.Size = [System.Drawing.Size]::new(490, 58)
$text.Text = if ($EntryState -eq 'pending') { 'An original project operation is pending. Continue that exact operation or read existing recovery.' } elseif ($EntryState -eq 'ready') { 'Choose an existing project to read its saved results. Switching does not run analysis or resume searches.' } else { 'Initialize a new installation and empty project, or recover existing data. Recovery never creates replacement data.' }
$form.Controls.Add($text)
$choices = [ordered]@{
    initialize_new_installation = 'Initialize new installation and project'
    create_new_project = 'Create new empty project'
    select_existing_project = 'Open existing project'
    recover_existing = 'Recover existing installation'
    continue_original = 'Continue original pending operation'
}
$radios = @{}
$position = 84
foreach ($entry in $choices.GetEnumerator()) {
    $radio = [System.Windows.Forms.RadioButton]::new()
    $radio.Location = [System.Drawing.Point]::new(28, $position)
    $radio.Size = [System.Drawing.Size]::new(480, 27)
    $radio.Text = $entry.Value
    $radio.Enabled = switch ($entry.Key) {
        initialize_new_installation { $EntryState -eq 'uninitialized' }
        create_new_project { $EntryState -eq 'ready' }
        select_existing_project { $EntryState -eq 'ready' -and $projectChoices.projects.Count -gt 0 }
        continue_original { $EntryState -eq 'pending' }
        default { $true }
    }
    $radios[$entry.Key] = $radio
    $form.Controls.Add($radio)
    $position += 30
}
if ($EntryState -eq 'pending') { $radios.continue_original.Checked = $true }
elseif ($EntryState -eq 'ready') { $radios.select_existing_project.Checked = $true }
else { $radios.initialize_new_installation.Checked = $true }
$label = [System.Windows.Forms.Label]::new()
$label.Text = 'Project name'
$label.Location = [System.Drawing.Point]::new(28, 250)
$label.Size = [System.Drawing.Size]::new(140, 25)
$form.Controls.Add($label)
$name = [System.Windows.Forms.TextBox]::new()
$name.Location = [System.Drawing.Point]::new(172, 248)
$name.Size = [System.Drawing.Size]::new(330, 28)
$form.Controls.Add($name)
$existing = [System.Windows.Forms.ComboBox]::new()
$existing.Location = [System.Drawing.Point]::new(28, 290)
$existing.Size = [System.Drawing.Size]::new(474, 30)
$existing.DropDownStyle = 'DropDownList'
$existing.DisplayMember = 'project_name'
foreach ($project in $projectChoices.projects) {
    $index = $existing.Items.Add($project)
    if ($project.project_id -eq $projectChoices.current_project_id) { $existing.SelectedIndex = $index }
}
if ($existing.SelectedIndex -lt 0 -and $existing.Items.Count -gt 0) { $existing.SelectedIndex = 0 }
$form.Controls.Add($existing)
$update = { $name.Enabled = $radios.initialize_new_installation.Checked -or $radios.create_new_project.Checked; $existing.Enabled = $radios.select_existing_project.Checked }
foreach ($radio in $radios.Values) { $radio.Add_CheckedChanged($update) }
& $update
$continue = [System.Windows.Forms.Button]::new()
$continue.Text = 'Continue'
$continue.Location = [System.Drawing.Point]::new(282, 365)
$continue.Size = [System.Drawing.Size]::new(108, 34)
$continue.Add_Click({
    if ($name.Enabled -and [string]::IsNullOrWhiteSpace($name.Text)) {
        [void][System.Windows.Forms.MessageBox]::Show($form, 'Enter a project name.', 'MAS', 'OK', 'Information')
        return
    }
    if ($existing.Enabled -and $existing.SelectedItem -eq $null) { return }
    $form.DialogResult = 'OK'
    $form.Close()
})
$cancel = [System.Windows.Forms.Button]::new()
$cancel.Text = 'Cancel'
$cancel.Location = [System.Drawing.Point]::new(400, 365)
$cancel.Size = [System.Drawing.Size]::new(102, 34)
$cancel.DialogResult = 'Cancel'
$form.Controls.AddRange(@($continue, $cancel))
$form.AcceptButton = $continue
$form.CancelButton = $cancel
try {
    if ($form.ShowDialog() -ne 'OK') { @{action = 'cancel'} | ConvertTo-Json -Compress }
    else {
        $selected = @($radios.Keys | Where-Object { $radios[$_].Checked })[0]
        $result = @{action = $selected}
        if ($selected -in @('initialize_new_installation', 'create_new_project')) { $result.project_name = $name.Text.Trim() }
        if ($selected -eq 'select_existing_project') {
            $result.project_id = $existing.SelectedItem.project_id
            $result.project_creation_request_id = $existing.SelectedItem.project_creation_request_id
            $result.expected_project_id = $projectChoices.current_project_id
        }
        $result | ConvertTo-Json -Compress
    }
}
finally { $form.Dispose() }
