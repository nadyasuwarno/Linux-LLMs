"""The brain as a server. bt_bridge.py passes it the N80's photos (start_n80.sh runs both).

    python server.py                 # listens on port 8000
    python server.py --mac-say       # the Mac also speaks (handy while testing)
    python server.py --llm           # narration rephrased by your node's model
    python server.py --vlm           # on scene change, a vision model names specific objects
    python server.py --vlm --dt      # ...asking DT Compute first, the local model as backup

It prints the addresses it can be reached at. Open http://localhost:8000 in a
browser to watch what the phone is seeing.

What the phone talks to (kept deliberately simple for a 2006 phone):

  GET  /ping           -> "ok"
  POST /frame          body = one JPEG photo
                       -> plain text, one "key=value" per line:
                            speak=1
                            text=I see a person and a cup.
                            objects=person:0.91,cup:0.78
                            faces=smiling
                            ms=41
  GET  /annotated.jpg  -> the last photo with boxes drawn on, sized for the N80 screen
  GET  /last.json      -> everything about the last photo, for debugging
"""
import argparse
import json
import socket
import threading
import time

from flask import Flask, Response, request

from vision import config
from vision.detector import Vision
from vision.media import MacVoice, from_jpeg, phone_size, to_jpeg
from vision.narrator import Narrator

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=config.SERVER_PORT)
ap.add_argument("--mac-say", action="store_true")
ap.add_argument("--llm", action="store_true")
ap.add_argument("--no-mediapipe", action="store_true")
ap.add_argument("--vlm", action="store_true",
                help="on scene change, ask a vision model for specific objects (vision/scene.py)")
ap.add_argument("--dt", action="store_true",
                help="with --vlm: ask DT Compute first, the local model only if DT fails (at school)")
ap.add_argument("--no-people", action="store_true", help="don't recognize taught faces")
a = ap.parse_args()

vision = Vision(use_mediapipe=not a.no_mediapipe)
narrator = Narrator(use_llm=a.llm)
watcher = None
if a.vlm:
    from vision.scene import SceneWatcher
    from vision import config
    order = sorted(config.VLM_BACKENDS, key=lambda b: b["name"] != "dt") if a.dt else None
    watcher = SceneWatcher(order)
people = None
if not a.no_people:
    try:
        from vision.people import People
        people = People()
    except Exception as e:
        print(f"[people] off ({e})")
from vision.history import History
history = History()            # every photo + what was said, for the dashboard
voice = MacVoice(enabled=a.mac_say)
lock = threading.Lock()        # one photo at a time through the models
last = {"jpeg": b"", "raw": b"", "result": None, "text": "", "time": 0.0, "client": ""}

app = Flask(__name__)


@app.get("/ping")
def ping():
    return Response("ok\n", mimetype="text/plain")


@app.post("/frame")
def frame():
    data = request.get_data()
    if not data and "image" in request.files:          # also accept a form upload
        data = request.files["image"].read()
    try:
        img = from_jpeg(data)
    except ValueError:
        return Response("error=not a JPEG\n", status=400, mimetype="text/plain")

    with lock:
        result = vision.analyze(img)
        result["people"] = people.recognize(img) if people else []
        if watcher is None:
            text, speak = narrator.update(result)
        else:   # the watcher decides when to talk, so YOLO's generic line can't talk over it
            before = watcher.latest_t()
            # capture=1: a person pressed the shutter (the N80), so always answer.
            said = watcher.look(img, result, force=request.args.get("capture") == "1")
            text, speak = (said, True) if said else (watcher.last_text, False)
            scene_t = watcher.latest_t() if watcher.latest_t() != before else None
        if watcher is None:
            scene_t = None
        drawn = vision.annotate(img, result)
        if people:
            drawn = people.annotate(drawn, result["people"])
        annotated = phone_size(drawn, config.PHONE_SCREEN)
        last.update(jpeg=to_jpeg(annotated, 75), raw=data, result=result, text=text,
                    time=time.time(), client=request.args.get("client", request.remote_addr))
        history.add(data, text, result, spoke=speak, scene_t=scene_t)

    if speak:
        print(f"[{last['client']}] {result['ms']} ms: {text}")
        voice.say(text)

    lines = [
        f"speak={1 if speak else 0}",
        f"text={text}",
        "objects=" + ",".join(f'{o["label"]}:{o["conf"]}' for o in result["objects"]),
        "faces=" + ",".join(f["expression"] or "face" for f in result["faces"]),
        "people=" + ",".join(p["name"] for p in result["people"] if p["name"]),
        f"ms={result['ms']}",
    ]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


# --- Teaching faces -------------------------------------------------------
# /teach?name=Ryan  uses the photo you POST, or (no body) the last photo the phone sent.
# Ask people before you teach their face. /forget?name=Ryan removes them.
def _reply(ok, text):
    print(f"[people] {text}")
    return Response(f"ok={1 if ok else 0}\ntext={text}\n", mimetype="text/plain",
                    status=200 if ok else 400 if people else 503)


@app.route("/teach", methods=["GET", "POST"])
def teach():
    if people is None:
        return _reply(False, "Face memory is off. Run python download_models.py, then restart.")
    data = request.get_data() or last["raw"]
    if not data:
        return _reply(False, "No photo yet. Take one with the phone first.")
    try:
        img = from_jpeg(data)
    except ValueError:
        return _reply(False, "That isn't a photo.")
    with lock:
        ok, text = people.teach(img, request.args.get("name", ""))
    return _reply(ok, text)


@app.route("/forget", methods=["GET", "POST"])
def forget():
    if people is None:
        return _reply(False, "Face memory is off.")
    with lock:
        ok, text = people.forget(request.args.get("name", ""))
    return _reply(ok, text)


@app.get("/people")
def people_list():
    return Response(json.dumps(people.names() if people else {}), mimetype="application/json")


# --- History: what was captured and what was said --------------------------
@app.get("/history.json")
def history_list():
    return Response(json.dumps(history.recent(60)), mimetype="application/json")


@app.get("/history/<entry_id>.jpg")
def history_photo(entry_id):
    jpeg = history.photo(entry_id)
    if jpeg is None:
        return Response("not found\n", status=404, mimetype="text/plain")
    return Response(jpeg, mimetype="image/jpeg")


@app.post("/history/delete")
def history_delete():
    """Delete one capture: its photo, its line, and its sighting in the model's memory."""
    with lock:
        entry = history.delete(request.args.get("id", ""))
        if entry and watcher and entry.get("scene_t"):
            watcher.forget(entry["scene_t"])
    ok = entry is not None
    return Response(f"ok={1 if ok else 0}\n", status=200 if ok else 404, mimetype="text/plain")


# --- Diary: DT Compute writes "what I saw today" from the history (text only) ---
@app.get("/diary.json")
def diary_list():
    from vision import diary
    return Response(json.dumps(diary.recent()), mimetype="application/json")


@app.post("/diary/write")
def diary_write():
    from datetime import date
    from vision import diary
    try:
        day = date.fromisoformat(request.args.get("date") or date.today().isoformat())
    except ValueError:
        return Response(json.dumps({"ok": False, "text": "bad date"}), status=400,
                        mimetype="application/json")
    ok, text, backend = diary.write(day, history)     # no lock: text only, photos keep flowing
    return Response(json.dumps({"ok": ok, "text": text, "backend": backend}),
                    status=200 if ok else 503, mimetype="application/json")


@app.post("/diary/delete")
def diary_delete():
    from vision import diary
    ok = diary.delete(request.args.get("date", ""))
    return Response(f"ok={1 if ok else 0}\n", status=200 if ok else 404, mimetype="text/plain")


@app.get("/annotated.jpg")
def annotated():
    if not last["jpeg"]:
        return Response("no photo yet\n", status=404, mimetype="text/plain")
    return Response(last["jpeg"], mimetype="image/jpeg")


@app.get("/last.json")
def last_json():
    return Response(json.dumps({k: v for k, v in last.items() if k not in ("jpeg", "raw")}, indent=2),
                    mimetype="application/json")


@app.get("/")
def home():
    return """<!doctype html><title>N80 vision</title>
<body style="background:#111;color:#eee;font:16px system-ui;text-align:center">
<h2>What the N80 sees</h2>
<img id=i style="width:640px;max-width:95vw;image-rendering:pixelated;border:1px solid #444">
<p id=t style="font-size:22px">waiting for the first photo...</p>
<form id=f style="margin:24px">
  <input id=n placeholder="name of the person in the photo" autocomplete=off
         style="font:16px system-ui;padding:8px;width:260px">
  <button style="font:16px system-ui;padding:8px 14px">Teach this face</button>
  <button type=button id=x style="font:16px system-ui;padding:8px 14px">Forget</button>
</form>
<p id=m style="color:#9cf"></p>
<p style="color:#888">People I know: <span id=p>-</span></p>
<h2 style="margin-top:40px">Diary</h2>
<p style="color:#888;margin-top:-8px">DT Compute reads the day's history (words only, no photos)
and writes what the N80 saw.</p>
<button id=dw style="font:16px system-ui;padding:8px 14px">Write today's diary</button>
<p id=ds style="color:#9cf;min-height:1em"></p>
<div id=d style="max-width:700px;margin:0 auto;text-align:left;padding:0 16px"></div>
<h2 style="margin-top:40px">History</h2>
<p style="color:#888;margin-top:-8px">every photo the N80 sent, and what it saw. Delete removes the photo
and takes it out of the camera's memory.</p>
<div id=h style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;
     max-width:1100px;margin:0 auto 60px;padding:0 16px;text-align:left"></div>
<style>
 .card{background:#1b1b1b;border:1px solid #333;border-radius:8px;overflow:hidden}
 .card img{width:100%;display:block;aspect-ratio:4/3;object-fit:cover;background:#000}
 .card div{padding:8px 10px}
 .when{color:#888;font-size:12px}
 .say{margin:4px 0;font-size:15px;line-height:1.3}
 .quiet{color:#999;font-style:italic}
 .tags{color:#8a8;font-size:12px}
 .del{float:right;font:12px system-ui;padding:3px 8px;background:#2a2a2a;color:#e88;
      border:1px solid #533;border-radius:4px;cursor:pointer}
</style>
<script>
const $ = id => document.getElementById(id);
function el(tag, cls, text) { const e = document.createElement(tag);
  if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
async function historyList() {
  const items = await (await fetch('/history.json')).json();
  const box = $('h'); box.replaceChildren();
  if (!items.length) { box.append(el('p', 'quiet', 'Nothing captured yet.')); return; }
  for (const it of items) {
    const card = el('div', 'card'), body = el('div');
    const img = el('img'); img.src = `/history/${it.id}.jpg`; img.loading = 'lazy';
    const del = el('button', 'del', 'Delete');
    del.onclick = async () => {
      if (!confirm('Delete this capture and forget it?')) return;
      await fetch(`/history/delete?id=${it.id}`, {method: 'POST'}); historyList();
    };
    const when = el('span', 'when', new Date(it.t * 1000).toLocaleString());
    const say = el('p', it.spoke ? 'say' : 'say quiet', it.text || '(nothing said)');
    const tags = el('p', 'tags', [...(it.people || []), ...(it.objects || [])].join(' · '));
    body.append(del, when, say, tags); card.append(img, body); box.append(card);
  }
}
const BY = {dt: 'DT Compute', local: 'the local model'};
async function diaryList() {
  const items = await (await fetch('/diary.json')).json();
  const box = $('d'); box.replaceChildren();
  if (!items.length) { box.append(el('p', 'quiet', 'No diary yet.')); return; }
  for (const it of items) {
    const card = el('div', 'card'), body = el('div');
    const del = el('button', 'del', 'Delete');
    del.onclick = async () => {
      if (!confirm(`Delete the diary for ${it.date}?`)) return;
      await fetch(`/diary/delete?date=${it.date}`, {method: 'POST'}); diaryList();
    };
    const day = new Date(it.date + 'T12:00').toLocaleDateString(undefined,
                  {weekday: 'long', day: 'numeric', month: 'long'});
    const head = el('p', 'say'); head.append(el('b', '', day));
    const meta = el('p', 'when', `written by ${BY[it.backend] || it.backend || '?'}` +
                    (it.captures ? ` from ${it.captures} photos` : ''));
    body.append(del, head, meta);
    for (const para of it.text.split(/\\n\\s*\\n/)) body.append(el('p', 'say', para));
    card.append(body); card.style.marginBottom = '14px'; box.append(card);
  }
}
$('dw').onclick = async () => {
  $('dw').disabled = true; $('ds').textContent = 'DT Compute is writing... (up to a minute)';
  try {
    const r = await (await fetch('/diary/write', {method: 'POST'})).json();
    $('ds').textContent = r.ok ? `Written by ${BY[r.backend] || r.backend}.` : r.text;
  } catch (e) { $('ds').textContent = 'Something went wrong: ' + e; }
  $('dw').disabled = false; diaryList();
};
diaryList();
let lastTime = 0;
historyList();
async function people() {
  const j = await (await fetch('/people')).json();
  $('p').textContent = Object.entries(j).map(([n, c]) => `${n} (${c})`).join(', ') || 'nobody yet';
}
async function call(path) {
  const name = $('n').value.trim(); if (!name) return;
  const r = await (await fetch(`/${path}?name=${encodeURIComponent(name)}`, {method: 'POST'})).text();
  $('m').textContent = (r.match(/text=(.*)/) || [, r])[1]; people();
}
$('f').onsubmit = e => { e.preventDefault(); call('teach'); };
$('x').onclick = () => call('forget');
people();
setInterval(async () => {
  const r = await fetch('/last.json'); const j = await r.json();
  if (j.result) { $('t').textContent = j.text; $('i').src = '/annotated.jpg?' + j.time; }
  if (j.time && j.time !== lastTime) { lastTime = j.time; historyList(); }   // new capture
}, 700);
</script>"""


def my_addresses():
    ips = set()
    try:  # the address other devices on your WiFi use to reach this Mac
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.168.0.1", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    return sorted(ips - {"0.0.0.0"})


if __name__ == "__main__":
    print("\nServer ready. Reach it at:")
    print(f"  this Mac:        http://localhost:{a.port}")
    for ip in my_addresses():
        print(f"  phone on WiFi:   http://{ip}:{a.port}   <- only for the old Wi-Fi version (archive/n80_client.py)")
    print()
    app.run(host="0.0.0.0", port=a.port, threaded=True)
