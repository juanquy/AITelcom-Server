#!/usr/bin/env bash
set -euo pipefail

# Creates Incus profiles:
# - ai-cpu      : CPU-only, modest resources, nesting enabled
# - ai-gpu-big  : Large CPU/RAM and GPU passthrough

create_or_update_cpu() {
  local name=ai-cpu
  if ! incus profile show "$name" >/dev/null 2>&1; then
    echo "[+] Creating profile $name"
    incus profile create "$name"
  else
    echo "[i] Updating existing profile $name"
  fi
  incus profile set "$name" limits.cpu=8 limits.memory=16GiB security.nesting=true
}

create_or_update_gpu_big() {
  local name=ai-gpu-big
  if ! incus profile show "$name" >/dev/null 2>&1; then
    echo "[+] Creating profile $name"
    incus profile create "$name"
  else
    echo "[i] Updating existing profile $name"
  fi
  incus profile set "$name" limits.cpu=32 limits.memory=128GiB security.nesting=true
  # Ensure a GPU device exists (idempotent)
  if ! incus profile device show "$name" gpu >/dev/null 2>&1; then
    incus profile device add "$name" gpu gpu || true
  fi
}

create_or_update_cpu
create_or_update_gpu_big

echo "[✓] Profiles ready: ai-cpu, ai-gpu-big"

