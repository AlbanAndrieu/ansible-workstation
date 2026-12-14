#!/usr/bin/env bash
# Build the W15 lab base images (docs/lab-vm-isolated.md) from a verified Ubuntu cloud image.
# Usage (root, libguestfs needs to read /boot/vmlinuz): lab-vm-build-images.sh WORKDIR
#   WORKDIR holds ubuntu-26.04-server-cloudimg-amd64.img (GPG and SHA-256 checked first);
#   it receives the two qcow2 images and base.sha256.txt for base_sha256.
# No account, password, SSH key or token goes into the images: the subject runs HP-02 once
# at first boot and logs to ttyS0 and /var/log/hp02.log (read with virt-cat --format=qcow2).
set -euo pipefail

WORK=${1:?usage: lab-vm-build-images.sh WORKDIR}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
HP02="$ROOT/files/lab-hp02-negative-test.sh"
PROXY=${NABLA_LAB_WITH_MITMPROXY:-NO}
case "$PROXY" in YES|NO) ;; *) echo "NABLA_LAB_WITH_MITMPROXY must be YES or NO" >&2; exit 2 ;; esac
guest_pkgs=(inetsim auditd dnsmasq)
if [[ $PROXY == YES ]]; then
  guest_pkgs+=(mitmproxy)
fi
SRC=ubuntu-26.04-server-cloudimg-amd64.img
LAB_DNS=192.0.2.2
export LIBGUESTFS_BACKEND=direct
cd "$WORK"
[[ -f $SRC ]] || {
  echo "missing $WORK/$SRC" >&2
  exit 1
}

netplan() { # $1 mac, $2 address, $3 optional nameserver; no route on purpose
  local ns=""
  [[ -n ${3:-} ]] && ns=$'\n      nameservers: {addresses: ['"$3"']}'
  cat <<EOF
network:
  version: 2
  ethernets:
    lab0:
      match: {macaddress: "$1"}
      set-name: lab0
      dhcp4: false
      dhcp6: false
      accept-ra: false
      link-local: []
      addresses: [$2/24]$ns
EOF
}

# shortcut: on this workstation the libguestfs appliance gets no DHCP lease from passt, so
# packages come from a local repo of .debs fetched with the host's signed APT sources
# (same release). Upgrade to --install once the appliance network works.
guest_packages() { # recursive Depends of the guest packages, real packages only
  local p
  apt-cache depends --recurse --no-recommends --no-suggests --no-conflicts --no-breaks \
    --no-replaces --no-enhances "${guest_pkgs[@]}" | grep -E '^[a-z0-9]' | sort -u |
    while read -r p; do
      apt-cache show "$p" >/dev/null 2>&1 && echo "$p"
    done
}
mkdir -p debs
(
  cd debs
  mapfile -t pkgs < <(guest_packages)
  apt-get download "${guest_pkgs[@]}" "${pkgs[@]}" >/dev/null
  apt-ftparchive packages . >Packages
)

netplan 52:54:00:4e:4c:02 "$LAB_DNS" >instr-netplan.yaml
netplan 52:54:00:4e:4c:10 192.0.2.10 "$LAB_DNS" >subj-netplan.yaml
cat >hp02-firstboot.sh <<EOF
#!/bin/bash
# Wait for a real IPv4 answer from the lab resolver (dig +short prints errors on stdout).
for _ in \$(seq 60); do
  dig +short +tries=1 +time=2 @$LAB_DNS example.com A | grep -qE '^[0-9]{1,3}(\.[0-9]{1,3}){3}\$' && break
  sleep 3
done
{ echo "=== HP-02 BEGIN \$(date -u +%FT%TZ)"; /usr/local/bin/hp02-negative-test.sh; echo "=== HP-02 EXIT \$?"; } 2>&1 |
  tee /var/log/hp02.log >/dev/ttyS0
EOF

common=(--no-network
  --run-command 'touch /etc/cloud/cloud-init.disabled'
  --run-command 'rm -f /etc/netplan/*.yaml'
  --run-command 'systemctl disable ssh.socket ssh.service snapd.service snapd.socket 2>/dev/null || true')
local_apt='apt-get -o Dir::Etc::SourceList=/etc/apt/sources.list.d/lab-local.list -o Dir::Etc::SourceParts=/dev/null'

rm -f nabla-lab-instrumentation.qcow2 nabla-lab-subject.qcow2
cp --reflink=auto "$SRC" nabla-lab-instrumentation.qcow2
cp --reflink=auto "$SRC" nabla-lab-subject.qcow2

# Instrumentation: INetSim (HTTP/HTTPS/SMTP...) + dnsmasq for DNS. INetSim 1.3.2 DNS stays
# silent with the current Net::DNS, so dnsmasq answers every name with the lab address and
# never forwards. The sed only touches the commented directives that carry a value.
# shellcheck disable=SC2016 # the single-quoted checks run inside the guest
virt-customize -a nabla-lab-instrumentation.qcow2 "${common[@]}" \
  --copy-in debs:/tmp \
  --write '/etc/apt/sources.list.d/lab-local.list:deb [trusted=yes] file:/tmp/debs ./' \
  --run-command "$local_apt update && DEBIAN_FRONTEND=noninteractive $local_apt install -y --no-install-recommends ${guest_pkgs[*]}" \
  --run-command 'rm -rf /tmp/debs /etc/apt/sources.list.d/lab-local.list /var/lib/apt/lists/_tmp_debs_*' \
  --upload instr-netplan.yaml:/etc/netplan/01-lab.yaml --chmod 0600:/etc/netplan/01-lab.yaml \
  --run-command "sed -i -E 's/^#?service_bind_address[[:space:]]+[0-9].*/service_bind_address $LAB_DNS/; s/^#?dns_default_ip[[:space:]]+[0-9].*/dns_default_ip $LAB_DNS/; s/^start_service dns\$/#start_service dns/' /etc/inetsim/inetsim.conf" \
  --write "/etc/dnsmasq.d/lab.conf:listen-address=$LAB_DNS
bind-interfaces
no-resolv
no-hosts
address=/#/$LAB_DNS
log-queries
" \
  --run-command 'systemctl enable inetsim auditd dnsmasq' \
  --run-command 'test $(grep -cE "^(service_bind_address|dns_default_ip) " /etc/inetsim/inetsim.conf) -eq 2' \
  --run-command 'grep -qx "#start_service dns" /etc/inetsim/inetsim.conf' \
  --hostname nabla-lab-instrumentation

# Optional pilot only: the unit has no Install section and is never enabled.
# Install into the guest image, never into the workstation or TrueNAS.
if [[ $PROXY == YES ]]; then
  virt-customize -a nabla-lab-instrumentation.qcow2 --no-network \
    --mkdir /usr/local/share/nabla-lab \
    --upload "$ROOT/files/deception/mitmproxy-synthetic.py":/usr/local/share/nabla-lab/mitmproxy-synthetic.py \
    --chmod 0644:/usr/local/share/nabla-lab/mitmproxy-synthetic.py \
    --upload "$ROOT/files/deception/nabla-lab-proxy.service":/etc/systemd/system/nabla-lab-proxy.service \
    --chmod 0644:/etc/systemd/system/nabla-lab-proxy.service \
    --run-command 'test -x /usr/bin/mitmdump && /usr/bin/mitmdump --version'
fi

# Subject: curl, dig, nc and ping already ship in the Ubuntu cloud image.
virt-customize -a nabla-lab-subject.qcow2 "${common[@]}" \
  --upload subj-netplan.yaml:/etc/netplan/01-lab.yaml --chmod 0600:/etc/netplan/01-lab.yaml \
  --upload "$HP02":/usr/local/bin/hp02-negative-test.sh --chmod 0755:/usr/local/bin/hp02-negative-test.sh \
  --firstboot hp02-firstboot.sh \
  --hostname nabla-lab-subject

sha256sum nabla-lab-instrumentation.qcow2 nabla-lab-subject.qcow2 | tee base.sha256.txt
