# -*- coding: utf-8 -*-
# bt_hello.py - Bluetooth test: can the N80 and the Mac talk without Wi-Fi?
# PyS60 1.4.x (Python 2.2 style). Copy to E:\Python\ and run from the Python app.
#
# The phone opens a Bluetooth serial service called "N80Link" and waits.
# On the Mac, run:  python bt_mac.py   (it connects, says hello, phone answers)

import socket, appuifw, e32

appuifw.app.title = u"N80 Bluetooth"
print "1. Opening Bluetooth service..."
server = socket.socket(socket.AF_BT, socket.SOCK_STREAM)
channel = socket.bt_rfcomm_get_available_server_channel(server)
server.bind(("", channel))
server.listen(1)
socket.bt_advertise_service(u"N80Link", server, True, socket.RFCOMM)
socket.set_security(server, 0)          # no extra prompts; pairing is enough
print "2. Waiting for the Mac on channel", channel

conn, addr = server.accept()
print "3. Connected:", addr
conn.send("hello from n80\n")

reply = ""
while reply.find("\n") < 0:
    chunk = conn.recv(64)
    if not chunk:
        break
    reply = reply + chunk
print "4. Mac says:", reply.strip()

conn.close()
socket.bt_advertise_service(u"N80Link", server, False, socket.RFCOMM)
server.close()
print "Done."
