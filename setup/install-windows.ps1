# setup/install-windows.ps1
# Setup AI-OS on Windows from zero. 1-command PowerShell.
#
# Usage (PowerShell as Admin):
#   git clone https://github.com/eddremonts86/ai-os $HOME\Projects\ai-os
#   cd $HOME\Projects\ai-os
#   powershell -ExecutionPolicy Bypass -File .\setup\install-windows.ps1
#
# Idempotent: runs multiple times without breaking anything.
#
# Options (env vars):
#   $env:SKIP_CHOCO = "1"       → skip chocolatey packages
#   $env:SKIP_NPM = "1"        → skip npm packages
#   $env:SKIP_PIP = "1"        → skip Python tools (local OCR: liteparse + OCRia-nano-1, step 7h)
#   $env:SKIP_PACKAGE_AGE = "1" → do not make npm, pnpm, Bun and `uv pip` wait 7 days for new releases
#   $env:SKIP_DOTFILES = "1"   → skip dotfile symlinks
#   $env:SKIP_MCP = "1"        → skip MCP config regeneration
#   $env:SKIP_MEMORY = "1"     → skip memory stack (FalkorDB, Ollama, code indexers)
#   $env:SKIP_VERIFY = "1"     → skip verification tests at the end
#   $env:AIOS_SHELL_THEME = "1" → replace your PowerShell profile with AI-OS's (yours kept as *.pre-aios.bak).
#                                 Default: keep your profile and add a marked block that dot-sources AI-OS's.
#   $env:AIOS_FONTS = "1"      → show the Nerd Font install hint
#   $env:FLOORPLAN = "1"       → also install Floorplan (github.com/haydenschmitty/floorplan), the interactive
#                                 codebase map, as a Claude Code / Codex plugin. It reads the commit vetted for AI-OS
#                                 ($env:FLOORPLAN_SHA) from ~\.cache\ai-os\floorplan, never the default branch, and is
#                                 opt-in even under --full: its Ask bar runs `claude -p` under your own permission rules.
#   $env:UI_INDEXER = "1"      → also install ui-indexador (github.com/eddremonts86/ui-indexador): the shadcn registry
#                                 index behind the aios-ui-* skills, as a local service (API :3040, MCP :3041/mcp) plus
#                                 two scheduled tasks. Needs `gh auth login` for the first ~15 min index build; --full
#                                 turns it on, and an existing clone is kept up to date without the flag.
#   $env:ASSUME_YES = "1"      → skip the preflight confirmation prompt
#   $env:DRY_RUN = "1"         → simulate without executing (CI mode)
#
# Flags: --full (or -Full) installs every CLI, component and package, ignoring install.yaml skip: and
# exclude:; --yes (or -Yes) is ASSUME_YES; --dry-run is DRY_RUN. To choose them one by one:
# `npx @edd_remonts/create-ai-os` or `ai-os install`.

$ErrorActionPreference = "Stop"

foreach ($arg in $args) {
    switch -Regex ($arg) {
        '^(--full|-Full)$' { $env:AIOS_FULL = "1"; $env:UI_INDEXER = "1" }
        '^(--yes|-y|-Yes)$' { $env:ASSUME_YES = "1" }
        '^(--dry-run|-DryRun)$' { $env:DRY_RUN = "1" }
        default { Write-Host "install-windows.ps1: unknown option $arg (--full, --yes, --dry-run)"; exit 2 }
    }
}

# ─── DRY_RUN mode (CI) ───
if ($env:DRY_RUN -eq "1") {
    & pwsh "$PSScriptRoot\install-windows.dry-run.ps1"
    exit $LASTEXITCODE
}

# ─── Paths ───
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AIOSRoot = Split-Path -Parent $ScriptDir
$HomeDir = $HOME
$Manifest = Join-Path $AIOSRoot "ai-config\manifest.yaml"
$AdapterTemplate = Join-Path $AIOSRoot "ai-config\templates\global-bridge.md.tmpl"
$LogPrefix = "[ai-os install]"

# Per-person install profile (git-ignored): `shell_theme: true` / `fonts: true` / `floorplan: true` turn the opt-ins on unless the
# AIOS_* env var is already set. Needs yq, like the manifest; without it the defaults (off) stay.
$InstallProfile = if ($env:AIOS_INSTALL_PROFILE) { $env:AIOS_INSTALL_PROFILE } else { Join-Path $AIOSRoot "context\personal\machine\install.yaml" }
# skip: (memory, mcp, ponytail, hooks) turns default-on parts off and exclude: drops packages from the shared
# Chocolatey list; --full / AIOS_FULL=1 ignores both.
# The shell profile, font and Floorplan stay opt-in under --full too (the theme replaces your own profile;
# Floorplan is a third-party plugin with its own Ask agent).
$ExcludedPackages = @()
$ClaudeSkillsOff = @()
if ((Test-Path $InstallProfile) -and -not (Get-Command yq -ErrorAction SilentlyContinue)) {
    # yq normally arrives with the Chocolatey packages in step 1, too late to read install.yaml.
    if (Get-Command choco -ErrorAction SilentlyContinue) {
        Write-Host "[ai-os install] Installing yq first, to read $InstallProfile..."
        choco install -y yq --no-progress 2>&1 | Out-Null
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    }
    if (-not (Get-Command yq -ErrorAction SilentlyContinue)) {
        Write-Host "[ai-os install] ⚠️  yq not available: $InstallProfile (skip:, exclude:, opt-ins) is NOT applied" -ForegroundColor Yellow
    }
}
if ((Test-Path $InstallProfile) -and (Get-Command yq -ErrorAction SilentlyContinue)) {
    foreach ($pair in @(@("AIOS_SHELL_THEME", "shell_theme"), @("AIOS_FONTS", "fonts"), @("FLOORPLAN", "floorplan"), @("UI_INDEXER", "ui_indexer"), @("EXTRAS", "extras"))) {
        if (-not [Environment]::GetEnvironmentVariable($pair[0])) {
            $value = (yq -r ".$($pair[1]) // false" $InstallProfile 2>$null)
            if ($value -eq "true") { [Environment]::SetEnvironmentVariable($pair[0], "1") }
        }
    }
}
if ($env:AIOS_FULL -ne "1" -and (Test-Path $InstallProfile) -and (Get-Command yq -ErrorAction SilentlyContinue)) {
    $skipVars = @{ memory = @("SKIP_MEMORY"); mcp = @("SKIP_MCP"); ponytail = @("SKIP_PONYTAIL"); hooks = @("SKIP_COMPACT_HOOK", "SKIP_MEMORY_HOOK") }
    foreach ($s in @(yq -r '.skip // [] | .[]' $InstallProfile 2>$null)) {
        foreach ($v in @($skipVars[$s])) {
            if ($v -and -not [Environment]::GetEnvironmentVariable($v)) { [Environment]::SetEnvironmentVariable($v, "1") }
        }
    }
    $ExcludedPackages = @(yq -r '.exclude // [] | .[]' $InstallProfile 2>$null)
    # claude_skills_off: skill names NOT linked into ~\.claude\skills (other CLIs keep them). Mirrors install-mac.sh.
    $ClaudeSkillsOff = @(yq -r '.claude_skills_off // [] | .[]' $InstallProfile 2>$null)
}

function Log($msg) { Write-Host "$LogPrefix $msg" }
function Ok($msg) { Write-Host "$LogPrefix ✅ $msg" }
function Warn($msg) { Write-Host "$LogPrefix ⚠️  $msg" -ForegroundColor Yellow }
function Err($msg) { Write-Host "$LogPrefix ❌ $msg" -ForegroundColor Red }
function Require-ManifestTool {
    if (-not (Get-Command yq -ErrorAction SilentlyContinue)) { throw "yq is required to read $Manifest" }
    if (-not (Test-Path $Manifest)) { throw "Manifest missing: $Manifest" }
}
function Preserve-OrReplace([string]$Target) {
    if ((Test-Path $Target) -and -not (Get-Item $Target -Force).Attributes.HasFlag([System.IO.FileAttributes]::ReparsePoint)) {
        if ($env:REPLACE_EXISTING -ne "1") {
            Warn "Preserving existing $Target (set REPLACE_EXISTING=1 to replace it)"
            return $false
        }
        Move-Item $Target "$Target.pre-aios.bak"
    }
    return $true
}
function Test-ClaudeSkillOff([string]$CliDir, [string]$Name) {
    # True (and the old link removed) when install.yaml claude_skills_off: names this skill and $CliDir is Claude's.
    if ((Split-Path (Split-Path $CliDir -Parent) -Leaf) -ne '.claude' -or $ClaudeSkillsOff -notcontains $Name) { return $false }
    $old = Get-Item -LiteralPath (Join-Path $CliDir $Name) -Force -ErrorAction SilentlyContinue
    if ($old -and ($old.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Remove-Item -LiteralPath $old.FullName -Force }
    return $true
}
function Add-AiosBlock([string]$File, [string]$Body) {
    # Add or refresh a marked block at the end of a file the user owns; their content is never replaced.
    $begin = "# >>> ai-os >>>"; $end = "# <<< ai-os <<<"
    $lines = @(); if (Test-Path $File) { $lines = @(Get-Content $File) }
    # An opening marker with no closing one would drop the rest of the file: keep a copy first.
    if (($lines -contains $begin) -and -not ($lines -contains $end)) {
        Copy-Item $File "$File.pre-aios.bak" -Force; Warn "$File had an unclosed ai-os block; copy kept at $File.pre-aios.bak"
    }
    $kept = @(); $skip = $false
    foreach ($l in $lines) {
        if ($l -eq $begin) { $skip = $true; continue }
        if ($l -eq $end) { $skip = $false; continue }
        if (-not $skip) { $kept += $l }
    }
    Set-Content -Path $File -Value ($kept + @($begin, $Body, $end))
}
function New-DirLink([string]$LinkPath, [string]$TargetPath) {
    # Directory symlinks need Developer Mode or admin elevation on Windows.
    # Confirmed empirically (2026-07-30): SymbolicLink throws "Administrator
    # privilege required" on a non-elevated, non-Developer-Mode machine and
    # $ErrorActionPreference="Stop" would abort the ENTIRE install script on
    # the very first skill. NTFS junctions give the same transparent
    # directory redirection without any privilege, so fall back to one
    # silently when the symlink attempt fails.
    try {
        New-Item -ItemType SymbolicLink -Path $LinkPath -Target $TargetPath -Force -ErrorAction Stop | Out-Null
    }
    catch {
        New-Item -ItemType Junction -Path $LinkPath -Target $TargetPath -Force -ErrorAction Stop | Out-Null
    }
}
function New-FileLink([string]$LinkPath, [string]$TargetPath) {
    # Same privilege gap as New-DirLink, but for a single file: NTFS hard
    # links (same volume only, true here since both paths are under $HomeDir)
    # are the no-privilege fallback.
    try {
        New-Item -ItemType SymbolicLink -Path $LinkPath -Target $TargetPath -Force -ErrorAction Stop | Out-Null
    }
    catch {
        New-Item -ItemType HardLink -Path $LinkPath -Target $TargetPath -Force -ErrorAction Stop | Out-Null
    }
}

# ─── Floorplan pin (read by the preflight manifest and step 7f) ───
# The commit security-reviewed for AI-OS (v0.11.0). A newer version is a new review, then a new SHA here.
# keep in sync with install-mac.sh FLOORPLAN_SHA and verify-windows.ps1.
$FloorplanSha = if ($env:FLOORPLAN_SHA) { $env:FLOORPLAN_SHA } else { "94f81b463b7617e06d873ac71323ce71644c8399" }

# ─── LiteParse pin (read by the preflight manifest and step 7h; same pin as dev-env/packages/pip-packages.txt) ───
$LiteparsePin = "liteparse==2.21.4"
# install.yaml `exclude: liteparse` (bare name) or the pinned entry both turn step 7h off.
$LiteparseExcluded = ($ExcludedPackages -contains "liteparse") -or ($ExcludedPackages -contains $LiteparsePin)

# ─── Chocolatey package list (single source: manifest + section 1) ───
# Core is what AI-OS itself runs on; the memory stack's tools come only while the memory stack is on. Everything else
# is an opt-in extra (install.yaml extras: true, EXTRAS=1 or --full), as dev-env/packages/Brewfile.extras on the Mac.
$ChocoCore = @("git", "gh", "nodejs", "python311", "uv", "pwsh", "jq", "yq")
$ChocoMemory = @("docker-desktop", "ollama", "golang")
$ChocoExtras = @("fzf", "ripgrep", "fd", "mkcert", "vscode", "windsurf", "googlechrome", "firefox", "slack", "discord",
    "7zip", "notepadplusplus", "keepassxc", "postman", "tableplus", "warp")
$WithExtras = ($env:EXTRAS -eq "1") -or ($env:AIOS_FULL -eq "1")
$ChocoPackages = @($ChocoCore) + @(if ($env:SKIP_MEMORY -ne "1") { $ChocoMemory }) + @(if ($WithExtras) { $ChocoExtras }) |
    Where-Object { $ExcludedPackages -notcontains $_ }
# A package whose command already works is left alone: no admin rights and no choco run needed for it.
$ChocoCommand = @{ git = "git"; gh = "gh"; nodejs = "node"; python311 = "python"; uv = "uv"; pwsh = "pwsh"; jq = "jq"; yq = "yq";
    "docker-desktop" = "docker"; ollama = "ollama"; golang = "go" }

function Show-Manifest {
    if ($env:AIOS_FULL -eq "1") { Log "--full: every CLI, component and package (install.yaml skip: and exclude: ignored)" }
    Log "This will install / configure the following on your machine:"
    Write-Host ""
    Write-Host "  📦 Chocolatey packages ($($ChocoPackages.Count)):"
    Write-Host ("        " + ($ChocoPackages -join ", "))
    if (-not $WithExtras) { Write-Host "        (not installed by default: $($ChocoExtras.Count) extras, add them with extras: true in install.yaml, EXTRAS=1 or --full)" }
    Write-Host ""
    Write-Host "  🧠 AI skills symlinked into every CLI"
    Write-Host "  🔌 MCP servers → ~/.hermes/config.yaml"
    Write-Host "  💾 Memory stack (Docker): FalkorDB, Ollama, code indexers"
    if ($env:SKIP_PIP -ne "1" -and -not $LiteparseExcluded) { Write-Host "  🔎 Local OCR: liteparse (uv tool) + OCRia-nano-1 model (~75 MB): free commercial use only under `$2M revenue and funding" }
    if ($env:UI_INDEXER -eq "1") { Write-Host "  🧩 ui-indexador (shadcn registry index: local service + MCP, first index build ~15 min)" }
    if ($env:FLOORPLAN -eq "1") { Write-Host "  🗺  Floorplan plugin (codebase map), pinned to $($FloorplanSha.Substring(0, 12))" }
    Write-Host "  🐚 PowerShell profile + dotfile symlinks"
    Write-Host "  📁 Instruction adapters for Claude, Codex, Gemini, Hermes, Antigravity"
    Write-Host "  🧩 VS Code (GitHub Copilot Chat) global instructions"
    Write-Host ""
    Log "Locations touched: choco install dir, `$HOME\.ai-os, `$HOME\.hermes,"
    Log "  `$HOME\.claude, `$HOME\.codex, `$HOME\.gemini, `$HOME\.agents, and `$HOME dotfiles."
    Write-Host ""
}

function Confirm-OrExit {
    # never block automation: honor ASSUME_YES, and auto-proceed when non-interactive
    if ($env:ASSUME_YES -eq "1") {
        Log "ASSUME_YES=1 — proceeding without prompt."
        return
    }
    if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected) {
        Log "Non-interactive shell — proceeding (set `$env:ASSUME_YES = '1' to silence this)."
        return
    }
    $reply = Read-Host "$LogPrefix Proceed with the installation above? [y/N]"
    if ($reply -notmatch '^(y|yes)$') {
        Log "Aborted — nothing was installed."
        exit 0
    }
    Write-Host ""
}

# ─── Header ───
Log "═══════════════════════════════════════════════════════════"
Log "  AI-OS Setup (Windows)"
Log "  Source: $AIOSRoot"
Log "  Target: $HomeDir"
Log "═══════════════════════════════════════════════════════════"
Write-Host ""

# ─── Preflight: show everything, then confirm ───
Show-Manifest
Confirm-OrExit

# ─── 0. Prereqs ───
Log "0. Verifying prerequisites..."

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Err "git not installed. Install Git for Windows: https://git-scm.com/download/win"
    exit 1
}
if (-not (Get-Command choco -ErrorAction SilentlyContinue)) {
    Warn "chocolatey not installed (recommended for Windows)"
    Log "Install with: Set-ExecutionPolicy Bypass; iex ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))"
}
else {
    Ok "chocolatey OK"
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Warn "Node.js not installed. Install from https://nodejs.org"
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Warn "Python not installed. Install from https://python.org"
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Warn "uv not installed (recommended for modern Python)"
}
Ok "Prerequisites OK"
Write-Host ""

# ─── 1. Chocolatey packages ───
if (-not $env:SKIP_CHOCO -and (Get-Command choco -ErrorAction SilentlyContinue)) {
    Log "1. Installing Chocolatey packages (may take 5-15 min)..."

    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    $chocoFailed = @(); $needReboot = $false
    $todo = @($ChocoPackages | Where-Object {
        $cmd = $ChocoCommand[$_]
        if ($cmd -and (Get-Command $cmd -ErrorAction SilentlyContinue)) { Ok "  $_ (already installed)"; $false } else { $true }
    })
    if ($todo.Count -and -not $isAdmin) {
        Warn "not running as Administrator: skipping $($todo.Count) Chocolatey package(s) ($($todo -join ', ')); re-run from an elevated PowerShell to install them"
        $todo = @()
    }
    foreach ($pkg in $todo) {
        choco install -y $pkg --no-progress 2>&1 | Out-Null
        if ($LASTEXITCODE -in 0, 1641, 3010) { Ok "  $pkg"; if ($LASTEXITCODE) { $needReboot = $true } } else { $chocoFailed += $pkg; Warn "  $pkg failed (choco exit $LASTEXITCODE)" }
    }
    if ($needReboot) { Warn "a package asked for a reboot (choco exit 1641/3010): restart Windows, then re-run this script" }
    if ($chocoFailed.Count) { Warn "Chocolatey: $($chocoFailed.Count) package(s) failed: $($chocoFailed -join ', ')" } else { Ok "Chocolatey packages installed" }
}
else {
    Log "1. SKIP_CHOCO=1, skipping chocolatey"
}
Write-Host ""

# ─── 1b. Package age gate ───
# Mirrors setup/install-mac.sh section 1b (setup/package-age.py does the work on both platforms).
if (-not $env:SKIP_PACKAGE_AGE) {
    Log "1b. Package age gate (new releases wait 7 days)..."
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        Warn "  python not installed — skipping (setup\package-age.py is a python script)"
    }
    else {
        & python (Join-Path $AIOSRoot "setup\package-age.py")
        if ($LASTEXITCODE -eq 0) { Ok "  package age gate set (your own values are kept)" }
        else { Warn "  package age gate incomplete — see the message above (never blocks the install)" }
    }
}
else { Log "1b. SKIP_PACKAGE_AGE=1, skipping the package age gate" }
Write-Host ""

# ─── 2. Fonts ───
if ($env:AIOS_FONTS -eq "1") {
    Log "2. Verifying Nerd Fonts..."
    # PowerShell does not handle fonts directly; user must install manually
    Warn "  Install CaskaydiaCove Nerd Font manually from:"
    Log "    https://github.com/ryanoasis/nerd-fonts/releases/latest"
    Log "    Or: choco install nerd-fonts-caskaydia-cove"
}
else { Log "2. Fonts: not requested (AIOS_FONTS=1)" }
Write-Host ""

# ─── 3. Symlinks for dotfiles ───
if (-not $env:SKIP_DOTFILES) {
    Log "3. Creating dotfiles symlinks..."

    # PowerShell profile
    if (Test-Path "$AIOSRoot\dev-env\dotfiles\powershell\Microsoft.PowerShell_profile.ps1") {
        # $PROFILE.CurrentUserAllHosts only resolves to THIS script's own host
        # (pwsh/PS7, since the null-coalescing operator used below requires
        # it). Windows PowerShell 5.1 (still the default in many VS Code
        # "PowerShell Extension" terminals when pwsh isn't on PATH yet) keeps
        # a separate profile under Documents\WindowsPowerShell\, which never
        # gets wired otherwise -- leaving that terminal without the PATH fix
        # below (nvm4w's %NVM_HOME%/%NVM_SYMLINK% expansion) or any AI-OS
        # customization at all. Wire both.
        $profileTargets = @(
            $PROFILE.CurrentUserAllHosts,
            # MyDocuments, not $HOME\Documents: OneDrive/folder redirection moves it, and PS 5.1 follows it.
            (Join-Path ([Environment]::GetFolderPath("MyDocuments")) "WindowsPowerShell\profile.ps1")
        ) | Select-Object -Unique
        foreach ($profilePath in $profileTargets) {
            $profileDir = Split-Path -Parent $profilePath
            if (-not (Test-Path $profileDir)) {
                New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
            }
            $aiosProfile = "$AIOSRoot\dev-env\dotfiles\powershell\Microsoft.PowerShell_profile.ps1"
            $own = (Test-Path $profilePath) -and -not (Get-Item $profilePath -Force).Attributes.HasFlag([System.IO.FileAttributes]::ReparsePoint)
            if ($own -and $env:AIOS_SHELL_THEME -ne "1") {
                Add-AiosBlock -File $profilePath -Body "if (Test-Path '$aiosProfile') { . '$aiosProfile' }"
                Ok "  $profilePath`: kept yours, AI-OS block dot-sources the AI-OS profile"
                continue
            }
            if ($own) { Move-Item $profilePath "$profilePath.pre-aios.bak" -Force }
            New-FileLink -LinkPath $profilePath -TargetPath $aiosProfile
            Ok "  $profilePath → ai-os"
        }
    }

    # Git config
    if (Test-Path "$AIOSRoot\dev-env\dotfiles\git\.gitconfig.template") {
        if (-not (Test-Path "$HomeDir\.gitconfig")) {
            Copy-Item "$AIOSRoot\dev-env\dotfiles\git\.gitconfig.template" "$HomeDir\.gitconfig"
            Ok "  .gitconfig → template (customize: git config --global user.name/email)"
        }
        else {
            Ok "  .gitconfig already exists, not overwriting"
        }
    }

    # Git ignore global
    if (Test-Path "$AIOSRoot\dev-env\dotfiles\git\.gitignore_global") {
        if (Test-Path "$HomeDir\.gitignore_global") {
            Move-Item "$HomeDir\.gitignore_global" "$HomeDir\.gitignore_global.pre-aios.bak" -Force
        }
        New-FileLink -LinkPath "$HomeDir\.gitignore_global" -TargetPath "$AIOSRoot\dev-env\dotfiles\git\.gitignore_global"
        git config --global core.excludesfile "$HomeDir\.gitignore_global" 2>&1 | Out-Null
        Ok "  .gitignore_global → ai-os"
    }

    # SSH config: copy only if missing. Unlike most AI-OS-managed dotfiles,
    # this one is expected to be hand-customized per user right after install
    # (real IdentityFile paths, extra Host blocks) -- unconditionally
    # overwriting it on every re-run silently destroyed that customization
    # (observed: reverted a fixed IdentityFile back to the template's
    # placeholder path, breaking `git push` over SSH). Same "copy once, never
    # clobber" behavior as .gitconfig above.
    if (Test-Path "$AIOSRoot\dev-env\dotfiles\ssh\config") {
        $sshDir = "$HomeDir\.ssh"
        if (-not (Test-Path $sshDir)) {
            New-Item -ItemType Directory -Path $sshDir -Force | Out-Null
        }
        if (-not (Test-Path "$sshDir\config")) {
            Copy-Item "$AIOSRoot\dev-env\dotfiles\ssh\config" "$sshDir\config"
            Ok "  .ssh/config → template (customize IdentityFile for your real key(s))"
        }
        else {
            Ok "  .ssh/config already exists, not overwriting"
        }
    }

    # Git Bash NVM PATH fix: nvm-windows (nvm4w) stores its PATH entries as
    # self-referencing %NVM_HOME%/%NVM_SYMLINK% placeholders (REG_EXPAND_SZ).
    # Native Windows shells (cmd, PowerShell) expand these when a NEW process
    # environment is built, but Git Bash / MSYS2 does not -- it copies the
    # literal, unexpanded text into $PATH, which silently breaks node/npm/pnpm
    # resolution in every Git Bash terminal. Append an idempotent, self-guarding
    # fix to ~/.bashrc (skipped entirely on machines without nvm4w). Must
    # convert through `cygpath -u`: appending the raw Windows backslash paths
    # (e.g. C:\nvm4w\nodejs) corrupts bash's colon-separated PATH, because the
    # drive-letter colon (C:) gets misparsed as a PATH separator -- this in
    # turn breaks POSIX shim scripts like pnpm's, which mis-resolve their own
    # location (observed: pnpm.cjs resolved under "C:\Program Files\Git\..."
    # instead of "C:\nvm4w\...").
    $bashrcPath = Join-Path $HomeDir ".bashrc"
    $nvmFixMarker = "AI-OS NVM PATH FIX"
    $bashExists = Get-Command bash -ErrorAction SilentlyContinue
    if ($bashExists) {
        $bashrcHasMarker = (Test-Path $bashrcPath) -and (Select-String -Path $bashrcPath -SimpleMatch $nvmFixMarker -Quiet)
        if (-not $bashrcHasMarker) {
            $nvmFixBlock = @"

# $nvmFixMarker -- see setup/install-windows.ps1 for the full explanation.
# Safe no-op on machines without nvm-windows (nvm4w).
if [ -n "`$NVM_HOME" ] && [ -n "`$NVM_SYMLINK" ]; then
  export PATH="`$PATH:`$(cygpath -u "`$NVM_HOME" 2>/dev/null):`$(cygpath -u "`$NVM_SYMLINK" 2>/dev/null)"
fi
"@
            Add-Content -Path $bashrcPath -Value $nvmFixBlock
            Ok "  ~/.bashrc  nvm4w PATH fix for Git Bash"
        }
        else {
            Ok "  ~/.bashrc already has the nvm4w PATH fix"
        }
    }
}
else {
    Log "3. SKIP_DOTFILES=1, skipping dotfiles"
}
Write-Host ""

# ─── 4. PowerShell profile (custom) ───
Log "4. PowerShell profile..."
$profileDir = Split-Path -Parent $PROFILE.CurrentUserAllHosts
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
}
$customProfile = "$AIOSRoot\dev-env\dotfiles\powershell\Microsoft.PowerShell_profile.ps1"
$customProfileDir = Split-Path -Parent $customProfile
if (-not (Test-Path $customProfileDir)) {
    New-Item -ItemType Directory -Path $customProfileDir -Force | Out-Null
}
$customProfileContent = @'
# AI-OS PowerShell profile
# Load Oh-My-Posh or Starship if installed (theme + git info)

# Prompt
function prompt {
    $location = Get-Location
    $gitBranch = ""
    if (Test-Path "$location\.git") {
        $gitBranch = " ($((git -C $location rev-parse --abbrev-ref HEAD) 2>$null))"
    }
    "$location$gitBranch > "
}

# Unix-style aliases
Set-Alias -Name ll -Value "ls -lh" -Option AllScope -Force
Set-Alias -Name la -Value "ls -lha" -Option AllScope -Force
Set-Alias -Name gs -Value "git status" -Option AllScope -Force
Set-Alias -Name gp -Value "git push" -Option AllScope -Force
Set-Alias -Name gpl -Value "git pull" -Option AllScope -Force
Set-Alias -Name gc -Value "git commit" -Option AllScope -Force
Set-Alias -Name gco -Value "git checkout" -Option AllScope -Force

# Paths
$env:Path = "$Home\bin;$env:Path"
$env:Path = "$Home\.local\bin;$env:Path"

# Hermes
function h { hermes }
Set-Alias -Name hc -Value "hermes chat" -Option AllScope -Force
Set-Alias -Name hcq -Value "hermes chat -q" -Option AllScope -Force

# Project shortcuts
function projects { Set-Location "$HOME\Projects" }
# Personal functions: context/personal/machine/shell.ps1 is git-ignored, so nothing about you is committed here.
if ($env:AI_OS_ROOT -and (Test-Path (Join-Path $env:AI_OS_ROOT 'context\personal\machine\shell.ps1'))) { . (Join-Path $env:AI_OS_ROOT 'context\personal\machine\shell.ps1') }
'@
if (-not (Test-Path $customProfile)) {
    Set-Content -Path $customProfile -Value $customProfileContent
    Ok "PowerShell custom profile created at $customProfile"
}
else {
    Ok "PowerShell custom profile already exists"
}
Write-Host ""

# ─── 4b. Personal context (context/personal/ is git-ignored: write the stubs once, never overwrite) ───
$seedPython = (Get-Command python -ErrorAction SilentlyContinue) ?? (Get-Command python3 -ErrorAction SilentlyContinue) ?? (Get-Command py -ErrorAction SilentlyContinue)
if ($seedPython) {
    $seeded = & $seedPython.Source (Join-Path $AIOSRoot "setup\seed-personal-context.py") $AIOSRoot 2>&1
    if ($LASTEXITCODE -eq 0) { Ok "4b. personal context: $seeded (edit context/personal/ to describe yourself)" }
    else { Warn "4b. could not seed context/personal/ ($seeded); run setup/seed-personal-context.py by hand" }
} else {
    Warn "4b. python not found; create context/personal/ as context/README.md describes"
}

# ─── 5. Global skills (native destinations from manifest) ───
Require-ManifestTool
Log "5. Setting global skills in native client destinations..."
$skillClients = (& yq -o=json '.platforms.windows.skills.clients' $Manifest | ConvertFrom-Json)
$cliDirs = @($skillClients | ForEach-Object { Join-Path $HomeDir $_.path })

foreach ($cliDir in $cliDirs) {
    if (-not (Test-Path $cliDir)) {
        New-Item -ItemType Directory -Path $cliDir -Force | Out-Null
    }
    # Prune stale ai-os links whose target no longer has a top-level SKILL.md —
    # a retired skill (or a bundle wrongly linked by an older run) otherwise
    # leaves a dangling reparse point here forever: the source dir is gone, so
    # the loop below never revisits that name. Mirrors setup/install-mac.sh
    # step 7. Only links pointing INTO ai-config\skills are ours to remove.
    foreach ($link in @(Get-ChildItem $cliDir -Force -ErrorAction SilentlyContinue)) {
        if (-not ($link.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
        $linkTarget = $link.Target
        if (-not $linkTarget) { continue }
        if ($linkTarget -notmatch '[\\/]ai-config[\\/]skills[\\/]') { continue }
        if (Test-Path (Join-Path $linkTarget "SKILL.md")) { continue }
        try {
            # No -Recurse: on a reparse point that would reach through to the
            # target's contents. Deleting the link is all we want.
            Remove-Item -LiteralPath $link.FullName -Force -ErrorAction Stop
            Ok "  pruned stale skill link: $($link.Name) (target gone: $linkTarget)"
        }
        catch { Warn "  could not prune stale link $($link.FullName): $($_.Exception.Message)" }
    }
    $skillDirs = Get-ChildItem "$AIOSRoot\ai-config\skills" -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "SKILL.md")
    }
    foreach ($skillDir in $skillDirs) {
        if (Test-ClaudeSkillOff $cliDir $skillDir.Name) { continue }
        $linkPath = Join-Path $cliDir $skillDir.Name
        if ((-not (Test-Path $linkPath)) -or (Preserve-OrReplace $linkPath)) {
            New-DirLink -LinkPath $linkPath -TargetPath $skillDir.FullName
        }
    }
}

$skillCount = (Get-ChildItem "$AIOSRoot\ai-config\skills" -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "SKILL.md")
    }).Count
Ok "Flat skills propagated to manifest client destinations ($skillCount skills in source)"
Write-Host ""

# ─── 5c. Vendored gstack skills (read-only subtree at vendor/gstack/) ───
# Mirrors setup/install-mac.sh step 7c: propagates the gstack-vendored skills
# (spec, context-save, context-restore) to the same CLI destinations as the
# flat skills above. Without this step, verify-windows.ps1 reports them as
# permanently missing since install-windows.ps1 never linked them.
$gstackDir = Join-Path $AIOSRoot "vendor\gstack"
if (Test-Path $gstackDir) {
    Log "5c. Setting vendored gstack skills in native client destinations..."
    $gstackSkillDirs = Get-ChildItem $gstackDir -Directory | Where-Object {
        Test-Path (Join-Path $_.FullName "SKILL.md")
    }
    foreach ($cliDir in $cliDirs) {
        if (-not (Test-Path $cliDir)) {
            New-Item -ItemType Directory -Path $cliDir -Force | Out-Null
        }
        foreach ($skillDir in $gstackSkillDirs) {
            if (Test-ClaudeSkillOff $cliDir $skillDir.Name) { continue }
            $linkPath = Join-Path $cliDir $skillDir.Name
            if ((-not (Test-Path $linkPath)) -or (Preserve-OrReplace $linkPath)) {
                New-DirLink -LinkPath $linkPath -TargetPath $skillDir.FullName
            }
        }
    }
    Ok "Vendored gstack skills propagated ($($gstackSkillDirs.Count) skills in source)"
}
else {
    Log "5c. vendor/gstack/ absent, skipping"
}
Write-Host ""

# ─── 5d. Global commands (source of truth: ai-config/commands) ───
# Mirrors the skills flow (step 5) for slash-command-style combos (/action,
# /full, /gen-html, ...) that don't fit the Agent Skills model as a distinct
# artifact everywhere: Claude Code/Codex/Antigravity/Hermes already get these
# via ai-config/skills/{action,full,gen-html} (step 5 above — Skills ARE
# commands there). This step covers the two client types that need a
# separate, differently-formatted command file: VS Code Copilot Chat's global
# prompts folder (*.prompt.md, same Markdown+frontmatter source verbatim) and
# Gemini CLI's custom commands (TOML only, per
# https://google-gemini.github.io/gemini-cli/docs/cli/custom-commands.html —
# confirmed 2026-07-30, no SKILL.md-based custom-command support documented).
Log "5d. Distributing global commands (VS Code prompts + Gemini TOML)..."
$commandsDir = Join-Path $AIOSRoot "ai-config\commands"
$commandFiles = Get-ChildItem $commandsDir -Filter "*.md" -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne "README.md" }
if ($commandFiles) {
    # VS Code Copilot Chat: global prompts folder, verbatim copy as *.prompt.md
    $vscodePrompts = Join-Path $env:APPDATA "Code\User\prompts"
    New-Item -ItemType Directory -Path $vscodePrompts -Force | Out-Null
    foreach ($cmd in $commandFiles) {
        Copy-Item $cmd.FullName (Join-Path $vscodePrompts ($cmd.BaseName + ".prompt.md")) -Force
    }
    Ok "  VS Code prompts: $($commandFiles.Count) command(s) -> $vscodePrompts"

    # Gemini CLI: TOML custom commands, generated from the same Markdown source
    $geminiCommands = Join-Path $HomeDir ".gemini\commands"
    New-Item -ItemType Directory -Path $geminiCommands -Force | Out-Null
    foreach ($cmd in $commandFiles) {
        $raw = Get-Content $cmd.FullName -Raw
        $frontmatter = ""
        $body = $raw
        if ($raw -match '(?s)^---\r?\n(.*?)\r?\n---\r?\n(.*)$') {
            $frontmatter = $Matches[1]
            $body = $Matches[2].Trim()
        }
        $desc = ""
        if ($frontmatter -match 'description:\s*(.+)') { $desc = $Matches[1].Trim() }
        $descEscaped = $desc -replace '"', '\"'
        $tomlLines = @()
        $tomlLines += "description = `"$descEscaped`""
        $tomlLines += 'prompt = """'
        $tomlLines += $body
        $tomlLines += '"""'
        Set-Content -Path (Join-Path $geminiCommands ($cmd.BaseName + ".toml")) -Value ($tomlLines -join "`n") -Encoding utf8
    }
    Ok "  Gemini TOML commands: $($commandFiles.Count) command(s) -> $geminiCommands"
}
else {
    Warn "  ai-config/commands/ empty or missing, skipping"
}
Write-Host ""

# ─── 5b. Rendered instruction adapters ───
Log "5b. Rendering path-neutral instruction adapters..."
if (-not (Test-Path $AdapterTemplate)) { throw "Adapter template missing: $AdapterTemplate" }
$adapterDir = Join-Path $HomeDir ".ai-os\adapters"
New-Item -ItemType Directory -Path $adapterDir -Force | Out-Null
$bridge = Join-Path $adapterDir "global-bridge.md"
(Get-Content $AdapterTemplate -Raw).Replace("{{AI_OS_ROOT}}", $AIOSRoot) | Set-Content -Path $bridge -NoNewline
# Personal addendum (chat language, tone, trigger phrases): context/personal/me/bridge.md is git-ignored.
$bridgeAddendum = Join-Path $AIOSRoot "context\personal\me\bridge.md"
if (Test-Path $bridgeAddendum) { Add-Content -Path $bridge -Value ("`n`n" + (Get-Content $bridgeAddendum -Raw)) -NoNewline }
$adapters = (& yq -o=json '.platforms.windows.adapters' $Manifest | ConvertFrom-Json)
foreach ($adapter in $adapters) {
    $target = Join-Path $HomeDir $adapter.path
    New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
    if (Preserve-OrReplace $target) {
        New-FileLink -LinkPath $target -TargetPath $bridge
    }
}
Ok "Required instruction adapters rendered from manifest"
Write-Host ""

# ─── 5e. VS Code (GitHub Copilot Chat) ───
# Mirrors setup/install-mac.sh's VS Code wiring step. Copilot Chat already
# discovers ~/.agents/skills on this box by whatever mechanism backs its
# custom chat mode, so no skill-symlink step is needed here. It only needs
# the bridge block, appended (idempotent) to its global custom-instructions
# file — the `applyTo: '**'` frontmatter makes it load on every request in
# every workspace, same role as CLAUDE.md/AGENTS.md/GEMINI.md for the other
# CLIs. The file lives under a per-account subfolder we can't predict, so
# glob for it; best-effort, never fails the install if VS Code / Copilot
# Chat isn't set up on this box.
# WIRE_VSCODE defaults to on (this is the whole point of a post-install
# step: every enabled IDE/CLI gets the same bridge automatically, with no
# extra flags). Set $env:WIRE_VSCODE = "0" to opt out.
Log "5e. Wiring VS Code (GitHub Copilot Chat) global instructions..."
$vscodeGlobs = @(
    (Join-Path $HomeDir "AppData\Roaming\Code\User\globalStorage\github.copilot-chat\github"),
    (Join-Path $HomeDir "AppData\Roaming\Code - Insiders\User\globalStorage\github.copilot-chat\github")
)
$vscodeBridgeBlock = @"

<!-- AI-OS BRIDGE -- managed by $AIOSRoot; remove this block to unlink -->
- AI-OS (operating context): single source of truth is ``$AIOSRoot``. For non-trivial work, read ``context/personal/me/profile.md`` and ``context/personal/me/preferences.md`` (if present) and ``CLAUDE.md`` from that repo before proceeding.
- Method: Spec -> Verifier -> Environment (Karpathy loop). Use the ``using-superpowers`` skill as the router for EVERY task, even simple ones -- check whether a skill applies before responding, not just for domain-specific work.
- Chat language and tone: see ``context/personal/me/preferences.md``. Code, commits, docs, comments, and logs stay in English always.
- Verify before claiming something is done: run the actual checks (tests/build/typecheck/browser) and report concrete evidence, never "looks fine" without proof.
- Confirm before irreversible or outward-facing actions (force-push, prod changes, sending messages, spending money) unless already explicitly authorized.
- Durable, cross-session facts go in this environment's own memory tool (``/memories/``); sync notable, cross-CLI-relevant facts back into ``context/personal/`` in the ai-os repo so Claude Code/Hermes/Codex/Gemini benefit too.
<!-- /AI-OS BRIDGE -->
"@
$vscodeWired = 0
foreach ($ghDir in $vscodeGlobs) {
    if (-not (Test-Path $ghDir)) { continue }
    Get-ChildItem $ghDir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $instrFile = Join-Path $_.FullName "instructions\default.instructions.md"
        if (-not (Test-Path $instrFile)) { return }
        if ($env:WIRE_VSCODE -ne "0") {
            $existing = Get-Content $instrFile -Raw -ErrorAction SilentlyContinue
            if ($existing -notmatch "AI-OS BRIDGE") {
                Add-Content -Path $instrFile -Value $vscodeBridgeBlock -NoNewline
            }
        }
        $script:vscodeWired++
    }
}
if ($vscodeWired -gt 0) {
    Ok "VS Code Copilot Chat instructions wired ($vscodeWired file(s))"
}
else {
    Warn "VS Code Copilot Chat adapter skipped (VS Code / Copilot Chat not found on this box)"
}
Write-Host ""

# ─── 6. Superpowers skills (REQUIRED) ───
Log "6. Verifying superpowers skills (REQUIRED)..."
$superpowersSkills = @(& yq -r '.required_skills[]' $Manifest)
$expected = $superpowersSkills.Count
$actual = 0
foreach ($skill in $superpowersSkills) {
    if (Test-Path "$HomeDir\.claude\skills\$skill") {
        $actual++
    }
}
if ($actual -ne $expected) {
    foreach ($skill in $superpowersSkills) {
        $source = Join-Path $AIOSRoot "ai-config\skills\$skill"
        if (-not (Test-Path $source)) { throw "Required skill missing from source: $skill" }
        foreach ($cliDir in $cliDirs) {
            $linkPath = Join-Path $cliDir $skill
            if (-not (Test-Path $linkPath)) { New-DirLink -LinkPath $linkPath -TargetPath $source }
        }
    }
    Ok "Required skills linked from local source ($expected/$expected)"
}
else {
    Ok "Superpowers OK ($actual/$expected)"
}
Write-Host ""

# ─── 6b. ui-indexador (optional: $env:UI_INDEXER = "1", or an existing clone) ───
# Mirrors setup/install-mac.sh step 8b. The shadcn registry index behind aios-ui-design / -improve / -review, as its
# own app and repo. It runs before step 7 so the MCP generators find its service answering: ai-config/mcp/
# ui-indexador.yaml has `requires_url`, so machines without it never get a broken MCP entry. memory\windows\
# ai-os-tasks.ps1 owns the service (ui-start, at logon) and the daily refresh; both look for this exact folder.
$UiDir = Join-Path $HomeDir ".ai-os\apps\ui-indexador"
$UiTasks = Join-Path (Join-Path $AIOSRoot "memory\windows") "ai-os-tasks.ps1"  # same file the memory step registers below
if ($env:UI_INDEXER -eq "1" -or (Test-Path (Join-Path $UiDir ".git"))) {
    Log "6b. ui-indexador ($UiDir)..."
    $uiOk = $true
    if (Test-Path (Join-Path $UiDir ".git")) {
        git -C $UiDir pull --ff-only --quiet 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok "  updated" } else { Warn "  git pull failed - keeping the current checkout" }
    }
    else {
        New-Item -ItemType Directory -Path (Split-Path $UiDir) -Force | Out-Null
        git clone --quiet https://github.com/eddremonts86/ui-indexador $UiDir 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok "  cloned" } else { Warn "  clone failed - skipping ui-indexador"; $uiOk = $false }
    }
    $uiPython = Get-Command python -ErrorAction SilentlyContinue
    if ($uiOk -and -not $uiPython) { Warn "  python not found - skipping ui-indexador"; $uiOk = $false }
    if ($uiOk) {
        $uiVenvPy = Join-Path $UiDir ".venv\Scripts\python.exe"
        if (-not (Test-Path $uiVenvPy)) { & $uiPython.Source -m venv (Join-Path $UiDir ".venv") 2>&1 | Out-Null }
        & $uiVenvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $UiDir "requirements.txt") 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { Ok "  Python environment ready" } else { Warn "  pip install failed - see $UiDir\requirements.txt"; $uiOk = $false }
    }
    if ($uiOk) {
        # The services and the daily refresh are per-user scheduled tasks; `run ui-start` brings them up now.
        try {
            & $UiTasks install | Out-Null
            & $UiTasks run ui-start | Out-Null
            $uiUp = $false
            foreach ($i in 1..15) {
                try { Invoke-RestMethod -Uri "http://127.0.0.1:3040/health" -TimeoutSec 2 | Out-Null; $uiUp = $true; break } catch { Start-Sleep -Seconds 1 }
            }
            if ($uiUp) { Ok "  services up (API :3040, MCP :3041/mcp, refresh daily 11:30)" } else { Warn "  service did not answer on :3040 - see $HomeDir\.ai-os\logs\ui-indexador-3040.err.log" }
        }
        catch { Warn "  scheduled tasks not registered ($_); run: pwsh $UiTasks install" }
        # The first build needs the GitHub API (stars rank the registries), so it needs `gh auth login`. ~15 min,
        # in the background; embeddings use the Ollama of the memory stack (step 7b) and are filled in by the refresh.
        if (-not (Test-Path (Join-Path $UiDir "data\catalog.json"))) {
            $uiGh = Get-Command gh -ErrorAction SilentlyContinue
            if ($uiGh) { & $uiGh.Source auth status 2>&1 | Out-Null }
            if ($uiGh -and $LASTEXITCODE -eq 0) {
                Start-Process pwsh -WindowStyle Hidden -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $UiTasks, "run", "ui-refresh") | Out-Null
                Ok "  first index build started in the background (~15 min, logs in $HomeDir\.ai-os\logs)"
            }
            else {
                Warn "  no index yet and gh is not logged in: run 'gh auth login', then: pwsh $UiTasks run ui-refresh"
            }
        }
    }
}
else {
    Log "6b. ui-indexador not installed (opt in with `$env:UI_INDEXER = '1'); the aios-ui-* skills fall back to npx shadcn search"
}
Write-Host ""

# ─── 7. MCP servers (regenerate ~/.hermes/config.yaml) ───
if (-not $env:SKIP_MCP) {
    Log "7. Configuring MCP servers from ai-config/mcp/*.yaml..."

    # generate-mcp-config.py needs PyYAML; sync-ide-mcp-servers.py (step 7c)
    # additionally needs tomlkit for Codex's config.toml. Neither ships with a
    # base Python install, and install-windows.ps1 has no separate "Python
    # packages" step (unlike install-mac.sh's uv venv) -- ensure both here,
    # once, against whichever interpreter we find, quietly (no-op if already
    # present).
    $pythonCmd = (Get-Command python -ErrorAction SilentlyContinue) ?? (Get-Command python3 -ErrorAction SilentlyContinue) ?? (Get-Command py -ErrorAction SilentlyContinue)
    if ($pythonCmd) {
        & $pythonCmd.Source -m pip install --quiet --disable-pip-version-check pyyaml tomlkit 2>&1 | Out-Null
    }

    if (-not (Test-Path "$HomeDir\.hermes")) {
        New-Item -ItemType Directory -Path "$HomeDir\.hermes" -Force | Out-Null
    }

    if (Test-Path "$HomeDir\.hermes\config.yaml") {
        Move-Item "$HomeDir\.hermes\config.yaml" "$HomeDir\.hermes\config.yaml.pre-aios.bak" -Force
    }

    # Generate config.yaml with Python (works on Windows)
    if ($pythonCmd) {
        # 3rd arg registers ~/.agents/skills under skills.external_dirs so Hermes
        # reads it natively instead of a symlinked copy under
        # ~/.hermes/skills/imported/ (P1-2; confirmed against
        # https://hermes-agent.nousresearch.com/docs/user-guide/features/skills).
        $pythonArgs = @(
            ($AIOSRoot + "\setup\generate-mcp-config.py"),
            ($AIOSRoot + "\ai-config\mcp"),
            ($HomeDir + "\.hermes\config.yaml"),
            ($HomeDir + "\.agents\skills")
        )
        & $pythonCmd.Source @pythonArgs
        if ($LASTEXITCODE -eq 0) {
            Ok "MCP servers + skills.external_dirs configured (Python: $($pythonCmd.Source))"
        }
        else {
            Warn "generate-mcp-config.py exited with code $LASTEXITCODE; check ~/.hermes/config.yaml manually"
        }
    }
    else {
        Warn "Python not found. MCP servers not configured automatically. Edit ~/.hermes/config.yaml manually."
    }
}
Write-Host ""

# \u2500\u2500\u2500 7a2. Clean up the superseded Hermes symlink tree (P1-2) \u2500\u2500\u2500
# Hermes now reads ~/.agents/skills via skills.external_dirs instead of getting
# a symlinked copy under ~/.hermes/skills/imported/. Remove that old tree, but
# only if AI-OS made it (every entry is still a symlink/reparse point into
# ai-config/skills) \u2014 never touch real user content.
$oldHermesImported = "$HomeDir\.hermes\skills\imported"
if (Test-Path $oldHermesImported) {
    $safeToRemove = $true
    Get-ChildItem $oldHermesImported -Force -ErrorAction SilentlyContinue | ForEach-Object {
        if (-not $_.Attributes.HasFlag([System.IO.FileAttributes]::ReparsePoint)) {
            $safeToRemove = $false
        }
    }
    if ($safeToRemove) {
        Remove-Item $oldHermesImported -Recurse -Force
        Ok "Removed superseded ~/.hermes/skills/imported/ (Hermes now reads ~/.agents/skills directly)"
    }
    else {
        Warn "~/.hermes/skills/imported/ contains non-AI-OS content; leaving it in place (Hermes also reads ~/.agents/skills now, so skills may appear twice)"
    }
}
Write-Host ""

# ─── 7g. Cross-CLI agents (ai-config/agents + context/personal/agents → each CLI's own format) ───
# Needs PyYAML; step 7 installs it only when MCP setup runs, so make sure here too (no-op if present).
$agentsPy = (Get-Command python -ErrorAction SilentlyContinue) ?? (Get-Command python3 -ErrorAction SilentlyContinue) ?? (Get-Command py -ErrorAction SilentlyContinue)
if ($agentsPy) {
    & $agentsPy.Source -m pip install --quiet --disable-pip-version-check pyyaml 2>&1 | Out-Null
    & $agentsPy.Source (Join-Path $AIOSRoot "setup\render-agents.py") --home $HomeDir
    if ($LASTEXITCODE -eq 0) { Ok "7g. Agents distributed (edit ai-config\agents, then re-run this step)" }
    else { Warn "7g. render-agents.py exited with code $LASTEXITCODE; agents not distributed" }
}
else { Warn "7g. Python not found; agents not distributed" }
Write-Host ""

# ─── 7c. IDE/CLI MCP servers (VS Code, Codex, Claude Code, Gemini) ───
# generate-mcp-config.py above only wires Hermes (~/.hermes/config.yaml).
# Every other AI client reads its OWN MCP config format/location -- without
# this step, tools like grepai/codebase-memory-mcp only ever get consulted by
# Hermes, never by whatever the user is actually chatting in day to day (VS
# Code Copilot Chat, Claude Code, Codex, Gemini CLI). Merge-preserving: only
# ADDS a server whose name doesn't already exist in that client's config --
# never overwrites (confirmed real case: this machine's own VS Code
# "filesystem" server already pointed at different directories than AI-OS's).
# Skips a target entirely if that client isn't installed (its config dir
# doesn't exist) rather than speculatively creating one.
if (-not $env:SKIP_MCP) {
    Log "7c. Wiring MCP servers into installed IDEs/CLIs..."
    $pythonCmd = (Get-Command python -ErrorAction SilentlyContinue) ?? (Get-Command python3 -ErrorAction SilentlyContinue) ?? (Get-Command py -ErrorAction SilentlyContinue)
    if ($pythonCmd) {
        $syncArgs = @(($AIOSRoot + "\setup\sync-ide-mcp-servers.py"), ($AIOSRoot + "\ai-config\mcp"))
        $vscodeMcp = Join-Path $env:APPDATA "Code\User\mcp.json"
        $vscodeInsidersMcp = Join-Path $env:APPDATA "Code - Insiders\User\mcp.json"
        if (Test-Path (Split-Path -Parent $vscodeMcp)) { $syncArgs += @("--vscode", $vscodeMcp) }
        if (Test-Path (Split-Path -Parent $vscodeInsidersMcp)) { $syncArgs += @("--vscode-insiders", $vscodeInsidersMcp) }
        if (Test-Path "$HomeDir\.codex") { $syncArgs += @("--codex", "$HomeDir\.codex\config.toml") }
        if (Test-Path "$HomeDir\.claude.json") { $syncArgs += @("--claude", "$HomeDir\.claude.json") }
        if (Test-Path "$HomeDir\.gemini") { $syncArgs += @("--gemini", "$HomeDir\.gemini\settings.json") }
        if ($syncArgs.Count -gt 2) {
            & $pythonCmd.Source @syncArgs
            if ($LASTEXITCODE -ne 0) {
                Warn "sync-ide-mcp-servers.py exited with code $LASTEXITCODE; check the IDE/CLI configs manually"
            }
        }
        else {
            Log "  No known IDE/CLI config directories found -- nothing to wire"
        }
    }
    else {
        Warn "Python not found. IDE/CLI MCP servers not configured automatically."
    }
}
else {
    Log "7c. SKIP_MCP=1, skipping IDE/CLI MCP server sync"
}
Write-Host ""

# ─── 7b. Memory stack (FalkorDB + Ollama + code indexers, cross-platform parity with Mac) ───
# Pinned versions are kept in sync with setup/install-mac.sh (P1-4): bump both
# together, deliberately, not via @latest.
if ($env:SKIP_MEMORY -ne "1") {
    Log "7b. Setting up AI-OS memory stack (FalkorDB, Ollama, code indexers)..."

    # 7b.1 — Ollama: Docker by default on Windows. `choco install ollama`
    # needs admin rights and was unreliable without them (P1 remediation);
    # Docker Desktop is already required for FalkorDB below, so this reuses
    # the same daemon with no extra elevation step. Set $env:OLLAMA_NATIVE =
    # "1" to prefer a native install instead (e.g. for direct GPU passthrough
    # without the WSL2 container layer). The actual container start happens
    # together with FalkorDB in 7b.2 (same docker-compose.yml, opt-in
    # "ollama-docker" profile) so both come up/down as one unit.
    $useDockerOllama = $false
    if ($env:OLLAMA_NATIVE -eq "1" -and (Get-Command ollama -ErrorAction SilentlyContinue)) {
        $ollamaRunning = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
        if (-not $ollamaRunning) {
            $env:OLLAMA_HOST = "127.0.0.1:11500"
            Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden -RedirectStandardOutput "$HomeDir\.ollama.log" -RedirectStandardError "$HomeDir\.ollama.log"
            Start-Sleep -Seconds 3
            Ok "  Ollama (native) launched on 127.0.0.1:11500 (background, logs: ~/.ollama.log)"
        }
        else {
            Ok "  Ollama (native) already running"
        }
        $env:OLLAMA_HOST = "127.0.0.1:11500"
        try {
            & ollama pull nomic-embed-text 2>&1 | Select-Object -Last 3
            if ($LASTEXITCODE -ne 0) { throw "ollama pull exited with code $LASTEXITCODE" }
            Ok "  nomic-embed-text ready"
        }
        catch {
            Warn "  ollama pull failed (will retry on first use)"
        }
    }
    elseif (Get-Command docker -ErrorAction SilentlyContinue) {
        $useDockerOllama = $true
        Log "  Ollama will run in Docker (127.0.0.1:11500) -- set `$env:OLLAMA_NATIVE = '1' to use a native install instead"
    }
    else {
        Warn "  Neither native ollama nor Docker available -- embedding features disabled"
    }

    # 7b.2 — FalkorDB graph DB (+ Ollama container if chosen in 7b.1)
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        # The compose file was unified into memory\docker-compose.yml; memory\falkordb only holds
        # its bind-mount data, so composing from there started nothing on Windows. Name the
        # services: a bare `up` would also pull ai-os/graphiti-mcp, a locally built image
        # (see the graphiti-mcp comment in the compose file), and abort the whole start.
        Push-Location "$AIOSRoot\memory"
        try {
            foreach ($d in "falkordb\data", "falkordb\ollama-data") {
                if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
            }
            $composeArgs = @("up", "-d", "falkordb")
            if ($useDockerOllama) { $composeArgs = @("--profile", "ollama-docker") + $composeArgs + @("ollama") }
            docker compose @composeArgs 2>&1 | Select-Object -Last 5
            if ($LASTEXITCODE -ne 0) { throw "docker compose up exited with code $LASTEXITCODE" }
            Ok "  FalkorDB launched: redis://localhost:6390 + Web UI http://localhost:3300 (image: falkordb/falkordb:v4.18.11, pinned)"
            if ($useDockerOllama) {
                Ok "  Ollama container launched: http://localhost:11500 (image: ollama/ollama:0.6.8, pinned)"
                try {
                    docker exec ia-os-ollama ollama pull nomic-embed-text 2>&1 | Select-Object -Last 3
                    if ($LASTEXITCODE -ne 0) { throw "pull failed" }
                    Ok "  nomic-embed-text ready (in container)"
                }
                catch {
                    Warn "  nomic-embed-text pull failed (will retry on first use): docker exec ia-os-ollama ollama pull nomic-embed-text"
                }
            }
        }
        catch {
            Warn "  docker compose up failed (run manually: cd $AIOSRoot\memory; docker compose up -d falkordb)"
        }
        finally {
            Pop-Location
        }
    }
    else {
        Warn "  docker not installed/running (FalkorDB disabled; choco install docker-desktop)"
    }

    # 7b.3 — Static binary download (codebase-memory-mcp), sha256-verified against
    # the checksums.txt published for the SAME pinned release tag (P1-4).
    $localBin = "$HomeDir\.local\bin"
    New-Item -ItemType Directory -Path $localBin -Force | Out-Null
    $cbmVersion = "v0.12.1"  # pinned: last release with assets — bump deliberately, keep in sync with install-mac.sh
    $cbmAsset = "codebase-memory-mcp-windows-amd64.zip"
    $cbmUrl = "https://github.com/deusdata/codebase-memory-mcp/releases/download/$cbmVersion/$cbmAsset"
    $cbmSumsUrl = "https://github.com/deusdata/codebase-memory-mcp/releases/download/$cbmVersion/checksums.txt"
    $cbmExe = "$localBin\codebase-memory-mcp.exe"
    if (-not (Test-Path $cbmExe)) {
        $tmpZip = New-TemporaryFile
        $tmpSums = New-TemporaryFile
        try {
            Invoke-WebRequest -Uri $cbmUrl -OutFile $tmpZip -UseBasicParsing
            Invoke-WebRequest -Uri $cbmSumsUrl -OutFile $tmpSums -UseBasicParsing
            $expectedLine = (Get-Content $tmpSums | Where-Object { $_ -match [regex]::Escape($cbmAsset) })
            $expectedSum = ($expectedLine -split '\s+')[0]
            $actualSum = (Get-FileHash -Path $tmpZip -Algorithm SHA256).Hash.ToLower()
            if ($expectedSum -and ($expectedSum -eq $actualSum)) {
                Expand-Archive -Path $tmpZip -DestinationPath $localBin -Force
                Ok "  codebase-memory-mcp binary installed at ~/.local/bin/ (from $cbmAsset, sha256 verified)"
            }
            else {
                Err "  codebase-memory-mcp checksum verification failed for $cbmAsset — refusing to install (expected $expectedSum, got $actualSum)"
            }
        }
        catch {
            Warn "  codebase-memory-mcp download failed: $_"
            Warn "  install manually from https://github.com/deusdata/codebase-memory-mcp/releases"
        }
        finally {
            Remove-Item $tmpZip, $tmpSums -ErrorAction SilentlyContinue
        }
    }
    else {
        Ok "  codebase-memory-mcp already installed"
    }

    # 7b.4 — grepai built from a shallow clone of a pinned tag (not @latest — P1-4, kept in
    # sync with install-mac.sh). `go install pkg@version` is rejected because upstream's
    # go.mod carries `exclude` directives, which Go only honours in the main module.
    $grepaiVersion = "v1.2.0"
    if (Get-Command go -ErrorAction SilentlyContinue) {
        $grepaiSrc = Join-Path ([System.IO.Path]::GetTempPath()) "grepai-src-$([guid]::NewGuid())"
        try {
            & git clone --quiet --depth 1 --branch $grepaiVersion https://github.com/yoanbernabeu/grepai.git $grepaiSrc 2>&1 | Select-Object -Last 2
            if ($LASTEXITCODE -ne 0) { throw "git clone exited with code $LASTEXITCODE" }
            $goBinGrepai = "$HomeDir\go\bin\grepai.exe"
            New-Item -ItemType Directory -Force -Path (Split-Path $goBinGrepai) | Out-Null
            Push-Location $grepaiSrc
            try {
                & go build -ldflags "-s -w -X main.version=$($grepaiVersion.TrimStart('v'))" -o $goBinGrepai ./cmd/grepai 2>&1 | Select-Object -Last 2
                if ($LASTEXITCODE -ne 0) { throw "go build exited with code $LASTEXITCODE" }
            }
            finally { Pop-Location }
            Copy-Item $goBinGrepai "$localBin\grepai.exe" -Force
            Ok "  grepai $grepaiVersion built from source"
        }
        catch {
            Warn "  grepai build failed (re-run install-windows.ps1 to retry): $_"
        }
        finally {
            Remove-Item -Recurse -Force $grepaiSrc -ErrorAction SilentlyContinue
        }
    }
    else {
        Warn "  go not installed (grepai skipped; install: choco install golang)"
    }

    # 7b.5 — Scheduled jobs (reindex every 4 h, daily backup, twice-weekly maintenance, ui-indexador where installed): the Windows
    # stand-in for memory/launchd/. Per-user tasks, no admin; logs in ~/.ai-os/logs with a final "exit=N".
    try {
        & (Join-Path $AIOSRoot "memory\windows\ai-os-tasks.ps1") install | ForEach-Object { Ok "  $_" }
    }
    catch {
        Warn "  scheduled tasks not registered ($_); run memory\windows\ai-os-tasks.ps1"
    }
}
else {
    Log "7b. SKIP_MEMORY=1, skipping memory stack"
    # `ai-os maintain` also covers skills, packages and security, so it is scheduled without the memory stack too.
    try { & (Join-Path $AIOSRoot "memory\windows\ai-os-tasks.ps1") install -Only maintain | ForEach-Object { Ok "  $_" } }
    catch { Warn "  maintenance not scheduled ($_)" }
}
Write-Host ""

# ─── 7d. Ponytail — lazy senior dev ruleset (portable: mac/linux/win) ───
# Mirrors setup/install-mac.sh section 9c. DietrichGebert/ponytail v4.9.0 (MIT).
# Default `full` (env-override via $env:PONYTAIL_DEFAULT_MODE). Idempotent, never
# aborts the whole install — worst case is AGENTS.md fallback (which most hosts
# already read). keep in sync with install-mac.sh PONYTAIL_VERSION.
if (-not $env:SKIP_PONYTAIL) {
    $ponytailVersion = if ($env:PONYTAIL_VERSION) { $env:PONYTAIL_VERSION } else { "4.9.0" }
    $ponytailDefault = if ($env:PONYTAIL_DEFAULT_MODE) { $env:PONYTAIL_DEFAULT_MODE } else { "full" }
    Log "7d. Ponytail $ponytailVersion (default: $ponytailDefault) — DietrichGebert/ponytail..."

    # 7d.1 — per-machine config (%APPDATA%\ponytail\config.json on win, ~/.config/... on git-bash)
    $ponytailCfgDir = Join-Path $HomeDir ".config\ponytail"
    if ($env:APPDATA) { $ponytailCfgDir = Join-Path $env:APPDATA "ponytail" }
    $ponytailCfg = Join-Path $ponytailCfgDir "config.json"
    if (-not (Test-Path $ponytailCfgDir)) { New-Item -ItemType Directory -Path $ponytailCfgDir -Force | Out-Null }
    if (-not (Test-Path $ponytailCfg)) {
        @{ defaultMode = $ponytailDefault } | ConvertTo-Json | Set-Content -Path $ponytailCfg -Encoding utf8
        Ok "  ponytail config: $ponytailCfg (defaultMode=$ponytailDefault)"
    } else {
        try {
            $cfg = Get-Content $ponytailCfg -Raw | ConvertFrom-Json
            if (-not $cfg.PSObject.Properties['defaultMode']) {
                $cfg | Add-Member -NotePropertyName defaultMode -NotePropertyValue $ponytailDefault -Force
                $cfg | ConvertTo-Json | Set-Content -Path $ponytailCfg -Encoding utf8
                Ok "  ponytail config: merged defaultMode=$ponytailDefault into $ponytailCfg"
            } else { Ok "  ponytail config already present: $ponytailCfg" }
        } catch { Warn "  ponytail config exists at $ponytailCfg but is not valid JSON — fix manually" }
    }
    $env:PONYTAIL_DEFAULT_MODE = $ponytailDefault

    # 7d.2 — ponytail source cache (git clone --depth 1 --branch vX.Y.Z)
    $ponytailVendor = Join-Path $AIOSRoot "vendor\ponytail"
    $ponytailCache = Join-Path $HomeDir ".cache\ai-os\ponytail"
    $ponytailSrc = $null
    if ((Test-Path (Join-Path $ponytailVendor ".git")) -and (Test-Path (Join-Path $ponytailVendor "AGENTS.md"))) {
        $ponytailSrc = $ponytailVendor; Ok "  ponytail source: vendored $ponytailSrc"
    } else {
        if (Test-Path (Join-Path $ponytailCache ".git")) {
            try { Push-Location $ponytailCache; & git fetch --tags --quiet 2>$null; & git checkout -q "v$ponytailVersion" 2>$null; Pop-Location } catch {} finally { if ((Get-Location).Path -eq $ponytailCache) { Pop-Location } }
        } elseif (Get-Command git -ErrorAction SilentlyContinue) {
            New-Item -ItemType Directory -Path (Split-Path -Parent $ponytailCache) -Force | Out-Null
            try { & git clone --depth 1 --branch "v$ponytailVersion" https://github.com/DietrichGebert/ponytail.git $ponytailCache 2>$null; Ok "  ponytail cache cloned: $ponytailCache @ v$ponytailVersion" } catch { Warn "  ponytail clone failed (offline?) — fallback to AGENTS.md-less mode" }
        }
        if (Test-Path (Join-Path $ponytailCache "AGENTS.md")) { $ponytailSrc = $ponytailCache; Ok "  ponytail source: cache $ponytailSrc" }
    }

    # 7d.3 — host plugins (best-effort)
    if (Get-Command claude -ErrorAction SilentlyContinue) {
        try { if (& claude plugin list 2>$null | Select-String "ponytail") { Ok "  Claude Code: ponytail plugin already installed" } else { & claude plugin marketplace add DietrichGebert/ponytail 2>$null | Out-Null; & claude plugin add "ponytail@ponytail" 2>$null; Ok "  Claude Code: ponytail plugin installed (run /hooks and trust)" } } catch { Warn "  Claude Code: ponytail plugin add failed — AGENTS.md fallback will still apply" }
    } else { Log "  Claude Code not detected — skipping claude plugin" }
    if (Get-Command codex -ErrorAction SilentlyContinue) {
        try { if (& codex plugin list 2>$null | Select-String "ponytail") { Ok "  Codex: ponytail plugin already installed" } else { & codex plugin marketplace add DietrichGebert/ponytail 2>$null | Out-Null; & codex plugin add "ponytail@ponytail" 2>$null; Ok "  Codex: ponytail plugin installed" } } catch { Warn "  Codex: ponytail plugin add failed — AGENTS.md fallback still applies" }
    }
    if (Get-Command hermes -ErrorAction SilentlyContinue) {
        try { if (& hermes plugins list 2>$null | Select-String -Pattern "ponytail" -CaseSensitive:$false) { Ok "  Hermes: ponytail plugin already installed" } else { & hermes plugins install DietrichGebert/ponytail --enable 2>$null | Out-Null; Ok "  Hermes: ponytail plugin installed (restart Hermes)" } } catch { Warn "  Hermes: ponytail plugin install failed — AGENTS fallback still applies" }
    }
    if (Get-Command gemini -ErrorAction SilentlyContinue) {
        try { if (-not (& gemini extensions list 2>$null | Select-String "ponytail")) { & gemini extensions install https://github.com/DietrichGebert/ponytail 2>$null | Out-Null; Ok "  Gemini: ponytail extension installed" } else { Ok "  Gemini: ponytail extension already installed" } } catch { Warn "  Gemini: ponytail install failed" }
    }

    # 7d.4 — AGENTS.md fallback (append guarded block to each host's AGENTS.md)
    if ($ponytailSrc -and (Test-Path (Join-Path $ponytailSrc "AGENTS.md"))) {
        $marker = "PONYTAIL (DietrichGebert/ponytail v$ponytailVersion)"
        $agentsContent = Get-Content (Join-Path $ponytailSrc "AGENTS.md") -Raw
        foreach ($rel in @(".agents\AGENTS.md", ".codex\AGENTS.md", ".config\opencode\AGENTS.md")) {
            $agPath = Join-Path $HomeDir $rel
            if (Test-Path $agPath) {
                $existing = Get-Content $agPath -Raw -ErrorAction SilentlyContinue
                if ($existing -match "PONYTAIL") { Ok "  AGENTS fallback already in $agPath"; continue }
                Add-Content -Path $agPath -Value "`n`n<!-- $marker -->`n$agentsContent`n<!-- /PONYTAIL -->`n" -NoNewline
                Ok "  AGENTS fallback appended to $agPath"
            } else {
                New-Item -ItemType Directory -Path (Split-Path -Parent $agPath) -Force | Out-Null
                Set-Content -Path $agPath -Value $agentsContent -Encoding utf8
                Ok "  AGENTS fallback created: $agPath"
            }
        }
        # CLAUDE.md is really the bridge symlink on win — don't diverge; rely on .agents/AGENTS.md
        Log "  Cursor/Windsurf/Cline/Qoder: copy $ponytailSrc\AGENTS.md to <project>\.cursor\rules\ponytail.md as needed"
    } else { Warn "  ponytail source not available — AGENTS.md fallback skipped (plugins above remain)" }
    Ok "Ponytail $ponytailVersion wiring complete (defaultMode=$ponytailDefault, src=$ponytailSrc)"
} else { Log "7d. SKIP_PONYTAIL=1, skipping ponytail" }
Write-Host ""

# ─── 7e. Strategic-compact hook (Claude Code PreToolUse) ───
# Mirrors setup/install-mac.sh section 9d. The suggester is vendored at
# vendor\ecc\scripts\hooks\suggest-compact.js; setup/wire-compact-hook.mjs does
# the symlink + settings.json merge in one cross-platform implementation, so
# the JSON handling is not written twice (bash/python here, PowerShell there).
if (-not $env:SKIP_COMPACT_HOOK) {
    Log "7e. Strategic-compact hook (Claude Code PreToolUse)..."
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        Warn "  node not installed — skipping (the hook is a node script)"
    }
    else {
        & node (Join-Path $AIOSRoot "setup\wire-compact-hook.mjs")
        if ($LASTEXITCODE -eq 0) { Ok "  strategic-compact hook wired (threshold: `$env:COMPACT_THRESHOLD, default 50)" }
        else { Warn "  strategic-compact hook not wired — see the message above (never blocks the install)" }
    }
}
else { Log "7e. SKIP_COMPACT_HOOK=1, skipping strategic-compact hook" }
Write-Host ""

# ─── 7j. AI-OS hooks: session memory, prompt code hints, PR guard, secret guard ───
# Mirrors setup/install-mac.sh section 9f (setup/wire-memory-hook.py does the
# settings.json merge on both platforms).
if (-not $env:SKIP_MEMORY_HOOK) {
    Log "7j. AI-OS hooks (Claude Code SessionStart + UserPromptSubmit + PR guard + secret guard)..."
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        Warn "  python not installed — skipping (the hooks are python scripts)"
    }
    else {
        & python (Join-Path $AIOSRoot "setup\wire-memory-hook.py")
        if ($LASTEXITCODE -eq 0) { Ok "  AI-OS hooks wired" }
        else { Warn "  AI-OS hooks not wired — see the message above (never blocks the install)" }
    }
}
else { Log "7j. SKIP_MEMORY_HOOK=1, skipping AI-OS hooks" }
Write-Host ""

# ─── 7h. Local OCR (LiteParse `lit` + OCRia-nano-1) ───
# Mirrors the liteparse entry of dev-env/packages/pip-packages.txt, which install-mac.sh step 3 installs into
# ~/.ai-os/venv. This installer has no shared-venv step, so the same pin goes in as a uv tool. Scans and
# screenshots then reach a model as text (rules/always_do.md "Images and scanned PDFs"). Model licence
# (OCRia-nano-1 Model License): free commercial use only under $2M revenue and $2M funding.
if ($env:SKIP_PIP -eq "1" -or $LiteparseExcluded) {
    Log "7h. Local OCR skipped (SKIP_PIP=1 or liteparse in exclude:)"
}
elseif (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Warn "7h. uv not installed; skipping local OCR (lit)"
}
else {
    Log "7h. Local OCR (LiteParse lit + OCRia-nano-1)..."
    # Native stderr must not turn into a terminating error here: offline or a failed pull only warns.
    $prevEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try {
        & uv tool install --quiet $LiteparsePin 2>&1 | Out-Null
        $lit = Join-Path (& uv tool dir --bin 2>$null) "lit.exe"
        if (-not (Test-Path $lit)) { Warn "  uv tool install $LiteparsePin failed; local OCR unavailable" }
        # `pull` re-downloads every time, so only pull when the model is not listed.
        elseif ((& $lit models list 2>$null) -match '^ocria-nano@') { Ok "  OCRia-nano-1 OCR model already present (lit)" }
        else {
            & $lit models pull ocria-nano@1.0.0 -q 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) { Ok "  OCRia-nano-1 OCR model installed (lit); licence: free commercial use only under `$2M revenue and funding" }
            else { Warn "  lit models pull ocria-nano@1.0.0 failed; lit falls back to Tesseract" }
        }
    }
    catch { Warn "  local OCR step failed: $($_.Exception.Message)" }
    finally { $ErrorActionPreference = $prevEap }
}
Write-Host ""

# ─── 7f. Floorplan (optional: $env:FLOORPLAN = "1") ───
# Mirrors setup/install-mac.sh section 9g. haydenschmitty/floorplan: an interactive plain-English map of a
# codebase, drawn by Claude or Codex. Reviewed at $FloorplanSha (no hooks, MCP servers or dependencies;
# local-only server). The plugin is read from a clone checked out at that commit and registered as a folder
# marketplace, so a later upstream change never reaches the machine until the pin moves. Its only outbound
# request is an opt-in waitlist form: ~\.floorplan\settings.json is seeded with "never" so the card does not ask.
if ($env:FLOORPLAN -eq "1") {
    Log "7f. Floorplan $($FloorplanSha.Substring(0, 12)) — haydenschmitty/floorplan..."
    # Native stderr must not turn into a terminating error here: this step never blocks the install.
    $prevEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try {
        $fpDir = Join-Path (Join-Path (Join-Path $HomeDir ".cache") "ai-os") "floorplan"
        $fpOk = $false
        New-Item -ItemType Directory -Path (Split-Path -Parent $fpDir) -Force | Out-Null
        if (-not (Test-Path (Join-Path $fpDir ".git"))) {
            Remove-Item $fpDir -Recurse -Force -ErrorAction SilentlyContinue
            $fpRepo = if ($env:FLOORPLAN_REPO) { $env:FLOORPLAN_REPO } else { "https://github.com/haydenschmitty/floorplan.git" }
            & git clone --quiet $fpRepo $fpDir 2>&1 | Select-Object -Last 2 | ForEach-Object { Log "    $_" }
        }
        if (Test-Path (Join-Path $fpDir ".git")) {
            & git -C $fpDir cat-file -e "$FloorplanSha^{commit}" 2>$null
            if ($LASTEXITCODE -ne 0) { & git -C $fpDir fetch --quiet --tags 2>$null }
            & git -C $fpDir checkout -q $FloorplanSha 2>$null
            if ((& git -C $fpDir rev-parse HEAD 2>$null) -eq $FloorplanSha) {
                Ok "  floorplan source: $fpDir @ $($FloorplanSha.Substring(0, 12))"
                $fpOk = $true
            }
        }
        if (-not $fpOk) { Warn "  floorplan: could not check out $FloorplanSha — skipping (no network, or the pin moved)" }
        else {
            $fpCfgDir = Join-Path $HomeDir ".floorplan"
            New-Item -ItemType Directory -Path $fpCfgDir -Force | Out-Null
            $fpCfg = Join-Path $fpCfgDir "settings.json"
            # BOM-less UTF-8: Windows PowerShell 5.1's Set-Content -Encoding utf8 adds a BOM, which JSON.parse rejects.
            if (-not (Test-Path $fpCfg)) { [IO.File]::WriteAllText($fpCfg, '{"cloud":{"status":"never"}}' + "`n", (New-Object Text.UTF8Encoding($false))) }
            if (Get-Command claude -ErrorAction SilentlyContinue) {
                # The pin holds only if the `floorplan` marketplace is OUR clone: one added earlier from GitHub would
                # install the default branch under the same name. Warn and leave it alone rather than replace it silently.
                # The entry line is "<marker> floorplan" (the marker is a glyph that a legacy console codepage may garble,
                # so it is matched as any non-space token); the path is matched literally, case-insensitively.
                $fpList = (& claude plugin marketplace list 2>$null | Out-String)
                if (($fpList -match '(?m)^\s*\S+\s+floorplan\s*$') -and $fpList.IndexOf($fpDir, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
                    Warn "  Claude Code: a 'floorplan' marketplace from another source exists, so the pin is not enforced — run 'claude plugin marketplace remove floorplan' and re-run"
                } else {
                    & claude plugin marketplace add $fpDir 2>&1 | Out-Null
                    if ((& claude plugin list 2>$null | Out-String) -match "floorplan@floorplan") {
                        & claude plugin update floorplan@floorplan 2>&1 | Out-Null   # picks up a moved pin; best-effort
                        Ok "  Claude Code: floorplan plugin installed (pinned clone)"
                    } else {
                        $fpOut = (& claude plugin install floorplan@floorplan 2>&1 | Out-String)
                        if ($LASTEXITCODE -eq 0) { Ok '  Claude Code: floorplan installed (ask: "Make me a floorplan of this app")' }
                        else { Warn "  Claude Code: floorplan install failed:"; ($fpOut -split "`r?`n" | Where-Object { $_ } | Select-Object -Last 3) | ForEach-Object { Write-Host "      $_" } }
                    }
                }
            } else { Log "  Claude Code not found — skipping its plugin" }
            if (Get-Command codex -ErrorAction SilentlyContinue) {
                # Codex copies the marketplace into its own folder: compare the release fingerprint with the pinned clone's.
                & codex plugin marketplace add $fpDir 2>&1 | Out-Null
                $fpRoot = @(& codex plugin marketplace list 2>$null | ForEach-Object {
                    $cols = $_.ToString().Trim() -split '\s+'
                    if ($cols.Count -ge 2 -and $cols[0] -eq "floorplan") { $cols[1] }
                }) | Select-Object -First 1
                if ($fpRoot -and ((Get-FileHash (Join-Path $fpRoot "CHECKSUMS.txt") -ErrorAction SilentlyContinue).Hash -ne (Get-FileHash (Join-Path $fpDir "CHECKSUMS.txt") -ErrorAction SilentlyContinue).Hash)) {
                    Warn "  Codex: its 'floorplan' marketplace is not the pinned clone, so the pin is not enforced — run 'codex plugin marketplace remove floorplan' and re-run"
                }
                elseif (@(& codex plugin list 2>$null | Where-Object { $_ -match "(?i)floorplan@" -and $_ -match "(?i)installed" }).Count -gt 0) { Ok "  Codex: floorplan plugin installed (pinned clone)" }
                else {
                    $fpOut = (& codex plugin add floorplan@floorplan 2>&1 | Out-String)
                    if ($LASTEXITCODE -eq 0) { Ok '  Codex: floorplan installed (type $floorplan)' }
                    else { Warn "  Codex: floorplan install failed:"; ($fpOut -split "`r?`n" | Where-Object { $_ } | Select-Object -Last 3) | ForEach-Object { Write-Host "      $_" } }
                }
            }
        }
    } catch { Warn "  floorplan: step failed ($($_.Exception.Message)) — never blocks the install" }
    finally { $ErrorActionPreference = $prevEap }
} else { Log "7f. Floorplan not installed (opt in with `$env:FLOORPLAN = '1')" }
Write-Host ""

# ─── 8. Terminal ───
Log "8. Terminal (Windows Terminal or WezTerm)..."
$wtInstalled = (Get-Command wt -ErrorAction SilentlyContinue) -ne $null
$weztermInstalled = (Get-Command wezterm -ErrorAction SilentlyContinue) -ne $null
if ($wtInstalled) {
    Ok "Windows Terminal detected"
}
elseif ($weztermInstalled) {
    Ok "WezTerm detected"
}
else {
    Warn "Neither Windows Terminal nor WezTerm detected. Install one:"
    Log "  choco install microsoft-windows-terminal"
    Log "  Or: choco install wezterm"
}
Write-Host ""

# ─── 9. Final verification ───
if (-not $env:SKIP_VERIFY) {
    Log "9. Final verification..."
    powershell -ExecutionPolicy Bypass -File "$ScriptDir\verify-windows.ps1"
}

Write-Host ""
Log "═══════════════════════════════════════════════════════════"
Ok "AI-OS setup complete!"
Log ""
Log "Next steps:"
Log "  1. Open new PowerShell (or Windows Terminal)"
Log "  2. Try: hermes chat --skills aios-quickstart"
Log "  3. Customize git config: git config --global user.name/email"
Log "  4. Install CaskaydiaCove Nerd Font manually if you haven't"
Log "═══════════════════════════════════════════════════════════"
