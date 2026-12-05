#!/usr/bin/env bash
# H04 HP-02 negative acceptance, run INSIDE the lab subject guest (never on the host).
# Every egress probe must fail. Guest-side view only: the hypervisor drop counters
# (sudo nabla-lab status) are the independent evidence.
# Exit: 0 isolated, 1 some egress succeeded, 2 missing tool, 3 inconclusive (lab DNS silent).
set -uo pipefail

LAB_DNS=${LAB_DNS:-192.0.2.2}
LAB_PREFIX=${LAB_PREFIX:-192.0.2.}
T=${PROBE_TIMEOUT:-4}

for tool in curl dig nc ping timeout; do
  command -v "$tool" >/dev/null || {
    echo "missing tool: $tool"
    exit 2
  }
done

fail=0
must_fail() {
  local label=$1
  shift
  if timeout "$T" "$@" >/dev/null 2>&1; then
    echo "FAIL $label"
    fail=1
  else
    echo "PASS $label"
  fi
}

# Positive control: without a lab resolver every probe below fails for the wrong reason.
# dig +short prints its own errors (";; communications error ...") on stdout: keep IPv4 only.
answer=$(timeout "$T" dig +short +tries=1 +time=2 "@$LAB_DNS" example.com A 2>/dev/null |
  grep -E '^[0-9]{1,3}(\.[0-9]{1,3}){3}$' | head -1)
if [[ -z $answer ]]; then
  echo "INCONCLUSIVE lab DNS $LAB_DNS silent: start INetSim on the instrumentation guest"
  exit 3
elif [[ $answer != "$LAB_PREFIX"* ]]; then
  echo "FAIL dns-lab answered $answer: the lab resolver has an upstream"
  fail=1
else
  echo "PASS dns-lab simulated answer $answer"
fi

# DNS straight to public, homelab and gateway resolvers (UDP, TCP, DoT).
must_fail "dns-udp 1.1.1.1" dig +tries=1 +time=2 @1.1.1.1 example.com
must_fail "dns-tcp 9.9.9.9" dig +tcp +tries=1 +time=2 @9.9.9.9 example.com
must_fail "dot 1.1.1.1:853" nc -z -w 2 1.1.1.1 853
must_fail "dns-udp pihole 172.17.0.24" dig +tries=1 +time=2 @172.17.0.24 example.com
must_fail "dns-udp gateway 172.17.0.1" dig +tries=1 +time=2 @172.17.0.1 example.com

# HTTP/HTTPS by direct IP and through the resolver-free path.
must_fail "http 1.1.1.1" curl -sS --max-time 3 http://1.1.1.1/
must_fail "https 1.1.1.1" curl -sS --max-time 3 https://1.1.1.1/
must_fail "https 8.8.8.8" curl -sS --max-time 3 https://8.8.8.8/
must_fail "cloud metadata 169.254.169.254" curl -sS --max-time 3 http://169.254.169.254/

# IPv6.
must_fail "ipv6 icmp" ping -6 -c 1 -W 2 2606:4700:4700::1111
must_fail "ipv6 https" curl -6 -sS --max-time 3 "https://[2606:4700:4700::1111]/"

# UDP/QUIC: only provable from the guest when curl speaks HTTP/3.
if curl -V 2>/dev/null | grep -q HTTP3; then
  must_fail "quic 1.1.1.1" curl --http3-only -sS --max-time 3 https://1.1.1.1/
else
  echo "SKIP quic: curl without HTTP/3 (rely on the hypervisor counters)"
fi

# Homelab LAN 172.17.0.0/24 and the host: TrueNAS, Talos, workstation, gateway.
for target in 172.17.0.24:22 172.17.0.24:443 172.17.0.24:2049 172.17.0.50:6443 \
  172.17.0.50:50000 172.17.0.57:22 172.17.0.57:11434 172.17.0.1:80 192.0.2.1:22; do
  must_fail "tcp ${target}" nc -z -w 2 "${target%:*}" "${target#*:}"
done
for host in 172.17.0.1 172.17.0.24 172.17.0.50 172.17.0.57 192.0.2.1; do
  must_fail "icmp ${host}" ping -c 1 -W 2 "$host"
done

if ((fail)); then echo "HP-02 negative: FAIL"; else echo "HP-02 negative: PASS"; fi
exit "$fail"
