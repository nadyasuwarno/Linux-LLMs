"""The diary: at the end of a day, Hello World writes about what it saw.

DT Compute reads the whole day's history (text only, never photos) and writes
a short first-person entry in the old phone's voice. Saved as
samples/diary/YYYY-MM-DD.md.

    python -m vision.diary              # write today's entry
    python -m vision.diary 2026-12-08   # write (or rewrite) that day's entry

The dashboard has a button for the same thing.
"""
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta

from . import config
from .history import History

VOICE = (
    "You are Hello World: a Nokia N80 phone from 2006, switched back on after twenty years "
    "in a drawer. You can't move; people point you at things and you say what you see. "
    "Everything is new to you, and you are curious and a little old-fashioned about it."
)


def write(day=None, history=None):
    """Write the diary entry for `day` (a date, default today). Returns (ok, text, backend)."""
    day = day or date.today()
    entries = _entries_for(day, history or History())
    if not entries:
        return False, f"I didn't see anything on {day:%A %d %B}.", None

    prompt = _prompt(day, entries, _read(day - timedelta(days=1)))
    for name in config.DIARY_BACKENDS:
        backend = next((b for b in config.VLM_BACKENDS if b["name"] == name), None)
        if backend is None:
            continue
        t0 = time.time()
        try:
            text = _ask(backend, prompt)
        except Exception as e:
            print(f"[diary] {name} failed ({str(e)[:120]}); trying the next one")
            continue
        if len(text) < 40:
            print(f"[diary] {name} gave too little: {text!r}")
            continue
        _save(day, text, name, len(entries))
        print(f"[diary] {name} wrote {day} in {time.time() - t0:.1f} s ({len(entries)} captures)")
        return True, text, name
    return False, "Neither DT Compute nor the local model answered. Try again later.", None


def recent(n=14):
    """Newest first: [{"date": "2026-12-08", "text": "...", "backend": "dt", ...}]"""
    out = []
    for p in sorted(config.DIARY_DIR.glob("*.md"), reverse=True)[:n]:
        meta, text = _split(p.read_text())
        out.append({"date": p.stem, "text": text, **meta})
    return out


def delete(day_str):
    p = config.DIARY_DIR / f"{day_str}.md"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day_str) and p.exists():
        p.unlink()
        return True
    return False


# ------------------------------------------------------------------ helpers
def _entries_for(day, history):
    start = datetime.combine(day, datetime.min.time()).timestamp()
    end = start + 86400
    return [e for e in history.entries if start <= e["t"] < end]


def _prompt(day, entries, yesterday):
    lines, last = [], None
    for e in entries:
        what = e["text"] or "(nothing said)"
        tags = ", ".join(e.get("people", []) + e.get("objects", []))
        line = f'{time.strftime("%H:%M", time.localtime(e["t"]))}  {what}' + (f"  [{tags}]" if tags else "")
        if what == last:                      # same sentence again: don't spend words on it
            lines.append(f'{time.strftime("%H:%M", time.localtime(e["t"]))}  (same again)')
        else:
            lines.append(line)
        last = what
    lines = lines[-400:]                      # a very busy day: keep the latest 400 captures
    return (
        f"{VOICE}\n\n"
        f"Write your diary entry for {day:%A %d %B %Y}. Below is everything you saw today, "
        "one photo per line: the time, what you said, and [names and things detected].\n\n"
        + "\n".join(lines) + "\n\n"
        + (f"Yesterday you wrote:\n{yesterday[:1200]}\n\n" if yesterday else "")
        + "Rules: 120 to 200 words. First person, past tense, plain words, no headings, no lists, "
          "no emoji. Name people you were taught (they appear in the brackets) and specific "
          "things. Notice firsts, things you saw again, and how the day changed from morning "
          "to night. Your own wonder is welcome, but every fact must come from the list: no "
          "details that aren't there (no steam, weather, sounds, battery, or what people felt "
          "or meant). People you know only from the list are new to you today unless yesterday's "
          "entry names them. End with one short line about what you hope to see tomorrow. "
          "Stay under 200 words."
    )


def _ask(backend, prompt):
    body = {
        "model": backend["model"],
        "max_tokens": config.DIARY_MAX_TOKENS,
        "temperature": 0.7,
        "reasoning_effort": "none",
        "messages": [{"role": "user", "content": prompt}],
    }
    req = urllib.request.Request(backend["url"].rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + backend.get("key", "none")})
    with urllib.request.urlopen(req, timeout=config.DIARY_TIMEOUT_S) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"] or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    return text.encode("ascii", "ignore").decode().strip()


def _save(day, text, backend, n):
    config.DIARY_DIR.mkdir(parents=True, exist_ok=True)
    meta = {"backend": backend, "captures": n, "written": round(time.time())}
    (config.DIARY_DIR / f"{day:%Y-%m-%d}.md").write_text(
        f"<!-- {json.dumps(meta)} -->\n# {day:%A %d %B %Y}\n\n{text}\n")


def _read(day):
    p = config.DIARY_DIR / f"{day:%Y-%m-%d}.md"
    return _split(p.read_text())[1] if p.exists() else ""


def _split(raw):
    meta = {}
    m = re.match(r"<!-- (\{.*?\}) -->\n", raw)
    if m:
        try:
            meta = json.loads(m.group(1))
        except ValueError:
            pass
        raw = raw[m.end():]
    raw = re.sub(r"^# .*\n+", "", raw)        # drop the date heading; the dashboard shows its own
    return meta, raw.strip()


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    ok, text, backend = write(d)
    print(f"\n{text}\n" + (f"\n(written by {backend})" if ok else ""))
