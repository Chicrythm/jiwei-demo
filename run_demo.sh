#!/usr/bin/env bash
# 一键启动 Demo（本机 mac/Linux）。首次会创建虚拟环境、准备数据，并尝试启动本地 Ollama。
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8501}"
HOST="${HOST:-127.0.0.1}"
OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5-coder:3b}"
PY=".venv/bin/python"
UV="${UV:-$(command -v uv || true)}"

# 本机 macOS 默认使用 Homebrew Python 3.11；Linux 内网服务器可用 PYTHON_BIN 指定。
if [[ -z "${PYTHON_BIN:-}" ]]; then
  if command -v python3.11 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3.11)"
  elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
  else
    echo "未找到 Python 3.11+。请先安装 Python，或用 PYTHON_BIN=/path/to/python3.11 ./run_demo.sh 指定。"
    exit 1
  fi
fi

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
  OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5-coder:3b}"
fi

if [[ ! -x "$PY" ]]; then
  echo "[1/4] 创建 Python 虚拟环境 ..."
  if [[ -n "$UV" ]]; then
    UV_CACHE_DIR="$PWD/.cache/uv" "$UV" venv --python "$PYTHON_BIN" .venv
    UV_CACHE_DIR="$PWD/.cache/uv" "$UV" pip install --python "$PY" -r requirements.txt
  else
    "$PYTHON_BIN" -m venv .venv
    "$PY" -m pip install -r requirements.txt
  fi
fi

if [[ ! -f data/processed/regulations.jsonl || ! -f data/processed/jiwei_demo.duckdb ]]; then
  echo "[2/4] 生成/解析数据并构建 DuckDB ..."
  "$PY" scripts/generate_synthetic.py
  "$PY" scripts/parse_regulations.py
  "$PY" scripts/build_db.py
fi

# 法规内容主库（DuckDB）初始化；若已初始化则以 DuckDB 为准同步检索索引。
"$PY" scripts/init_regulation_db.py

OLLAMA_BIN="${OLLAMA_BIN:-}"
if [[ -z "$OLLAMA_BIN" ]]; then
  if command -v ollama >/dev/null 2>&1; then
    OLLAMA_BIN="$(command -v ollama)"
  elif [[ -x ".ollama/0.40.23/libexec/ollama" ]]; then
    OLLAMA_BIN="$PWD/.ollama/0.40.23/libexec/ollama"
  fi
fi

if [[ "${SKIP_OLLAMA:-0}" != "1" ]] && [[ -n "$OLLAMA_BIN" ]]; then
  export OLLAMA_MODELS="${OLLAMA_MODELS:-$PWD/.ollama/models}"
  if ! curl -fsS --max-time 2 "http://127.0.0.1:11434/api/tags" >/dev/null 2>&1; then
    echo "[3/4] 启动本地 Ollama ..."
    mkdir -p .run
    nohup "$OLLAMA_BIN" serve > .run/ollama.log 2>&1 &
    sleep 2
  fi
  if ! "$OLLAMA_BIN" list 2>/dev/null | awk 'NR>1 {print $1}' | grep -qx "$OLLAMA_MODEL"; then
    gguf=""
    case "$OLLAMA_MODEL" in
      "qwen2.5:0.5b") gguf=".models/qwen2.5-0.5b-instruct-q4_k_m.gguf" ;;
      "qwen2.5-coder:3b") gguf=".models/qwen2.5-coder-3b-instruct-q4_k_m.gguf" ;;
    esac
    if [[ -n "$gguf" && -f "$gguf" ]]; then
      echo "使用本地 GGUF 导入模型 $OLLAMA_MODEL ..."
      printf 'FROM %s\nPARAMETER num_ctx 4096\n' "$PWD/$gguf" > .run/Modelfile
      "$OLLAMA_BIN" create "$OLLAMA_MODEL" -f .run/Modelfile
    else
      echo "首次需要下载模型 $OLLAMA_MODEL（仅需一次）..."
      "$OLLAMA_BIN" pull "$OLLAMA_MODEL" || echo "模型下载失败；Demo 会自动使用离线兜底模式。"
    fi
  fi
else
  echo "[3/4] 未使用本地 Ollama（未安装或 SKIP_OLLAMA=1）；将使用离线/API 模式。"
fi

echo "[4/4] 启动 Streamlit：http://${HOST}:${PORT}"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
exec "$PY" -m streamlit run streamlit_app.py \
  --server.port "$PORT" \
  --server.address "$HOST" \
  --server.headless true \
  --browser.gatherUsageStats false
