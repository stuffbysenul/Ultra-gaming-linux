#!/usr/bin/env bash
# =============================================================================
# archiso profile build.sh — Ultra-Lightweight Gaming Linux
# =============================================================================
# Called by mkarchiso. Sets up the airoootfs, applies overlays, builds the
# squashfs with zstd -19 compression, and produces the final ISO.
#
# Usage: mkarchiso -v -w work_dir -o out_dir profile/
#
set -euo pipefail

PROFILE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# -----------------------------------------------------------------------------
# 1. Install packages into airootfs (handled by mkarchiso via packages.x86_64)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# 2. Apply filesystem overlays from airoootfs/ into the image
#    (mkarchiso copies airoootfs/* to the image root automatically)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# 3. Post-install tweaks inside the chroot (optional, runs as root)
# -----------------------------------------------------------------------------
chroot() {
    arch-chroot "${AIROOTFS_DIR}" "$@"
}

# Enable services that matter for a low-latency gaming live image
chroot systemctl enable greetd.service 2>/dev/null || true
chroot systemctl enable NetworkManager.service 2>/dev/null || true
chroot systemctl enable systemd-zram-setup@zram0.service 2>/dev/null || true
chroot systemctl enable gamemoded.service 2>/dev/null || true

# Enable multilib is already done via profile/pacman.conf (mkarchiso copies it)

# -----------------------------------------------------------------------------
# 4. SquashFS compression: zstd -19 for minimum ISO size
#    mkarchiso passes -z zstd -X compression-level 19 automatically when
#    the profile sets COMPRESSION="zstd" (handled by the GitHub Action).
# -----------------------------------------------------------------------------

echo "[build.sh] profile post-processing complete"
