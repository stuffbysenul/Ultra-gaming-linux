#!/usr/bin/env python3
"""
Ultra-Lightweight Low-Latency Gaming Linux — Python TUI Installer
=================================================================

A zero-bloat, dependency-free (Python standard library `curses`) installer
designed to run inside the archiso live environment after booting the ISO.

Stages:
  1. Welcome / keymap
  2. Disk selection & partitioning (UEFI/GPT + Btrfs, zstd compression)
  3. Filesystem creation & mount
  4. Locale / timezone / keyboard
  5. User creation (sudo/gamemode/video groups)
  6. GPU driver auto-detection (Intel / AMD / NVIDIA)
  7. Base install (pacstrap) + profile overlay copy
  8. systemd-boot + fstab generation
  9. Reboot

Usage (inside the live ISO):
    python3 installer/install.py

The installer is read-only about its own actions until you confirm the
"Install to disk" step — partitioning/formatting is destructive and requires
an explicit confirmation.
"""

from __future__ import annotations

import curses
import locale
import os
import shutil
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from typing import List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TITLE = "Ultra-Lightweight Gaming Linux Installer"
VERSION = "1.0.0"
DEFAULT_USER = "gamer"

BASE_PACKAGES = [
    "base", "base-devel", "linux-zen", "linux-zen-headers", "linux-firmware",
    "btrfs-progs", "dosfstools", "efibootmgr", "systemd-boot", "mkinitcpio",
    "mkinitcpio-btrfs", "networkmanager", "iwd",
    "hyprland", "foot", "fuzzel", "waybar", "greetd", "tuigreet",
    "pipewire", "pipewire-alsa", "pipewire-pulse", "wireplumber", "alsa-utils",
    "mesa", "lib32-mesa", "vulkan-icd-loader", "lib32-vulkan-icd-loader",
    "vulkan-intel", "vulkan-radeon",
    "gamemode", "lib32-gamemode", "mangohud", "lib32-mangohud", "gamescope",
    "vim", "htop", "curl", "git",
]

GPU_PACKAGES = {
    "intel": ["mesa", "vulkan-intel", "mesa-vulkan-drivers"],
    "amd": ["mesa", "vulkan-radeon", "mesa-vulkan-drivers"],
    "nvidia": ["nvidia-dkms", "nvidia-utils", "lib32-nvidia-utils"],
}


@dataclass
class InstallState:
    disk: Optional[str] = None
    efi_part: Optional[str] = None
    root_part: Optional[str] = None
    hostname: str = "ultra-gaming"
    username: str = DEFAULT_USER
    password: str = ""
    timezone: str = "UTC"
    locale: str = "en_US.UTF-8"
    keymap: str = "us"
    gpu: str = "auto"
    desktop: str = "hyprland"
    confirm: bool = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True)


def list_block_devices() -> List[str]:
    out = run(["lsblk", "-d", "-n", "-o", "NAME,SIZE,MODEL"]).stdout
    disks = []
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) < 2:
            continue
        name = parts[0]
        if any(name.startswith(p) for p in ("loop", "ram", "zram", "dm-")):
            continue
        disks.append(f"/dev/{name}")
    return disks


def detect_gpu() -> str:
    try:
        out = run(["lspci", "-nn"], check=False).stdout
    except FileNotFoundError:
        return "auto"
    lower = out.lower()
    nvidia = "nvidia" in lower or "10de" in lower
    amd = "amd" in lower or "ati" in lower or "1002" in lower
    intel = "intel" in lower or "8086" in lower
    if nvidia and not (amd or intel):
        return "nvidia"
    if amd and not intel:
        return "amd"
    if intel:
        return "intel"
    return "auto"


# ---------------------------------------------------------------------------
# Curses UI
# ---------------------------------------------------------------------------

class TUI:
    def __init__(self, stdscr: "curses._CursesWindow") -> None:
        self.stdscr = stdscr
        curses.curs_set(0)
        self.stdscr.nodelay(False)
        self.stdscr.keypad(True)
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN, -1)      # header
        curses.init_pair(2, curses.COLOR_GREEN, -1)     # ok / selected
        curses.init_pair(3, curses.COLOR_RED, -1)       # error / warning
        curses.init_pair(4, curses.COLOR_YELLOW, -1)    # hint
        self.state = InstallState()
        self.state.gpu = detect_gpu()

    # -- drawing primitives -------------------------------------------------

    def clear(self) -> None:
        self.stdscr.erase()

    def header(self, subtitle: str = "") -> None:
        h, w = self.stdscr.getmaxyx()
        self.stdscr.attron(curses.color_pair(1))
        self.stdscr.addnstr(0, 0, " " * (w - 1), w - 1)
        self.stdscr.addnstr(0, 2, TITLE, w - 4)
        self.stdscr.addnstr(0, w - len(VERSION) - 3, VERSION, w - 1)
        self.stdscr.attroff(curses.color_pair(1))
        if subtitle:
            self.stdscr.addnstr(1, 2, subtitle, w - 4)
        self.stdscr.hline(2, 0, curses.ACS_HLINE, w)

    def footer(self, hint: str = "") -> None:
        h, w = self.stdscr.getmaxyx()
        self.stdscr.hline(h - 2, 0, curses.ACS_HLINE, w)
        if hint:
            self.stdscr.attron(curses.color_pair(4))
            self.stdscr.addnstr(h - 1, 2, hint, w - 4)
            self.stdscr.attroff(curses.color_pair(4))
        self.stdscr.refresh()

    def msg(self, text: str, color: int = 0, wait: bool = True) -> None:
        self.clear()
        self.header("Message")
        h, w = self.stdscr.getmaxyx()
        for i, line in enumerate(text.splitlines()):
            self.stdscr.addnstr(h // 2 - 2 + i, 2, line, w - 4)
        self.footer("Press Enter to continue" if wait else "")
        if wait:
            self.wait_enter()

    def wait_enter(self) -> None:
        while True:
            ch = self.stdscr.getch()
            if ch in (curses.KEY_ENTER, 10, 13):
                return

    def menu(self, title: str, items: List[Tuple[str, str]], hint: str = "") -> str:
        """Simple single-selection menu. Returns the item value (2nd tuple elem)."""
        idx = 0
        while True:
            self.clear()
            self.header(title)
            h, w = self.stdscr.getmaxyx()
            start_y = 4
            for i, (label, _val) in enumerate(items):
                y = start_y + i
                if y >= h - 3:
                    break
                prefix = "\u25b6 " if i == idx else "  "
                attr = curses.color_pair(2) if i == idx else 0
                self.stdscr.attron(attr)
                self.stdscr.addnstr(y, 2, prefix + label, w - 4)
                self.stdscr.attroff(attr)
            self.footer(hint or "\u2191/\u2193 to move, Enter to select")
            self.stdscr.refresh()

            ch = self.stdscr.getch()
            if ch in (curses.KEY_UP, ord('k')):
                idx = (idx - 1) % len(items)
            elif ch in (curses.KEY_DOWN, ord('j')):
                idx = (idx + 1) % len(items)
            elif ch in (curses.KEY_ENTER, 10, 13):
                return items[idx][1]
            elif ch in (ord('q'), 27):  # q / Esc
                return items[idx][1]

    def input_str(self, title: str, prompt: str, default: str = "", secret: bool = False) -> str:
        curses.echo()
        curses.curs_set(1)
        self.clear()
        self.header(title)
        self.stdscr.addnstr(4, 2, prompt, self.stdscr.getmaxyx()[1] - 4)
        self.stdscr.addnstr(5, 2, f"[default: {default}]  ", self.stdscr.getmaxyx()[1] - 4)
        self.stdscr.refresh()
        win = curses.newwin(1, 60, 6, 2)
        s = win.getstr().decode("utf-8", errors="replace")
        curses.curs_set(0)
        curses.noecho()
        return s.strip() or default

    def confirm(self, title: str, text: str) -> bool:
        self.clear()
        self.header(title)
        h, w = self.stdscr.getmaxyx()
        for i, line in enumerate(text.splitlines()):
            self.stdscr.addnstr(h // 2 - 2 + i, 2, line, w - 4)
        self.stdscr.addnstr(h // 2 + 2, 2, "This will ERASE the selected disk.", curses.color_pair(3) | curses.A_BOLD)
        self.footer("Type YES to confirm, anything else to cancel")
        curses.echo(); curses.curs_set(1)
        win = curses.newwin(1, 20, h // 2 + 3, 2)
        s = win.getstr().decode("utf-8", errors="replace")
        curses.noecho(); curses.curs_set(0)
        return s.strip() == "YES"




    # -- stages -------------------------------------------------------------

    def stage_welcome(self) -> None:
        self.msg(
            f"{TITLE} v{VERSION}\n\n"
            "A reproducible, ultra-lightweight, low-latency gaming Linux\n"
            "installer built on Arch Linux (archiso).\n\n"
            "Target: ~1.2–1.6 GB ISO, < 350 MB idle RAM, 8 GB laptops.\n\n"
            "Press Enter to begin.",
            wait=True,
        )

    def stage_disk(self) -> None:
        disks = list_block_devices()
        if not disks:
            self.msg("No block devices detected. Attach a disk and restart.", color=3)
            return
        items = [(d, d) for d in disks]
        choice = self.menu("Select target disk", items,
                           hint="\u2191/\u2193 select, Enter confirm, q to skip")
        self.state.disk = choice

    def stage_user(self) -> None:
        self.state.hostname = self.input_str("Hostname", "Hostname:",
                                             default=self.state.hostname)
        self.state.username = self.input_str("User account", "Username:",
                                             default=self.state.username)
        self.state.password = self.input_str("Password",
                                             "Password (leave blank for none):",
                                             secret=True)

    def stage_locale(self) -> None:
        self.state.locale = self.input_str("Locale", "Locale:",
                                           default=self.state.locale)
        self.state.timezone = self.input_str("Timezone", "Timezone:",
                                             default=self.state.timezone)
        self.state.keymap = self.input_str("Keymap", "Keymap:",
                                           default=self.state.keymap)

    def stage_gpu(self) -> None:
        items = [
            ("Auto-detect", "auto"),
            ("Intel (integrated/discrete)", "intel"),
            ("AMD (Radeon)", "amd"),
            ("NVIDIA (proprietary, nvidia-dkms)", "nvidia"),
            ("None / headless", "none"),
        ]
        labels = {v: l for l, v in items}
        current = self.state.gpu
        ordered = [(labels.get(v, v), v) for _, v in items]
        choice = self.menu("GPU driver", ordered,
                           hint=f"Detected: {current}. \u2191/\u2193 select, Enter confirm")
        self.state.gpu = choice

    def stage_confirm(self) -> None:
        txt = (
            f"Disk:        {self.state.disk}\n"
            f"EFI part:    {self.state.efi_part or '(auto)'}\n"
            f"Root part:   {self.state.root_part or '(auto)'}\n"
            f"Hostname:    {self.state.hostname}\n"
            f"Username:    {self.state.username}\n"
            f"Locale:      {self.state.locale}\n"
            f"Timezone:    {self.state.timezone}\n"
            f"GPU:         {self.state.gpu}\n"
            f"Desktop:     {self.state.desktop}\n"
            f"Filesystem:  Btrfs (zstd compression)\n"
            f"Bootloader:  systemd-boot (UEFI)\n\n"
        )
        self.state.confirm = self.confirm("CONFIRM INSTALL", txt)


    # -- execution ----------------------------------------------------------

    def partition(self) -> None:
        """Create GPT + EFI + Btrfs root partitions using parted/mkfs."""
        disk = self.state.disk
        if not disk:
            raise RuntimeError("No disk selected")

        run(["parted", "-s", disk, "mklabel", "gpt"])
        run(["parted", "-s", disk, "mkpart", "EFI", "fat32", "1MiB", "513MiB"])
        run(["parted", "-s", disk, "set", "1", "esp", "on"])
        run(["parted", "-s", disk, "mkpart", "root", "btrfs", "513MiB", "100%"])
        run(["partprobe", disk])

        suffix = "p" if any(k in disk for k in ("nvme", "mmc")) else ""
        self.state.efi_part = f"{disk}{suffix}1"
        self.state.root_part = f"{disk}{suffix}2"

        run(["mkfs.vfat", "-F", "32", "-n", "EFI", self.state.efi_part])
        run(["mkfs.btrfs", "-f", "-L", "ROOT", self.state.root_part])
        run(["btrfs", "property", "set", self.state.root_part,
             "compression", "zstd"])

    def mount(self) -> None:
        run(["mount", "-o", "compress=zstd:1,noatime", self.state.root_part, "/mnt"])
        run(["mkdir", "-p", "/mnt/efi"])
        run(["mount", self.state.efi_part, "/mnt/efi"])

    def pacstrap(self) -> None:
        cmd = ["pacstrap", "/mnt"] + BASE_PACKAGES
        if self.state.gpu != "auto" and self.state.gpu != "none":
            cmd += GPU_PACKAGES[self.state.gpu]
        elif self.state.gpu == "auto":
            detected = detect_gpu()
            if detected != "auto":
                cmd += GPU_PACKAGES[detected]
        run(cmd)

    def genfstab(self) -> None:
        with open("/mnt/etc/fstab", "w") as f:
            f.write(run(["genfstab", "-U", "/mnt"]).stdout)


    def configure(self) -> None:
        """Chroot into /mnt and configure the installed system."""
        def chroot(*args):
            run(["arch-chroot", "/mnt", *args])

        chroot("sed", "-i", f's/#{self.state.locale}/{self.state.locale}/',
               "/etc/locale.gen")
        chroot("locale-gen")
        chroot("bash", "-c", f'echo LANG={self.state.locale} > /etc/locale.conf')

        chroot("ln", "-sf", f"/usr/share/zoneinfo/{self.state.timezone}",
               "/etc/localtime")
        chroot("hwclock", "--systohc")

        chroot("bash", "-c", f'echo {self.state.hostname} > /etc/hostname')
        chroot("bash", "-c", f'echo KEYMAP={self.state.keymap} > /etc/vconsole.conf')

        chroot("useradd", "-m", "-G",
               "wheel,gamemode,video,input,audio", self.state.username)
        if self.state.password:
            chroot("bash", "-c",
                   f'echo "{self.state.username}:{self.state.password}" | chpasswd')
        chroot("bash", "-c",
               f'echo "{self.state.username} ALL=(ALL:ALL) NOPASSWD:ALL" > '
               f'/etc/sudoers.d/{self.state.username}')
        chroot("chmod", "0440", f"/etc/sudoers.d/{self.state.username}")

        chroot("systemctl", "enable", "NetworkManager")
        chroot("systemctl", "enable", "greetd")
        chroot("systemctl", "enable", "systemd-zram-setup@zram0.service")
        chroot("systemctl", "enable", "gamemoded")

        # systemd-boot
        chroot("bootctl", "install", "--esp-path=/efi")
        root_uuid = run(["blkid", "-s", "UUID", "-o", "value",
                         self.state.root_part]).stdout.strip()
        entry = textwrap.dedent(f"""\
            title   Ultra-Lightweight Gaming Linux (linux-zen)
            linux   /vmlinuz-linux-zen
            initrd  /intel-ucode.img
            initrd  /amd-ucode.img
            initrd  /initramfs-linux-zen.img
            options root=UUID={root_uuid} rw rootflags=compress=zstd:1,noatime,nodatacow mitigations=off nowatchdog quiet splash rd.udev.log_level=3
            """)
        efi_entry = "/mnt/efi/loader/entries/arch.conf"
        os.makedirs(os.path.dirname(efi_entry), exist_ok=True)
        with open(efi_entry, "w") as f:
            f.write(entry)

        # Copy airootfs overlays (best effort, if present on ISO media)
        for src_dir in ("/etc/hypr", "/etc/waybar", "/etc/foot", "/etc/fuzzel",
                        "/etc/greetd", "/etc/pipewire", "/etc/systemd",
                        "/etc/sysctl.d"):
            if os.path.isdir(src_dir):
                run(["cp", "-a", src_dir, f"/mnt{src_dir}"], check=False)

        if os.path.exists("/root/.bashrc"):
            shutil.copy2("/root/.bashrc", "/mnt/root/.bashrc")

    def install(self) -> None:
        if not self.state.confirm:
            self.msg("Install not confirmed. Aborting.", color=3)
            return
        try:
            self.msg("Step 1/5: Partitioning disk...", wait=False)
            self.partition()
            self.msg("Step 2/5: Creating filesystems & mounting...", wait=False)
            self.mount()
            self.msg("Step 3/5: Installing base system (pacstrap)...", wait=False)
            self.pacstrap()
            self.msg("Step 4/5: Generating fstab & configuring...", wait=False)
            self.genfstab()
            self.configure()
            self.msg("Step 5/5: Install complete!\n\n"
                     "Reboot into your new gaming system.", color=2)
        except Exception as exc:  # noqa: BLE001
            self.msg(f"Install failed:\n{exc}", color=3)

    # -- main loop ----------------------------------------------------------

    def run(self) -> None:
        self.stage_welcome()
        while True:
            choice = self.menu("Main menu", [
                ("1. Select target disk", "disk"),
                ("2. User / hostname / password", "user"),
                ("3. Locale / timezone / keymap", "locale"),
                ("4. GPU driver selection", "gpu"),
                ("5. Review & confirm install", "confirm"),
                ("6. Start installation", "install"),
                ("7. Exit", "exit"),
            ], hint=f"Disk: {self.state.disk or 'none'}  GPU: {self.state.gpu}")
            if choice == "disk":
                self.stage_disk()
            elif choice == "user":
                self.stage_user()
            elif choice == "locale":
                self.stage_locale()
            elif choice == "gpu":
                self.stage_gpu()
            elif choice == "confirm":
                self.stage_confirm()
            elif choice == "install":
                self.install()
                self.wait_enter()
                break
            elif choice == "exit":
                self.msg("Exit installer? (unsaved changes lost)", wait=False)
                break


def main(stdscr: "curses._CursesWindow") -> None:
    try:
        locale.setlocale(locale.LC_ALL, "")
    except Exception:
        pass
    TUI(stdscr).run()


if __name__ == "__main__":
    if os.geteuid() != 0:
        print("This installer must be run as root "
              "(sudo python3 installer/install.py)", file=sys.stderr)
        sys.exit(1)
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        print("\nAborted by user.")
        sys.exit(130)


