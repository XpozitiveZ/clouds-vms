#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
BASE=/var/lib/libvirt/images/clouds
IMG_URL=${IMG_URL:-https://cloud-images.ubuntu.com/resolute/current/resolute-server-cloudimg-amd64.img}
IMG="$BASE/images/$(basename "$IMG_URL")"
KEY=${SSH_PUB_KEY_FILE:-$HOME/.ssh/id_ed25519.pub}
work="$BASE/base"

[ -f "$KEY" ] || { echo "no SSH public key: $KEY" >&2; exit 1; }
mkdir -p "$BASE/images" "$work"
[ -f "$IMG" ] || wget -O "$IMG" "$IMG_URL"
format=$(qemu-img info --output=json "$IMG" | jq -er .format)
qemu-img create -f qcow2 -F "$format" -b "$IMG" "$work/disk.qcow2" 10G

python3 - "$work" "$KEY" <<'PY'
import json
from pathlib import Path
import sys

from app.guest_config import domain_xml, write_seed

folder, public_key = map(Path, sys.argv[1:])
name = "base-vm"
user_data = "#cloud-config\nhostname: base-vm\nusers: [default]\nssh_authorized_keys: "
user_data += json.dumps([public_key.read_text().strip()]) + "\n"
seed = write_seed(folder, name, name, user_data)
(folder / "domain.xml").write_text(domain_xml(name, 1, 1024, folder / "disk.qcow2", seed), encoding="utf-8")
PY

virsh -c qemu:///system define "$work/domain.xml"
virsh -c qemu:///system start base-vm
