<p align="center">
  <a href="https://kozo.page"><img src="kozo-logo.svg" width="240" alt="KOZO"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Odin-3882D2?style=flat-square&logo=odin&logoColor=white" alt="Odin">
  <img src="https://img.shields.io/badge/Rust-000000?style=flat-square&logo=rust&logoColor=white" alt="Rust">
  <img src="https://img.shields.io/badge/NASM-x86__64-4B5563?style=flat-square" alt="NASM x86_64">
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Bash-4EAA25?style=flat-square&logo=gnubash&logoColor=white" alt="Bash">
  <img src="https://img.shields.io/badge/QEMU-FF6600?style=flat-square&logo=qemu&logoColor=white" alt="QEMU">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT%20%2F%20Apache--2.0-64748B?style=flat-square" alt="MIT / Apache-2.0"></a>
</p>

<h3 align="center">A new operating system written in Odin.</h3>

<p align="center">
  <a href="docs/wiki/GETTING_STARTED.md"><strong>Get Started</strong></a> ·
  <a href="https://github.com/irgordon/kozo/releases/tag/v1.4.2">Latest Release (v1.4.2)</a> ·
  <a href="docs/wiki/WHY_KOZO.md">Why KOZO?</a> ·
  <a href="docs/wiki/README.md">Wiki</a> ·
  <a href="docs/ROADMAP.md">Roadmap</a>
</p>

---

**KOZO** is a modern operating system built for clarity. It pairs an explicit, readable **Odin** kernel with **Rust** on the user side—designed so one person can follow the entire system from boot to application execution without wading through decades of legacy complexity.

- **Written in Odin** — Direct, readable systems code with no hidden control flow.
- **Explicit Boundaries** — Clear, capability-oriented separation between the kernel and user programs.
- **Verified End-to-End** — Reproducible builds and automated QEMU verification across every release.

## Try KOZO

Boot the published **[KOZO v1.4.2](https://github.com/irgordon/kozo/releases/tag/v1.4.2)** image in QEMU in under a minute—no source build or disk install required.

Follow **[Getting Started](docs/wiki/GETTING_STARTED.md)** to download and run it, or read the **[User Guide](docs/wiki/USER_GUIDE.md)** to see what happens under the hood.

> KOZO is an early-stage operating system built in the open. Today’s release runs a self-contained runtime demonstration in QEMU; standalone applications and interactive graphics are ahead on the [Roadmap](docs/ROADMAP.md).

ADR 0033 also qualifies an opt-in stateful Rust client. The published default
boot does not launch it; the kernel ELF remains byte-identical to v1.4.0.
In a separate observation build, [ADR 0034](docs/adr/0034-two-images-one-kernel.md)
qualifies two external native ELF64 test programs running in either order
without relinking the kernel. This does not add Linux application support.
[ADR 0035](docs/adr/0035-owned-native-surface.md) separately qualifies a
native client that draws an owned surface and responds to two key events.
This observation is not part of the published image or a general GUI stack.
[ADR 0036](docs/adr/0036-static-linux-echo-profile.md) qualifies a separate
observation build for one unmodified static Linux program: sbase `echo hello`,
with stdout writable or read-only. The published release remains v1.4.2.

## Dive Deeper

- **Explore & Run:** [Wiki](docs/wiki/README.md) · [Why KOZO?](docs/wiki/WHY_KOZO.md) · [Getting Started](docs/wiki/GETTING_STARTED.md) · [User Guide](docs/wiki/USER_GUIDE.md) · [Troubleshooting](docs/wiki/TROUBLESHOOTING.md)
- **Build & Contribute:** [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Maintainer Guide](docs/wiki/MAINTAINER_GUIDE.md) · [Governance](docs/GOVERNANCE.md) · [Changelog](CHANGELOG.md)

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE). See [LICENSE](LICENSE).
