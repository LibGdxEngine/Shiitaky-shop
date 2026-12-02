#!/usr/bin/env bash
# Create and enable a swap file on a small Linux host. Safe to re-run.
# Usage: sudo bash scripts/setup-swap.sh [size]   (default 2G)
set -euo pipefail

size="${1:-2G}"
swapfile=/swapfile

if [[ "$(id -u)" -ne 0 ]]; then
    echo "Run as root: sudo bash $0 [size]" >&2
    exit 1
fi

if swapon --show=NAME --noheadings | grep -qx "$swapfile"; then
    echo "$swapfile is already active."
elif [[ -n "$(swapon --show=NAME --noheadings)" ]]; then
    echo "Other swap is already active; leaving it alone:" >&2
    swapon --show >&2
    exit 0
else
    if [[ ! -f "$swapfile" ]]; then
        # Build under a temporary name so an interrupted run never leaves a
        # half-written or unformatted file at the final path.
        tmp="$swapfile.tmp"
        rm -f "$tmp"
        # fallocate is instant but unsupported on some filesystems; dd always works.
        fallocate -l "$size" "$tmp" 2>/dev/null \
            || dd if=/dev/zero of="$tmp" bs=1M count="$(numfmt --from=iec "$size" --to-unit=1M)" status=progress
        chmod 600 "$tmp"
        mkswap "$tmp"
        mv "$tmp" "$swapfile"
    fi
    swapon "$swapfile"
fi

# Persist across reboots.
grep -qE "^$swapfile\s" /etc/fstab || echo "$swapfile none swap sw 0 0" >> /etc/fstab

# Prefer RAM; swap is a safety net for builds and spikes, not a working set.
cat > /etc/sysctl.d/99-swap.conf <<'EOF'
vm.swappiness=10
vm.vfs_cache_pressure=50
EOF
sysctl --quiet -p /etc/sysctl.d/99-swap.conf

swapon --show
free -h
