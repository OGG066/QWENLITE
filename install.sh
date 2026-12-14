#!/bin/bash
# QWENLITE install (macOS / Linux): model + agent + port-scan helper.
#   ./install.sh            -> all
#   ./install.sh --no-pull  -> skip model download if already pulled
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
command -v ollama >/dev/null || { echo "!! ollama yok -> https://ollama.com/download"; exit 1; }
curl -s http://localhost:11434/api/version >/dev/null 2>&1 || { (ollama serve &) >/dev/null 2>&1; sleep 3; }

if [ "$1" != "--no-pull" ]; then
  echo ">> model indiriliyor (qwen3:8b, ~5GB)..."
  ollama pull qwen3:8b
fi

echo ">> qwen-lite modeli olusturuluyor..."
ollama create qwen-lite -f "$DIR/Modelfile"

echo ">> ajan kuruluyor..."
QL_HOME="$HOME/.qwenlite"
mkdir -p "$QL_HOME/bin" "$QL_HOME/tmp" "$QL_HOME/memory" "$QL_HOME/sessions"
PY="python3"; command -v python3 >/dev/null || PY="python"
PYBIN="$(command -v python3 || command -v python)"
mkdir -p "$HOME/.local/bin"
install -m 755 "$DIR/agent/qwenlite.py" "$HOME/.qwenlite/agent.py"
# launcher
cat > "$HOME/.qwenlite/qwen" <<EOF
#!/bin/bash
exec "$PYBIN" "$HOME/.qwenlite/agent.py" "\$@"
EOF
chmod +x "$HOME/.qwenlite/qwen"
# port-scan tool
install -m 755 "$DIR/tools/ql-portscan.py" "$HOME/.qwenlite/bin/ql-portscan" 2>/dev/null || true
( echo 'export PATH="$HOME/.qwenlite:$PATH"' ) >> "$HOME/.bashrc" 2>/dev/null || true

echo ">> Bitti: 'qwen \"merhaba\"' ile dene (PATH'e ~/.qwenlite ekli)."
