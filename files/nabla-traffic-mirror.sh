#!/usr/bin/env bash
# W04: copy the workstation's traffic, except what goes to or comes from TrueNAS, to TrueNAS
# in VXLAN (UDP 4789). Suricata and ntopng capture br0 there and decode VXLAN (probe 29/11/2026),
# so TrueNAS needs no new interface. TrueNAS traffic is excluded: br0 already sees it, NFS would
# double, and the VXLAN packets themselves go to TrueNAS (no mirror loop).
# Usage: nabla-traffic-mirror up|down|status. NABLA_MIRROR_DRY_RUN=1 prints the commands.
set -euo pipefail

IFACE="${NABLA_MIRROR_IFACE:-eno1}"
COLLECTOR="${NABLA_MIRROR_COLLECTOR:-172.17.0.24}"
VNI="${NABLA_MIRROR_VNI:-4242}"
# The copies are shaped on the VXLAN device only: real traffic is never policed.
RATE="${NABLA_MIRROR_RATE:-200mbit}"
DEV=nabmirror0
PRIOS=(4901 4902 4903)

[[ "$IFACE" =~ ^[a-zA-Z0-9_.-]{1,15}$ ]] || {
  echo "invalid interface: $IFACE" >&2
  exit 2
}
[[ "$COLLECTOR" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || {
  echo "invalid collector: $COLLECTOR" >&2
  exit 2
}
if ! [[ "$VNI" =~ ^[0-9]{1,8}$ ]] || ((VNI < 1 || VNI > 16777215)); then
  echo "invalid VNI: $VNI" >&2
  exit 2
fi
[[ "$RATE" =~ ^[0-9]+(kbit|mbit|gbit)$ ]] || {
  echo "invalid rate: $RATE" >&2
  exit 2
}

run() {
  if [[ "${NABLA_MIRROR_DRY_RUN:-0}" == 1 ]]; then echo "$*"; else "$@"; fi
}

down() {
  local dir prio
  for dir in ingress egress; do
    for prio in "${PRIOS[@]}"; do
      run tc filter del dev "$IFACE" "$dir" prio "$prio" 2>/dev/null || true
    done
  done
  run ip link del "$DEV" 2>/dev/null || true
}

up() {
  local dir
  down
  run ip link add "$DEV" type vxlan id "$VNI" remote "$COLLECTOR" dstport 4789 dev "$IFACE" nolearning
  run ip link set "$DEV" up
  run tc qdisc replace dev "$DEV" root tbf rate "$RATE" burst 256kb latency 50ms
  # clsact may already exist (another tool): keep it and its filters.
  run tc qdisc add dev "$IFACE" clsact 2>/dev/null || true
  for dir in ingress egress; do
    # Lower prio runs first: TrueNAS traffic stops here, everything else is mirrored.
    run tc filter add dev "$IFACE" "$dir" prio 4901 protocol ip flower dst_ip "$COLLECTOR" action pass
    run tc filter add dev "$IFACE" "$dir" prio 4902 protocol ip flower src_ip "$COLLECTOR" action pass
    run tc filter add dev "$IFACE" "$dir" prio 4903 protocol all matchall action mirred egress mirror dev "$DEV"
  done
}

status() {
  run ip -d -s link show "$DEV"
  run tc -s filter show dev "$IFACE" ingress
  run tc -s filter show dev "$IFACE" egress
}

case "${1:-}" in
up) up ;;
down) down ;;
status) status ;;
*)
  echo "usage: $0 up|down|status" >&2
  exit 2
  ;;
esac
