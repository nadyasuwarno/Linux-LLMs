# N80: `print "Hello, World!"`

*A 2006 phone, cold-booted into the present, learning the world from the people around it.*

PSAM 5600 B: Small Linux Devices, Large Language Models. Parsons, Fall 2026.
[@nadyasuwarno](https://github.com/nadyasuwarno)

---

## Concept

Environments make us. We become who we are through what we see, what we hear, and
the people who teach us how to behave.

*N80: Hello, World* asks what happens when a machine is raised the same way. A Nokia
N80, asleep since 2006, is woken into a world it has never seen. It can see and hear,
but it knows nothing of now. Like a newborn imprinting on the first faces it meets, it
learns from the people in the room: what things are, what people are doing, and how
to behave around them.

Vision and sound are only the first steps toward experience. The phone cannot feel
or understand; it can only be taught. What it becomes depends entirely on who teaches
it, and what they choose to say. Its conscience is not built in. It is given to it,
one lesson at a time.

"Hello, World" is the first thing every new program says. Here it is the phone's first
word, and the start of its education.

## What it is

A talking, learning camera made from an obsolete phone. The N80 sees through its
camera and speaks through its own 2006 synthetic voice. Its mind lives on a nearby
laptop: a small vision-language model (VLM) that runs on the laptop itself. At school
it can also lean on **DT Compute**, Parsons' shared AI server, as a backup and to
write its diary.

The human is always in control. The phone only sees what you point it at, and only
knows the people it has been introduced to.

## What it does

1. **It looks.** You point the N80 at something and press the center key.
2. **It names what it sees.** Not "a box" but "a Mintia mint tin, held in a hand",
   said out loud in its old voice. *Next:* like a child, it will ask about what it
   doesn't know: *"What is this? What are they doing?"*
3. **You teach it.** You can introduce people: *"This is Ryan."* From then on it
   greets them by name: *"There's Ryan, holding a blue pen."* *Next:* lessons typed on
   the keypad: *"That is a cup. People share coffee in the morning."*
4. **It remembers.** Every photo it is shown is kept with the date and what it said,
   and the last few sightings shape what it says next: it notices when something
   comes back, or has changed. At the end of each day it writes a **diary** in its
   own voice about what it saw.
5. **It grows.** *Next:* over the semester it is periodically retrained on its own
   lessons, producing new "ages" of the same child that can be compared side by side.

People move around the room and teach it **behavioral etiquette**: greeting,
waiting, sharing, interrupting, what is polite and what is not. When lessons
disagree, it becomes unsure, and says so. *(Planned.)*

## Format

- **The object:** the Nokia N80, handheld, passed from person to person.
- **The mind:** a laptop nearby, linked to the phone by Bluetooth.
- **The diary:** a screen showing the child's growing memory: every photo it was
  shown and what it said, the people it knows, and the diary it writes each day.
- **Setting:** an installation or workshop where visitors take turns teaching. The
  same child continues across sessions; it never resets.

## How it works

```
N80 (PyS60)                       Laptop                                  DT Compute (school)
───────────                       ─────────────────────────────────────   ───────────────────
camera: 320x240 photo ─Bluetooth─▶ YOLO: everyday objects (fast)
                                   faces: is this someone it was taught?
                                   VLM (Qwen, local) + recent memory:  ──▶ backup if the
                                     what is this, specifically?           local model fails
screen + voice ◀── one sentence ── history: photo, sentence, date
                                   end of day: the day's words ────────▶ writes the diary
```

- **Phone:** Nokia N80, Symbian S60 3rd Edition, Python for S60 (Python 2, 2006).
- **Link:** Bluetooth serial (RFCOMM, channel 20).
- **Vision:** YOLO26s for objects, OpenCV YuNet to find faces and SFace to recognize
  people it was taught, and Qwen 3.5 (4B) running in Ollama on the laptop to say what
  it sees.
- **DT Compute:** Parsons' shared server, reached over Tailscale. Its model
  (d12-qwen-flash) answers when the laptop's model can't, and writes the daily diary.
- **Memory:** every photo and sentence, a short memory of recent sightings, the faces
  it was taught, and the diary. *Next:* lessons from the keypad, then baking them into
  the model through periodic fine-tuning (LoRA).

The technical guide, with every file and how to run it, is in [README.md](README.md).

## Ethics and limits

- **Identity, only with consent.** It learns who someone is only when it is
  introduced to them, and only with their permission. What it keeps is a numerical
  "fingerprint" of the face, on the laptop. Anyone can be forgotten at once.
- **Mostly local.** Photos, faces and memory stay on the laptop and are never uploaded.
  Two things leave it, both to DT Compute: a photo, when the laptop's model fails, and
  the day's words (never photos) when the diary is written. DT Compute keeps no
  prompts, answers or photos, only who used it and when.
- **Consent and deletion.** Teachers choose to take part. Any photo can be deleted
  from its history, and that also removes it from its memory.
- **Taught, not true.** Its readings of people, especially emotions, are guesses from
  a small, dim photo, and it presents them as guesses.
- **Shaped by its teachers.** People may teach it rude or biased things. That is part
  of the question the work asks: if environments make us, what kind of environment
  are we?

## Status

**Working prototype.** The N80 takes a photo with one key press and sends it to the
laptop over Bluetooth. The laptop names what it sees with a local vision-language
model, recognizes people it was introduced to, and sends one sentence back; the
phone shows it, says it, and is ready for the next photo. Everything it sees is kept
in a history, and DT Compute writes a daily diary from it.

**Next:** the child's questioning voice, teaching on the keypad, behavioral
etiquette, and periodic retraining on its lessons.
