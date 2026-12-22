<#
.SYNOPSIS
    Pasang skill kitabah-tarjamah ke direktori global AI Agent di Windows.
.EXAMPLE
    .\scripts\install.ps1 -Target antigravity
    .\scripts\install.ps1 -Target all
#>
param(
    [ValidateSet("antigravity", "claude", "cursor", "codex", "all")]
    [string]$Target = "all"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$SkillSrc = Join-Path $RepoRoot "skills\kitabah-tarjamah"
$SkillName = "kitabah-tarjamah"

function Install-SkillTo {
    param([string]$Label, [string]$DestRoot)
    if (-not (Test-Path $DestRoot)) {
        New-Item -ItemType Directory -Path $DestRoot -Force | Out-Null
    }
    $Dest = Join-Path $DestRoot $SkillName
    if (Test-Path $Dest) {
        Remove-Item -Path $Dest -Recurse -Force
    }
    Copy-Item -Path $SkillSrc -Destination $Dest -Recurse -Force
    Write-Host "[OK] Terpasang untuk $Label -> $Dest" -ForegroundColor Green
}

$Targets = @{
    antigravity = @("Antigravity", (Join-Path $HOME ".gemini\config\skills"))
    claude      = @("Claude Code", (Join-Path $HOME ".claude\skills"))
    cursor      = @("Cursor", (Join-Path $HOME ".cursor\skills"))
    codex       = @("Codex / Agents Standard", (Join-Path $HOME ".agents\skills"))
}

if ($Target -eq "all") {
    foreach ($key in @("antigravity", "claude", "cursor", "codex")) {
        Install-SkillTo -Label $Targets[$key][0] -DestRoot $Targets[$key][1]
    }
} else {
    Install-SkillTo -Label $Targets[$Target][0] -DestRoot $Targets[$Target][1]
}
