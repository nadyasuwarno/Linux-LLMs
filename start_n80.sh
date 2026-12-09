#!/bin/bash
# start_n80.sh - one command to connect the N80 over Bluetooth.
# First, on the phone: Python > Run script > bt_camera.py  (wait for "Waiting for Mac (ch 20)")
# Then here:   ./start_n80.sh            the normal way: server + vision model + Bluetooth + dashboard
#              ./start_n80.sh --dt       at school: DT Compute answers first, the local model is the backup
#              ./start_n80.sh --echo     Bluetooth link test only (no vision)
#              ./start_n80.sh --oracle   older option: sentences rephrased by the LLM on the Oracle node
cd "$(dirname "$0")"
source .venv/bin/activate

if ! ls /dev/cu.* 2>/dev/null | grep -qi n80; then
  echo "No N80 Bluetooth port. Pair from the PHONE while bt_camera.py is waiting:"
  echo "  Connect. > Bluetooth > Paired devices > Options > New paired device > this Mac"
  exit 1
fi

if [ "$1" == "--echo" ]; then
  .venv/bin/python bt_bridge.py --echo
  exit
fi

SERVER_ARGS=""
if [ "$1" == "--oracle" ]; then
  # Oracle node runs the language model (Ollama). Reach it through an SSH tunnel:
  # localhost:11434 on this Mac -> 127.0.0.1:11434 on the node. No new port is opened.
  ssh-add --apple-load-keychain >/dev/null 2>&1
  if ! curl -s http://localhost:11434/api/tags >/dev/null; then
    echo "Opening SSH tunnel to the Oracle node..."
    ssh -f -N -o ExitOnForwardFailure=yes -L 11434:127.0.0.1:11434 ubuntu@150.136.209.22 || {
      echo "Tunnel failed. Check: ssh ubuntu@150.136.209.22 works, and Ollama runs there."; exit 1; }
    sleep 1
  fi
  if curl -s http://localhost:11434/api/tags | grep -q '"name"'; then
    echo "Oracle model ready: $(curl -s http://localhost:11434/api/tags | grep -o '"name":"[^"]*"' | head -3 | tr '\n' ' ')"
  else
    echo "Tunnel is up but Ollama answered nothing. On the node run: ollama pull qwen3.5:4b"; exit 1
  fi
  SERVER_ARGS="--llm"
else
  # Default: the language model runs on this Mac (Ollama app). Use it if it's on and
  # has the model from vision/config.py; otherwise plain narration.
  MODEL=$(grep -o '^LLM_MODEL = "[^"]*"' vision/config.py | cut -d'"' -f2)
  if curl -s http://localhost:11434/api/tags | grep -q "\"name\":\"$MODEL\""; then
    echo "Local model ready: $MODEL"
    SERVER_ARGS="--llm"
  else
    echo "Local model $MODEL not available - plain narration. To use it: open Ollama, then: ollama pull $MODEL"
  fi
fi

if [ "$1" == "--dt" ]; then
  if curl -s -m 5 http://100.95.113.72:8800/v1/models -H "Authorization: Bearer d12" | grep -q d12-qwen-flash; then
    echo "DT Compute answers first (local model is the backup)."
    SERVER_ARGS="$SERVER_ARGS --dt"
  else
    echo "Can't reach DT Compute (is Tailscale on?). Using the local model first."
  fi
fi

.venv/bin/python -u server.py --vlm $SERVER_ARGS > server.log 2>&1 &
SERVER=$!
trap "kill $SERVER 2>/dev/null" EXIT
echo "Starting server.py (log: server.log)..."
for i in $(seq 1 30); do
  curl -s http://localhost:8000/ping >/dev/null && break
  sleep 1
done
# Open the "What the N80 sees" dashboard in the default browser (skip with NO_BROWSER=1)
[ -z "$NO_BROWSER" ] && open http://localhost:8000
.venv/bin/python -u bt_bridge.py 2>&1 | tee bridge.log
