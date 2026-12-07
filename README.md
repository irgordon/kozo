<p align="center">
  <a href="https://kozo.page"><img src="kozo-logo.svg" width="240" alt="KOZO"></a>
</p>

# KOZO

KOZO is a new operating system written in Odin, with Rust code on the user side. It is built for people who want to follow an operating system from its first instruction to the work it does for a program. The kernel decides what a program may ask for; the program makes a request and checks the answer. Those boundaries are explicit enough to inspect in the source and watch in a running release.

**Try [KOZO v1.4.0](https://github.com/irgordon/kozo/releases/tag/v1.4.0).** It runs a self-contained demonstration in a QEMU virtual machine and prints its progress in your terminal. You don't need to clone the repository, build a kernel, or install KOZO on a disk.

## Boot it in three steps

On macOS or Linux, start in an empty directory with the GitHub CLI (`gh`), QEMU's x86-64 emulator, and `shasum` installed. For Windows, browser downloads, or a Linux system with `sha256sum`, see [Getting Started](docs/wiki/GETTING_STARTED.md).

1. Download the release files:

   ```sh
   gh release download v1.4.0 --repo irgordon/kozo
   ```
2. Check that all five files listed in the manifest report `OK`. Stop if any file is missing or differs:

   ```sh
   shasum -a 256 -c SHA256SUMS
   ```
3. Start KOZO:

   ```sh
   qemu-system-x86_64 -machine q35 -accel tcg -m 256M -cpu qemu64 -display none -monitor none -serial stdio -no-reboot -no-shutdown -cdrom kozo.iso
   ```

Look for `KOZO_RUNTIME_RETURN_OK` at the end. The guest has finished; it waits rather than showing a prompt. Stop QEMU with Ctrl+C in the launch terminal. [What did I just run?](docs/wiki/USER_GUIDE.md)

## Where it's going

Today you can inspect the Odin kernel, verify a download, and reproduce the kernel and boot image under the project's pinned build conditions. Next we want a Rust program that remembers what it did between requests. The longer-term goal is to launch programs without rebuilding the kernel and let them respond to input on screen. Interactive apps and graphics are on the roadmap, not in this release.

[Why KOZO?](docs/wiki/WHY_KOZO.md) · [Explore the wiki](docs/wiki/README.md)

## Contribute

[Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Governance](docs/GOVERNANCE.md) · [Changelog](CHANGELOG.md) · [Maintainer guide](docs/wiki/MAINTAINER_GUIDE.md)

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE). See [LICENSE](LICENSE).
