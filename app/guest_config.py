"""Native libvirt and NoCloud configuration shared by the API and base VM."""

import hashlib
import json
from pathlib import Path
import subprocess
from xml.sax.saxutils import escape, quoteattr


def mac_address(name):
    suffix = hashlib.blake2s(name.encode(), digest_size=3).hexdigest()
    return "52:54:00:" + ":".join(suffix[i:i + 2] for i in range(0, len(suffix), 2))


def domain_xml(name, cpus, ram_mb, disk, seed):
    return f"""<domain type="kvm">
  <name>{escape(name)}</name>
  <memory unit="MiB">{ram_mb}</memory>
  <vcpu>{cpus}</vcpu>
  <os><type arch="x86_64" machine="pc">hvm</type><boot dev="hd"/></os>
  <features><acpi/><apic/><pmu state="off"/><kvm><hidden state="on"/></kvm></features>
  <cpu mode="host-passthrough"><feature policy="disable" name="tsc-deadline"/></cpu>
  <clock offset="utc"><timer name="kvmclock" present="no"/></clock>
  <on_reboot>restart</on_reboot>
  <devices>
    <disk type="file" device="disk">
      <driver name="qemu" type="qcow2"/>
      <source file={quoteattr(str(disk))}/><target dev="vda" bus="virtio"/>
    </disk>
    <disk type="file" device="cdrom">
      <driver name="qemu" type="raw"/>
      <source file={quoteattr(str(seed))}/><target dev="hda" bus="ide"/><readonly/>
    </disk>
    <interface type="network">
      <mac address="{mac_address(name)}"/><source network="default"/><model type="virtio"/>
    </interface>
    <serial type="pty"><target port="0"/></serial>
  </devices>
</domain>"""


def write_seed(directory, name, hostname, user_data):
    folder = Path(directory)
    seed, user, meta, network = (folder / file for file in ("seed.iso", "user-data", "meta-data", "network-config"))
    user.write_text(user_data, encoding="utf-8")
    meta.write_text(json.dumps({"instance-id": name, "local-hostname": hostname}), encoding="utf-8")
    network.write_text(json.dumps({
        "version": 2,
        "ethernets": {"guest": {"match": {"macaddress": mac_address(name)}, "dhcp4": True,
                                "dhcp6": False, "dhcp-identifier": "mac", "optional": True}},
    }), encoding="utf-8")
    result = subprocess.run(["cloud-localds", "--network-config", network, seed, user, meta],
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"cloud-localds: {result.stderr.strip()}")
    return seed
