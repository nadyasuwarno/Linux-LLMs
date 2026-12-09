"""Bluetooth test, Mac side. Pairs with nothing itself: pair the N80 in
System Settings > Bluetooth first, start n80/bt_hello.py on the phone, then:

    source .venv/bin/activate
    pip install pyserial          # once
    python bt_mac.py              # lists Bluetooth serial ports and picks the N80's
    python bt_mac.py /dev/cu.XXX  # or name the port yourself
"""
import glob
import sys

import serial  # pip install pyserial

ports = [p for p in glob.glob("/dev/cu.*") if "n80" in p.lower()]   # only the phone's port
print("Serial ports found:", ports or "none")
if len(sys.argv) > 1:
    port = sys.argv[1]
elif ports:
    port = ports[0]
else:
    raise SystemExit("No N80 serial port. Remove the N80 in Bluetooth settings, start bt_hello.py on the phone, then pair again. Ports now: " + ", ".join(glob.glob("/dev/cu.*")))

print("Opening", port, "(the phone should show 'Connected')...")
s = serial.Serial(port, 115200, timeout=20)
line = s.readline().decode(errors="replace").strip()
print("Phone says:", line or "(nothing within 20 s)")
s.write(b"ok from mac\n")
s.flush()
s.close()
print("Done.")
