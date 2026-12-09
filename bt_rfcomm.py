"""bt_rfcomm.py - talk to the N80 over Bluetooth without /dev/cu.NOKIAN80.

macOS remembers the phone's channel number from the moment you paired. The phone
picks a new channel each time bt_camera.py starts (9, 3, ...), so the old
/dev/cu port often knocks on the wrong door. This asks the phone which channel
its "N80Link" service is on *every time*, then opens that channel directly.

    python bt_rfcomm.py        # just look up the channel (phone must be waiting)

Used by bt_bridge.py. Needs:  pip install pyobjc-framework-IOBluetooth
"""
import os
import time

import IOBluetooth
from Foundation import NSDate, NSObject, NSRunLoop

SERVICE = "N80Link"
CHANNEL = 20          # must match CHANNEL in n80/bt_camera.py


class LinkClosed(Exception):
    pass


def _spin(seconds):
    """Let macOS deliver Bluetooth events (they only arrive while the run loop runs)."""
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


N80_ADDRESS = os.environ.get("N80_ADDRESS", "08-00-28-4f-a6-f4")   # from System Information > Bluetooth


def find_phone(name_part="N80"):
    paired = IOBluetooth.IOBluetoothDevice.pairedDevices() or []
    for d in paired:
        if name_part.lower() in (d.name() or "").lower():
            return d
    # macOS doesn't always list a phone-initiated pairing; go by address instead
    d = IOBluetooth.IOBluetoothDevice.deviceWithAddressString_(N80_ADDRESS)
    if d is not None:
        return d
    names = ", ".join((p.name() or "?") for p in paired) or "none"
    raise LinkClosed(f"Can't find the N80 (paired devices: {names}). Pair it first, "
                     f"or set N80_ADDRESS to its Bluetooth address.")


def find_channels(dev, timeout=20):
    """Ask the phone for its current service list and return every N80Link channel.

    macOS keeps an old copy of the list, so wait until the phone has really answered.
    """
    before = dev.getLastServicesUpdate()
    dev.performSDPQuery_(None)
    fresh = False
    end = time.time() + timeout
    while time.time() < end:
        _spin(0.2)
        after = dev.getLastServicesUpdate()
        if after is not None and (before is None or after.timeIntervalSinceDate_(before) > 0):
            fresh = True
            break
    if not fresh:
        raise LinkClosed("The phone didn't answer the service lookup. Keep it close, Bluetooth on, "
                         "and bt_camera.py showing 'Waiting for Mac'.")
    names, channels = [], []
    for rec in dev.services() or []:
        name = rec.getServiceName() or ""
        err, ch = rec.getRFCOMMChannelID_(None)
        names.append(f"{name or '?'}" + (f"(ch {ch})" if err == 0 else ""))
        if name == SERVICE and err == 0 and ch not in channels:
            channels.append(ch)
    print("Phone offers:", ", ".join(names) or "nothing")
    if not channels:
        raise LinkClosed(f"The phone isn't offering '{SERVICE}'. Is bt_camera.py running and "
                         f"showing 'Waiting for Mac'?")
    return channels


class _Delegate(NSObject):
    def initWithLink_(self, link):
        self = self.init()
        self.link = link
        return self

    def rfcommChannelData_data_length_(self, channel, data, length):
        self.link._buf += bytes(data[:length])

    def rfcommChannelClosed_(self, channel):
        self.link._closed = True


class RFCOMMLink:
    """Looks like a pyserial port: readline(), read(n), write(), flush(), close()."""

    def __init__(self, dev, channel_id, timeout=30):
        self.timeout = timeout
        self._buf = b""
        self._closed = False
        self._delegate = _Delegate.alloc().initWithLink_(self)
        err, self._ch = dev.openRFCOMMChannelSync_withChannelID_delegate_(None, channel_id, self._delegate)
        if err != 0 or self._ch is None:
            raise LinkClosed(f"Couldn't open channel {channel_id} (error {err:#x})")
        self._mtu = max(64, self._ch.getMTU() or 127)

    def _wait(self, ready):
        end = time.time() + self.timeout
        while not ready():
            if self._closed:
                raise LinkClosed("the phone closed the link")
            if time.time() > end:
                return False
            _spin(0.02)
        return True

    def readline(self):
        if not self._wait(lambda: b"\n" in self._buf):
            return b""
        i = self._buf.index(b"\n") + 1
        line, self._buf = self._buf[:i], self._buf[i:]
        return line

    def read(self, n):
        self._wait(lambda: len(self._buf) > 0)
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def write(self, data):
        for i in range(0, len(data), self._mtu):
            part = data[i:i + self._mtu]
            err = self._ch.writeSync_length_(part, len(part))
            if err != 0:
                raise LinkClosed(f"write failed (error {err:#x})")

    def flush(self):
        pass

    def idle(self, seconds):
        """Keep the Bluetooth link serviced while we wait on something else (the server).
        Without this the link goes quiet for as long as the vision model thinks."""
        if self._closed:
            raise LinkClosed("the phone closed the link")
        _spin(seconds)

    def close(self):
        try:
            self._ch.closeChannel()
        except Exception:
            pass


def connect(timeout=30):
    dev = find_phone()
    print(f"Trying {SERVICE} on channel {CHANNEL} (the agreed channel)...")
    try:
        return RFCOMMLink(dev, CHANNEL, timeout=timeout)
    except LinkClosed as e:
        print(f"  channel {CHANNEL} didn't answer ({e}); asking the phone instead")
    last = None
    for ch in reversed(find_channels(dev)):   # newest service is usually listed last
        print(f"Trying {SERVICE} on channel {ch}...")
        try:
            return RFCOMMLink(dev, ch, timeout=timeout)
        except LinkClosed as e:
            last = e
    raise last


if __name__ == "__main__":
    d = find_phone()
    print("Phone:", d.name(), d.addressString())
    print(f"{SERVICE} channel(s):", find_channels(d))
