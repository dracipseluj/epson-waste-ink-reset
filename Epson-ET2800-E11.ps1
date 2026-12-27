#Requires -Version 5.1
<#
.SYNOPSIS
  Waste Ink Reset 4.0.0-rc.2 | Epson ET-2800 | Windows x64 | USB
.DESCRIPTION
  Waste Ink Reset — Dracip Seluj. Licence 1.0. Revente interdite. No resale.
  -AvisClient / -CustomerNotice    -Licence / -License
  Independent experimental maintenance utility. Use only after replacing
  the main waste pads. Backups contain private data. No unattended writes.
  Utilitaire indépendant. Remplacer les tampons du bac principal avant toute
  remise à zéro. Les sauvegardes sont privées. Aucune écriture sans confirmation.
.EXAMPLE
  .\Epson-ET2800-E11.ps1 -Language fr -Demo
.EXAMPLE
  .\Epson-ET2800-E11.ps1 -Language en -Diagnostic
#>
[CmdletBinding(DefaultParameterSetName='Menu')]
param(
    [ValidateSet('auto','fr','en')][string]$Language = 'auto',
    [Parameter(ParameterSetName='Demo')][switch]$Demo,
    [Parameter(ParameterSetName='Diagnostic')][switch]$Diagnostic,
    [Parameter(ParameterSetName='Backup')][Alias('Backup')][switch]$Sauvegarde,
    [Parameter(ParameterSetName='Notice')][Alias('CustomerNotice')][switch]$AvisClient,
    [Parameter(ParameterSetName='Terms')][Alias('License')][switch]$Licence,
    [switch]$SansPause
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$script:lang = $Language.ToLowerInvariant()
if ($script:lang -eq 'auto') {
    $script:lang = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'fr') { 'fr' } else { 'en' }
}
$base = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Entretien-ET2800'
$copies = Join-Path $base 'Backups-v4'
$cache = Join-Path $base 'Modules-v2'
$pyFile = 'python-3.13.14-embed-amd64.zip'
$pyHash = '90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907'
$usbFile = 'epson_usb-0.1.2-py3-none-any.whl'
$usbHash = 'dc2ab3743c7ac8bd067a2757d172804b989a9772104d1c345ae98404f1946f9b'

function Get-Text([string]$Fr,[string]$En) {
    if ($script:lang -eq 'fr') { return $Fr }
    return $En
}

function Get-CustomerNotice {
    Get-Text 'Waste Ink Reset est gratuit. Aucun frais ne vous est facturé pour le logiciel, sa licence ou son activation. Les frais éventuels couvrent les services rendus et les pièces fournies.' 'Waste Ink Reset is free of charge. You are not charged for the software, its licence or its activation. Any charges cover services performed and parts supplied.'
}

function Show-RepairReminder {
    Write-Host (Get-Text '  Gratuit · Revente interdite · Dracip Seluj' '  Free of charge · No resale · Dracip Seluj') -ForegroundColor Cyan
    Write-Host (Get-Text '  Réparation payante : informe le client de la gratuité avant utilisation (A).' '  Paid repair: tell the customer the software is free before use (A).') -ForegroundColor Yellow
}

function Get-ProjectTerms {
    foreach ($file in @('LICENSE','THIRD_PARTY.md')) {
        [IO.File]::ReadAllText((Join-Path $PSScriptRoot $file), [Text.Encoding]::UTF8)
    }
}

function Test-Empreinte([string]$Fichier,[string]$Attendu) {
    if ((Get-FileHash -LiteralPath $Fichier -Algorithm SHA256).Hash -ne $Attendu) {
        throw (Get-Text 'Empreinte incorrecte. Exécution bloquée.' 'Checksum mismatch. Execution blocked.')
    }
}

function Get-ModuleVerifie([string]$Nom,[string]$Empreinte) {
    $final = Join-Path $cache $Nom
    if (!(Test-Path -LiteralPath $final -PathType Leaf)) {
        $ProgressPreference = 'SilentlyContinue'
        $tmp = Join-Path $cache ([IO.Path]::GetRandomFileName())
        if ($Nom -eq $pyFile) {
            $uri = "https://www.python.org/ftp/python/3.13.14/$pyFile"
        } elseif ($Nom -eq $usbFile) {
            $meta = Invoke-RestMethod -Uri 'https://pypi.org/pypi/epson-usb/0.1.2/json' -UseBasicParsing -TimeoutSec 35
            $urls = @($meta.urls | Where-Object { $_.filename -ceq $Nom -and $_.digests.sha256 -eq $Empreinte })
            if ($urls.Count -ne 1 -or $urls[0].url -notmatch '^https://files\.pythonhosted\.org/') {
                throw (Get-Text 'Module attendu absent de PyPI.' 'Expected package missing on PyPI.')
            }
            $uri = $urls[0].url
        } else { throw 'Unknown package' }
        try {
            Write-Host (Get-Text "Téléchargement de $Nom" "Downloading $Nom")
            Invoke-WebRequest -UseBasicParsing -Uri $uri -OutFile $tmp -TimeoutSec 150
            Test-Empreinte $tmp $Empreinte
            [IO.File]::Move($tmp,$final)
        } finally {
            if (Test-Path -LiteralPath $tmp -PathType Leaf) { Remove-Item -LiteralPath $tmp -Force }
        }
    }
    Test-Empreinte $final $Empreinte
    return $final
}

function Select-Operation {
    Write-Host ''
    Write-Host '  Waste Ink Reset    /    ET-2800    /    4.0.0-rc.2' -ForegroundColor Cyan
    Write-Host (Get-Text '  Windows x64 · USB · Projet indépendant' '  Windows x64 · USB · Independent project')
    Write-Host ''
    Show-RepairReminder
    Write-Host (Get-Text '  A   Avis au client     C   Licence et sources' '  A   Customer notice     C   Licence and sources')
    Write-Host ''
    Write-Host (Get-Text '  D   Démonstration sans imprimante' '  D   Demo without a printer')
    Write-Host (Get-Text '  5   Lire les trois compteurs' '  5   Read all three counters') -ForegroundColor Green
    Write-Host (Get-Text '  7   Tester la liaison USB et sa fermeture' '  7   Test USB connection and release')
    Write-Host (Get-Text '  1   Créer une sauvegarde privée V4' '  1   Create a private V4 backup')
    Write-Host (Get-Text '  2   Comparer une sauvegarde avec l''imprimante' '  2   Compare a backup to this printer')
    Write-Host (Get-Text '  6   Ouvrir les sauvegardes et rapports' '  6   Open backups and reports')
    Write-Host ''
    Write-Host (Get-Text '  ENTRETIEN EXPÉRIMENTAL · Après remplacement du bac principal' '  EXPERIMENTAL MAINTENANCE · Only after main pad replacement') -ForegroundColor Yellow
    Write-Host (Get-Text '  9   Prévisualiser la remise à zéro du bac principal' '  9   Preview a main pad reset')
    Write-Host (Get-Text '  4   Prévisualiser une restauration ciblée' '  4   Preview a targeted restore')
    Write-Host (Get-Text '  L   English     0   Quitter' '  L   Français     0   Quit')
    $choice = Read-Host (Get-Text 'Ton choix' 'Your choice')
    if ($null -eq $choice) { return 'quit' }
    $modes = @{'0'='quit'; '1'='backup'; '2'='verify'; '4'='restore'; '5'='diagnostic'
               '6'='folder'; '7'='channel'; '9'='main4'; 'd'='demo'; 'l'='language'; 'a'='notice'; 'c'='terms'}
    if ($modes.ContainsKey($choice.Trim())) { return $modes[$choice.Trim()] }
    return 'invalid'
}

function Invoke-OperationEpson([string]$action) {
    if ($action -eq 'folder') {
        if (Test-Path -LiteralPath $copies -PathType Container) { Invoke-Item -LiteralPath $copies }
        else { Write-Host (Get-Text 'Commence par le choix 1.' 'Start with option 1.') }
        return
    }
    if ($action -notin @('demo','diagnostic','channel','verify','backup','main4','restore')) { throw 'Unknown action' }
    if (![Environment]::Is64BitOperatingSystem -or $env:OS -ne 'Windows_NT') { throw 'Windows x64 required' }
    if ($action -in @('main4','restore','verify') -and !(Test-Path -LiteralPath $copies -PathType Container)) {
        throw (Get-Text 'Crée une sauvegarde V4 avec 1.' 'Create a V4 backup with 1.')
    }
    if ($action -ne 'demo') {
        Write-Host (Get-Text 'Branche une seule ET-2800 par USB. Ferme les utilitaires Epson.' 'Connect one ET-2800 by USB. Close Epson utilities.')
        Write-Host (Get-Text 'Ne lance ni impression ni nettoyage. Garde les relevés privés.' 'No printing or cleaning. Keep all records private.')
        if ($action -in @('main4','restore')) {
            Write-Host (Get-Text 'Aucune écriture avant confirmation. Retour arrière conditionnel.' 'No writing before confirmation. Recovery is conditional.') -ForegroundColor Yellow
        } else {
            Write-Host (Get-Text 'Lecture seule.' 'Read only.') -ForegroundColor Green
        }
    }
    $needUSB = $action -ne 'demo'
    $missing = !(Test-Path -LiteralPath (Join-Path $cache $pyFile) -PathType Leaf)
    if ($needUSB -and !(Test-Path -LiteralPath (Join-Path $cache $usbFile) -PathType Leaf)) { $missing = $true }
    if ($missing) {
        Write-Host (Get-Text 'Composants manquants. Téléchargement local, environ 11 Mo au maximum.' 'Missing components. Local download up to about 11 MB.')
        Write-Host '  Python 3.13.14   python.org   SHA-256'
        if ($needUSB) { Write-Host '  epson-usb 0.1.2   PyPI   SHA-256' }
        $answer = Read-Host (Get-Text 'Tape OUI pour télécharger' 'Type YES to download')
        if ($answer -cne (Get-Text 'OUI' 'YES')) { throw (Get-Text 'Annulé.' 'Cancelled.') }
    }
    [void][IO.Directory]::CreateDirectory($cache)
    $archive = Get-ModuleVerifie $pyFile $pyHash
    $wheel = if ($needUSB) { Get-ModuleVerifie $usbFile $usbHash } else { '-' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $root = [IO.Path]::GetFullPath($cache)
    $name = 'execution-' + [Guid]::NewGuid().ToString('N')
    $session = Join-Path $root $name
    if (Test-Path -LiteralPath $session) { throw 'Temporary directory conflict' }
    [void][IO.Directory]::CreateDirectory($session)
    try {
        [IO.Compression.ZipFile]::ExtractToDirectory($archive,$session)
        $program = Join-Path $session 'entretien.py'
        [IO.File]::WriteAllText($program,$engine,[Text.UTF8Encoding]::new($false))
        $python = Join-Path $session 'python.exe'
        & $python -I -S -B -X utf8 $program $wheel $copies $action $script:lang
        if ($LASTEXITCODE -ne 0) {
            throw (Get-Text 'Opération interrompue. Si une écriture a été tentée, conserve le dossier et vérifie avec 2.' 'Stopped. If a write was attempted, keep the folder and check with 2.')
        }
    } finally {
        $temp = Get-Item -LiteralPath $session -Force -ErrorAction SilentlyContinue
        if ($null -ne $temp -and $temp.Parent.FullName -eq $root -and $temp.Name -ceq $name -and
            $temp.Name -match '^execution-[0-9a-f]{32}$' -and !($temp.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $temp.FullName -Force -Recurse -ErrorAction SilentlyContinue
        }
    }
}

function Start-AssistantEpson {
    if ($AvisClient) { Get-CustomerNotice; return }
    if ($Licence) { Get-ProjectTerms; return }
    if ($Demo -or $Sauvegarde -or $Diagnostic) { Show-RepairReminder }
    if ($Demo) { Invoke-OperationEpson 'demo'; return }
    if ($Sauvegarde) { Invoke-OperationEpson 'backup'; return }
    if ($Diagnostic) { Invoke-OperationEpson 'diagnostic'; return }
    while ($true) {
        $action = Select-Operation
        switch ($action) {
            'quit' { return }
            'notice' { Write-Host ''; Write-Host (Get-CustomerNotice) -ForegroundColor Cyan }
            'terms' { Get-ProjectTerms | Out-Host }
            'invalid' { Write-Host (Get-Text 'Choix non reconnu.' 'Unknown option.') -ForegroundColor Yellow }
            'language' { $script:lang = if ($script:lang -eq 'fr') { 'en' } else { 'fr' } }
            default {
                try { Invoke-OperationEpson $action }
                catch { Write-Host $_.Exception.Message -ForegroundColor Yellow }
            }
        }
    }
}

# Both text-only commands work without the maintenance engine or USB.
if ($AvisClient -or $Licence) { Start-AssistantEpson; return }

# The build tool replaces this single line in the standalone release.
$engine = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'entretien.py'), [Text.Encoding]::UTF8)
Start-AssistantEpson
