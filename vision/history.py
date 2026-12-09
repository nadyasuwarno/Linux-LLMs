"""History: every photo the phone sent, and what Hello World saw and said about it.

    history = History()
    entry = history.add(jpeg_bytes, "A mint tin...", result)
    history.recent(50)               # newest first, for the dashboard
    history.delete(entry["id"])      # removes the photo and its line

Kept in samples/history/ (private, gitignored): one JPEG per capture plus
history.jsonl with one line of text per capture.
"""
import json
import time

from . import config


class History:
    def __init__(self, folder=None, keep=None):
        self.folder = folder or config.HISTORY_DIR
        self.keep = keep or config.HISTORY_KEEP
        self.folder.mkdir(parents=True, exist_ok=True)
        self.index = self.folder / "history.jsonl"
        self.entries = _load(self.index)
        print(f"[history] {len(self.entries)} past captures")

    def add(self, jpeg, text, result, spoke=True, scene_t=None):
        entry = {
            "id": str(int(time.time() * 1000)),
            "t": round(time.time(), 1),
            "text": text,
            "spoke": bool(spoke),
            "objects": sorted({o["label"] for o in result.get("objects", [])}),
            "people": sorted({p["name"] for p in result.get("people", []) if p.get("name")}),
            "scene_t": scene_t,          # links to the scene-log line this capture made, if any
        }
        (self.folder / f'{entry["id"]}.jpg').write_bytes(jpeg)
        self.entries.append(entry)
        while len(self.entries) > self.keep:
            self._remove_photo(self.entries.pop(0)["id"])
        self._save()
        return entry

    def recent(self, n=50):
        return list(reversed(self.entries[-n:]))

    def delete(self, entry_id):
        """Remove one capture: its photo and its line. Returns the removed entry, or None."""
        for i, e in enumerate(self.entries):
            if e["id"] == entry_id:
                del self.entries[i]
                self._remove_photo(entry_id)
                self._save()
                return e
        return None

    def photo(self, entry_id):
        if not entry_id.isdigit():                # ids are numbers: nothing else can be a path
            return None
        p = self.folder / f"{entry_id}.jpg"
        return p.read_bytes() if p.exists() else None

    def _remove_photo(self, entry_id):
        try:
            (self.folder / f"{entry_id}.jpg").unlink()
        except OSError:
            pass

    def _save(self):
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(e) + "\n" for e in self.entries))
        tmp.replace(self.index)


def _load(path):
    try:
        return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    except (OSError, ValueError):
        return []
