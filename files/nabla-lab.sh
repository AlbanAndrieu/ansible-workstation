#!/usr/bin/env bash
# Lifecycle of the H04 HP-02/HP-10 isolated lab, installed by tasks/lab_vm.yml (tag lab_vm).
# Usage (root): nabla-lab preflight|start|halt|stop|restore|kill|status
#   start    preflight, XML guards, base checksums, firewall, network, fresh overlays, guests
#   halt     stop and undefine guests; retain overlays and firewall for private evidence
#   stop     halt guests and restore the clean snapshot (fresh overlays)
#   kill     kill switch: destroy and undefine guests and network, drop overlays and firewall
# Nothing is ever autostarted. docs/lab-vm-isolated.md
set -euo pipefail

CONF_DIR=${NABLA_LAB_CONF_DIR:-/etc/nabla-lab}
PROC=${NABLA_LAB_PROC:-/proc}
# shellcheck source=/dev/null
. "$CONF_DIR/lab.env"

die() {
  echo "nabla-lab: $*" >&2
  exit 1
}
virsh() { LC_ALL=C command virsh --connect qemu:///system "$@"; }

# A failed libvirt query is not proof of absence. Use the same fixed URI and
# locale for state checks; distinguish shut off from paused, crashed and unknown.
domain_exists() {
  local names
  names=$(virsh list --all --name) || die "cannot enumerate domains; isolation retained"
  grep -Fxq -- "$1" <<<"$names"
}

network_exists() {
  local names
  names=$(virsh net-list --all --name) || die "cannot enumerate networks; isolation retained"
  grep -Fxq -- "$NABLA_LAB_NETWORK" <<<"$names"
}

assert_guests_inactive() {
  local d state names
  names=$(virsh list --all --name) || die "cannot enumerate domains; isolation retained"
  for d in $NABLA_LAB_DOMAINS; do
    if grep -Fxq -- "$d" <<<"$names"; then
      state=$(virsh domstate "$d") || die "cannot establish state of $d"
      [[ $state == "shut off" ]] || die "$d is not confirmed shut off; overlays retained"
    fi
  done
}

# Stop and undefine only the declared guests. Check absence independently
# before touching disks, network or firewall, even when a command returns 0.
halt_guests() {
  local d state
  for d in $NABLA_LAB_DOMAINS; do
    if domain_exists "$d"; then
      state=$(virsh domstate "$d") || die "cannot establish state of $d"
      if [[ $state != "shut off" ]]; then
        virsh destroy "$d" || die "cannot stop $d; isolation retained"
      fi
      if domain_exists "$d"; then
        state=$(virsh domstate "$d") || die "cannot establish state of $d"
        [[ $state == "shut off" ]] ||
          die "$d is not confirmed shut off; isolation retained"
        virsh undefine "$d" "$@" || die "cannot undefine $d; isolation retained"
      fi
    fi
  done
  for d in $NABLA_LAB_DOMAINS; do
    if domain_exists "$d"; then
      die "$d still defined; isolation retained"
    fi
  done
  echo "lab guests absent; overlays and isolation retained"
}

preflight() {
  local avail need cpus load disk
  avail=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' "$PROC/meminfo")
  need=$((NABLA_LAB_MEMORY_MIB + NABLA_LAB_MIN_FREE_AFTER_MIB))
  [[ $avail -ge $need ]] || die "RAM: ${avail} MiB available < ${need} MiB (guests + reserve)"
  cpus=$(nproc)
  load=$(cut -d' ' -f1 "$PROC/loadavg")
  awk -v l="$load" -v c="$cpus" -v m="$NABLA_LAB_MAX_LOAD_PER_CPU" 'BEGIN {exit !(l / c <= m)}' ||
    die "CPU: load ${load} on ${cpus} CPUs above ${NABLA_LAB_MAX_LOAD_PER_CPU} per CPU"
  disk=$(df --output=avail -BG "$NABLA_LAB_DIR" | tail -1 | tr -dc 0-9)
  [[ $disk -ge $NABLA_LAB_MIN_DISK_GIB ]] || die "disk: ${disk} GiB free < ${NABLA_LAB_MIN_DISK_GIB} GiB"
  echo "preflight ok: RAM ${avail}/${need} MiB, load ${load} on ${cpus} CPUs, disk ${disk} GiB"
}

# The rendered XML is the contract: refuse anything that would bridge the lab to the host or LAN.
check_xml() {
  local d
  if grep -Eq '<(forward|ip|dns|dhcp|route)[ />]|ipv6=' "$CONF_DIR/network.xml"; then
    die "network.xml forwards, routes or gives the host an address"
  fi
  for d in $NABLA_LAB_DOMAINS; do
    if grep -Eq '<(filesystem|hostdev|redirdev|smartcard|graphics|channel|shmem|vsock|tpm)[ />]' "$CONF_DIR/$d.xml"; then
      die "$d.xml shares a host path, device or channel"
    fi
    if [[ $(grep -c '<interface ' "$CONF_DIR/$d.xml") != 1 ]] ||
      ! grep -q "<source network='$NABLA_LAB_NETWORK'/>" "$CONF_DIR/$d.xml"; then
      die "$d.xml must have one interface, on $NABLA_LAB_NETWORK only"
    fi
  done
}

restore() {
  local d
  assert_guests_inactive
  for d in $NABLA_LAB_DOMAINS; do
    rm -f "$NABLA_LAB_DIR/run/$d.qcow2"
    qemu-img create -q -f qcow2 -F qcow2 -b "$NABLA_LAB_DIR/base/$d.qcow2" "$NABLA_LAB_DIR/run/$d.qcow2"
  done
  echo "clean snapshot restored (fresh overlays)"
}

start() {
  local d
  preflight
  check_xml
  assert_guests_inactive
  [[ -c /dev/kvm ]] || die "/dev/kvm missing"
  [[ $(grep -c . "$CONF_DIR/base.sha256" || true) == $(wc -w <<<"$NABLA_LAB_DOMAINS") ]] ||
    die "record every base image SHA-256 (base_sha256) first"
  sha256sum --quiet --strict --check "$CONF_DIR/base.sha256" || die "a base image no longer matches its SHA-256"
  for d in $NABLA_LAB_DOMAINS; do
    chmod 0444 "$NABLA_LAB_DIR/base/$d.qcow2"
  done
  nft -f "$CONF_DIR/lab.nft"
  virsh net-info "$NABLA_LAB_NETWORK" >/dev/null 2>&1 || virsh net-define "$CONF_DIR/network.xml"
  virsh net-autostart --disable "$NABLA_LAB_NETWORK" >/dev/null
  [[ $(virsh net-info "$NABLA_LAB_NETWORK" | awk '/^Active:/ {print $2}') == yes ]] ||
    virsh net-start "$NABLA_LAB_NETWORK"
  sysctl -qw "net.ipv6.conf.$NABLA_LAB_BRIDGE.disable_ipv6=1"
  [[ -z $(ip -o addr show dev "$NABLA_LAB_BRIDGE") ]] || die "the host has an address on $NABLA_LAB_BRIDGE"
  restore
  for d in $NABLA_LAB_DOMAINS; do
    # The rendered XML has no UUID: a leftover definition would make define fail.
    if virsh dominfo "$d" >/dev/null 2>&1; then
      [[ $(virsh domstate "$d") == "shut off" ]] || die "$d is still running: sudo nabla-lab stop"
      virsh undefine "$d" >/dev/null
    fi
    virsh define "$CONF_DIR/$d.xml" >/dev/null
    virsh autostart --disable "$d" >/dev/null
    virsh start "$d"
  done
  echo "console: sudo virsh console <guest>; after the run: sudo nabla-lab stop"
}

stop() {
  halt_guests
  restore
}

kill_switch() {
  local d active tables family
  halt_guests --snapshots-metadata
  if network_exists; then
    active=$(virsh net-info "$NABLA_LAB_NETWORK" | awk '/^Active:/ {print $2}') ||
      die "cannot establish network state; isolation retained"
    case "$active" in
    yes) virsh net-destroy "$NABLA_LAB_NETWORK" || die "cannot stop network; isolation retained" ;;
    no) ;;
    *) die "unknown network state; isolation retained" ;;
    esac
    if network_exists; then
      active=$(virsh net-info "$NABLA_LAB_NETWORK" | awk '/^Active:/ {print $2}') ||
        die "cannot establish network state; isolation retained"
      [[ $active == no ]] || die "network still active; isolation retained"
      virsh net-undefine "$NABLA_LAB_NETWORK" || die "cannot undefine network; isolation retained"
    fi
  fi
  if network_exists; then
    die "network still defined; isolation retained"
  fi
  # Only after confirmed absence of guests and network may isolation be removed.
  tables=$(nft list tables) || die "cannot enumerate firewall tables"
  for family in bridge inet; do
    if grep -Fxq "table $family nabla_lab" <<<"$tables"; then
      nft delete table "$family" nabla_lab || die "cannot remove lab firewall table"
    fi
  done
  tables=$(nft list tables) || die "cannot verify firewall cleanup"
  if grep -Eq '^table (bridge|inet) nabla_lab$' <<<"$tables"; then
    die "lab firewall cleanup incomplete"
  fi
  for d in $NABLA_LAB_DOMAINS; do
    rm -f "$NABLA_LAB_DIR/run/$d.qcow2"
  done
  echo "kill switch done: guests, network, overlays and firewall removed; base images kept"
}

status() {
  local d
  for d in $NABLA_LAB_DOMAINS; do
    echo "$d: $(virsh domstate "$d" 2>/dev/null || echo undefined)"
  done
  # Drop counters are the hypervisor-side HP-02 evidence: they must not grow from lab traffic.
  nft list table bridge nabla_lab 2>/dev/null || echo "firewall: not loaded"
  nft list table inet nabla_lab 2>/dev/null || true
}

# Serialize only lifecycle mutations from this script. Direct libvirt/root
# operations remain outside this lock and must not run concurrently.
case ${1:-} in
start | halt | stop | restore | kill)
  [[ ! -L "$CONF_DIR/lifecycle.lock" ]] || die "invalid lifecycle lock"
  (
    umask 077
    : >>"$CONF_DIR/lifecycle.lock"
  )
  exec 9>>"$CONF_DIR/lifecycle.lock"
  flock -n 9 || die "another lab lifecycle operation is in progress"
  ;;
esac

case ${1:-} in
preflight) preflight ;;
start) start ;;
halt) halt_guests ;;
stop) stop ;;
restore) restore ;;
kill) kill_switch ;;
status) status ;;
*) die "usage: nabla-lab preflight|start|halt|stop|restore|kill|status" ;;
esac
