# One-command GitHub publishing for the OpenEvidence India starter on Windows.
# Requires: Git, GitHub CLI (gh). Authentication happens through GitHub's login flow.
# Usage (PowerShell from project root): powershell -ExecutionPolicy Bypass -File .\scripts\publish-to-github.ps1
param(
    [ValidateSet('public', 'private')]
    [string]$Visibility = 'public'
)

$ErrorActionPreference = 'Stop'
$repoOwner = 'Hari5681'
$repoName = 'openevidence-india'
$repoFullName = "$repoOwner/$repoName"
$expectedRemote = "https://github.com/$repoFullName.git"
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Executable $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

foreach ($tool in @('git', 'gh')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "$tool was not found. Install Git (https://git-scm.com/downloads) and GitHub CLI (https://cli.github.com/) first."
    }
}

Push-Location $root
try {
    Write-Host "Publishing OpenEvidence India from $root" -ForegroundColor Cyan
    & gh auth status *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Sign in to GitHub using your browser. Do NOT paste tokens into this script.' -ForegroundColor Yellow
        Invoke-Checked -Executable 'gh' -Arguments @('auth', 'login', '--hostname', 'github.com', '--git-protocol', 'https', '--web')
    }

    $login = (& gh api user --jq '.login' | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $login -ne $repoOwner) {
        throw "The GitHub CLI must be signed in as $repoOwner. Current login: $login"
    }

    if (-not (Test-Path '.git')) {
        Invoke-Checked -Executable 'git' -Arguments @('init', '-b', 'main')
    }
    $branch = (& git branch --show-current | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') {
        throw "Expected the main branch, found '$branch'. Review existing Git state before pushing."
    }

    # Set local commit identity only when missing; do not edit global git configuration.
    $author = (& git config --local user.name | Out-String).Trim()
    if (-not $author) { Invoke-Checked -Executable 'git' -Arguments @('config', '--local', 'user.name', 'Hari5681') }
    $email = (& git config --local user.email | Out-String).Trim()
    if (-not $email) {
        Invoke-Checked -Executable 'git' -Arguments @('config', '--local', 'user.email', '143798979+Hari5681@users.noreply.github.com')
    }

    # Add only known source directories and files, not local databases, .env, caches or secrets.
    Invoke-Checked -Executable 'git' -Arguments @('add', '--', 'README.md', 'LICENSE', '.gitignore', '.env.example', 'Dockerfile', 'requirements.txt', 'requirements-dev.txt', 'requirements-prod.txt', 'app', 'docs', 'tests', 'scripts', '.github')
    & git diff --cached --quiet
    if ($LASTEXITCODE -eq 1) {
        Invoke-Checked -Executable 'git' -Arguments @('commit', '-m', 'feat: publish OpenEvidence India evidence intelligence MVP')
    } elseif ($LASTEXITCODE -ne 0) {
        throw 'Could not inspect staged git changes.'
    }

    $remotes = @(& git remote)
    if ($remotes -contains 'origin') {
        $existingRemote = (& git remote get-url origin | Out-String).Trim()
        if ($existingRemote -ne $expectedRemote -and $existingRemote -ne "git@github.com:$repoFullName.git") {
            throw "Origin is '$existingRemote', not $expectedRemote. No remote was changed."
        }
    }

    & gh repo view $repoFullName --json name *> $null
    $repoExists = ($LASTEXITCODE -eq 0)
    if (-not $repoExists) {
        Write-Host "Creating GitHub repository $repoFullName ($Visibility)" -ForegroundColor Cyan
        $createArgs = @('repo', 'create', $repoFullName, "--$Visibility", '--source', '.', '--push')
        if (-not ($remotes -contains 'origin')) { $createArgs += @('--remote', 'origin') }
        Invoke-Checked -Executable 'gh' -Arguments $createArgs
    } else {
        if (-not ($remotes -contains 'origin')) {
            Invoke-Checked -Executable 'git' -Arguments @('remote', 'add', 'origin', $expectedRemote)
        }
        # Normal push only: deliberately do NOT force-push or overwrite remote history.
        Invoke-Checked -Executable 'git' -Arguments @('push', '-u', 'origin', 'main')
    }
    Write-Host "Published: https://github.com/$repoFullName" -ForegroundColor Green
    Write-Host "Automatic CI: https://github.com/$repoFullName/actions" -ForegroundColor Green
} finally {
    Pop-Location
}
