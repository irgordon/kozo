# Try KOZO in QEMU

You need QEMU with x86-64 system emulation and the KOZO release files. You **don't** need the KOZO source, Odin, or Rust. These instructions run a virtual machine, not an installer.

## 1. Download v1.4.2

Open the [v1.4.2 release](https://github.com/irgordon/kozo/releases/tag/v1.4.2) and download its six named assets into one empty folder. Ignore GitHub's automatic “Source code” downloads. Leave `kozo-v1.4.2.tar.xz` compressed: the boot image, `kozo.iso`, is already provided separately. This default image runs the same 54-marker demonstration as v1.4.0; ADR 0033's stateful client is selector-gated.

Alternatively, open a terminal in that empty folder and use the GitHub CLI:

```sh
gh release download v1.4.2 --repo irgordon/kozo
```

## 2. Verify the files

Stay in the download folder. `SHA256SUMS` lists the other five files. On **macOS** use `shasum -a 256 -c SHA256SUMS`; on **Linux** use `sha256sum -c SHA256SUMS`. Each line should end in `OK`.

On **Windows**, use PowerShell:

```powershell
foreach ($line in Get-Content .\SHA256SUMS) {
    $hash, $name = $line.Trim() -split '\s+', 2
    $actual = (Get-FileHash -LiteralPath $name -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($actual -ne $hash) { throw "Checksum mismatch: $name" }
    Write-Output "$name OK"
}
```

If any check fails, stop and download the files again from the same release. Don't boot an image with a missing or mismatched checksum.

## 3. Boot the image

Install [QEMU](https://www.qemu.org/download/) for your host if it isn't already available. On macOS or Linux, run this command in the download folder:

```sh
qemu-system-x86_64 -machine q35 -accel tcg -m 256M -cpu qemu64 -display none -monitor none -serial stdio -no-reboot -no-shutdown -cdrom kozo.iso
```

On Windows use the same arguments with the QEMU executable. For a standard installation the PowerShell command is:

```powershell
& "C:\Program Files\qemu\qemu-system-x86_64.exe" -machine q35 -accel tcg -m 256M -cpu qemu64 -display none -monitor none -serial stdio -no-reboot -no-shutdown -cdrom kozo.iso
```

Adjust the executable path if you installed QEMU elsewhere. These are launch instructions; the project's required guest-runtime verification runs on Linux.

QEMU prints to your terminal instead of opening a display window. When you see `KOZO_RUNTIME_RETURN_OK`, the demonstration is complete. The guest waits rather than shutting itself down. Press Ctrl+C to stop QEMU, or terminate the emulator process from your host.

[Understand the output](USER_GUIDE.md) · [Troubleshoot a boot](TROUBLESHOOTING.md) · [Build or contribute from source](MAINTAINER_GUIDE.md)
