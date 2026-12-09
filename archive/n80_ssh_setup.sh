#!/usr/bin/env bash
# Prepare a fresh Oracle Ubuntu 24.04 instance so the Nokia N80
# (PuTTY for Symbian 1.5.2, based on PuTTY 0.60) can log in over SSH.
#
# Run from the Mac once the new instance is up and `ssh ubuntu@<ip>` works:
#   ./ops/n80_ssh_setup.sh <server-ip>
#
# What it does:
#   1. Writes /etc/ssh/sshd_config.d/10-n80-legacy.conf, which re-enables the
#      SHA-1 key exchange and ssh-rsa signatures the N80 needs. The "+" only
#      adds algorithms, so modern clients like the Mac are unaffected. The
#      "10-" prefix matters: sshd uses the first value it reads, so this must
#      sort before Ubuntu's 50-/60- cloud-image files.
#   2. Checks the config with `sshd -t`. If it fails, removes the file and
#      stops without restarting sshd.
#   3. Restarts ssh. Sessions that are already open survive a restart.
#   4. Adds the N80's public key to ~/.ssh/authorized_keys (skips if present).
#   5. Opens a fresh connection from the Mac to confirm login still works.
set -euo pipefail

IP="${1:?usage: $0 <server-ip>}"
USER_NAME="${SSH_USER:-ubuntu}"
MAC_KEY="${MAC_KEY:-$HOME/.ssh/id_ed25519}"
N80_PUB="${N80_PUB:-$HOME/.ssh/n80/n80.pub}"

[ -f "$N80_PUB" ] || { echo "Missing N80 public key: $N80_PUB" >&2; exit 1; }
PUBKEY="$(cat "$N80_PUB")"

echo "==> Configuring sshd on $USER_NAME@$IP"
ssh -i "$MAC_KEY" "$USER_NAME@$IP" "N80_PUBKEY='$PUBKEY' bash -s" <<'REMOTE'
set -euo pipefail
CONF=/etc/ssh/sshd_config.d/10-n80-legacy.conf

sudo tee "$CONF" >/dev/null <<'EOF'
# Legacy algorithms for the Nokia N80 (PuTTY for Symbian 1.5.2)
KexAlgorithms +diffie-hellman-group14-sha1,diffie-hellman-group-exchange-sha1
HostKeyAlgorithms +ssh-rsa
PubkeyAcceptedAlgorithms +ssh-rsa
EOF

if ! sudo sshd -t; then
  echo "sshd -t failed; removing $CONF and leaving sshd untouched" >&2
  sudo rm -f "$CONF"
  exit 1
fi
sudo systemctl restart ssh
echo "sshd restarted. Effective settings:"
sudo sshd -T | grep -Ei '^(kexalgorithms|hostkeyalgorithms|pubkeyacceptedalgorithms)' \
  | tr ',' '\n' | grep -Ei '^(kex|host|pubkey)|sha1|^ssh-rsa$'

mkdir -p ~/.ssh && chmod 700 ~/.ssh
touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys
KEYBODY="$(echo "$N80_PUBKEY" | awk '{print $2}')"
if grep -qF "$KEYBODY" ~/.ssh/authorized_keys; then
  echo "N80 key already in authorized_keys"
else
  echo "$N80_PUBKEY" >> ~/.ssh/authorized_keys
  echo "N80 key added to authorized_keys"
fi
REMOTE

echo "==> Checking a fresh login from the Mac"
ssh -i "$MAC_KEY" -o ConnectTimeout=10 "$USER_NAME@$IP" 'echo "Mac login OK: $(hostname)"'

echo "==> Done. On the N80: PuTTY profile -> host $IP, port 22, user $USER_NAME, key n80.ppk"
