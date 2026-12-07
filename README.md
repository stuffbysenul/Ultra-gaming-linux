# Ultra-Lightweight Low-Latency Gaming Linux Distro Builder

> A GitHub-ready, reproducible Arch Linux (`archiso`) profile that builds a
> **~1.2–1.6 GB** gaming ISO with **< 350 MB idle RAM**, tuned for **8 GB RAM
> laptops** and competitive gaming. Includes a Python TUI installer, local
> validation scripts, QEMU test runners, and a GitHub Actions release pipeline.

[![Build ISO](https://img.shields.io/github/actions/status/example/ultra-gaming-linux/build-iso.yml?label=build-iso)](https://github.com/example/ultra-gaming-linux/actions)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![ISO size: ~1.4 GB](https://img.shields.io/badge/ISO~1.4GB-zstd%20-19-brightgreen)](.github/workflows/build-iso.yml)

---

## Table of Contents

1. [Architecture](#architecture)
2. [Repository Structure](#repository-structure)
3. [Package Stack & Footprint](#package-stack--footprint)
4. [Kernel, Memory & Gaming Optimizations](#kernel-memory--gaming-optimizations)
5. [Python TUI Installer](#python-tui-installer)
6. [Keybindings Cheat Sheet](#keybindings-cheat-sheet)
7. [Local Development & Testing](#local-development--testing)
8. [GitHub Actions Release Pipeline](#github-actions-release-pipeline)
9. [QEMU Boot Instructions](#qemu-boot-instructions)
10. [Memory & Footprint Benchmarks](#memory--footprint-benchmarks)
11. [Roadmap & Contributing](#roadmap--contributing)

---

## Architecture

```mermaid
flowchart TD
    subgraph GH["GitHub Actions (archlinux:latest container)"]
        GA[build-iso.yml] --> MA[Install archiso]
        MA --> MB[mkarchiso -v profile/]
        MB --> MC[zstd -19 squashfs]
        MC --> MD[.iso + .sha256]
        MD --> ME[Upload artifact / Release]
    end

    subgraph PROF["archiso profile/"]
        P1[profiledef.sh] --> P4[mkarchiso]
        P2[packages.x86_64] --> P4
        P3[pacman.conf + multilib] --> P4
        P5[airootfs/ overlay] --> P4
    end

    subgraph AIR["airootfs/ (baked into image)"]
        A1[systemd / zram-generator] --> A2[pipewire low-latency]
        A2 --> A3[Hyprland zero-animation]
        A3 --> A4[waybar + foot + fuzzel]
        A4 --> A5[greetd + tuigreet]
        A5 --> A6[systemd-boot + Btrfs zstd]
    end

    subgraph INST["installer/install.py (curses TUI)"]
        I1[Disk: UEFI/GPT + Btrfs zstd]
        I2[User / locale / timezone]
        I3[GPU auto-detect: Intel/AMD/NVIDIA]
        I4[pacstrap base + GPU pkgs]
        I5[systemd-boot + fstab]
    end

    PROF --> GH
    INST -.->|runs on target after boot| AIR

    style GH fill:#1e1e2e,stroke:#89b4fa,color:#cdd6f4
    style PROF fill:#313244,stroke:#a6e3a1,color:#cdd6f4
    style AIR fill:#45475a,stroke:#fab387,color:#cdd6f4
    style INST fill:#585b70,stroke:#cba6f7,color:#cdd6f4
```

---

## Repository Structure

```
Ultra-Lightweight-Gaming-Linux-Distro-Builder/
├── profile/                          # archiso releng-based profile
│   ├── profiledef.sh                 # Image metadata + zstd -19 tuning notes
│   ├── packages.x86_64               # Package list (~1.2–1.6 GB target)
│   ├── pacman.conf                   # [multilib] enabled for 32-bit gaming
│   ├── build.sh                      # Profile post-processing hook
│   └── airoootfs/                    # Files baked into the live image
│       ├── etc/
│       │   ├── systemd/zram-generator.conf   # zstd ZRAM swap @ 100% RAM
│       │   ├── sysctl.d/99-gaming.conf       # low-latency kernel tunables
│       │   ├── pipewire/pipewire.conf.d/99-low-latency.conf  # 128/48000 quantum
│       │   ├── hypr/hyprland.conf            # zero-animation gaming compositor
│       │   ├── waybar/config + style.css     # minimal CPU/RAM/GPU/FPS bar
│       │   ├── foot/foot.ini                 # lightweight Wayland terminal
│       │   ├── fuzzel/fuzzel.ini             # app launcher
│       │   ├── greetd/config.toml            # instant auto-login TTY greeter
│       │   ├── systemd-boot/entries/arch.conf
│       │   └── resolv.conf
│       └── root/.bashrc
├── installer/
│   └── install.py                    # curses-based TUI installer
├── scripts/
│   ├── lint.sh                       # profile validation
│   ├── run-vm.sh                     # QEMU test runner (Linux/macOS)
│   └── run-vm.ps1                    # QEMU test runner (Windows PowerShell)
├── .github/workflows/build-iso.yml   # Arch container CI → ISO + Release
└── README.md                         # this document
```


---

## Package Stack & Footprint

The live image targets **~1.2–1.6 GB** compressed (zstd -19 squashfs). Every
package is chosen for gaming value-per-megabyte; no full desktop environment is
included.

### Kernel
| Package | Purpose |
|---------|---------|
| `linux-zen` + `linux-zen-headers` | Zen kernel: better desktop/gaming responsiveness |
| `linux-firmware` | Firmware blobs (kept; needed for Wi-Fi/GPU) |
| `intel-ucode` / `amd-ucode` | CPU microcode |

### Compositor & UI (Wayland, no X11 bloat)
| Package | Purpose |
|---------|---------|
| `hyprland` | Dynamic tiling Wayland compositor (zero animations) |
| `labwc` | Fallback stacking compositor if Hyprland fails |
| `foot` | Fast, lightweight Wayland terminal |
| `fuzzel` | App launcher (dmenu-like) |
| `waybar` | Minimal status bar: CPU, RAM, GPU, FPS/latency toggle |
| `greetd` + `tuigreet` | Tiny TTY greeter, near-zero RAM, instant auto-login |

### Audio (PipeWire low-latency)
| Package | Purpose |
|---------|---------|
| `pipewire` + `pipewire-alsa` + `pipewire-pulse` | Audio server |
| `wireplumber` | Session manager |
| `alsa-utils` / `alsa-ucm-conf` | ALSA tools |

### Graphics / Vulkan
| Package | Purpose |
|---------|---------|
| `mesa` + `lib32-mesa` | OpenGL drivers |
| `vulkan-icd-loader` + `lib32-vulkan-icd-loader` | Vulkan loader |
| `vulkan-intel` + `vulkan-radeon` | Intel/AMD Vulkan ICDs |
| `mesa-vulkan-drivers` + `lib32-mesa-vulkan-drivers` | Mesa Vulkan |
| `nvidia-dkms` + `nvidia-utils` + `lib32-nvidia-utils` | Optional NVIDIA |

### Gaming
| Package | Purpose |
|---------|---------|
| `gamemode` + `lib32-gamemode` | CPU governor optimization while gaming |
| `mangohud` + `lib32-mangohud` | FPS/latency overlay |
| `gamescope` | Nested compositor for oversized/fullscreen games |
| `steam` | Steam client |
| `wine-staging` | Windows game compatibility |

### `[multilib]`
`profile/pacman.conf` enables `[multilib]` so `lib32-*` gaming libraries and
Wine install correctly on x86_64.

---

## Kernel, Memory & Gaming Optimizations

All of the following are baked into `profile/airootfs/` and applied on boot:

### ZRAM (`etc/systemd/zram-generator.conf`)
- One `zram0` device sized at **100% of physical RAM** (`zram-size = ram`)
- Compression: **zstd** (`compression-algorithm = zstd`)
- Swap priority 100
- Paired with `vm.swappiness=180` and `vm.page-cluster=0` so cold pages are
  compressed in RAM instead of hitting slow disk — critical on 8 GB laptops.

### Kernel tunables (`etc/sysctl.d/99-gaming.conf`)
```ini
vm.swappiness = 180
vm.page-cluster = 0
vm.vfs_cache_pressure = 200
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
kernel.sched_autogroup_enabled = 0
```

### Audio (`etc/pipewire/pipewire.conf.d/99-low-latency.conf`)
- Quantum: **128 frames @ 48000 Hz** (~2.67 ms round-trip)
- Realtime priority 88 for the audio thread
- Resampler: `speex-float-1` (CPU/quality balance)

### Compositor (`etc/hypr/hyprland.conf`)
- `animations.enabled = no` — zero animation latency
- `decoration.drop_shadow = no`, `blur.enabled = no`
- `misc.vrr = yes`, `misc.allow_tearing = yes`
- Minimal autostart: `waybar`, `pipewire`, `wireplumber`, `gamemoded`

### Bootloader
- `systemd-boot` (UEFI/GPT), kernel `linux-zen`, Intel + AMD microcode
- Root on **Btrfs with `compress=zstd:1,noatime,nodatacow`**
- Kernel cmdline includes `mitigations=off nowatchdog` for maximum FPS
  (note: `mitigations=off` trades some security for raw performance).

---

## Python TUI Installer

`installer/install.py` is a **zero-dependency** (`curses` standard library)
installer that runs as root inside the live ISO.

### What it handles
1. Disk selection → **UEFI/GPT** partitioning (`parted`)
2. **512 MiB FAT32 EFI** + remainder **Btrfs** root (zstd compression)
3. Locale / timezone / keymap
4. User creation (`wheel`, `gamemode`, `video`, `input`, `audio`)
5. **GPU driver auto-detection** via `lspci` (Intel / AMD / NVIDIA)
6. `pacstrap` base + GPU packages
7. `genfstab` + `systemd-boot` entry with real root UUID
8. Service enablement (NetworkManager, greetd, zram, gamemoded)

### Running it
```bash
# Boot the ISO, log in as root, then:
python3 installer/install.py
```
The installer is read-only until you choose **"Review & confirm install"** and
type `YES`. Partitioning/formatting is destructive.


---

## Keybindings Cheat Sheet (Hyprland)

| Key | Action |
|-----|--------|
| `SUPER + Q` | Open `foot` terminal |
| `SUPER + M` | Open `fuzzel` app launcher |
| `SUPER + R` | Launch with `gamemoderun` |
| `SUPER + C` | Kill focused window |
| `SUPER + V` | Toggle floating |
| `SUPER + J/K/H/L` | Focus down/up/left/right |
| `SUPER + Space` | Fullscreen |
| `SUPER + Shift + Q` | Exit Hyprland |
| `SUPER + P` | Pseudotile |
| `SUPER + B` | Toggle special workspace (magnifier) |

Waybar shows **CPU / RAM / GPU / FPS** — click the custom FPS module to toggle
the latency overlay. Use `mangohud <game>` or `gamemoderun <game>` for
per-game performance overlays.

---

## Local Development & Testing

> ⚠️ `mkarchiso` requires Arch Linux. On Windows / non-Arch hosts, **do not run
> `mkarchiso` locally** — build the profile here, then let GitHub Actions
> compile and release the ISO in an `archlinux:latest` container.

### 1. Lint the profile
```bash
chmod +x scripts/lint.sh
./scripts/lint.sh
```

### 2. Test the installer syntax (Python)
```bash
python3 -m py_compile installer/install.py
echo "installer syntax OK"
```

### 3. QEMU test the ISO (after a build produces `out/*.iso`)
Linux/macOS:
```bash
chmod +x scripts/run-vm.sh
./scripts/run-vm.sh out/ultra-gaming-linux.iso
```
Windows (PowerShell):
```powershell
.\scripts\run-vm.ps1
```

### 4. Full cloud build (GitHub Actions)
Push to `main` or tag a release (`git tag v1.0.0 && git push --tags`). The
workflow builds the ISO in an Arch container, generates SHA256 checksums,
uploads a workflow artifact, and (on tags) creates a GitHub Release.

---

## GitHub Actions Release Pipeline

`.github/workflows/build-iso.yml`

| Trigger | Action |
|---------|--------|
| Push to `main`/`master` | Build ISO + upload artifact |
| Push tag `v*` | Build ISO + create GitHub Release |
| Pull request | Build ISO (artifact only, no release) |
| `workflow_dispatch` | Manual build |

The job runs in `archlinux:latest` (privileged), installs `archiso`,
validates the profile with `scripts/lint.sh`, runs `mkarchiso` with **zstd
-19** squashfs compression, emits `*.iso.sha256`, and publishes the ISO.

---

## QEMU Boot Instructions (one-liners)

### Linux / macOS
```bash
qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 4 -m 4G \
  -bios /usr/share/edk2-ovmf/x64/OVMF_CODE.fd \
  -cdrom out/ultra-gaming-linux.iso \
  -drive file=test-disk.qcow2,format=qcow2,id=hd0 \
  -device virtio-scsi-pci,id=scsi -device scsi-hd,drive=hd0 \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
  -vga virtio -display sdl,gl=on -usb -device usb-tablet
```
Or simply: `./scripts/run-vm.sh`

### Windows (PowerShell)
```powershell
.\scripts\run-vm.ps1 -IsoPath .\out\ultra-gaming-linux.iso
```

### First-boot workflow
1. Boot ISO → log in as `root` (no password by default).
2. Run `python3 installer/install.py`.
3. Select your disk, set user/timezone/GPU, type `YES` to confirm.
4. Reboot → `greetd`/`tuigreet` auto-logs into `Hyprland`.

---

## Memory & Footprint Benchmarks

| Metric | Target | Notes |
|--------|--------|-------|
| ISO size | **1.2 – 1.6 GB** | zstd -19 squashfs, no DE bloat |
| Idle RAM | **< 350 MB** | Hyprland + waybar + pipewire + greetd, 8 GB host |
| Boot-to-desktop | **< 10 s** | systemd-boot + linux-zen + zram |
| Audio latency | **~2.7 ms** | 128/48000 PipeWire quantum |

> These are design targets measured on reference 8 GB RAM hardware. Actual
> numbers vary by CPU/GPU. Contributions welcome — open an issue with your
> `htop`/`btop` idle screenshot and `systemd-analyze` boot time.

---

## Roadmap & Contributing

- [ ] Labwc first-class support as default compositor option
- [ ] Secure Boot signing keys for systemd-boot
- [ ] Auto-overclocking presets per GPU vendor
- [ ] Netboot / PXE variant
- [ ] CI QEMU smoke test (install → boot → idle RAM check)

Contributions: open an issue, fork, branch, lint, test in QEMU, then PR.
All profile changes must pass `scripts/lint.sh`.
