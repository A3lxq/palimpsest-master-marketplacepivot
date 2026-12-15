#!/bin/bash
set -e

: "${CTF_SECRET:?CTF_SECRET must be set}"
export CTF_SECRET

flag() { python3 /opt/generate_flags.py "$1"; }

SVC_PASSWORD="Pivot2022!"  # fixed/narrative -- discoverable via /api/account IDOR refresher, same for every team by design
export SVC_PASSWORD

echo "[*] Initializing Palimpsest Retail -- Build Four (the marketplace pivot)..."

# --- 'pivot_svc' Linux account: the SSH foothold ------------------------
if ! id pivot_svc &>/dev/null; then
    useradd -m -s /bin/bash pivot_svc
fi
echo "pivot_svc:${SVC_PASSWORD}" | chpasswd
mkdir -p /run/sshd

# --- Undocumented refresher: info disclosure that leads straight into
# --- the IDOR (flag 1 is embedded in the account-2 response, not here) --
mkdir -p /srv/archive
cat << EOF > /srv/archive/pivot_notes_draft.txt
Build Four internal changelog draft (never meant to be public).
- Onboarded third-party sellers, new seller dashboard + image upload
- Retired the old customer-notes export, replaced with per-account API
- Internal ops account is still account id 2 on the new API -- same
  numbering as every relaunch before this one, nobody ever changes it
EOF
chmod -R a+rX /srv/archive

# --- pivot_svc's home: SSH foothold (flag 7) + GTFOBins hint (flag 8) ---
HOME_DIR="/home/pivot_svc"
echo "$(flag 7)" > "$HOME_DIR/user.txt"

cat << EOF > "$HOME_DIR/notes.txt"
To-do:
- Stop reusing the pivot service password everywhere (yeah, right).
- Ops gave me passwordless sudo on 'tar' ages ago so I can grab a
  quick backup of the ops logs without bugging anyone for root.
  Never got around to asking for anything narrower.

Flag 8: $(flag 8)
EOF
chown -R pivot_svc:pivot_svc "$HOME_DIR"
chmod 600 "$HOME_DIR/user.txt"
chmod 644 "$HOME_DIR/notes.txt"

# --- A root-only log, reachable via the 'tar' GTFOBins trick (flag 9) ---
mkdir -p /var/log
cat << EOF > /var/log/palimpsest_ops.log
[ops] Build Four shipped the marketplace pivot, same cut corners as before
[ops] pivot_svc password unchanged since deployment

Flag 9: $(flag 9)
EOF
chown root:root /var/log/palimpsest_ops.log
chmod 600 /var/log/palimpsest_ops.log

# --- sudoers: pivot_svc may run 'tar' as root, no password --------------
cat << 'EOF' > /etc/sudoers.d/pivot_svc
pivot_svc ALL=(ALL) NOPASSWD: /usr/bin/tar
EOF
chmod 440 /etc/sudoers.d/pivot_svc

# --- Final root flag (flag 10) -------------------------------------------
mkdir -p /root
echo "$(flag 10)" > /root/root.txt
chmod 600 /root/root.txt

ssh-keygen -A

cd /app && python3 app.py &

exec /usr/sbin/sshd -D -e
