#!/usr/bin/env bash
# NetworkManager dispatcher, root-owned and explicitly installed via Ansible.
# Mitigate the recurring Intel I219-V (e1000e) "Detected Hardware Unit Hang" on
# eno1 by disabling TX segmentation and generic receive offload (the documented
# trigger). A NIC reset re-enables offload, so reapply on up / DHCP renewal /
# reapply. Apply only to the vetted eno1 link; never touch any other interface.
set -euo pipefail

iface="${1:-}"
action="${2:-}"
[[ "$iface" == "eno1" ]] || exit 0

case "$action" in
up | dhcp4-change | reapply) ;;
*) exit 0 ;;
esac

ethtool="/usr/sbin/ethtool"
[[ -x "$ethtool" ]] || ethtool="/sbin/ethtool"
[[ -x "$ethtool" ]] || exit 0

# Only toggle when an offload is still on, to avoid needless datapath churn.
if "$ethtool" -k eno1 2>/dev/null |
  grep -Eq '^(tcp-segmentation-offload|generic-segmentation-offload|generic-receive-offload): on'; then
  "$ethtool" -K eno1 tso off gso off gro off || exit 0
fi
exit 0
