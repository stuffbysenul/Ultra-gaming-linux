# =============================================================================
# run-vm.ps1 — Launch the built ISO in QEMU on Windows (PowerShell)
# =============================================================================
# Usage (PowerShell):
#   .\scripts\run-vm.ps1 [path\to\ultra-gaming-linux.iso]
#
# Defaults to .\out\ultra-gaming-linux.iso
# Requires qemu-system-x86_64.exe on PATH (e.g. from qemu-windows).
# =============================================================================
param(
    [string]$IsoPath = "$PSScriptRoot\..\out\ultra-gaming-linux.iso",
    [string]$Memory  = "4G",
    [int]$Cpus       = 4,
    [string]$DiskImg = "$PSScriptRoot\..\out\test-disk.qcow2"
)

$ErrorActionPreference = "Stop"

Resolve-Path $IsoPath -ErrorAction Stop | Out-Null

# Resolve repo root
$RepoDir = Resolve-Path "$PSScriptRoot\.."

# Create test disk if missing
if (!(Test-Path $DiskImg)) {
    New-Item -ItemType Directory -Path (Split-Path $DiskImg) -Force | Out-Null
    Write-Host "[run-vm.ps1] Creating test disk image: $DiskImg (40G)" -ForegroundColor Cyan
    if (Get-Command qemu-img.exe -ErrorAction SilentlyContinue) {
        qemu-img.exe create -f qcow2 $DiskImg 40G
    } else {
        Write-Warning "qemu-img not found; disk image not created. VM will boot ISO only (no install target)."
    }
}

Write-Host "[run-vm.ps1] Booting ISO: $IsoPath" -ForegroundColor Cyan
Write-Host "[run-vm.ps1] RAM: $Memory  CPUs: $Cpus  Disk: $DiskImg" -ForegroundColor Cyan
Write-Host "[run-vm.ps1] Press Ctrl+A then X to exit QEMU monitor" -ForegroundColor Yellow
Write-Host ""

$qemu = Get-Command qemu-system-x86_64.exe -ErrorAction SilentlyContinue
if (-not $qemu) {
    Write-Error "qemu-system-x86_64.exe not found on PATH. Install qemu-windows or use WSL2 + run-vm.sh"
    exit 1
}

$args = @(
    "-machine", "q35,accel=kvm:tcg",
    "-cpu", "host",
    "-smp", $Cpus.ToString(),
    "-m", $Memory,
    "-cdrom", $IsoPath,
    "-drive", "file=$DiskImg,format=qcow2,id=hd0",
    "-device", "virtio-scsi-pci,id=scsi",
    "-device", "scsi-hd,drive=hd0",
    "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0",
    "-vga", "virtio",
    "-display", "sdl,gl=on",
    "-usb", "-device", "usb-tablet",
    "-rtc", "base=localtime,clock=host"
)

& $qemu @args
