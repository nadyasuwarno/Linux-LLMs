# Archive: early experiments

These were steps on the way to the working system. Nothing in the current setup uses
them, but they show how it was built, one small test at a time.

| File | What it tested |
|---|---|
| `phone_hello.py`, `n80_hello.py` | Is Python running on the N80? Can it show a popup and speak? |
| `hello_n80.py` | Wi-Fi version, first test: speech, camera and a round trip to the Mac server |
| `n80_client.py` | Wi-Fi version of the talking camera (phone side). Replaced by `n80/bt_camera.py` over Bluetooth, because the N80 can't join modern Wi-Fi |
| `fake_phone.py` | Pretends to be the Wi-Fi phone, to test `server.py`. Run from the project folder: `.venv/bin/python -m archive.fake_phone` |
| `bt_hello.py` + `bt_mac.py` | Can the N80 and the Mac talk over Bluetooth, without Wi-Fi? (phone side + Mac side) |
| `n80_ssh_setup.sh` | Preparing an Oracle cloud server so the N80 could log in over SSH (PuTTY for Symbian) |
