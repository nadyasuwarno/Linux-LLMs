"""bt_bridge.py - the Mac side of bt_camera.py: Bluetooth in, server.py out.

The N80 sends a photo over Bluetooth; this passes it to server.py (YOLO +
narrator) and sends the sentence back to the phone.

    source .venv/bin/activate
    python bt_bridge.py --echo        # test 1: only checks photos arrive (no server)
    python server.py                  # test 2, window 1
    python bt_bridge.py               # test 2, window 2: real detection
    python bt_bridge.py --server http://150.136.209.22:9000   # later: server on Oracle

Start bt_camera.py on the phone FIRST (it waits), then this. The bridge asks the
phone which channel it is on each time, so re-pairing isn't needed when it changes.
Each photo the phone sends is saved as samples/from_n80_latest.jpg.
"""
import argparse
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import serial  # pip install pyserial

ap = argparse.ArgumentParser()
ap.add_argument("--port", help="use this /dev/cu serial port instead of looking the channel up")
ap.add_argument("--server", default="http://localhost:8000")
ap.add_argument("--echo", action="store_true", help="skip the server; just confirm photos arrive")
a = ap.parse_args()

if not a.echo:
    try:
        urllib.request.urlopen(a.server + "/ping", timeout=5).read()
        print("server.py reachable at", a.server)
    except Exception as e:
        raise SystemExit(f"Can't reach server.py at {a.server} ({e}). Start it with: python server.py "
                         "(or run this with --echo to test Bluetooth alone)")

samples = Path(__file__).resolve().parent / "samples"
samples.mkdir(exist_ok=True)


def open_link():
    if a.port:                                # old way: the /dev/cu port from pairing
        return serial.Serial(a.port, 115200, timeout=30)
    import bt_rfcomm                          # new way: ask the phone for its channel
    return bt_rfcomm.connect(timeout=30)


print("Connecting to the N80 - start bt_camera.py on the phone if it isn't waiting yet")
link = None
for attempt in range(1, 21):                 # keep trying for about a minute
    try:
        link = open_link()
        break
    except Exception as e:
        print(f"  try {attempt}/20: {str(e)[:160]}")
        time.sleep(3)
if link is None:
    raise SystemExit("Couldn't connect. Close Python on the phone (hold Menu, Python, C), "
                     "run bt_camera.py again, then run this again.")
print("Connected - the phone should show 'Mac connected'")


def read_exact(n):
    buf = bytearray()
    while len(buf) < n:
        chunk = link.read(n - len(buf))
        if not chunk:
            raise TimeoutError(f"photo stopped arriving at {len(buf)} of {n} bytes")
        buf += chunk
    return bytes(buf)


def clean(text):
    """The phone wants one plain line: ASCII only, no '|' or line breaks."""
    text = text.encode("ascii", "ignore").decode().replace("|", " ").replace("\n", " ")
    return text.strip()[:200]


def analyze(jpeg):
    if a.echo:
        return "1", f"Got your photo, {len(jpeg) // 1024} kilobytes."
    req = urllib.request.Request(a.server + "/frame?client=n80-bluetooth&capture=1", data=jpeg,
                                 headers={"Content-Type": "image/jpeg"})
    reply = urllib.request.urlopen(req, timeout=30).read().decode(errors="replace")
    fields = dict(line.split("=", 1) for line in reply.splitlines() if "=" in line)
    return fields.get("speak", "0"), fields.get("text", "")


def analyze_while_idling(jpeg):
    """Ask the server in a helper thread, and keep the Bluetooth link serviced meanwhile.
    With --vlm the answer takes 1-7 s instead of ~50 ms; macOS only delivers Bluetooth
    events while this (main) thread runs its loop, so we must not just sit and wait."""
    idle = getattr(link, "idle", None)
    if idle is None:                         # plain serial port (--port): nothing to service
        return analyze(jpeg)
    box = {}

    def work():
        try:
            box["result"] = analyze(jpeg)
        except Exception as e:
            box["error"] = e

    t = threading.Thread(target=work, daemon=True)
    t.start()
    while t.is_alive():
        idle(0.05)
    if "error" in box:
        raise box["error"]
    return box["result"]


count = 0
try:
    while True:
        header = link.readline().decode("ascii", "replace").strip()
        if not header:
            print("…waiting for the phone")
            continue
        if header.startswith(("TEACH ", "FORGET ")) and not a.echo:
            # "TEACH Ryan": remember the face in the last photo. "FORGET Ryan": drop it.
            verb, _, name = header.partition(" ")
            url = f"{a.server}/{verb.lower()}?name={urllib.parse.quote(name.strip())}"
            try:
                reply = urllib.request.urlopen(urllib.request.Request(url, method="POST"),
                                               timeout=15).read().decode(errors="replace")
            except urllib.error.HTTPError as e:      # 400 = no face / unknown name, still has text
                reply = e.read().decode(errors="replace")
            except Exception as e:
                reply = f"text=server error ({e})"
            text = dict(l.split("=", 1) for l in reply.splitlines() if "=" in l).get("text", "")
            link.write(f"1|{clean(text)}\n".encode("ascii"))
            link.flush()
            print(f"{verb.lower()} {name.strip()!r} -> {text}")
            continue
        if not header.startswith("IMG "):
            print("ignoring:", header[:60])
            continue
        size = int(header[4:])
        t0 = time.time()
        jpeg = read_exact(size)
        t1 = time.time()
        (samples / "from_n80_latest.jpg").write_bytes(jpeg)
        try:
            speak, text = analyze_while_idling(jpeg)
        except Exception as e:
            speak, text = "0", "server error"
            print("server problem:", e)
        t2 = time.time()
        link.write(f"{speak}|{clean(text)}\n".encode("ascii"))
        link.flush()
        count += 1
        print(f"#{count}: {size // 1024} KB over Bluetooth in {t1 - t0:.1f} s, "
              f"analysis {t2 - t1:.2f} s -> {text}" + ("  [speak]" if speak == "1" else ""))
except KeyboardInterrupt:
    print("\nStopped.")
except Exception as e:
    print("Bluetooth link closed:", e)
finally:
    link.close()
