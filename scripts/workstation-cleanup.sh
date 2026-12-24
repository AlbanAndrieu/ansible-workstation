#!/usr/bin/env bash
# Workstation cleanup around BleachBit (operator tool, not part of the role).
# Replaces the rm -Rf chains of nabla/env/linux/cleanup-*.sh with BleachBit
# built-in cleaners plus files/bleachbit/workstation_dev.xml (CleanerML).
#
# Usage: bash scripts/workstation-cleanup.sh [check|apply|periodic|apply-system|timer-install|timer-remove]
#   check (default) read-only: disk usage, cleaner availability, preview.
#   apply           user caches only: install the custom cleaner, then
#                   bleachbit --clean. No sudo.
#   periodic        what the weekly user timer runs: developer caches and
#                   tool prunes only, never browser/editor caches of open apps.
#   timer-install   install and start the weekly systemd --user timer.
#   timer-remove    stop and remove it.
#   apply and periodic also prune the agent scratch under $OPS_ROOT/*-ops:
#                   tmp files and, in clones idle for OPS_RETENTION_DAYS,
#                   regenerable dirs (.venv, node_modules...). Never a clone.
#   apply-system    explicit sudo: apt caches, disabled snap revisions,
#                   journald size, unused flatpaks, optional motion retention.
# Never deletes profiles, installed tools (mise), credentials, databases,
# Docker containers or volumes, audit logs, or Trash unless opted in.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
ACTION="${1:-check}"

CLEANER_SRC="$ROOT/files/bleachbit/workstation_dev.xml"
CLEANER_DST="${XDG_CONFIG_HOME:-$HOME/.config}/bleachbit/cleaners/workstation_dev.xml"
# Space-separated opt-ins, e.g. "system.trash workstation_dev.maven_repository".
EXTRA_CLEANERS="${EXTRA_CLEANERS:-}"
# Matches SystemMaxUse in files/etc/systemd/journald.conf.d/size.conf.
JOURNAL_MAX="${JOURNAL_MAX:-2G}"
APT_AUTOREMOVE="${APT_AUTOREMOVE:-0}"
# Opt-in: also remove Docker images unused for this many days (re-pullable;
# a local-only image would have to be rebuilt).
DOCKER_UNUSED_IMAGE_DAYS="${DOCKER_UNUSED_IMAGE_DAYS:-}"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
MOTION_DIR="${MOTION_DIR:-/workspace/Dropbox/motion}"
MOTION_RETENTION_DAYS="${MOTION_RETENTION_DAYS:-}"
# Scratch of the agents (~/w/<repo>-ops/{tmp,clones}), on /workspace: the weekly
# timer never covered it, and the disk reached 85 % on 13/12/2026.
OPS_ROOT="${OPS_ROOT:-$HOME/w}"
OPS_RETENTION_DAYS="${OPS_RETENTION_DAYS:-7}"
OPS_REGENERABLE=(.venv .tox node_modules .mypy_cache .pytest_cache .ruff_cache .direnv .next .turbo)

# Regenerable caches only. Each id is skipped when this BleachBit lacks it.
USER_CLEANERS=(
  vscode.cache
  google_chrome.cache
  google_chrome.ai
  firefox.cache
  thunderbird.cache
  thumbnails.cache
  claude.cache
  claude.logs
  claude.tmp
  claude.shell_snapshots
  workstation_dev.python_caches
  workstation_dev.node_caches
  workstation_dev.editor_extras
  workstation_dev.chrome_component_caches
  workstation_dev.ansible_tmp
)
# Options backed by an external command: selected only when it is on PATH.
# The weekly timer: caches nobody holds open, unlike browser and editor caches.
PERIODIC_CLEANERS=(
  thumbnails.cache
  workstation_dev.python_caches
  workstation_dev.node_caches
  workstation_dev.ansible_tmp
)
TOOL_CLEANERS=(
  "brew:workstation_dev.brew_cleanup"
  "go:workstation_dev.go_build_cache"
  "uv:workstation_dev.uv_cache"
  "pre-commit:workstation_dev.pre_commit_gc"
  "docker:workstation_dev.docker_build"
)
SYSTEM_CLEANERS=(apt.clean apt.autoclean snap.disabled)
# Never accepted, even as opt-in: data loss, credential loss or audit loss.
DENIED_REGEX='(\.passwords$|^system\.(free_disk_space|memory|custom)$|^journald\.clean$)'

info() { printf 'INFO: %s\n' "$*"; }
pass() { printf 'PASS: %s\n' "$*"; }
refuse() {
  printf 'REFUSED: %s\n' "$*" >&2
  exit 2
}
have() { command -v "$1" >/dev/null 2>&1; }

case "$ACTION" in
check | apply | periodic | apply-system | timer-install | timer-remove) ;;
*)
  printf 'Usage: %s {check|apply|periodic|apply-system|timer-install|timer-remove}\n' "$0" >&2
  exit 2
  ;;
esac

if [ "$(id -u)" -eq 0 ]; then
  refuse "run as your user; apply-system calls sudo for each system step"
fi
for id in $EXTRA_CLEANERS; do
  [[ "$id" =~ ^[a-z0-9_]+\.[a-z0-9_]+$ ]] ||
    refuse "EXTRA_CLEANERS entries must be cleaner.option ids"
  if [[ "$id" =~ $DENIED_REGEX ]]; then
    refuse "$id is never allowed by this tool"
  fi
done
[[ "$JOURNAL_MAX" =~ ^[0-9]+[KMG]$ ]] || refuse "JOURNAL_MAX must look like 500M"
[[ "$APT_AUTOREMOVE" =~ ^[01]$ ]] || refuse "APT_AUTOREMOVE must be 0 or 1"
if [ -n "$DOCKER_UNUSED_IMAGE_DAYS" ]; then
  [[ "$DOCKER_UNUSED_IMAGE_DAYS" =~ ^[1-9][0-9]*$ ]] ||
    refuse "DOCKER_UNUSED_IMAGE_DAYS must be a positive integer"
fi
if [ -n "$MOTION_RETENTION_DAYS" ]; then
  [[ "$MOTION_RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]] ||
    refuse "MOTION_RETENTION_DAYS must be a positive integer"
fi
[[ "$OPS_RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]] ||
  refuse "OPS_RETENTION_DAYS must be a positive integer"

AVAILABLE=""
load_available() {
  AVAILABLE="$(bleachbit --list-cleaners 2>/dev/null || true)"
}

# Print the wanted ids that this BleachBit provides, one per line.
select_available() {
  local id
  for id in "$@"; do
    if printf '%s\n' "$AVAILABLE" | grep -qxF -- "$id"; then
      printf '%s\n' "$id"
    else
      info "skipped (not provided by this BleachBit or cleaner not installed): $id" >&2
    fi
  done
}

wanted_user_cleaners() {
  local entry id
  if [ "$ACTION" = periodic ]; then
    printf '%s\n' "${PERIODIC_CLEANERS[@]}"
  else
    printf '%s\n' "${USER_CLEANERS[@]}"
  fi
  for entry in "${TOOL_CLEANERS[@]}"; do
    if have "${entry%%:*}"; then
      printf '%s\n' "${entry#*:}"
    fi
  done
  for id in $EXTRA_CLEANERS; do
    printf '%s\n' "$id"
  done
}

summary_tail() { tail -n 4; }

report_usage() {
  local path
  echo "--- disk"
  df -h / "$HOME" 2>/dev/null | awk 'NR == 1 || !seen[$0]++'
  echo "--- largest cache locations (read-only)"
  for path in "$HOME/.cache" "$HOME/.npm" "$HOME/.m2" "$HOME/.config/Code" \
    "$HOME/.config/Cursor" "$HOME/.config/google-chrome" \
    "$HOME/.local/share/Trash"; do
    [ -e "$path" ] && du -sh -- "$path" 2>/dev/null || true
  done
  if have docker; then
    echo "--- docker (images/build cache only are cleaned; never volumes)"
    docker system df 2>/dev/null || true
  fi
}

check_cleaner_install() {
  local target
  if [ ! -f "$CLEANER_DST" ]; then
    info "custom cleaner not installed yet (apply installs it): $CLEANER_DST"
    echo "--- custom cleaner targets (read-only sizes)"
    grep -oE 'path="[^"]+"' "$CLEANER_SRC" | sed -E 's/^path="(.*)"$/\1/' |
      while read -r target; do
        target="${target/#\~/$HOME}"
        [ -e "$target" ] && du -sh -- "$target" 2>/dev/null || true
      done
  elif cmp -s "$CLEANER_SRC" "$CLEANER_DST"; then
    pass "custom cleaner up to date"
  else
    info "custom cleaner differs from the repository copy (apply updates it)"
  fi
}

run_user() {
  local -a selection
  if ! have bleachbit; then
    [ "$ACTION" = check ] || refuse "bleachbit is not installed (tasks/workstation.yml installs it)"
    info "bleachbit not installed: preview skipped"
    return
  fi
  load_available
  mapfile -t selection < <(wanted_user_cleaners | sort -u)
  mapfile -t selection < <(select_available "${selection[@]}")
  if [ "${#selection[@]}" -eq 0 ]; then
    info "no cleaner selected"
    return
  fi
  if [ "$ACTION" = check ]; then
    echo "--- bleachbit --preview (${#selection[@]} options)"
    bleachbit --preview "${selection[@]}" 2>&1 | summary_tail
  else
    echo "--- bleachbit --clean (${#selection[@]} options)"
    bleachbit --clean "${selection[@]}" 2>&1 | summary_tail
  fi
}

prune_unused_docker_images() {
  [ -n "$DOCKER_UNUSED_IMAGE_DAYS" ] && have docker || return 0
  # « until » porte sur la date de création de l'image, pas sur son dernier usage.
  echo "--- docker images without a container, created over ${DOCKER_UNUSED_IMAGE_DAYS}d ago"
  docker image prune --all --force --filter "until=$((DOCKER_UNUSED_IMAGE_DAYS * 24))h"
}

# A clone is idle when its git index (checkout, add, commit) is older than the
# retention. Worktrees (.git file) are skipped: their state lives elsewhere.
idle_ops_clones() {
  local index
  for index in "$OPS_ROOT"/*-ops/clones/*/.git/index "$OPS_ROOT"/*-ops/clones/*/*/.git/index; do
    [ -f "$index" ] || continue
    [ -n "$(find "$index" -mtime -"$OPS_RETENTION_DAYS" -print -quit)" ] ||
      dirname "$(dirname "$index")"
  done
}

# Go's module cache is written read-only (0555 dirs): on 20/12/2026 it made
# find -delete fail and set -e skipped everything after it. Only our own dirs
# get their write bit back; symlinks are never followed.
unlock_dirs() {
  find "$1" -xdev -type d -user "$(id -u)" ! -perm -u+w -exec chmod u+w -- {} +
}

prune_ops_workspaces() {
  local clone dir failed=0
  local -a names=()
  for dir in "${OPS_REGENERABLE[@]}"; do
    names+=(-name "$dir" -o)
  done
  unset 'names[${#names[@]}-1]'
  echo "--- agent scratch $OPS_ROOT/*-ops: tmp files and regenerable dirs idle over ${OPS_RETENTION_DAYS}d"
  for dir in "$OPS_ROOT"/*-ops/tmp; do
    [ -d "$dir" ] || continue
    if [ "$ACTION" = check ]; then
      find "$dir" -xdev -mindepth 1 -type f -mtime +"$OPS_RETENTION_DAYS" -printf '%s\n' |
        awk -v d="$dir" '{s += $1} END {printf "%s: %d MB of old files\n", d, s / 1048576}'
    else
      unlock_dirs "$dir" || failed=1
      find "$dir" -xdev -mindepth 1 -type f -mtime +"$OPS_RETENTION_DAYS" -delete || failed=1
      find "$dir" -xdev -mindepth 1 -type d -empty -delete || failed=1
    fi
  done
  while read -r clone; do
    while read -r dir; do
      if [ "$ACTION" = check ]; then
        du -sh -- "$dir" 2>/dev/null || true
      else
        # Bounded: a named cache dir of an idle clone, never the clone itself.
        unlock_dirs "$dir" || failed=1
        find "$dir" -xdev -delete || failed=1
      fi
    done < <(find "$clone" -xdev -maxdepth 3 -type d \( "${names[@]}" \) -prune -print)
  done < <(idle_ops_clones)
  # One stubborn path must not stop the others, but the unit still fails.
  return "$failed"
}

install_timer() {
  mkdir -p -- "$UNIT_DIR"
  cat >"$UNIT_DIR/workstation-cleanup.service" <<EOF_UNIT
# Managed by ansible-workstation scripts/workstation-cleanup.sh timer-install
[Unit]
Description=Weekly cleanup of regenerable developer caches (BleachBit)

[Service]
Type=oneshot
# mise shims: uv, pre-commit and go come from mise, absent from the default user PATH.
Environment=PATH=%h/.local/share/mise/shims:%h/.local/bin:/usr/local/bin:/usr/bin:/bin
# Images sans conteneur créées il y a plus de 7 jours : retéléchargeables (W11, décision du 11/12).
Environment=DOCKER_UNUSED_IMAGE_DAYS=7
ExecStart=/usr/bin/bash $ROOT/scripts/workstation-cleanup.sh periodic
Nice=19
IOSchedulingClass=idle
EOF_UNIT
  cat >"$UNIT_DIR/workstation-cleanup.timer" <<EOF_UNIT
# Managed by ansible-workstation scripts/workstation-cleanup.sh timer-install
[Unit]
Description=Weekly cleanup of regenerable developer caches

[Timer]
OnCalendar=Sun *-*-* 12:30
RandomizedDelaySec=1h
Persistent=true

[Install]
WantedBy=timers.target
EOF_UNIT
  systemctl --user daemon-reload
  systemctl --user enable --now workstation-cleanup.timer
  systemctl --user list-timers workstation-cleanup.timer --no-pager || true
}

remove_timer() {
  systemctl --user disable --now workstation-cleanup.timer 2>/dev/null || true
  rm -f -- "$UNIT_DIR/workstation-cleanup.service" "$UNIT_DIR/workstation-cleanup.timer"
  systemctl --user daemon-reload
  pass "weekly cleanup timer removed"
}

check_system() {
  echo "--- system (apply-system, sudo)"
  if have journalctl; then
    journalctl --disk-usage 2>/dev/null || true
  fi
  if have snap; then
    info "disabled snap revisions: $(LC_ALL=C snap list --all 2>/dev/null |
      awk '$NF ~ /disabled/' | wc -l)"
  fi
  if have apt-get; then
    info "apt autoremove candidates: $(apt-get -s autoremove 2>/dev/null |
      grep -c '^Remv' || true) (removed only with APT_AUTOREMOVE=1)"
  fi
  if [ -n "$MOTION_RETENTION_DAYS" ] && [ -d "$MOTION_DIR" ]; then
    info "motion captures older than ${MOTION_RETENTION_DAYS}d: $(find "$MOTION_DIR" \
      -xdev -type f \( -name '*.jpg' -o -name '*.mkv' \) \
      -mtime +"$MOTION_RETENTION_DAYS" 2>/dev/null | wc -l)"
  fi
}

run_system() {
  local -a selection
  have sudo || refuse "sudo is required for apply-system"
  if have bleachbit; then
    load_available
    mapfile -t selection < <(select_available "${SYSTEM_CLEANERS[@]}")
    if [ "${#selection[@]}" -gt 0 ]; then
      echo "--- sudo bleachbit --clean ${selection[*]}"
      sudo bleachbit --clean "${selection[@]}" 2>&1 | summary_tail
    fi
  fi
  if have snap; then
    if ! printf '%s\n' "$AVAILABLE" | grep -qxF snap.disabled; then
      LC_ALL=C snap list --all | awk '$NF ~ /disabled/ {print $1, $3}' |
        while read -r name revision; do
          sudo snap remove "$name" --revision="$revision"
        done
    fi
    sudo snap set system refresh.retain=2
  fi
  if have journalctl; then
    sudo journalctl --vacuum-size="$JOURNAL_MAX"
  fi
  if have flatpak; then
    flatpak uninstall --user --unused -y || true
    sudo flatpak uninstall --system --unused -y || true
  fi
  if [ "$APT_AUTOREMOVE" = 1 ]; then
    sudo apt-get autoremove --purge -y
  fi
  if [ -n "$MOTION_RETENTION_DAYS" ] && [ -d "$MOTION_DIR" ]; then
    sudo find "$MOTION_DIR" -xdev -type f \( -name '*.jpg' -o -name '*.mkv' \) \
      -mtime +"$MOTION_RETENTION_DAYS" -delete
  fi
}

case "$ACTION" in
check)
  echo "=== workstation cleanup: check (read-only) ==="
  report_usage
  check_cleaner_install
  run_user
  prune_ops_workspaces
  check_system
  ;;
apply | periodic)
  echo "=== workstation cleanup: $ACTION (user caches, no sudo) ==="
  install -D -m 0644 -- "$CLEANER_SRC" "$CLEANER_DST"
  run_user
  prune_unused_docker_images
  ops_status=0
  prune_ops_workspaces || ops_status=$?
  df -h "$HOME" | tail -n 1
  if [ -d "$OPS_ROOT/" ]; then df -h "$OPS_ROOT/" | tail -n 1; fi
  exit "$ops_status"
  ;;
timer-install)
  have bleachbit || refuse "bleachbit is not installed (tasks/workstation.yml installs it)"
  install_timer
  ;;
timer-remove)
  remove_timer
  ;;
apply-system)
  echo "=== workstation cleanup: apply-system (sudo) ==="
  run_system
  df -h / | tail -n 1
  ;;
esac
