# Official-host launcher. Legacy owned host selection can only be restored.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$Root = $PSScriptRoot

function Test-CerPython {
    param([string]$Executable)
    $Probe = "import sys,json; sys.exit('Python 3.11+ is required') if sys.version_info < (3,11) else None; import tomllib; print(json.dumps({'executable':sys.executable,'version':list(sys.version_info[:3])}))"
    try {
        $Lines = @(& $Executable -I -B -c $Probe 2>$null)
        if ($LASTEXITCODE -ne 0) { return $null }
        $Info = ($Lines -join "`n") | ConvertFrom-Json -ErrorAction Stop
        if ($Info.version.Count -ne 3 -or $Info.version[0] -ne 3 -or $Info.version[1] -lt 11) { return $null }
        if (-not [IO.Path]::IsPathRooted($Info.executable) -or
            -not (Test-Path -LiteralPath $Info.executable -PathType Leaf)) { return $null }
        return $Info
    } catch {
        return $null
    }
}

function Resolve-CerPython {
    # An explicit override is authoritative: never silently switch away from it.
    if (-not [string]::IsNullOrWhiteSpace($env:CER_PYTHON)) {
        if (-not [IO.Path]::IsPathRooted($env:CER_PYTHON) -or
            -not (Test-Path -LiteralPath $env:CER_PYTHON -PathType Leaf)) {
            throw 'CER_PYTHON must be the full path to an existing Python 3.11+ executable.'
        }
        $Found = Test-CerPython $env:CER_PYTHON
        if ($null -eq $Found) { throw 'CER_PYTHON could not run Python 3.11+ with tomllib; no files changed.' }
        return $Found
    }
    # A command named python is not proof of a compatible runtime.
    foreach ($Name in @('python', 'python3')) {
        foreach ($Candidate in @(Get-Command $Name -CommandType Application -All -ErrorAction SilentlyContinue)) {
            $Found = Test-CerPython $Candidate.Source
            if ($null -ne $Found) { return $Found }
        }
    }
    # List installed runtimes only. Do not request a missing version or trigger downloads.
    foreach ($Launcher in @(Get-Command py -CommandType Application -All -ErrorAction SilentlyContinue)) {
        try { $Installed = @(& $Launcher.Source -0p 2>$null) } catch { continue }
        if ($LASTEXITCODE -ne 0) { continue }
        foreach ($Line in $Installed) {
            if ($Line -match '(?<exe>(?:[A-Za-z]:[\\/]|\\\\)[^"\r\n]*\.exe)"?\s*$') {
                $Found = Test-CerPython $Matches.exe
                if ($null -ne $Found) { return $Found }
            }
        }
    }
    throw 'No usable Python 3.11+ with tomllib found. Set CER_PYTHON to a verified full executable path; python/py defaults may be 3.10. Nothing was installed or changed.'
}

function Get-CerUserCli {
    [Environment]::GetEnvironmentVariable('CODEX_CLI_PATH', 'User')
}

function Set-CerUserCli {
    param([AllowNull()][object]$Value)
    # Preserve null deletion; PowerShell otherwise coerces it to an empty string.
    # The Windows API also broadcasts WM_SETTINGCHANGE to refresh Explorer.
    if ($null -eq $Value) {
        [Environment]::SetEnvironmentVariable('CODEX_CLI_PATH', [NullString]::Value, 'User')
    } else {
        [Environment]::SetEnvironmentVariable('CODEX_CLI_PATH', [string]$Value, 'User')
    }
}

function Get-CerHostSelectionPath {
    $SelectionRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else {
        Join-Path ([Environment]::GetFolderPath('UserProfile')) '.codex'
    }
    if (-not [IO.Path]::IsPathRooted($SelectionRoot)) { throw 'CODEX_HOME must be absolute for host selection.' }
    Join-Path $SelectionRoot 'hosts/selection.json'
}

function Read-CerHostSelection {
    param([string]$Path)
    $Cursor = $Path
    while ($Cursor) {
        if ((Test-Path -LiteralPath $Cursor) -and
            ((Get-Item -LiteralPath $Cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Host selection record and its directories must not be links.'
        }
        $Parent = Split-Path -Parent $Cursor
        if ($Parent -eq $Cursor) { break }
        $Cursor = $Parent
    }
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw 'Host selection record must be a file; nothing was changed.'
    }
    $Record = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
    $Fields = @($Record.PSObject.Properties.Name)
    if ($Record -isnot [pscustomobject] -or
        @($Fields | Where-Object { $_ -cnotin @('owner', 'schema', 'cli', 'previous_cli', 'transition_cli') }).Count -or
        $Record.owner -isnot [string] -or $Record.owner -cne 'cer-native-host-selection' -or
        ($Record.schema -isnot [int] -and $Record.schema -isnot [long]) -or $Record.schema -ne 1 -or
        $Record.cli -isnot [string] -or -not [IO.Path]::IsPathRooted($Record.cli) -or
        'previous_cli' -cnotin $Fields -or
        ($null -ne $Record.previous_cli -and $Record.previous_cli -isnot [string]) -or
        ('transition_cli' -cin $Fields -and
         $null -ne $Record.transition_cli -and $Record.transition_cli -isnot [string])) {
        throw 'Unowned or invalid host selection record; nothing was changed.'
    }
    return $Record
}

function Invoke-CerHost {
    param([string[]]$Arguments)
    if (@($Arguments | Where-Object { $_ -cnotin @('--restore', '--dry-run') }).Count -or
        @($Arguments | Select-Object -Unique).Count -ne $Arguments.Count -or
        '--restore' -cnotin $Arguments) {
        throw 'Custom host selection and launch are retired. Use the official Codex app; only cer.ps1 host --restore [--dry-run] is supported.'
    }
    if (Test-Path -LiteralPath (Join-Path $Root '.cer-install.json')) {
        throw 'Run legacy host restore from the source checkout; the installed Skill cannot change host selection.'
    }
    $Preview = '--dry-run' -cin $Arguments
    $SelectionPath = Get-CerHostSelectionPath
    $Selection = Read-CerHostSelection $SelectionPath
    if ($null -eq $Selection) { throw 'No owned host selection to restore.' }
    $Current = Get-CerUserCli
    if ($Current -cne $Selection.cli -and $Current -cne $Selection.previous_cli -and
        ('transition_cli' -cnotin $Selection.PSObject.Properties.Name -or
         $Current -cne $Selection.transition_cli)) {
        throw 'User CODEX_CLI_PATH changed outside this installer; preserving it and its backup.'
    }
    if (-not $Preview) {
        if ($Current -cne $Selection.previous_cli) {
            Set-CerUserCli $Selection.previous_cli
        }
        if ((Get-CerUserCli) -cne $Selection.previous_cli) { throw 'Host selection restore did not persist.' }
        Remove-Item -LiteralPath $SelectionPath
    }
    [pscustomobject]@{status=$(if ($Preview) {'RESTORE_PREVIEW'} else {'RESTORED'});
        cli=$Selection.previous_cli; restart_required=$true} | ConvertTo-Json -Compress
}

# Loading functions supports isolated OS-boundary tests without touching user settings.
if ($MyInvocation.InvocationName -eq '.') { return }
if ($args.Count -gt 0 -and [string]$args[0] -eq 'host') {
    Invoke-CerHost -Arguments @($args | Select-Object -Skip 1)
    exit 0
}

$Commands = @{
    install = 'install.py'; uninstall = 'uninstall.py'; doctor = 'doctor.py'
    guard = 'write_guard.py'; canary = 'canary.py'; compare = 'compare_runs.py'
    read = 'readonly_reader.py'
}
if ($args.Count -eq 0 -or -not $Commands.ContainsKey([string]$args[0])) {
    throw 'Usage: .\cer.ps1 <host|read|install|uninstall|doctor|guard|canary|compare> [script arguments]'
}
$Action = [string]$args[0]
$Forward = @($args | Select-Object -Skip 1)
if ($Action -ne 'read' -and (Test-Path -LiteralPath (Join-Path $Root '.cer-install.json') -PathType Leaf)) {
    throw 'Installed Skill launcher supports read only; run lifecycle commands from the source checkout.'
}
$Python = Resolve-CerPython
if ($Action -eq 'read') {
    $Reader = Join-Path $Root 'scripts/readonly_reader.py'
    if (-not (Test-Path -LiteralPath $Reader -PathType Leaf)) {
        $Reader = Join-Path $Root 'hooks/readonly_reader.py'
    }
    if (-not (Test-Path -LiteralPath $Reader -PathType Leaf)) { throw 'CER reader is missing.' }
    & $Python.executable -I -B $Reader @Forward
    exit $LASTEXITCODE
}
[Console]::Error.WriteLine(('CER Python {0}: {1}' -f ($Python.version -join '.'), $Python.executable))
# Do not use -I for these scripts: their own adjacent imports must remain available.
& $Python.executable -B (Join-Path $Root ('scripts/' + $Commands[$Action])) @Forward
exit $LASTEXITCODE
