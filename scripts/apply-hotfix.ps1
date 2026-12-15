#requires -Version 5.1
<#
.SYNOPSIS
    Applies Andressa Souza Arquiteta V1.0 hotfixes safely from Git.

.DESCRIPTION
    Default use from the VS Code terminal:
        .\scripts\apply-hotfix.ps1

    The script fetches the configured working branch, validates that it is compatible
    with the V1.0 baseline, backs up every affected path, temporarily protects local
    changes with Git stash, performs only a fast-forward update, validates the result,
    refreshes only affected running Docker Compose services in project andressa_v1,
    and restores local changes.

    It never runs docker compose down, removes volumes, prunes Docker, deletes untracked
    files, or performs database migrations. Any failure after the update triggers an
    automatic rollback to the exact pre-hotfix commit. DryRun never stashes, resets,
    merges, builds, restarts containers, or creates a backup directory. A fetch still
    updates Git's remote-tracking metadata so the plan is based on the real remote.

.EXAMPLE
    .\scripts\apply-hotfix.ps1

.EXAMPLE
    .\scripts\apply-hotfix.ps1 -DryRun

.EXAMPLE
    .\scripts\apply-hotfix.ps1 -Action Rollback
#>

[CmdletBinding()]
param(
    [ValidateSet('Apply', 'Status', 'Rollback')]
    [string]$Action = 'Apply',

    [string]$Remote = 'origin',

    [string]$TargetBranch = 'feat/recover-commercial-proposal',

    [string]$BaselineBranch = 'main',

    [string]$MinimumBaselineCommit = 'fba3609935bbdaf0e378a713b4cc608c8ead7491',

    [string]$ExpectedRepository = 'acontadini/andressa-souza-arquiteta',

    [string]$ProjectRoot,

    [string]$BackupRoot,

    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.-]*$')]
    [string]$ComposeProject = 'andressa_v1',

    [string]$RollbackId = 'latest',

    [switch]$DryRun,

    [switch]$SkipDocker,

    [switch]$SkipTests,

    [switch]$AllowInfrastructureChanges
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$script:LogPath = $null
$script:ComposeProgram = $null
$script:ComposePrefix = @()
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Write-Log {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [ValidateSet('INFO', 'WARN', 'ERROR', 'OK')][string]$Level = 'INFO'
    )

    $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    $line = '[{0}] [{1}] {2}' -f $timestamp, $Level, $Message
    $color = 'Gray'
    if ($Level -eq 'OK') { $color = 'Green' }
    elseif ($Level -eq 'WARN') { $color = 'Yellow' }
    elseif ($Level -eq 'ERROR') { $color = 'Red' }
    Write-Host $line -ForegroundColor $color

    if ($script:LogPath) {
        [System.IO.File]::AppendAllText($script:LogPath, $line + [Environment]::NewLine, $script:Utf8NoBom)
    }
}

function Write-Step {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Host ''
    Write-Host ('==> ' + $Message) -ForegroundColor Cyan
    Write-Log -Message $Message
}

function Write-TextFile {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [AllowEmptyString()][string]$Content
    )
    [System.IO.File]::WriteAllText($Path, $Content, $script:Utf8NoBom)
}

function Test-CommandAvailable {
    param([Parameter(Mandatory = $true)][string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Invoke-NativeCapture {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$ArgumentList = @(),
        [switch]$AllowFailure
    )

    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & $FilePath @ArgumentList 2>&1
        $exitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $oldPreference
    }

    $text = (($output | ForEach-Object { $_.ToString() }) -join [Environment]::NewLine).TrimEnd()
    if ($script:LogPath -and $text) {
        [System.IO.File]::AppendAllText($script:LogPath, $text + [Environment]::NewLine, $script:Utf8NoBom)
    }

    if (($exitCode -ne 0) -and (-not $AllowFailure)) {
        $displayArgs = $ArgumentList -join ' '
        throw "Command failed ($exitCode): $FilePath $displayArgs`n$text"
    }

    return [PSCustomObject]@{
        ExitCode = $exitCode
        Output   = $text
    }
}

function Invoke-Git {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$AllowFailure
    )
    return Invoke-NativeCapture -FilePath 'git' -ArgumentList $Arguments -AllowFailure:$AllowFailure
}

function Resolve-ProjectPaths {
    if (-not $script:ProjectRoot) {
        $scriptDirectory = $PSScriptRoot
        if (-not $scriptDirectory) {
            $scriptPath = $MyInvocation.ScriptName
            if (-not $scriptPath) { $scriptPath = $PSCommandPath }
            $scriptDirectory = Split-Path -Parent $scriptPath
        }
        $script:ProjectRoot = [System.IO.Path]::GetFullPath((Join-Path $scriptDirectory '..'))
    }
    else {
        $script:ProjectRoot = [System.IO.Path]::GetFullPath($script:ProjectRoot)
    }

    if (-not (Test-Path -LiteralPath $script:ProjectRoot -PathType Container)) {
        throw "Project root does not exist: $script:ProjectRoot"
    }

    if (-not $script:BackupRoot) {
        $parent = Split-Path -Parent $script:ProjectRoot
        $script:BackupRoot = Join-Path $parent '.andressa-hotfix-backups'
    }
    else {
        $script:BackupRoot = [System.IO.Path]::GetFullPath($script:BackupRoot)
    }

    # Do not create the directory here: Status and DryRun must not change the
    # filesystem outside Git's fetch metadata. New-Backup creates it on demand.
}

function Ensure-BackupRoot {
    if (-not (Test-Path -LiteralPath $script:BackupRoot -PathType Container)) {
        New-Item -ItemType Directory -Path $script:BackupRoot -Force | Out-Null
    }
}

function Test-SafeRelativePath {
    param([Parameter(Mandatory = $true)][string]$RelativePath)

    if ([System.IO.Path]::IsPathRooted($RelativePath)) { return $false }
    $rootWithSeparator = $script:ProjectRoot.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $script:ProjectRoot $RelativePath))
    return $candidate.StartsWith($rootWithSeparator, [System.StringComparison]::OrdinalIgnoreCase)
}

function Assert-Repository {
    Write-Step 'Checking PowerShell, Git, repository, branch, and remote'

    if (($PSVersionTable.PSVersion.Major -lt 5) -or
        (($PSVersionTable.PSVersion.Major -eq 5) -and ($PSVersionTable.PSVersion.Minor -lt 1))) {
        throw 'Windows PowerShell 5.1 or newer is required.'
    }
    if (-not (Test-CommandAvailable -Name 'git')) {
        throw 'Git was not found in PATH.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $script:ProjectRoot '.git'))) {
        throw "Not a Git working tree: $script:ProjectRoot"
    }

    Set-Location -LiteralPath $script:ProjectRoot
    $inside = (Invoke-Git -Arguments @('rev-parse', '--is-inside-work-tree')).Output.Trim()
    if ($inside -ne 'true') { throw 'The selected directory is not a Git working tree.' }

    foreach ($branchName in @($TargetBranch, $BaselineBranch)) {
        $validBranch = Invoke-Git -Arguments @('check-ref-format', '--branch', $branchName) -AllowFailure
        if ($validBranch.ExitCode -ne 0) { throw "Invalid Git branch name: $branchName" }
    }
    $knownRemotes = @((Invoke-Git -Arguments @('remote')).Output -split "`r?`n" | Where-Object { $_ })
    if ($knownRemotes -notcontains $Remote) { throw "Git remote not found: $Remote" }

    $branch = (Invoke-Git -Arguments @('branch', '--show-current')).Output.Trim()
    if (-not $branch) { throw 'Detached HEAD is not supported. Switch to the working branch first.' }

    $remoteUrl = (Invoke-Git -Arguments @('remote', 'get-url', $Remote)).Output.Trim()
    if ($ExpectedRepository) {
        $normalized = $remoteUrl -replace '\\', '/'
        $expectedPattern = [Regex]::Escape($ExpectedRepository) + '(\.git)?/?$'
        if ($normalized -notmatch $expectedPattern) {
            throw "Remote '$Remote' points to '$remoteUrl', not the expected repository '$ExpectedRepository'."
        }
    }

    if (($Action -ne 'Status') -and ($Action -ne 'Rollback') -and ($branch -ne $TargetBranch)) {
        throw "Current branch is '$branch'. Switch to '$TargetBranch' before applying a hotfix."
    }

    return [PSCustomObject]@{
        Branch    = $branch
        RemoteUrl = $remoteUrl
        Head      = (Invoke-Git -Arguments @('rev-parse', 'HEAD')).Output.Trim()
    }
}

function Fetch-AndValidateTarget {
    param([Parameter(Mandatory = $true)]$Repository)

    Write-Step "Fetching '$TargetBranch' and '$BaselineBranch' from '$Remote'"
    $targetRefSpec = '+refs/heads/{0}:refs/remotes/{1}/{0}' -f $TargetBranch, $Remote
    $baselineRefSpec = '+refs/heads/{0}:refs/remotes/{1}/{0}' -f $BaselineBranch, $Remote
    Invoke-Git -Arguments @('fetch', '--prune', $Remote, $targetRefSpec, $baselineRefSpec) | Out-Null

    $targetRef = '{0}/{1}' -f $Remote, $TargetBranch
    $baselineRef = '{0}/{1}' -f $Remote, $BaselineBranch
    $targetCommit = (Invoke-Git -Arguments @('rev-parse', $targetRef)).Output.Trim()
    $baselineCommit = (Invoke-Git -Arguments @('rev-parse', $baselineRef)).Output.Trim()

    $baselineExists = Invoke-Git -Arguments @('cat-file', '-e', ($MinimumBaselineCommit + '^{commit}')) -AllowFailure
    if ($baselineExists.ExitCode -ne 0) {
        throw "Required V1.0 baseline commit is unavailable: $MinimumBaselineCommit"
    }

    $compatibility = Invoke-Git -Arguments @('merge-base', '--is-ancestor', $MinimumBaselineCommit, $targetCommit) -AllowFailure
    if ($compatibility.ExitCode -ne 0) {
        throw "Target '$targetRef' is not compatible with the Andressa V1.0 baseline."
    }

    $currentCompatibility = Invoke-Git -Arguments @('merge-base', '--is-ancestor', $MinimumBaselineCommit, $Repository.Head) -AllowFailure
    if ($currentCompatibility.ExitCode -ne 0) {
        throw "Current HEAD is older than or unrelated to the required Andressa V1.0 baseline. No update was applied."
    }

    $baselineCompatibility = Invoke-Git -Arguments @('merge-base', '--is-ancestor', $baselineCommit, $targetCommit) -AllowFailure
    if ($baselineCompatibility.ExitCode -ne 0) {
        Write-Log -Level 'WARN' -Message "Current '$baselineRef' is not an ancestor of the target. Compatibility is based on the fixed V1.0 baseline commit."
    }

    $fastForward = Invoke-Git -Arguments @('merge-base', '--is-ancestor', $Repository.Head, $targetCommit) -AllowFailure
    if ($fastForward.ExitCode -ne 0) {
        throw "Local HEAD $($Repository.Head.Substring(0, 7)) cannot be fast-forwarded to $($targetCommit.Substring(0, 7)). Local commits were preserved; reconcile the branch manually."
    }

    return [PSCustomObject]@{
        TargetRef      = $targetRef
        TargetCommit   = $targetCommit
        BaselineRef    = $baselineRef
        BaselineCommit = $baselineCommit
        HasUpdate      = ($Repository.Head -ne $targetCommit)
    }
}

function Get-ChangedEntries {
    param(
        [Parameter(Mandatory = $true)][string]$FromCommit,
        [Parameter(Mandatory = $true)][string]$ToCommit
    )

    $result = Invoke-Git -Arguments @('-c', 'core.quotepath=false', 'diff', '--name-status', '--find-renames=50%', ($FromCommit + '..' + $ToCommit))
    $entries = New-Object System.Collections.ArrayList
    if (-not $result.Output) { return @() }

    foreach ($line in ($result.Output -split "`r?`n")) {
        if (-not $line.Trim()) { continue }
        $parts = $line -split "`t"
        $status = $parts[0]
        $paths = @()
        if ($status.StartsWith('R') -or $status.StartsWith('C')) {
            if ($parts.Count -lt 3) { throw "Unable to parse renamed path: $line" }
            $paths += $parts[1]
            $paths += $parts[2]
        }
        else {
            if ($parts.Count -lt 2) { throw "Unable to parse changed path: $line" }
            $paths += $parts[1]
        }

        foreach ($path in $paths) {
            if (-not (Test-SafeRelativePath -RelativePath $path)) {
                throw "Git returned an unsafe path: $path"
            }
        }

        [void]$entries.Add([PSCustomObject]@{
            Status = $status
            Paths  = $paths
        })
    }
    return @($entries)
}

function Get-ChangedPaths {
    param(
        [AllowNull()]
        [AllowEmptyCollection()]
        [object[]]$Entries = @()
    )
    $set = @{}
    if ($null -eq $Entries) { return @() }
    foreach ($entry in $Entries) {
        foreach ($path in $entry.Paths) { $set[$path] = $true }
    }
    return @($set.Keys | Sort-Object)
}

function Get-ExplicitComposeVolumeNames {
    param([AllowEmptyString()][string]$Content)
    if (-not $Content) { return @() }
    $names = New-Object System.Collections.ArrayList
    foreach ($line in ($Content -split "`r?`n")) {
        if ($line -match '^\s+name:\s*["'']?([^\s#"'']+)["'']?\s*(?:#.*)?$') {
            if (-not $names.Contains($matches[1])) { [void]$names.Add($matches[1]) }
        }
    }
    return @($names)
}

function Assert-ComposeVolumeContinuity {
    param(
        [Parameter(Mandatory = $true)][string]$FromCommit,
        [Parameter(Mandatory = $true)][string]$ToCommit,
        [Parameter(Mandatory = $true)][string]$ComposePath
    )
    $oldResult = Invoke-Git -Arguments @('show', ($FromCommit + ':' + $ComposePath)) -AllowFailure
    $newResult = Invoke-Git -Arguments @('show', ($ToCommit + ':' + $ComposePath)) -AllowFailure
    if (($oldResult.ExitCode -ne 0) -or ($newResult.ExitCode -ne 0)) {
        throw "Infrastructure update refused: '$ComposePath' must exist before and after the hotfix."
    }
    $oldNames = @(Get-ExplicitComposeVolumeNames -Content $oldResult.Output)
    $newNames = @(Get-ExplicitComposeVolumeNames -Content $newResult.Output)
    foreach ($name in $oldNames) {
        if ($newNames -notcontains $name) {
            throw "Infrastructure update refused: Compose volume '$name' was renamed or removed. Existing databases/files must remain attached."
        }
    }
    foreach ($requiredName in @('andressa_v1_db-data-install', 'andressa_v1_sites-install')) {
        if (($oldNames -contains $requiredName) -and ($newNames -notcontains $requiredName)) {
            throw "Infrastructure update refused: required V1 volume '$requiredName' is not preserved."
        }
    }
}

function Assert-HotfixSafety {
    param(
        [Parameter(Mandatory = $true)][string]$FromCommit,
        [Parameter(Mandatory = $true)][string]$ToCommit,
        [AllowEmptyCollection()][string[]]$ChangedPaths = @()
    )

    $protected = @($ChangedPaths | Where-Object {
        $p = $_.Replace('\', '/').ToLowerInvariant()
        $p -match '(^|/)\.env($|\.)' -or
        $p -match '(^|/)(backups?|artifacts?|sites?|data|database|volumes?)(/|$)' -or
        $p -match '(^|/)(site_config\.json|common_site_config\.json)$'
    })
    if ($protected.Count -gt 0) {
        throw "Hotfix refused because protected local/data paths would change: $($protected -join ', ')"
    }

    $migrationSensitive = @($ChangedPaths | Where-Object {
        $p = $_.Replace('\', '/').ToLowerInvariant()
        $p -match '(^|/)patches(/|\.txt$)' -or
        $p -match '(^|/)doctype/[^/]+/[^/]+\.json$' -or
        $p -match '(^|/)schema(/|$)'
    })
    if ($migrationSensitive.Count -gt 0) {
        throw "Hotfix refused because these changes may require a database migration, which this safe updater never runs: $($migrationSensitive -join ', ')"
    }

    $infrastructure = @($ChangedPaths | Where-Object {
        $p = $_.Replace('\', '/').ToLowerInvariant()
        $p -match '(^|/)(compose\.ya?ml|docker-compose\.ya?ml|dockerfile[^/]*|install\.ps1|backup\.ps1|rollback\.ps1|restore\.ps1)$' -or
        $p -match '(^|/)(requirements[^/]*\.txt|pyproject\.toml|poetry\.lock|package\.json|package-lock\.json|yarn\.lock)$'
    })
    if (($infrastructure.Count -gt 0) -and (-not $AllowInfrastructureChanges)) {
        throw "Infrastructure/dependency changes require explicit review. Rerun only after review with -AllowInfrastructureChanges: $($infrastructure -join ', ')"
    }

    foreach ($composePath in @($ChangedPaths | Where-Object { $_.Replace('\', '/') -match '(^|/)(compose\.ya?ml|docker-compose\.ya?ml)$' })) {
        Assert-ComposeVolumeContinuity -FromCommit $FromCommit -ToCommit $ToCommit -ComposePath $composePath
    }
}

function New-Backup {
    param(
        [Parameter(Mandatory = $true)]$Repository,
        [Parameter(Mandatory = $true)]$Target,
        [Parameter(Mandatory = $true)]$Entries
    )

    Ensure-BackupRoot
    $id = (Get-Date -Format 'yyyyMMdd-HHmmssfff') + '-' + $Repository.Head.Substring(0, 7) + '-to-' + $Target.TargetCommit.Substring(0, 7)
    $directory = Join-Path $script:BackupRoot $id
    $filesDirectory = Join-Path $directory 'files-before'
    New-Item -ItemType Directory -Path $filesDirectory -Force | Out-Null
    $script:LogPath = Join-Path $directory 'apply-hotfix.log'
    Write-TextFile -Path $script:LogPath -Content ''

    $paths = Get-ChangedPaths -Entries $Entries
    $fileRecords = New-Object System.Collections.ArrayList
    foreach ($relativePath in $paths) {
        $source = Join-Path $script:ProjectRoot $relativePath
        $exists = Test-Path -LiteralPath $source -PathType Leaf
        if ($exists) {
            $destination = Join-Path $filesDirectory $relativePath
            $destinationParent = Split-Path -Parent $destination
            if (-not (Test-Path -LiteralPath $destinationParent)) {
                New-Item -ItemType Directory -Path $destinationParent -Force | Out-Null
            }
            Copy-Item -LiteralPath $source -Destination $destination -Force
            $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        }
        else {
            $hash = $null
        }
        [void]$fileRecords.Add([PSCustomObject]@{
            Path   = $relativePath
            Existed = $exists
            Sha256 = $hash
        })
    }

    $status = (Invoke-Git -Arguments @('status', '--porcelain=v1', '--untracked-files=all')).Output
    Write-TextFile -Path (Join-Path $directory 'git-status-before.txt') -Content $status
    Write-TextFile -Path (Join-Path $directory 'local-unstaged.patch') -Content (Invoke-Git -Arguments @('diff', '--binary')).Output
    Write-TextFile -Path (Join-Path $directory 'local-staged.patch') -Content (Invoke-Git -Arguments @('diff', '--binary', '--cached')).Output

    $manifest = [ordered]@{
        SchemaVersion      = 1
        Id                 = $id
        Product            = 'Andressa Souza Arquiteta V1.0'
        CreatedAt          = (Get-Date).ToString('o')
        Status             = 'Prepared'
        ProjectRoot        = $script:ProjectRoot
        Branch             = $Repository.Branch
        Remote             = $Remote
        RemoteUrl          = $Repository.RemoteUrl
        TargetBranch       = $TargetBranch
        ComposeProject     = $ComposeProject
        InfrastructureAllowed = [bool]$AllowInfrastructureChanges
        BaselineCommit     = $MinimumBaselineCommit
        PreHead            = $Repository.Head
        PostHead           = $null
        StashCommit        = $null
        DockerServices     = @()
        DockerBuild        = $false
        ChangedEntries     = @($Entries)
        FilesBefore        = @($fileRecords)
        CompletedAt        = $null
    }

    Save-Manifest -Directory $directory -Manifest $manifest
    return [PSCustomObject]@{
        Id        = $id
        Directory = $directory
        Manifest  = $manifest
    }
}

function Save-Manifest {
    param(
        [Parameter(Mandatory = $true)][string]$Directory,
        [Parameter(Mandatory = $true)]$Manifest
    )
    $json = $Manifest | ConvertTo-Json -Depth 8
    Write-TextFile -Path (Join-Path $Directory 'manifest.json') -Content $json
}

function Protect-LocalChanges {
    param([Parameter(Mandatory = $true)]$Backup)

    $status = (Invoke-Git -Arguments @('status', '--porcelain=v1', '--untracked-files=all')).Output
    if (-not $status) { return $null }

    Write-Step 'Protecting tracked, staged, and untracked local changes'
    $message = 'apply-hotfix/{0}' -f $Backup.Id
    Invoke-Git -Arguments @('stash', 'push', '--include-untracked', '--message', $message) | Out-Null
    $stashCommit = (Invoke-Git -Arguments @('rev-parse', 'refs/stash')).Output.Trim()
    if ($stashCommit -notmatch '^[0-9a-fA-F]{40}$') { throw 'Git did not return a valid stash commit. No update was applied.' }
    $Backup.Manifest.StashCommit = $stashCommit
    Save-Manifest -Directory $Backup.Directory -Manifest $Backup.Manifest

    $remaining = (Invoke-Git -Arguments @('status', '--porcelain=v1', '--untracked-files=all')).Output
    if ($remaining) { throw "Working tree is not clean after protecting local changes:`n$remaining" }
    Write-Log -Level 'OK' -Message "Local changes protected in stash commit $($stashCommit.Substring(0, 7))."
    return $stashCommit
}

function Get-StashReference {
    param([Parameter(Mandatory = $true)][string]$StashCommit)
    $list = (Invoke-Git -Arguments @('stash', 'list', "--format=%gd`t%H")).Output
    foreach ($line in ($list -split "`r?`n")) {
        $parts = $line -split "`t"
        if (($parts.Count -ge 2) -and ($parts[1] -eq $StashCommit)) { return $parts[0] }
    }
    return $null
}

function Restore-LocalChanges {
    param(
        [string]$StashCommit,
        [switch]$KeepStash
    )
    if (-not $StashCommit) { return }

    Write-Step 'Restoring local changes'
    $apply = Invoke-Git -Arguments @('stash', 'apply', '--index', $StashCommit) -AllowFailure
    if ($apply.ExitCode -ne 0) {
        throw "Local changes could not be restored cleanly. The stash was preserved as $StashCommit."
    }

    if (-not $KeepStash) {
        $reference = Get-StashReference -StashCommit $StashCommit
        if ($reference) {
            $drop = Invoke-Git -Arguments @('stash', 'drop', $reference) -AllowFailure
            if ($drop.ExitCode -ne 0) {
                Write-Log -Level 'WARN' -Message "Local changes were restored, but the safety stash could not be dropped: $StashCommit"
            }
        }
    }
    Write-Log -Level 'OK' -Message 'Local changes restored.'
}

function Find-ComposeFile {
    $names = @('compose.yaml', 'compose.yml', 'docker-compose.yml', 'docker-compose.yaml')
    foreach ($name in $names) {
        $path = Join-Path $script:ProjectRoot $name
        if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
    }
    return $null
}

function Initialize-Compose {
    if (-not (Test-CommandAvailable -Name 'docker')) {
        if (Test-CommandAvailable -Name 'docker-compose') {
            $script:ComposeProgram = 'docker-compose'
            $script:ComposePrefix = @('--project-name', $ComposeProject)
            return
        }
        throw 'Docker Compose is required because this repository has a Compose file. Start Docker Desktop or use -SkipDocker.'
    }

    $composeVersion = Invoke-NativeCapture -FilePath 'docker' -ArgumentList @('compose', 'version') -AllowFailure
    if ($composeVersion.ExitCode -eq 0) {
        $script:ComposeProgram = 'docker'
        $script:ComposePrefix = @('compose', '--project-name', $ComposeProject)
        return
    }
    if (Test-CommandAvailable -Name 'docker-compose') {
        $script:ComposeProgram = 'docker-compose'
        $script:ComposePrefix = @('--project-name', $ComposeProject)
        return
    }
    throw 'Docker Compose v2 or docker-compose was not found.'
}

function Invoke-Compose {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$AllowFailure
    )
    $allArguments = @($script:ComposePrefix) + $Arguments
    return Invoke-NativeCapture -FilePath $script:ComposeProgram -ArgumentList $allArguments -AllowFailure:$AllowFailure
}

function Get-DockerPlan {
    param([Parameter(Mandatory = $true)][string[]]$ChangedPaths)

    $composeFile = Find-ComposeFile
    if (-not $composeFile) {
        return [PSCustomObject]@{ Enabled = $false; Services = @(); Build = $false; Reason = 'No Compose file found.' }
    }
    if ($SkipDocker) {
        return [PSCustomObject]@{ Enabled = $false; Services = @(); Build = $false; Reason = 'Docker refresh skipped by parameter.' }
    }

    Initialize-Compose
    if (Test-CommandAvailable -Name 'docker') {
        $dockerInfo = Invoke-NativeCapture -FilePath 'docker' -ArgumentList @('info', '--format', '{{.ServerVersion}}') -AllowFailure
        if ($dockerInfo.ExitCode -ne 0) {
            throw 'Docker Desktop is not running. Start it or rerun with -SkipDocker.'
        }
    }

    $runningResult = Invoke-Compose -Arguments @('ps', '--services', '--filter', 'status=running') -AllowFailure
    if ($runningResult.ExitCode -ne 0) {
        $runningResult = Invoke-Compose -Arguments @('ps', '--services') -AllowFailure
    }
    if ($runningResult.ExitCode -ne 0) {
        throw "Could not inspect running services in Compose project '$ComposeProject'."
    }
    $runningServices = @($runningResult.Output -split "`r?`n" | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
    if ($runningServices.Count -eq 0) {
        return [PSCustomObject]@{ Enabled = $false; Services = @(); Build = $false; Reason = 'No running Compose services.' }
    }

    $codeChanged = $false
    $frontendChanged = $false
    $backendChanged = $false
    $composeChanged = $false
    $buildRequired = $false
    foreach ($path in $ChangedPaths) {
        $normalized = $path.Replace('\', '/').ToLowerInvariant()
        if ($normalized -match '(^|/)(dockerfile[^/]*|compose\.ya?ml|docker-compose\.ya?ml)$' -or
            $normalized -match '(^|/)(requirements[^/]*\.txt|pyproject\.toml|poetry\.lock|package\.json|package-lock\.json|yarn\.lock)$') {
            $buildRequired = $true
        }
        if ($normalized -match '(^|/)(compose\.ya?ml|docker-compose\.ya?ml)$') { $composeChanged = $true }
        if ($normalized -match '^(tests?|docs?|scripts?)/' -or $normalized -match '(^|/)(readme|license|changelog)(\.[^/]*)?$') {
            continue
        }
        if ($normalized -match '^app/' -or $normalized -match '\.(py|json|html|js|css)$') { $codeChanged = $true }
        if ($normalized -match '^app/') { $buildRequired = $true }
        if ($normalized -match '(^|/)(public|templates)/' -or $normalized -match '\.(html|js|css)$') { $frontendChanged = $true }
        if ($normalized -match '\.(py|json)$' -or $normalized -match '(^|/)(doctype|api|setup|templates)/') { $backendChanged = $true }
    }

    if ((-not $codeChanged) -and (-not $composeChanged) -and (-not $buildRequired)) {
        return [PSCustomObject]@{ Enabled = $false; Services = @(); Build = $false; Reason = 'Only documentation/tests/tooling changed.' }
    }

    $selected = New-Object System.Collections.ArrayList
    $infrastructurePattern = '^(db|database|mariadb|mysql|postgres|redis|redis-cache|redis-queue|redis-socketio)$'
    foreach ($service in $runningServices) {
        $lower = $service.ToLowerInvariant()
        if ($lower -match $infrastructurePattern) { continue }
        $include = $false
        if ($composeChanged -or $buildRequired -or $codeChanged) { $include = $true }
        elseif ($backendChanged -and ($lower -match 'backend|worker|queue|scheduler|websocket|socketio')) { $include = $true }
        elseif ($frontendChanged -and ($lower -match 'frontend|nginx|web|backend|websocket|socketio')) { $include = $true }
        if ($include -and (-not $selected.Contains($service))) { [void]$selected.Add($service) }
    }

    $reason = 'No affected running application service found.'
    if ($selected.Count -gt 0) { $reason = 'Affected application services detected.' }

    return [PSCustomObject]@{
        Enabled  = ($selected.Count -gt 0)
        Services = @($selected)
        Build    = $buildRequired
        Reason   = $reason
    }
}

function Wait-ComposeServices {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyCollection()][string[]]$Services,
        [int]$TimeoutSeconds = 300
    )
    if ($Services.Count -eq 0) { return }
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $runningResult = Invoke-Compose -Arguments @('ps', '--services', '--filter', 'status=running') -AllowFailure
        if ($runningResult.ExitCode -ne 0) {
            $runningResult = Invoke-Compose -Arguments @('ps', '--services') -AllowFailure
        }
        if ($runningResult.ExitCode -eq 0) {
            $running = @($runningResult.Output -split "`r?`n" | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
            $missing = @($Services | Where-Object { $running -notcontains $_ })
            if ($missing.Count -eq 0) {
                foreach ($service in $Services) {
                    $containerResult = Invoke-Compose -Arguments @('ps', '-q', $service) -AllowFailure
                    if (($containerResult.ExitCode -ne 0) -or (-not $containerResult.Output.Trim())) {
                        throw "Compose service '$service' has no container after refresh."
                    }
                    foreach ($containerId in @($containerResult.Output -split "`r?`n" | Where-Object { $_.Trim() })) {
                        $healthResult = Invoke-NativeCapture -FilePath 'docker' -ArgumentList @('inspect', '--format', '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}', $containerId.Trim()) -AllowFailure
                        if (($healthResult.ExitCode -ne 0) -or ($healthResult.Output.Trim() -notin @('running', 'healthy'))) {
                            $missing += $service
                            break
                        }
                    }
                }
                if ($missing.Count -eq 0) { return }
            }
        }
        Start-Sleep -Seconds 5
    } while ((Get-Date) -lt $deadline)
    throw "Docker services did not become running/healthy within $TimeoutSeconds seconds: $($Services -join ', ')"
}

function Invoke-DockerRefresh {
    param(
        [Parameter(Mandatory = $true)]$Plan,
        [switch]$RollbackRefresh
    )
    if (-not $Plan.Enabled) {
        Write-Log -Level 'INFO' -Message ('Docker: ' + $Plan.Reason)
        return
    }

    if (-not (Find-ComposeFile)) {
        if ($RollbackRefresh) {
            Write-Log -Level 'WARN' -Message 'The pre-hotfix revision has no Compose file; existing containers were left untouched during rollback.'
            return
        }
        throw 'The Docker Compose file disappeared before services could be refreshed.'
    }

    Write-Step ('Validating Docker Compose and refreshing: ' + ($Plan.Services -join ', '))
    Invoke-Compose -Arguments @('config', '--quiet') | Out-Null

    if ($Plan.Build) {
        Write-Log -Level 'INFO' -Message 'Application/build inputs changed; rebuilding the project image without touching volumes.'
        Invoke-Compose -Arguments @('build') | Out-Null
        Invoke-Compose -Arguments (@('up', '-d', '--no-deps') + @($Plan.Services)) | Out-Null
    }
    else {
        Write-Log -Level 'INFO' -Message 'Source-only hotfix; restarting affected services without rebuilding images.'
        Invoke-Compose -Arguments (@('restart') + @($Plan.Services)) | Out-Null
    }

    Wait-ComposeServices -Services @($Plan.Services)

    if ($RollbackRefresh) {
        Write-Log -Level 'OK' -Message 'Docker services refreshed after rollback.'
    }
    else {
        Write-Log -Level 'OK' -Message 'Only affected Docker services were refreshed; databases and volumes were untouched.'
    }
}

function Get-PythonCommand {
    if (Test-CommandAvailable -Name 'py') {
        return [PSCustomObject]@{ Program = 'py'; Prefix = @('-3') }
    }
    if (Test-CommandAvailable -Name 'python') {
        return [PSCustomObject]@{ Program = 'python'; Prefix = @() }
    }
    if (Test-CommandAvailable -Name 'python3') {
        return [PSCustomObject]@{ Program = 'python3'; Prefix = @() }
    }
    return $null
}

function Test-UpdatedFiles {
    param(
        [Parameter(Mandatory = $true)][string]$FromCommit,
        [Parameter(Mandatory = $true)][string]$TargetCommit,
        [Parameter(Mandatory = $true)][string[]]$ChangedPaths
    )

    Write-Step 'Validating updated files and running basic tests'
    Invoke-Git -Arguments @('diff', '--check', ($FromCommit + '..' + $TargetCommit)) | Out-Null

    $treeDiff = Invoke-Git -Arguments @('diff', '--quiet', $TargetCommit, '--') -AllowFailure
    if ($treeDiff.ExitCode -ne 0) { throw 'Working tree does not exactly match the fetched target before local changes are restored.' }

    $jsonFiles = @($ChangedPaths | Where-Object { $_.ToLowerInvariant().EndsWith('.json') -and (Test-Path -LiteralPath (Join-Path $script:ProjectRoot $_) -PathType Leaf) })
    foreach ($relativePath in $jsonFiles) {
        $content = Get-Content -LiteralPath (Join-Path $script:ProjectRoot $relativePath) -Raw
        $null = $content | ConvertFrom-Json
    }
    if ($jsonFiles.Count -gt 0) { Write-Log -Level 'OK' -Message "$($jsonFiles.Count) JSON file(s) parsed successfully." }

    $psFiles = @($ChangedPaths | Where-Object { $_.ToLowerInvariant().EndsWith('.ps1') -and (Test-Path -LiteralPath (Join-Path $script:ProjectRoot $_) -PathType Leaf) })
    foreach ($relativePath in $psFiles) {
        $tokens = $null
        $parseErrors = $null
        [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $script:ProjectRoot $relativePath), [ref]$tokens, [ref]$parseErrors)
        if ($parseErrors.Count -gt 0) {
            $messages = ($parseErrors | ForEach-Object { $_.Message }) -join '; '
            throw "PowerShell syntax error in '$relativePath': $messages"
        }
    }
    if ($psFiles.Count -gt 0) { Write-Log -Level 'OK' -Message "$($psFiles.Count) PowerShell file(s) parsed successfully." }

    $python = Get-PythonCommand
    $pythonFiles = @($ChangedPaths | Where-Object { $_.ToLowerInvariant().EndsWith('.py') -and (Test-Path -LiteralPath (Join-Path $script:ProjectRoot $_) -PathType Leaf) })
    if ($pythonFiles.Count -gt 0) {
        if (-not $python) {
            Write-Log -Level 'WARN' -Message 'Python 3 was not found on the host; Python syntax and pytest checks were skipped. Git, JSON, PowerShell, and Docker Compose validations still run.'
        }
        else {
            $syntaxCheck = 'import ast,pathlib,sys; [ast.parse(pathlib.Path(p).read_bytes(), filename=p) for p in sys.argv[1:]]'
            $arguments = @($python.Prefix) + @('-c', $syntaxCheck) + @($pythonFiles)
            Invoke-NativeCapture -FilePath $python.Program -ArgumentList $arguments | Out-Null
            Write-Log -Level 'OK' -Message "$($pythonFiles.Count) Python file(s) parsed successfully."
        }
    }

    if (-not $SkipTests) {
        $staticTest = Join-Path $script:ProjectRoot 'tests/test_static.py'
        if ((Test-Path -LiteralPath $staticTest -PathType Leaf) -and $python) {
            $pytestCheck = Invoke-NativeCapture -FilePath $python.Program -ArgumentList (@($python.Prefix) + @('-c', 'import pytest')) -AllowFailure
            if ($pytestCheck.ExitCode -eq 0) {
                $oldNoByteCode = $env:PYTHONDONTWRITEBYTECODE
                $env:PYTHONDONTWRITEBYTECODE = '1'
                try {
                    Invoke-NativeCapture -FilePath $python.Program -ArgumentList (@($python.Prefix) + @('-m', 'pytest', 'tests/test_static.py', '-q', '-p', 'no:cacheprovider')) | Out-Null
                }
                finally {
                    $env:PYTHONDONTWRITEBYTECODE = $oldNoByteCode
                }
                Write-Log -Level 'OK' -Message 'tests/test_static.py passed.'
            }
            else {
                Write-Log -Level 'WARN' -Message 'pytest is not installed; repository static test was skipped. Git, JSON, PowerShell, and Python validations still ran.'
            }
        }
        else {
            Write-Log -Level 'INFO' -Message 'No runnable tests/test_static.py was found; built-in validations completed.'
        }
    }

    Write-Log -Level 'OK' -Message 'Basic validation completed successfully.'
}

function Undo-AppliedUpdate {
    param(
        [Parameter(Mandatory = $true)][string]$PreHead,
        [string]$StashCommit,
        $DockerPlan,
        [Parameter(Mandatory = $true)]$Backup
    )

    Write-Step "Rolling back automatically to $($PreHead.Substring(0, 7))"
    Invoke-Git -Arguments @('reset', '--hard', $PreHead) | Out-Null
    $refreshError = $null
    try {
        if ($DockerPlan -and $DockerPlan.Enabled) {
            Invoke-DockerRefresh -Plan $DockerPlan -RollbackRefresh
        }
    }
    catch {
        $refreshError = $_
        Write-Log -Level 'ERROR' -Message ('Code was rolled back, but the Docker refresh failed: ' + $_.Exception.Message)
    }
    finally {
        # Local work is more important than a container refresh and must always
        # be attempted after the original commit has been restored.
        Restore-LocalChanges -StashCommit $StashCommit
    }
    $Backup.Manifest.Status = 'RolledBackAfterFailure'
    $Backup.Manifest.CompletedAt = (Get-Date).ToString('o')
    Save-Manifest -Directory $Backup.Directory -Manifest $Backup.Manifest
    Write-Log -Level 'OK' -Message 'Automatic rollback completed; original commit and local changes were restored.'
    if ($refreshError) { throw $refreshError }
}

function Show-Status {
    param(
        [Parameter(Mandatory = $true)]$Repository,
        [Parameter(Mandatory = $true)]$Target
    )
    $status = (Invoke-Git -Arguments @('status', '--short', '--branch')).Output
    Write-Host $status
    Write-Host ''
    Write-Host ('Current commit : ' + $Repository.Head)
    Write-Host ('Target commit  : ' + $Target.TargetCommit)
    Write-Host ('Update pending : ' + $Target.HasUpdate)
    Write-Host ('Backup folder  : ' + $script:BackupRoot)
}

function Get-RollbackBackup {
    if (-not (Test-Path -LiteralPath $script:BackupRoot -PathType Container)) {
        throw "Backup root does not exist: $script:BackupRoot"
    }
    if ($RollbackId -ne 'latest') {
        if ($RollbackId -notmatch '^[A-Za-z0-9][A-Za-z0-9_.-]*$') { throw 'RollbackId must be a backup folder name, not a path.' }
        $directory = Join-Path $script:BackupRoot $RollbackId
        $resolvedRoot = [System.IO.Path]::GetFullPath($script:BackupRoot.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar)
        $resolvedDirectory = [System.IO.Path]::GetFullPath($directory)
        if (-not $resolvedDirectory.StartsWith($resolvedRoot, [System.StringComparison]::OrdinalIgnoreCase)) { throw 'RollbackId resolves outside the backup root.' }
        $manifestPath = Join-Path $directory 'manifest.json'
        if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw "Rollback manifest not found: $manifestPath" }
        return [PSCustomObject]@{ Directory = $directory; Manifest = (Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json) }
    }

    $directories = @(Get-ChildItem -LiteralPath $script:BackupRoot -Directory | Sort-Object Name -Descending)
    foreach ($item in $directories) {
        $manifestPath = Join-Path $item.FullName 'manifest.json'
        if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { continue }
        $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        if ($manifest.Status -eq 'Applied') {
            return [PSCustomObject]@{ Directory = $item.FullName; Manifest = $manifest }
        }
    }
    throw 'No successfully applied hotfix is available for rollback.'
}

function Assert-RollbackManifest {
    param([Parameter(Mandatory = $true)]$Manifest)
    foreach ($property in @('Id', 'Branch', 'PreHead', 'PostHead', 'Status', 'RemoteUrl', 'ComposeProject')) {
        $manifestProperty = $Manifest.PSObject.Properties[$property]
        if (-not $manifestProperty -or [string]::IsNullOrWhiteSpace([string]$manifestProperty.Value)) {
            throw "Rollback manifest is missing required property '$property'."
        }
    }
    if (($Manifest.PreHead -notmatch '^[0-9a-fA-F]{40}$') -or ($Manifest.PostHead -notmatch '^[0-9a-fA-F]{40}$')) {
        throw 'Rollback manifest contains an invalid Git commit ID.'
    }
    if ($Manifest.Status -ne 'Applied') { throw "Rollback manifest is not in Applied state: $($Manifest.Status)" }
    if ($Manifest.ComposeProject -ne $ComposeProject) {
        throw "Rollback manifest belongs to Compose project '$($Manifest.ComposeProject)', not '$ComposeProject'."
    }
    foreach ($entry in @($Manifest.ChangedEntries)) {
        foreach ($path in @($entry.Paths)) {
            if (-not (Test-SafeRelativePath -RelativePath ([string]$path))) { throw "Rollback manifest contains unsafe path: $path" }
        }
    }
    foreach ($commit in @($Manifest.PreHead, $Manifest.PostHead)) {
        $exists = Invoke-Git -Arguments @('cat-file', '-e', ($commit + '^{commit}')) -AllowFailure
        if ($exists.ExitCode -ne 0) { throw "Rollback commit is unavailable: $commit" }
    }
}

function Invoke-ManualRollback {
    param([Parameter(Mandatory = $true)]$Repository)

    $backup = Get-RollbackBackup
    $manifest = $backup.Manifest
    Assert-RollbackManifest -Manifest $manifest
    $script:LogPath = Join-Path $backup.Directory 'rollback.log'
    Write-TextFile -Path $script:LogPath -Content ''

    if ($Repository.Branch -ne $manifest.Branch) {
        throw "Rollback belongs to branch '$($manifest.Branch)', but current branch is '$($Repository.Branch)'."
    }
    if ($Repository.Head -ne $manifest.PostHead) {
        throw "Rollback refused: current HEAD is not the hotfix commit recorded in '$($manifest.Id)'. No history was changed."
    }

    if ($Repository.RemoteUrl -ne $manifest.RemoteUrl) {
        throw "Rollback belongs to a different remote repository: $($manifest.RemoteUrl)"
    }

    $entries = @($manifest.ChangedEntries)
    $paths = @(Get-ChangedPaths -Entries $entries)
    if ($DryRun) {
        Write-Host ''
        Write-Host ('Rollback backup : ' + $manifest.Id)
        Write-Host ('Current commit  : ' + $manifest.PostHead)
        Write-Host ('Restore commit  : ' + $manifest.PreHead)
        Write-Host ('Files           : ' + $paths.Count)
        foreach ($path in $paths) { Write-Host ('  - ' + $path) }
        Write-Log -Level 'OK' -Message 'Rollback dry run completed. No stash, reset, backup, file, or Docker change was made.'
        return
    }
    $dockerPlan = Get-DockerPlan -ChangedPaths $paths
    $rollbackBackupTarget = [PSCustomObject]@{
        TargetCommit = $manifest.PreHead
    }
    $currentBackup = New-Backup -Repository $Repository -Target $rollbackBackupTarget -Entries $entries
    $currentStash = $null
    $rollbackResetApplied = $false

    try {
        $currentStash = Protect-LocalChanges -Backup $currentBackup
        Write-Step "Restoring pre-hotfix commit $($manifest.PreHead.Substring(0, 7))"
        Invoke-Git -Arguments @('reset', '--hard', $manifest.PreHead) | Out-Null
        $rollbackResetApplied = $true
        Invoke-DockerRefresh -Plan $dockerPlan -RollbackRefresh
        Restore-LocalChanges -StashCommit $currentStash

        $manifest.Status = 'RolledBack'
        $manifest.CompletedAt = (Get-Date).ToString('o')
        Save-Manifest -Directory $backup.Directory -Manifest $manifest
        $currentBackup.Manifest.Status = 'RollbackSafetyBackup'
        $currentBackup.Manifest.CompletedAt = (Get-Date).ToString('o')
        Save-Manifest -Directory $currentBackup.Directory -Manifest $currentBackup.Manifest
        Write-Log -Level 'OK' -Message 'Hotfix rollback completed. Databases, Docker volumes, and local changes were preserved.'
    }
    catch {
        $rollbackFailure = $_
        Write-Log -Level 'ERROR' -Message $rollbackFailure.Exception.Message
        if ($rollbackResetApplied) {
            Write-Log -Level 'WARN' -Message 'Rollback failed; restoring the post-hotfix commit and runtime.'
            Invoke-Git -Arguments @('reset', '--hard', $Repository.Head) | Out-Null
            try { Invoke-DockerRefresh -Plan $dockerPlan }
            catch { Write-Log -Level 'ERROR' -Message ('Could not refresh Docker after restoring the post-hotfix commit: ' + $_.Exception.Message) }
        }
        if ($currentStash) {
            try { Restore-LocalChanges -StashCommit $currentStash }
            catch { Write-Log -Level 'ERROR' -Message ('Could not restore protected local changes automatically; stash preserved as ' + $currentStash + ': ' + $_.Exception.Message) }
        }
        $currentBackup.Manifest.Status = 'RollbackAttemptFailed'
        $currentBackup.Manifest.CompletedAt = (Get-Date).ToString('o')
        Save-Manifest -Directory $currentBackup.Directory -Manifest $currentBackup.Manifest
        throw $rollbackFailure
    }
}

# Main
$script:ProjectRoot = $ProjectRoot
$script:BackupRoot = $BackupRoot
$originalLocation = Get-Location

try {
    Resolve-ProjectPaths
    $repository = Assert-Repository

    if ($Action -eq 'Rollback') {
        Invoke-ManualRollback -Repository $repository
    }
    else {
        $target = Fetch-AndValidateTarget -Repository $repository
        if ($Action -eq 'Status') {
            Show-Status -Repository $repository -Target $target
        }
        elseif (-not $target.HasUpdate) {
            Write-Host ''
            Write-Host ('Current : ' + $repository.Head.Substring(0, 7))
            Write-Host ('Target  : ' + $target.TargetCommit.Substring(0, 7))
            Write-Host 'Files   : 0'
            Write-Log -Level 'OK' -Message 'Already up to date. No files, containers, databases, volumes, stashes, or backup folders were changed.'
        }
        else {
            # @() is intentional: a PowerShell function that emits an empty
            # collection otherwise assigns $null. This fixes the original
            # "Cannot bind ... Entries because it is null" failure.
            $entries = @(Get-ChangedEntries -FromCommit $repository.Head -ToCommit $target.TargetCommit)
            $changedPaths = @(Get-ChangedPaths -Entries $entries)
            if ($changedPaths.Count -eq 0) {
                throw 'Target commit differs from HEAD but has no changed paths. Refusing an ambiguous update.'
            }
            Assert-HotfixSafety -FromCommit $repository.Head -ToCommit $target.TargetCommit -ChangedPaths $changedPaths

            Write-Host ''
            Write-Host ('Current : ' + $repository.Head.Substring(0, 7))
            Write-Host ('Target  : ' + $target.TargetCommit.Substring(0, 7))
            Write-Host ('Files   : ' + $changedPaths.Count)
            foreach ($path in $changedPaths) { Write-Host ('  - ' + $path) }

            if ($DryRun) {
                Write-Log -Level 'OK' -Message 'Dry run completed. Only remote-tracking Git metadata was fetched; no working-tree, stash, backup, file, Docker, database, or volume change was made.'
            }
            else {
                $backup = New-Backup -Repository $repository -Target $target -Entries $entries
                Write-Log -Level 'OK' -Message "Affected files backed up to $($backup.Directory)"
                $stashCommit = $null
                $updateApplied = $false
                $dockerPlan = $null

                try {
                    $stashCommit = Protect-LocalChanges -Backup $backup
                    $dockerPlan = Get-DockerPlan -ChangedPaths $changedPaths
                    $backup.Manifest.DockerServices = @($dockerPlan.Services)
                    $backup.Manifest.DockerBuild = $dockerPlan.Build
                    Save-Manifest -Directory $backup.Directory -Manifest $backup.Manifest

                    Write-Step "Fast-forwarding '$TargetBranch' to $($target.TargetCommit.Substring(0, 7))"
                    Invoke-Git -Arguments @('merge', '--ff-only', $target.TargetRef) | Out-Null
                    $updateApplied = $true
                    $backup.Manifest.PostHead = (Invoke-Git -Arguments @('rev-parse', 'HEAD')).Output.Trim()
                    $backup.Manifest.Status = 'Validating'
                    Save-Manifest -Directory $backup.Directory -Manifest $backup.Manifest

                    Test-UpdatedFiles -FromCommit $repository.Head -TargetCommit $target.TargetCommit -ChangedPaths $changedPaths
                    Invoke-DockerRefresh -Plan $dockerPlan
                    Restore-LocalChanges -StashCommit $stashCommit

                    $backup.Manifest.Status = 'Applied'
                    $backup.Manifest.CompletedAt = (Get-Date).ToString('o')
                    Save-Manifest -Directory $backup.Directory -Manifest $backup.Manifest
                    Write-Log -Level 'OK' -Message "Hotfix applied successfully: $($repository.Head.Substring(0, 7)) -> $($target.TargetCommit.Substring(0, 7))."
                    Write-Host ''
                    Write-Host 'Rollback command (if needed):' -ForegroundColor Yellow
                    Write-Host ('.\scripts\apply-hotfix.ps1 -Action Rollback -RollbackId ' + $backup.Id)
                }
                catch {
                    $applyFailure = $_
                    Write-Log -Level 'ERROR' -Message $applyFailure.Exception.Message
                    if ($updateApplied) {
                        try {
                            Undo-AppliedUpdate -PreHead $repository.Head -StashCommit $stashCommit -DockerPlan $dockerPlan -Backup $backup
                        }
                        catch {
                            Write-Log -Level 'ERROR' -Message ('Automatic rollback needs attention: ' + $_.Exception.Message)
                            Write-Log -Level 'ERROR' -Message "Safety backup and log: $($backup.Directory)"
                        }
                    }
                    elseif ($stashCommit) {
                        try { Restore-LocalChanges -StashCommit $stashCommit }
                        catch { Write-Log -Level 'ERROR' -Message ('Could not restore protected local changes automatically; stash preserved as ' + $stashCommit + ': ' + $_.Exception.Message) }
                        $backup.Manifest.Status = 'FailedBeforeUpdate'
                        $backup.Manifest.CompletedAt = (Get-Date).ToString('o')
                        Save-Manifest -Directory $backup.Directory -Manifest $backup.Manifest
                    }
                    throw $applyFailure
                }
            }
        }
    }
}
catch {
    Write-Log -Level 'ERROR' -Message $_.Exception.Message
    throw
}
finally {
    Set-Location -LiteralPath $originalLocation
}
