"""All the settings in one place. Change things here, not inside the other files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"

# --- Objects: YOLO ---------------------------------------------------------
# "s" = small: more accurate than "n" (nano) and still fast on the M2 Max. Knows
# 80 everyday things (person, cup, laptop, dog, chair...). Back to "yolo26n.pt"
# if a slower computer has to run it.
YOLO_MODEL = MODELS_DIR / "yolo26s.pt"
YOLO_CONF = 0.30        # ignore guesses below 30% (N80 photos are small and dim)
YOLO_IMGSZ = 320        # the N80 sends tiny photos, so a small input size is enough

# --- Faces -----------------------------------------------------------------
# MediaPipe Face Landmarker: 478 face points + 52 "blendshape" scores
# (smile, jaw open, brows up...). We turn those into an expression word.
FACE_LANDMARKER = MODELS_DIR / "face_landmarker.task"
# OpenCV YuNet: a tiny, fast face *finder*. Used when MediaPipe isn't available.
YUNET = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
MAX_FACES = 3

# --- People: remembering faces by name (vision/people.py) -------------------
# OpenCV SFace turns a face into 128 numbers (a "fingerprint"). Two photos of
# the same person give similar numbers. Ask people before you teach their face.
SFACE = MODELS_DIR / "face_recognition_sface_2021dec.onnx"
PEOPLE_FILE = ROOT / "samples" / "people.json"   # private (samples/ is gitignored)
PEOPLE_MATCH = 0.36        # cosine similarity to count as the same person (OpenCV's value: 0.363)
PEOPLE_MAX_PHOTOS = 10     # fingerprints kept per person (teach 3-5 from different angles)
PEOPLE_MIN_FACE_PX = 28    # faces smaller than this (N80 photos are tiny) are too blurry to trust

# --- The phone -------------------------------------------------------------
PHONE_FRAME = (320, 240)     # size the N80 sends (and we simulate on the Mac)
PHONE_SCREEN = (320, 240)    # size of the annotated picture we send back
JPEG_QUALITY = 60            # lower = smaller file = faster over old WiFi

# --- Server ----------------------------------------------------------------
SERVER_PORT = 8000

# --- Narration -------------------------------------------------------------
REPEAT_AFTER_S = 8.0   # say the same thing again only after this many seconds

# Optional: let a language model rephrase the narration. Off unless you pass --llm.
# The default points at Ollama through an SSH tunnel to your Oracle node
# (ssh -L 11434:127.0.0.1:11434 <your-node>), the same setup as the class Week 11 kit.
LLM_URL = "http://127.0.0.1:11434/v1/chat/completions"
LLM_MODEL = "qwen3.5:4b"
LLM_TIMEOUT_S = 6.0

# --- Second look: a vision-language model on scene change (vision/scene.py) ---
# Off unless server.py gets --vlm. Backends are tried in order. On the Mintia
# test photo the local qwen3.5:4b read the brand; DT Compute's model guessed wrong,
# so local comes first and DT Compute (over Tailscale) is the fallback.
VLM_BACKENDS = [
    {"name": "local", "url": "http://127.0.0.1:11434/v1", "model": "qwen3.5:4b", "key": "local"},
    {"name": "dt", "url": "http://100.95.113.72:8800/v1", "model": "d12-qwen-flash", "key": "d12"},
]
VLM_COOLDOWN_S = 3.0       # at most one VLM call per this many seconds
VLM_PIXEL_DIFF = 12.0      # 0-255 mean change of a 32x24 thumbnail that counts as "new scene"
VLM_MAX_SIDE = 800         # shrink bigger photos to this; the N80's 320x240 is sent as-is
VLM_MAX_TOKENS = 80        # two short lines is all we want
VLM_TIMEOUT_S = 15.0       # first call loads the model, so allow a bit
VLM_CONTEXT_ENTRIES = 5    # how many recent sightings go into each prompt
VLM_KEEP_WARM = "30m"      # keep the local model loaded this long (refreshed every 4 min
                           # while server.py runs). Uses ~4 GB of memory while loaded.
SCENE_LOG = ROOT / "samples" / "scene_log.jsonl"   # private (samples/ is gitignored)

# --- History: every photo the phone sent, with what was said (dashboard list) ---
HISTORY_DIR = ROOT / "samples" / "history"     # photos + history.jsonl, private
HISTORY_KEEP = 300                             # oldest are deleted past this many

# --- Diary: once a day, DT Compute writes "what I saw today" (vision/diary.py) ---
# Only TEXT goes to DT (times, sentences, object words, taught names), never photos.
# DT first: its model reads the whole day at once. Local Qwen is the backup.
DIARY_DIR = ROOT / "samples" / "diary"         # one YYYY-MM-DD.md per day, private
DIARY_BACKENDS = ["dt", "local"]               # names from VLM_BACKENDS, tried in order
DIARY_MAX_TOKENS = 600
DIARY_TIMEOUT_S = 60.0
