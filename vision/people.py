"""Remembering people by face: "that's Ryan" -> later, "There's Ryan, holding a pen."

    people = People()
    people.teach(photo, "Ryan")      # -> (True, "Got it, that's Ryan. 1 photo of Ryan so far.")
    people.recognize(photo)          # -> [{"name": "Ryan", "score": 0.61, "box": [...], "where": "left"}]
    people.forget("Ryan")

How it works: OpenCV YuNet finds each face and its eyes, nose and mouth corners;
OpenCV SFace lines the face up and turns it into 128 numbers (a fingerprint).
Photos of the same person give fingerprints that point the same way, so we compare
with cosine similarity. Nothing is trained; teaching just saves fingerprints.

The fingerprints live in samples/people.json on this Mac only. They never go to
the phone or to DT Compute. Ask people before you teach their face, and forget
them when they ask.
"""
import json

import cv2
import numpy as np

from . import config


class People:
    def __init__(self):
        if not config.SFACE.exists() or not config.YUNET.exists():
            raise FileNotFoundError("face models missing: run  python download_models.py")
        self.finder = cv2.FaceDetectorYN.create(str(config.YUNET), "", (320, 320), 0.6)
        self.sface = cv2.FaceRecognizerSF.create(str(config.SFACE), "")
        self.book = _load(config.PEOPLE_FILE)          # {"Ryan": [[128 floats], ...], ...}
        who = ", ".join(f"{n} ({len(f)})" for n, f in self.book.items()) or "nobody yet"
        print(f"[people] faces I know: {who}")

    # ------------------------------------------------------------ recognize
    def recognize(self, bgr):
        """Every face in the photo, with a name if it matches someone taught."""
        out = []
        known = [(name, np.array(f, np.float32)) for name, fs in self.book.items() for f in fs]
        for row in self._faces(bgr):
            box = _box(row)
            face = {"name": None, "score": 0.0, "box": box, "where": _where(box, bgr.shape[1])}
            if box[2] - box[0] >= config.PEOPLE_MIN_FACE_PX and known:
                fp = self._fingerprint(bgr, row)
                name, score = max(((n, float(fp @ k)) for n, k in known), key=lambda t: t[1])
                face["score"] = round(score, 2)
                if score >= config.PEOPLE_MATCH:
                    face["name"] = name
            out.append(face)

        # The same person can't be in the photo twice: keep the best match for each name.
        best = {}
        for f in out:
            if f["name"] and f["score"] > best.get(f["name"], 0):
                best[f["name"]] = f["score"]
        for f in out:
            if f["name"] and f["score"] < best[f["name"]]:
                f["name"] = None
        return out

    # ---------------------------------------------------------------- teach
    def teach(self, bgr, name):
        """Save the biggest face in the photo under this name. Returns (ok, sentence to say)."""
        name = _clean_name(name)
        if not name:
            return False, "Tell me a name to remember."
        faces = self._faces(bgr)
        if not faces:
            return False, f"I can't see a face. Point me at {name} and try again."
        row = faces[0]                                   # biggest face
        box = _box(row)
        if box[2] - box[0] < config.PEOPLE_MIN_FACE_PX:
            return False, f"{name} is too far away. Come closer and try again."

        prints = self.book.setdefault(name, [])
        prints.append([round(float(v), 5) for v in self._fingerprint(bgr, row)])
        del prints[:-config.PEOPLE_MAX_PHOTOS]           # keep the newest few
        self._save()
        n = len(prints)
        extra = " Teach me a couple more angles." if n < 3 else ""
        return True, f"Got it, that's {name}. {n} photo{'s' if n > 1 else ''} of {name} so far.{extra}"

    def forget(self, name):
        name = _clean_name(name)
        match = next((n for n in self.book if n.lower() == name.lower()), None)
        if match is None:
            return False, f"I don't know anyone called {name}."
        del self.book[match]
        self._save()
        return True, f"I forgot {match}."

    def names(self):
        return {n: len(f) for n, f in self.book.items()}

    # -------------------------------------------------------------- drawing
    def annotate(self, bgr, faces):
        """Write names under the faces, on top of what detector.annotate drew."""
        scale = max(bgr.shape[1] / 640.0, 0.5)
        for f in faces:
            if not f["name"]:
                continue
            x1, _, _, y2 = f["box"]
            label = f'{f["name"]} {int(f["score"] * 100)}%'
            font, fs = cv2.FONT_HERSHEY_SIMPLEX, 0.5 * scale
            (tw, th), _ = cv2.getTextSize(label, font, fs, 1)
            y = min(y2 + th + 8, bgr.shape[0] - 2)
            cv2.rectangle(bgr, (x1, y - th - 4), (x1 + tw + 4, y), (40, 140, 220), -1)
            cv2.putText(bgr, label, (x1 + 2, y - 3), font, fs, (255, 255, 255), 1, cv2.LINE_AA)
        return bgr

    # -------------------------------------------------------------- helpers
    def _faces(self, bgr):
        h, w = bgr.shape[:2]
        self.finder.setInputSize((w, h))
        _, found = self.finder.detect(bgr)
        rows = [] if found is None else list(found[: config.MAX_FACES])
        return sorted(rows, key=lambda r: -(r[2] * r[3]))   # biggest first

    def _fingerprint(self, bgr, row):
        aligned = self.sface.alignCrop(bgr, row)
        fp = self.sface.feature(aligned).flatten().astype(np.float32)
        return fp / (np.linalg.norm(fp) + 1e-9)            # unit length: dot product = cosine

    def _save(self):
        config.PEOPLE_FILE.parent.mkdir(exist_ok=True)
        tmp = config.PEOPLE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.book))
        tmp.replace(config.PEOPLE_FILE)


def _box(row):
    x, y, w, h = [int(v) for v in row[:4]]
    return [max(0, x), max(0, y), x + w, y + h]


def _where(box, width):
    mid = (box[0] + box[2]) / 2 / width
    return "left" if mid < 0.36 else "right" if mid > 0.64 else "middle"


def _clean_name(name):
    name = (name or "").encode("ascii", "ignore").decode()
    name = "".join(c for c in name if c.isalnum() or c in " -'.").strip()
    return " ".join(name.split())[:30]


def _load(path):
    try:
        data = json.loads(path.read_text())
        return {str(k): v for k, v in data.items() if isinstance(v, list)}
    except (OSError, ValueError):
        return {}
