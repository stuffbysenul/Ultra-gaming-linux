#!/usr/bin/env bash
# =============================================================================
# run-vm.sh — Launch the built ISO in QEMU for testing (Linux / macOS)
# =============================================================================
# Usage:
#   ./scripts/run-vm.sh [path/to/ultra-gaming-linux.iso]
#
# Defaults to ./out/ultra-gaming-linux.iso
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

ISO_PATH="${1:-$REPO_DIR/out/ultra-gaming-linux.iso}"

if [[ ! -f "$ISO_PATH" ]]; then
    echo "ISO not found: $ISO_PATH" >&2
    echo "Build it first (GitHub Actions) or point to a valid .iso" >&2
    exit 1
fi

MEM="${QEMU_MEM:-4G}"           # 4 GB RAM for the VM (8 GB host target)
CPUS="${QEMU_CPUS:-4}"
DISK_IMG="${QEMU_DISK:-$REPO_DIR/out/test-disk.qcow2}"

# Create a test disk if it doesn't exist (40 GB, thin-provisioned)
if [[ ! -f "$DISK_IMG" ]]; then
    echo "[run-vm] Creating test disk image: $DISK_IMG (40G)"
    qemu-img create -f qcow2 "$DISK_IMG" 40G
fi

echo "[run-vm] Booting ISO: $ISO_PATH"
echo "[run-vm] RAM: $MEM  CPUs: $CPUS  Disk: $DISK_IMG"
echo "[run-vm] Press Ctrl+A then X to exit QEMU monitor"
echo

exec qemu-system-x86_64 \
    -machine q35,accel=kvm:tcg \
    -cpu host \
    -smp "$CPUS" \
    -m "$MEM" \
    -bios /usr/share/edk2-ovmf/x64/OVMF.fd 2>/dev/null \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2-ovmf/x64/OVMF_CODE.fd 2>/dev/null || true \
    -drive if=pflash,format=raw,file=/usr/share/edk2-ovmf/x64/OVMF_VARS.fd 2>/dev/null || true \
    -cdrom "$ISO_PATH" \
    -drive file="$DISK_IMG",format=qcow2,id=hd0 \
    -device virtio-scsi-pci,id=scsi \
    -device scsi-hd,drive=hd0 \
    -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
    -vga virtio \
    -display sdl,gl=on \
    -usb -device usb-tablet \
    -rtc base=localtime,clock=host \
    "$@"
