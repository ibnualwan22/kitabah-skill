#!/usr/bin/env bash
# install.sh — Pasang skill kitabah-tarjamah ke direktori global AI Agent (Linux / WSL / macOS)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_SRC="$REPO_ROOT/skills/kitabah-tarjamah"
SKILL_NAME="kitabah-tarjamah"

TARGET="${1:-all}"

install_to() {
    local label="$1"
    local dest_root="$2"
    mkdir -p "$dest_root"
    rm -rf "$dest_root/$SKILL_NAME"
    cp -R "$SKILL_SRC" "$dest_root/$SKILL_NAME"
    chmod +x "$dest_root/$SKILL_NAME/scripts/"*.py 2>/dev/null || true
    echo "[OK] Terpasang untuk $label -> $dest_root/$SKILL_NAME"
}

case "$TARGET" in
    antigravity)
        install_to "Antigravity" "$HOME/.gemini/config/skills"
        ;;
    claude)
        install_to "Claude Code" "$HOME/.claude/skills"
        ;;
    cursor)
        install_to "Cursor" "$HOME/.cursor/skills"
        ;;
    codex)
        install_to "Codex / Agents Standard" "$HOME/.agents/skills"
        ;;
    all)
        install_to "Antigravity" "$HOME/.gemini/config/skills"
        install_to "Claude Code" "$HOME/.claude/skills"
        install_to "Cursor" "$HOME/.cursor/skills"
        install_to "Codex / Agents Standard" "$HOME/.agents/skills"
        ;;
    *)
        echo "Penggunaan: bash scripts/install.sh [antigravity|claude|cursor|codex|all]" >&2
        exit 1
        ;;
esac
