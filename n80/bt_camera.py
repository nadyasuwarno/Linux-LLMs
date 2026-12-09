# -*- coding: utf-8 -*-
# bt_camera.py - Phase 4 over Bluetooth. The screen shows the live camera view.
# Press the CENTER key (or 5) to take a photo: it goes to the Mac over Bluetooth,
# the Mac answers with one sentence, the phone shows it and says it.
#
# PyS60 1.4.x (Python 2.2 style on purpose). Copy to E:\Python\ and run it from
# the Python app. Then on the Mac:  python bt_bridge.py
#
# The phone offers a service called "N80Link" on Bluetooth channel 20 and
# waits; the Mac (bt_bridge.py -> bt_rfcomm.py) connects straight to channel 20.
#
# Wire format (one photo per round):
#   phone -> Mac:  "IMG <number of bytes>\n" then the JPEG bytes
#   Mac -> phone:  "<1 or 0>|<sentence>\n"    (1 = say it out loud)

import socket, appuifw, e32, camera, graphics, audio, sys, key_codes, time

PHOTO_PATH = u"D:\\n80_bt.jpg"   # D: = RAM drive, much faster than the memory card (E:)
TARGET = (320, 240)              # photo size sent to the Mac
QUALITY = 50                     # JPEG quality: lower = smaller = faster
HOLD = 3.0                       # seconds the photo + answer stay on screen, counted from
                                 # when the answer arrives (speaking it is included)
SPEAK = 1
FAST_SHOT = 1                    # 1 = send the live-view frame (instant)
                                 # 0 = real camera.take_photo (sharper, ~1-2 s slower)

LOG_PATH = "E:\\Python\\n80_log.txt"   # what each step did, with the time: read it after a hang


def log(msg):
    # One line per step, saved right away so it survives a hang or a restart.
    try:
        t = time.localtime()
        f = open(LOG_PATH, "a")
        f.write("%02d:%02d:%02d %s\n" % (t[3], t[4], t[5], msg))
        f.close()
    except:
        pass

try:                                   # start a fresh log each run
    open(LOG_PATH, "w").close()
except:
    pass

state = {"run": 1, "img": None, "lines": [u"Starting..."], "shoot": 0, "live": 0,
         "buf": None, "hold": 0, "busy": 0}
# hold = 1: keep the captured photo on screen (the live view keeps running underneath,
#           so going back to it is instant: no camera stop/start, which was slow)
# busy = 1: a photo is on its way; ignore extra key presses until it's done


def redraw(rect=None):
    # Draw everything into an off-screen image first, then put it on the screen
    # in one go. Clearing the screen directly made it flash black every frame.
    try:
        w, h = canvas.size
        buf = state["buf"]
        if buf is None or buf.size != (w, h):
            buf = graphics.Image.new((w, h))
            state["buf"] = buf
        buf.clear(0)
        img = state["img"]
        if img is not None:
            iw, ih = img.size
            x = (w - iw) / 2
            y = (h - 40 - ih) / 2
            if x < 0 or y < 0:      # bigger than the space: shrink to fit
                buf.blit(img, target=(0, 0, w, h - 40), scale=1)
            else:                   # same size as the finder: copy, no scaling
                buf.blit(img, target=(x, y))
        y = h - 24
        for l in state["lines"][-2:]:
            buf.text((3, y), l[:36], fill=0x00ff00)
            y = y + 16
        canvas.blit(buf)
    except:
        pass

def on_event(ev):
    # Catch the shoot keys here as well as with canvas.bind below: on some N80s the
    # center key never reaches a bind(). keycode = the key's meaning, scancode = the
    # physical key, so checking both covers the joystick press and the 5 key.
    try:
        if ev.get("type") == appuifw.EEventKey and (
                ev.get("keycode") in SHOOT_KEYCODES or ev.get("scancode") in SHOOT_SCANCODES):
            shoot()
    except:
        pass

SHOOT_KEYCODES = (key_codes.EKeySelect, key_codes.EKey5, 0xF845, 53)   # 53 = "5"
SHOOT_SCANCODES = (getattr(key_codes, "EScancodeSelect", 167), getattr(key_codes, "EScancode5", 53))

canvas = appuifw.Canvas(redraw_callback=redraw, event_callback=on_event)
appuifw.app.body = canvas
appuifw.app.title = u"N80 eyes"


def show(msg):
    state["lines"].append(unicode(msg))
    redraw()
    e32.ao_yield()


def quit():
    state["run"] = 0

appuifw.app.exit_key_handler = quit


def shoot():
    if not state["shoot"] and not state["busy"]:
        state["shoot"] = 1       # the main loop takes the photo
        state["lines"].append(u"click!")
        redraw()

canvas.bind(key_codes.EKeySelect, shoot)
canvas.bind(key_codes.EKey5, shoot)
# Always works, whatever the keys do: left soft key -> Options -> Take photo.
appuifw.app.menu = [(u"Take photo", shoot), (u"Exit", quit)]


def finder(img):                 # called for every live preview frame
    if not state["hold"]:        # while holding, the captured photo stays on screen
        state["img"] = img
        redraw()


def finder_size():
    # Ask for frames the size they'll be shown (4:3, at most 320 wide). The
    # default is a tiny 74x55 that gets stretched to the whole screen: blocky.
    w, h = canvas.size
    fw = min(w, TARGET[0])
    fh = fw * 3 / 4
    if fh > h - 40:
        fh = h - 40
        fw = fh * 4 / 3
    return (fw, fh)


def live_on():
    try:
        camera.start_finder(finder, size=finder_size())
        state["live"] = 1
    except:
        try:                        # older builds: no size option
            camera.start_finder(finder)
            state["live"] = 1
        except:
            show(u"no live view: " + unicode(str(sys.exc_info()[1])))


def live_off():
    if state["live"]:
        try:
            camera.stop_finder()
        except:
            pass
        state["live"] = 0


# ------------------------------------------------------------- camera
def pick_size():
    sizes = camera.image_sizes()
    best = None
    for s in sizes:
        if s[0] >= TARGET[0] and (best is None or s[0] < best[0]):
            best = s
    if best is None:
        best = sizes[-1]
    return best


def take_jpeg(size, frame=None):
    if frame is not None:
        img = frame                 # live-view frame: already in memory, no shutter wait
    else:
        img = camera.take_photo(size=size)
    try:
        if img.size[0] > TARGET[0]:
            img = img.resize(TARGET)
    except:
        pass                      # no resize on this build: send it bigger
    state["img"] = img
    img.save(PHOTO_PATH, quality=QUALITY)
    f = open(PHOTO_PATH, "rb")
    data = f.read()
    f.close()
    return data


# ------------------------------------------------------------- bluetooth
def send_all(conn, data):
    while data:
        part = data[:2048]
        n = conn.send(part)
        if n is None or n <= 0:
            n = len(part)
        data = data[n:]


def read_line(conn):
    buf = ""
    while buf.find("\n") < 0:
        chunk = conn.recv(256)
        if not chunk:
            raise IOError("Mac closed the link")
        buf = buf + chunk
    return buf[:buf.find("\n")]


# ------------------------------------------------------------- main
size = pick_size()
show(u"Photo size %dx%d" % (size[0], size[1]))

# Always channel 20: the Mac (bt_rfcomm.py) goes straight there.
# The N80's own services use 2, 8-13, 15, 28, 29, so 20 is free.
# If 20 is busy, an old copy of this script is still running inside Python:
# restart the phone. (We don't pick another channel - the Mac wouldn't find it.)
CHANNEL = 20
server = socket.socket(socket.AF_BT, socket.SOCK_STREAM)
try:
    server.bind(("", CHANNEL))
except:
    show(u"ch %d busy: restart the phone" % CHANNEL)
    appuifw.note(u"Channel %d is busy. Turn the phone off and on, then run again." % CHANNEL, "error")
    raise SystemExit
channel = CHANNEL
server.listen(1)
socket.bt_advertise_service(u"N80Link", server, True, socket.RFCOMM)
socket.set_security(server, 0)
show(u"Waiting for Mac (ch %d)" % channel)

conn, addr = server.accept()
show(u"Mac connected")
log("Mac connected")

show(u"Center/5 or Options>Take photo")
live_on()
n = 0
while state["run"]:
    if not state["shoot"]:
        e32.ao_sleep(0.1)
        continue
    state["shoot"] = 0
    state["busy"] = 1
    try:
        n = n + 1
        # 1. CAPTURE: freeze the frame that's on screen and send it.
        frame = None
        if FAST_SHOT and state["live"]:
            frame = state["img"]    # the frame on screen right now
        state["hold"] = 1
        if frame is None:           # real photo: the camera needs the live view off
            live_off()
        data = take_jpeg(size, frame)
        log("#%d captured" % n)
        show(u"#%d looking..." % n)
        send_all(conn, "IMG %d\n" % len(data))
        send_all(conn, data)
        reply = read_line(conn)
        bar = reply.find("|")
        speak = reply[:bar] == "1"
        text = reply[bar + 1:]

        log("#%d answer (%d bytes): %s" % (n, len(data), text))

        # 2. READ IT: show and say the answer; hold HOLD seconds from when it arrived.
        t0 = time.time()
        show(unicode(text))
        if SPEAK and speak and text:
            # The N80 can't reliably run the camera preview and speech at the same time:
            # with both on it hung after a few photos. So pause the preview while it talks.
            live_off()
            try:
                audio.say(unicode(text))
            except:
                log("#%d say failed: %s" % (n, sys.exc_info()[1]))
            log("#%d spoke (%.1f s)" % (n, time.time() - t0))
        left = HOLD - (time.time() - t0)
        if left > 0:
            e32.ao_sleep(left)

        # 3. RESET: back to the live view, ready for the next photo.
        state["hold"] = 0
        if not state["live"]:
            live_on()
        show(u"Ready - press center")
        log("#%d ready (%.1f s since answer)" % (n, time.time() - t0))
    except:
        show(u"error: " + unicode(str(sys.exc_info()[1])))
        log("#%d error: %s" % (n, sys.exc_info()[1]))
        break
    state["busy"] = 0

live_off()
try:
    conn.close()
except:
    pass
try:
    socket.bt_advertise_service(u"N80Link", server, False, socket.RFCOMM)
    server.close()
except:
    pass
try:
    camera.release()
except:
    pass
show(u"Stopped. Press Exit.")
