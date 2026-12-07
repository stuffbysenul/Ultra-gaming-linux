#!/usr/bin/env bash
# =============================================================================
# archiso profile definition — Ultra-Lightweight Low-Latency Gaming Linux
# =============================================================================

# Image metadata
iso_name="ultra-gaming-linux"
iso_label="ULTRA_GAMING"
iso_publisher="Gaming Linux Distro Builder <https://github.com/example/ultra-gaming-linux>"
iso_application="Ultra-Lightweight Low-Latency Gaming Linux Live/Install ISO"
iso_version="$(date +%Y%m%d)"

# Build directories
build_dir="archiso_build"
work_dir="work"
out_dir="out"

# -----------------------------------------------------------------------------
# Minimum ISO footprint tuning
# -----------------------------------------------------------------------------
# SquashFS compression: zstd -19 (maximum compression, still fast enough to
# decompress on-the-fly at boot). Applied by mkarchiso via the -Z flag or the
# profile's build.sh wrapper (see scripts/ and .github/workflows/build-iso.yml).
#
# Files under airootfs/ are intentionally minimal so the compressed squashfs
# lands in the ~1.2 GB – 1.6 GB target range.

# Keep the work directory small: do not preserve package cache after install.
# (mkarchiso cleans pacman cache by default in releng profiles.)

echo "[profiledef] $iso_name v$iso_version ready"
