# Hello World: Revival of the N80

*Giving old tech eyes.*

In 2006 the Nokia N80 was the future: a camera, a big bright screen, a voice of its own.
Then the world moved on, and it went into a drawer. Its screen still lights up. Its
camera still works. It just never knew what it was looking at.

Hello World gives it eyes. Point it at something, press one key, and twenty years later
the phone speaks again:

> "A brown notebook held in a hand, with a white mouse nearby."

The phone doesn't become smarter. It gets a companion: a laptop nearby does the
seeing, and the old phone does what it always did best, looking and talking. If there
is an old device in your drawer, consider this an invitation to wake it up.

*PSAM 5600 B: Small Linux Devices, Large Language Models. Parsons, Fall 2026.
The concept behind the work is in [STATEMENT.md](STATEMENT.md).*

## How it works, in five steps

<table>
<tr>
<td align="center" valign="top" width="20%"><img src="docs/steps/1-turn-on.jpg" width="160" alt="The N80 starting up"><br><b>1. Wake it up</b><br>Hold the power key until the Nokia logo appears.</td>
<td align="center" valign="top" width="20%"><a href="docs/videos/2-bluetooth.mov"><img src="docs/steps/2-bluetooth.gif" width="160" alt="Bluetooth settings on the N80"></a><br><b>2. Open a channel</b><br>Turn Bluetooth on, on the phone and on the Mac.</td>
<td align="center" valign="top" width="20%"><a href="docs/videos/3-run-script.mov"><img src="docs/steps/3-run-script.gif" width="160" alt="The Python script list on the N80"></a><br><b>3. Give it a voice</b><br>Open Python and run <code>bt_camera.py</code>.</td>
<td align="center" valign="top" width="20%"><a href="docs/videos/4-terminal.mov"><img src="docs/steps/4-terminal.gif" width="160" alt="The terminal next to the waiting phone"></a><br><b>4. Wake the brain</b><br>On the Mac, run <code>./start_n80.sh</code> in Terminal.</td>
<td align="center" valign="top" width="20%"><a href="docs/videos/5-show-the-world.mov"><img src="docs/steps/5-show-the-world.gif" width="160" alt="The N80 describing a photo it took"></a><br><b>5. Show it the world</b><br>Point, press the center key, and listen.</td>
</tr>
</table>

Click a step to watch its full video. These five steps are for every session. The first time, do the one-time setup in
[Run it](#5-run-it) first.

![Hello World system map](docs/hello_world_system_map.png)

---

## 1. Why a 2006 phone

The **Nokia N80** came out in 2006. It was one of Nokia's flagship
"multimedia computers": a slider phone with a big screen, a good camera and Wi-Fi,
years before the iPhone made all of that normal. It runs **Symbian S60 3rd Edition**, and
Nokia's own port of Python, **PyS60**, lets you write small programs for it.

| It can | It can't |
|---|---|
| take photos with its 3-megapixel camera | run any AI model: its processor is far too slow |
| show pictures and text on its 352 × 416 screen | join modern Wi-Fi (WPA3, school log-in pages) |
| speak any sentence with its built-in voice (`audio.say`) | open modern secure websites |
| talk to a laptop over **Bluetooth** | run modern Python: PyS60 is based on Python 2.2 |

So the phone does what it's good at (looking and talking) and sends everything else to
a laptop. That split is the whole design of this project.

## 2. What we're exploring

- **Can obsolete hardware take part in today's AI?** Not by running models, but as a
  body: eyes, a voice and a key to press.
- **What does it mean for a machine to "learn" from the people around it?** Here it
  remembers what it saw, can be taught people's faces, and writes a daily diary.
- **Where should the thinking happen?** On the laptop (private, offline), or on a
  shared school server (faster for the laptop, shared with classmates)?

## 3. How it works: one photo's journey

Follow a single photo, from the key press to the spoken sentence. Times are measured
on this project's own runs.

| # | Where | What happens | Time |
|---|---|---|---|
| 1 | **N80** · `n80/bt_camera.py` | You press the center key. The phone freezes the frame on screen and saves it as a small 320 × 240 JPEG (5–11 KB). | instant |
| 2 | **Bluetooth** | The phone sends `IMG <size>` and the photo to the laptop, on Bluetooth channel 20. | 0.1–0.2 s |
| 3 | **Laptop** · `bt_bridge.py` | The bridge receives the photo and hands it to the server. | instant |
| 4 | **Laptop** · `server.py` + `vision/detector.py` | **YOLO** lists everyday objects ("cup", "person"); **YuNet** finds faces; **SFace** checks them against people you taught (`vision/people.py`). | ~50 ms |
| 5 | **Laptop** · `vision/scene.py` | A **vision-language model** (Qwen, running in Ollama) gets the photo, YOLO's guesses, any names, and the last 5 things it saw. It answers with the specific objects and one sentence: *"A Mintia mint tin held in a hand."* If it fails, DT Compute answers instead (or the other way round with `--dt`, below). | 0.7–1.9 s |
| 6 | **Laptop** · `vision/history.py` | The photo and the sentence are saved to the history; the sighting goes into the memory for the next prompts. | instant |
| 7 | **Bluetooth** → **N80** | The sentence goes back as one line of text. The phone shows it, says it out loud, holds it for 3 seconds, then returns to the live camera. | 2–4 s (speaking) |

Meanwhile the **dashboard** at http://localhost:8000 shows the photo, the sentence, the
history of everything captured, and the diary. Once a day, **DT Compute** reads the
day's history (text only) and writes a diary entry in the phone's voice
(`vision/diary.py`).

Why two kinds of model? **YOLO** is fast but only knows 80 generic things, so it would
call a mint tin a "cell phone". The **vision-language model** is slower but can read
brands and name specific objects. YOLO runs on every photo; the VLM is asked when the
scene changed, or whenever you press the key on the phone.

## 4. What you need

| | Notes |
|---|---|
| **Nokia N80** | With a memory card (drive `E:`). Secondhand ones are cheap. |
| **A Mac** | Apple Silicon recommended. Needs about 5 GB of disk and ~5 GB of free memory while running. |
| **PyS60 1.4.5** on the phone | Python for S60 3rd Edition (see step 6 below). |
| **Ollama** + the `qwen3.5:4b` model | Runs the vision model on the Mac. 3.7 GB download. |
| **Tailscale** *(optional)* | Only to reach DT Compute, the school's shared AI server. |

**Cost:** nothing beyond the phone. Every model and tool here is free, and DT Compute is
lent free to The New School's students, faculty and staff.

## 5. Run it

Do each step once, in order. Run the commands in Terminal, inside this folder.

**1. Python packages** (a private "box" for this project, so nothing mixes with the rest of your Mac):

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements.txt
```

The first install takes a few minutes and about 1 GB (YOLO brings PyTorch and OpenCV).

**2. Model files** (YOLO, face finder, face fingerprints):

```bash
.venv/bin/python download_models.py
```

You'll know it worked when the last line says `All models ready.`

**3. The vision model.** Install Ollama from [ollama.com](https://ollama.com), open it,
then:

```bash
ollama pull qwen3.5:4b
```

**4. Try it without the phone.** Watch your Mac's webcam at N80 size:

```bash
.venv/bin/python run_webcam.py
```

Press **q** to quit. The first time, allow Terminal to use the camera.

**5. Pair the N80 with the Mac.** On the phone: **Connectivity → Bluetooth → Paired
devices → Options → New paired device**, pick your Mac.

**6. Python on the phone.** Phone: **Menu → Tools → App. mgr. → Options → Settings →
Software installation → All**. Then install the **PyS60 1.4.5 for S60 3rd Edition**
packages (`.sis`): first the Python runtime, then the Python Script Shell. Archived
copies are online; check where they come from before installing. If it says
**"Certificate expired"**, set the phone's date to 2008, install, then set it back.

**7. Put the camera script on the phone.** Send `n80/bt_camera.py` to the phone and
install it to `E:\Python\`:

```bash
open -a "Bluetooth File Exchange" n80/bt_camera.py
```

(Or copy it onto the memory card with a card reader.) **Every time `bt_camera.py`
changes, send it again**: the phone runs its own copy. Everything else runs on the Mac.

**8. Every session after that:**

1. Phone: **Python → Options → Run script → bt_camera.py**. Wait for
   `Waiting for Mac (ch 20)`.
2. Mac:

```bash
./start_n80.sh
```

It starts the server, opens the dashboard in your browser, and connects to the phone.

**With DT Compute.** If Tailscale is on (it works anywhere, not only at school), use this
instead. DT Compute answers first and the laptop's model becomes the backup:

```bash
./start_n80.sh --dt
```

Your first photo takes a DT box; it goes back after 30 minutes with no photos. If DT
can't be reached, it says so and uses the local model first.

3. When the phone says `Center/5 or Options>Take photo`, press the center key.

You'll know it worked when the phone says what it sees, and the photo appears on the dashboard.

## 6. Frameworks and models

| What | Used for | Runs on |
|---|---|---|
| **PyS60 1.4.5** (Python for S60) | the phone's program: camera, screen, voice, Bluetooth | N80 |
| **Bluetooth RFCOMM** via PyObjC `IOBluetooth` | the phone ↔ laptop link | both |
| **Flask** | the server and the dashboard | Mac |
| **YOLO26s** (Ultralytics) | fast list of 80 everyday objects, on every photo | Mac |
| **OpenCV YuNet** | finding faces | Mac |
| **OpenCV SFace** | face "fingerprints", to recognize people you taught | Mac |
| **MediaPipe Face Landmarker** | facial expressions (smiling, surprised…). It crashes on some Macs; the system then uses YuNet and skips expressions | Mac |
| **Qwen 3.5 4B** in **Ollama** | the vision-language model: names specific objects, writes the sentence | Mac |
| **d12-qwen-flash** on **DT Compute** (via **Tailscale**) | backup for photos; writes the daily diary | school server |

## 7. Files

```
n80/bt_camera.py      ON THE PHONE. Camera, screen, voice, Bluetooth. Capture → read (3 s) → reset.

start_n80.sh          The one command to run: starts server.py and bt_bridge.py, opens the dashboard.
bt_bridge.py          Bluetooth to server: photos in, sentences out.
bt_rfcomm.py          Opens the Bluetooth channel to the phone (macOS IOBluetooth).
server.py             The brain + the dashboard at http://localhost:8000.

vision/config.py      Every setting in one place: models, thresholds, which AI goes first.
vision/detector.py    YOLO objects + face finding, and drawing boxes.
vision/scene.py       When the scene changes: asks the vision model (local, then DT). Keeps the memory.
vision/people.py      Face memory: teach a name, recognize, forget.
vision/history.py     Every photo + what was said, for the dashboard.
vision/diary.py       The daily diary, written by DT Compute.
vision/narrator.py    The plain sentence when no AI answers ("I see a cup.").
vision/media.py       Resizing, JPEG, Mac speech.

download_models.py    Fetches the model files into models/.
run_image.py          Test: one photo, no phone.        (.venv/bin/python run_image.py photo.jpg --phone)
run_webcam.py         Test: live Mac webcam at N80 size.

docs/                 The system map, step pictures and step videos.
archive/              Early experiments and the old Wi-Fi version. Not used (see archive/README.md).
models/  samples/     Downloaded models; your photos, history, faces and diary (private, not in git).
```

## 8. Privacy and ethics

The camera sees people, so it matters what it keeps and where it goes.

| What | Where it is kept | Leaves the laptop? |
|---|---|---|
| Photos + sentences (history) | `samples/history/` | No |
| What it saw recently (memory) | `samples/scene_log.jsonl` | No |
| Face fingerprints of people you taught | `samples/people.json` | No |
| Diary entries | `samples/diary/` | The day's **text** goes to DT Compute to write it |
| A photo, when the local model fails | not kept | **Yes**, to DT Compute as a backup |

- **`samples/` is never uploaded to GitHub** (it's in `.gitignore`).
- **Ask before you teach someone's face.** Teaching stores a fingerprint of their face.
  **Forget** on the dashboard deletes it, and **Delete** removes any photo from the
  history and from the memory.
- **DT Compute** keeps no prompts, answers or photos: it records only who used a box,
  when, and how many requests ([its own guide](http://100.95.113.72:8800/guides/keeps),
  reachable over Tailscale).
- **It guesses.** Its descriptions, especially of people, are guesses from a small,
  dim photo. It can be wrong, and it can be confidently wrong.

## 9. Limits, troubleshooting, next steps

**Known limits**
- Dark rooms: the N80's camera is weak, and the model will say it sees nothing.
- The phone's voice is slow (2–4 s a sentence), so expect a photo every 5–6 seconds.
- Face recognition needs a face close to the camera, and 3–5 taught photos from
  different angles.

**When something goes wrong**

| Symptom | Fix |
|---|---|
| `python: command not found` from `start_n80.sh` | The project folder moved. `start_n80.sh` uses `.venv/bin/python`; if the venv itself is broken, delete `.venv` and redo step 1. |
| Phone: `Channel 20 is busy` | An old copy of the script is still running. Restart the phone. |
| Phone screen shows an old message (e.g. `Press center key to shoot`) | The phone has an old `bt_camera.py`. Send it again (step 7). |
| The center key does nothing | Use **Options → Take photo**. |
| It hangs after a few photos | Read `E:\Python\n80_log.txt` on the phone: the last line says which step stopped. |
| Not sure the Bluetooth link works | `./start_n80.sh --echo` tests only the link, without any vision. |
| The bridge stops with no message | macOS blocked Bluetooth for that app. Run `./start_n80.sh` from Terminal or VS Code and allow Bluetooth. |
| `faces: yunet` instead of `mediapipe` | MediaPipe crashed on this Mac. Everything works, except expressions. |
| Logs | `server.log` and `bridge.log` in this folder; the phone's log is `E:\Python\n80_log.txt`. |

**Next steps**
- Teaching on the keypad: the phone asks *"What is this?"* and you type the answer
  (the idea in [STATEMENT.md](STATEMENT.md)).
- Bring back the Wi-Fi version (`archive/n80_client.py`) for places where Bluetooth is awkward.

## 10. Credits

By [@nadyasuwarno](https://github.com/nadyasuwarno), for PSAM 5600 B at Parsons.
Co-authored with **Claude Opus 5.5** (Anthropic); every commit where a model contributed
carries a `Co-Authored-By:` line naming it, per the course's attribution policy.

YOLO26 is © Ultralytics (AGPL-3.0). MediaPipe is © Google (Apache-2.0). OpenCV, YuNet and
SFace are Apache-2.0. Qwen models are © Alibaba Cloud under their own licences.
DT Compute is run by Parsons' D12 lab.
