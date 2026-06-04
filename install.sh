#!/bin/bash
# DeepSeek Vision Bridge — one-command install
# Usage: bash install.sh
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
HOOK_SCRIPT="$SCRIPT_DIR/hook.py"
MCP_SCRIPT="$SCRIPT_DIR/mcp-server.py"

echo "=== DeepSeek Vision Bridge Installer ==="
echo ""

# 1. Check Python
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 required but not found."
    exit 1
fi
echo "[OK] python3: $(python3 --version)"

# 2. Check hook.py exists
if [ ! -f "$HOOK_SCRIPT" ]; then
    echo "ERROR: $HOOK_SCRIPT not found. Run from the project root."
    exit 1
fi
echo "[OK] hook.py found at $HOOK_SCRIPT"

# 3. Make scripts executable
chmod +x "$HOOK_SCRIPT" "$MCP_SCRIPT"
echo "[OK] Scripts are executable"

# 4. Create vision-keys.json from example
if [ ! -f "$SCRIPT_DIR/vision-keys.json" ]; then
    cp "$SCRIPT_DIR/vision-keys.example.json" "$SCRIPT_DIR/vision-keys.json"
    chmod 600 "$SCRIPT_DIR/vision-keys.json"
    echo "[OK] Created vision-keys.json from example (chmod 600)"
    echo "    >>> EDIT $SCRIPT_DIR/vision-keys.json to add your API keys!"
else
    echo "[OK] vision-keys.json already exists"
fi

# 5. Configure settings.json hook
echo ""
echo "=== Manual Steps (edit these files) ==="
echo ""
echo "1. Add this to ~/.claude/settings.json -> hooks.PreToolUse:"
echo ""
echo '  {'
echo '    "matcher": "Read",'
echo '    "hooks": [{'
echo '      "type": "command",'
echo "      \"command\": \"python3 $HOOK_SCRIPT\","
echo '      "timeout": 40'
echo '    }]'
echo '  }'
echo ""
echo "2. Add this to ~/.claude.json -> mcpServers:"
echo ""
echo '  "ai-vision": {'
echo '    "command": "python3",'
echo "    \"args\": [\"$MCP_SCRIPT\"]"
echo '  }'
echo ""
echo "3. Restart Claude Code to apply."
echo ""
echo "=== Done ==="
