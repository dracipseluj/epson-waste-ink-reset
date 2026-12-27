# Offline tests. Parse the actual release, replace actions with a recorder.
param([string]$Root = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
function Read-Tree([string]$File) {
    $tokens = $null
    $errors = $null
    $tree = [Management.Automation.Language.Parser]::ParseFile($File, [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw $errors[0] }
    return $tree
}
$tree = Read-Tree (Join-Path $Root 'dist\Epson-ET2800-E11.ps1')
$source = Read-Tree (Join-Path $Root 'Epson-ET2800-E11.ps1')
$embedded = $tree.Find({param($n) $n -is [Management.Automation.Language.AssignmentStatementAst] -and
    $n.Left.Extent.Text -eq '$engine'}, $true).Right.Expression.Value
$expected = [IO.File]::ReadAllText((Join-Path $Root 'entretien.py'))
if ($expected.TrimEnd().Replace([string][char]13,'') -cne $embedded.TrimEnd().Replace([string][char]13,'')) {
    throw 'Different engine in bundled file'
}
foreach ($name in @('Get-Text','Get-CustomerNotice','Show-RepairReminder','Get-ProjectTerms','Select-Operation','Start-AssistantEpson')) {
    $fn = $tree.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name},$true)
    . ([ScriptBlock]::Create($fn.Extent.Text))
}
$script:lang = 'fr'
$script:fault = ''
function Read-Host([string]$prompt) {
    if (!$script:inputs.Count) { throw 'Unexpected prompt' }
    return $script:inputs.Dequeue()
}
function Invoke-OperationEpson([string]$action) {
    $script:actions.Add($action)
    if ($action -eq $script:fault) {throw 'Simulated USB error'}
}
function Test-Sequence([string[]]$values, [string]$expected, [string]$failOn = '',
    [switch]$Diagnostic, [switch]$Demo, [switch]$Sauvegarde, [switch]$AvisClient, [switch]$Licence) {
    $script:inputs = New-Object 'System.Collections.Generic.Queue[string]'
    foreach ($v in $values) { $script:inputs.Enqueue($v) }
    $script:actions = New-Object 'System.Collections.Generic.List[string]'
    $script:fault = $failOn
    $script:captured = @(Start-AssistantEpson 6>&1) -join "`n"
    if ($expected -and $script:captured -notmatch 'Dracip Seluj') { throw 'Missing repair reminder' }
    if ($script:inputs.Count -or ($script:actions -join ',') -cne $expected) { throw "Unexpected menu actions for $expected" }
}
Test-Sequence @('0') ''
Test-Sequence @('3','8','10','0') ''
Test-Sequence @('5','1','2','9','2','4','0') 'diagnostic,backup,verify,main4,verify,restore'
Test-Sequence @('D','l','7','6','0') 'demo,channel,folder'
if ($script:lang -cne 'en') { throw 'Language switch' }
Test-Sequence @(' 9 ','2','0') 'main4,verify' 'main4'
Test-Sequence @() 'demo' -Demo
Test-Sequence @() 'backup' -Sauvegarde
Test-Sequence @() 'diagnostic' -Diagnostic
$lic = [IO.File]::ReadAllText((Join-Path $Root 'LICENSE')).TrimEnd()
$third = [IO.File]::ReadAllText((Join-Path $Root 'THIRD_PARTY.md')).TrimEnd()
Test-Sequence @('a','L','a','0') ''
if (!$script:captured.Contains('Waste Ink Reset est gratuit.') -or !$script:captured.Contains('Waste Ink Reset is free of charge.')) {
    throw 'Bilingual menu notice missing'
}
foreach ($l in @('fr','en')) {
    $script:lang = $l
    Test-Sequence @() '' -AvisClient
    $message = Get-CustomerNotice
    if ($script:captured -cne $message -or !$lic.Contains($message)) { throw 'Notice inconsistent with licence' }
}
Test-Sequence @() '' -Licence
if ($script:captured.Replace([string][char]13,'') -cne ($lic + "`n`n" + $third).Replace([string][char]13,'')) {
    throw 'Licence or third-party text differs from standalone file'
}
"PowerShell $($PSVersionTable.PSVersion) - 12 menu and shortcut cases, licence and release parity passed."
