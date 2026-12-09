"""The second look: when the scene changes, ask a vision-language model what's *really* there.

YOLO only knows 80 generic things ("cup", "cell phone"), and it misses anything outside
that list. So YOLO stays as the fast check on every photo, and this asks a VLM
(Qwen with vision, on this Mac via Ollama or on DT Compute) for specifics like
"a Mintia Breeze mint tin", but only when the picture actually changed.

    watcher = SceneWatcher()
    text = watcher.look(bgr, yolo_result)   # None = nothing new, keep quiet

It keeps a running log of what it has seen (samples/scene_log.jsonl) and feeds the last
few entries back into each prompt, so the model can say "the same mint tin, now open".
"""
import base64
import json
import re
import threading
import time
import urllib.request

import cv2
import numpy as np

from . import config
from .media import to_jpeg
from .narrator import describe


class SceneWatcher:
    def __init__(self, backends=None):
        # Tried in order; if the first one fails, the next is used.
        self.backends = backends or config.VLM_BACKENDS
        self.last_thumb = None
        self.last_labels = set()
        self.last_call = 0.0
        self.last_text = ""
        self.log = _load_log(config.SCENE_LOG)
        names = ", ".join(f'{b["name"]} ({b["model"]})' for b in self.backends)
        print(f"[scene] VLM on scene change: {names}; {len(self.log)} past sightings in the log")
        for b in self.backends:
            if ":11434" in b["url"]:   # an Ollama on this Mac: keep its model loaded
                threading.Thread(target=_keep_warm, args=(b,), daemon=True).start()

    # ---------------------------------------------------------------- trigger
    def changed(self, bgr, result):
        """Has the scene changed enough to be worth a VLM call? Cheap: runs on every photo.
        Two signals, because YOLO alone is blind to things outside its 80 labels:
          - YOLO's set of labels changed (something it knows came or went)
          - the picture itself changed (tiny grayscale thumbnail, mean pixel difference)"""
        thumb = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (32, 24),
                           interpolation=cv2.INTER_AREA).astype(np.float32)
        labels = {o["label"] for o in result["objects"]}
        labels |= {"person:" + p["name"] for p in result.get("people", []) if p["name"]}

        first = self.last_thumb is None
        pixel_diff = 0.0 if first else float(np.mean(np.abs(thumb - self.last_thumb)))
        labels_changed = labels != self.last_labels
        self.last_thumb, self.last_labels = thumb, labels

        if time.time() - self.last_call < config.VLM_COOLDOWN_S:
            return False
        return first or labels_changed or pixel_diff > config.VLM_PIXEL_DIFF

    # ------------------------------------------------------------------- look
    def look(self, bgr, result, force=False):
        """Returns a sentence to speak if the scene changed, else None (stay quiet).
        The sentence is the VLM's, or YOLO's plain one if every backend failed.
        force=True: someone pressed the shutter on purpose, so always look and answer."""
        changed = self.changed(bgr, result)      # always run: it keeps the last-scene memory current
        if not (changed or force):
            return None
        self.last_call = time.time()

        prompt = self._prompt(result)
        image = _jpeg_b64(bgr)
        for b in self.backends:
            t0 = time.time()
            try:
                reply = _ask(b, prompt, image)
            except Exception as e:
                print(f"[scene] {b['name']} failed ({str(e)[:120]}); trying the next one")
                continue
            objects, say = _parse(reply)
            if not say:
                print(f"[scene] {b['name']} gave an unusable answer: {reply[:120]!r}")
                continue
            ms = int((time.time() - t0) * 1000)
            self._remember(objects, say, b["name"], result)
            print(f"[scene] {b['name']} {ms} ms: {objects} -> {say}")
            self.last_text = say
            return say
        # The scene changed but no model answered: fall back to YOLO's plain sentence.
        self.last_text = describe(result)
        return self.last_text

    # ---------------------------------------------------------------- helpers
    def _prompt(self, result):
        yolo = sorted({o["label"] for o in result["objects"]})
        faces = [f["expression"] or "face" for f in result["faces"]]
        known = [p for p in result.get("people", []) if p["name"]]
        who = ""
        if known:
            who = ("Face recognition says these people are in the photo (trust the names): "
                   + "; ".join(f'{p["name"]} ({p["where"]} side)' if p["where"] != "middle"
                               else f'{p["name"]} (middle)' for p in known)
                   + ". Call them by name and say what they are holding or doing, "
                     "for example 'There's Ryan, holding a blue pen.'\n")
        recent = self.log[-config.VLM_CONTEXT_ENTRIES:]
        history = "\n".join(f'- {time.strftime("%H:%M", time.localtime(e["t"]))}: '
                            + ", ".join(e.get("people", []) + e["objects"])
                            for e in recent) or "- (nothing yet)"
        return (
            "You are the eyes of an old Nokia N80 phone camera. The photo is small and dim.\n"
            "Name the SPECIFIC things in it: brand or text you can read, kind of object, colour, "
            "material. Say 'a Mintia mint tin', not 'a box'. Skip the background unless it matters.\n"
            f"A simple detector guessed: {', '.join(yolo) or 'nothing'}"
            + (f"; faces: {', '.join(faces)}" if faces else "") + ".\n"
            + who +
            f"What you saw recently, oldest first:\n{history}\n"
            "If something from before is still here or has changed, you may say so.\n"
            "Answer in exactly two lines, plain ASCII:\n"
            "OBJECTS: item, item, item\n"
            "SAY: one short spoken sentence, at most 18 words"
        )

    def forget(self, t):
        """Drop the sighting logged at time t, so it no longer goes into prompts."""
        before = len(self.log)
        self.log = [e for e in self.log if e.get("t") != t]
        if len(self.log) == before:
            return False
        try:   # rewrite the file without it (it holds at most a few hundred short lines)
            kept = [l for l in config.SCENE_LOG.read_text().splitlines()
                    if l.strip() and json.loads(l).get("t") != t]
            config.SCENE_LOG.write_text("".join(l + "\n" for l in kept))
        except (OSError, ValueError) as e:
            print(f"[scene] couldn't rewrite the log ({e})")
        return True

    def latest_t(self):
        return self.log[-1]["t"] if self.log else None

    def _remember(self, objects, say, backend, result):
        entry = {"t": round(time.time(), 1), "objects": objects, "say": say, "backend": backend,
                 "yolo": sorted({o["label"] for o in result["objects"]}),
                 "people": sorted({p["name"] for p in result.get("people", []) if p["name"]})}
        self.log.append(entry)
        self.log = self.log[-200:]                       # keep memory small
        try:
            config.SCENE_LOG.parent.mkdir(exist_ok=True)
            with open(config.SCENE_LOG, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError as e:
            print(f"[scene] couldn't write the log ({e})")


def _keep_warm(backend):
    """Ollama unloads a model after 5 idle minutes, and reloading costs ~6 s on the next
    photo. Load it now and refresh it every few minutes so every photo is fast.
    (An empty request with keep_alive only loads the model; it generates nothing.)"""
    url = backend["url"].rstrip("/").removesuffix("/v1") + "/api/generate"
    body = json.dumps({"model": backend["model"], "keep_alive": config.VLM_KEEP_WARM}).encode()
    first = True
    while True:
        t0 = time.time()
        try:
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=120).read()
            if first:
                print(f"[scene] {backend['model']} loaded and kept warm ({time.time() - t0:.1f} s)")
        except Exception as e:
            if first:
                print(f"[scene] couldn't warm up {backend['model']} ({str(e)[:80]}); will retry")
        first = False
        time.sleep(240)


def _jpeg_b64(bgr):
    h, w = bgr.shape[:2]
    s = config.VLM_MAX_SIDE / max(h, w)
    if s < 1:   # only ever shrink: the N80's 320x240 goes up as-is
        bgr = cv2.resize(bgr, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    return base64.b64encode(to_jpeg(bgr, 85)).decode()


def _ask(backend, prompt, image_b64):
    body = {
        "model": backend["model"],
        "max_tokens": config.VLM_MAX_TOKENS,
        "temperature": 0.2,
        "reasoning_effort": "none",   # Qwen 3.5 "thinking" makes each answer seconds slower
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}},
        ]}],
    }
    req = urllib.request.Request(backend["url"].rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + backend.get("key", "none")})
    with urllib.request.urlopen(req, timeout=backend.get("timeout", config.VLM_TIMEOUT_S)) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"] or ""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def _parse(reply):
    """'OBJECTS: a, b\\nSAY: ...' -> (["a", "b"], "..."). Tolerates a model that ignores the format."""
    reply = reply.encode("ascii", "ignore").decode()
    objects, say = [], ""
    for line in reply.splitlines():
        key, _, val = line.partition(":")
        key = key.strip().strip("*").upper()
        if key == "OBJECTS":
            objects = [o.strip(" .") for o in val.split(",") if o.strip(" .")]
        elif key == "SAY":
            say = val.strip().strip('"')
    if not say and reply and "OBJECTS" not in reply.upper():
        say = reply.splitlines()[0].strip()          # no format at all: use the first line
    return objects[:8], " ".join(say.split())[:160]


def _load_log(path):
    try:
        lines = path.read_text().splitlines()[-200:]
        return [json.loads(l) for l in lines if l.strip()]
    except (OSError, ValueError):
        return []
