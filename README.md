<p align="center">
  <a href="https://kozo.page"><img src="kozo-logo.svg" width="240" alt="KOZO"></a>
</p>

# KOZO

KOZO is a small x86-64 operating-system kernel built to make low-level behavior
easy to inspect and verify. It is for people who want to study or extend a
kernel whose claimed behavior is tied to explicit tests and runtime evidence.

Low-level software can fail before normal debugging tools exist. KOZO addresses
that problem by keeping each runtime feature bounded, recording progress over
the serial port, and checking source, kernel-binary, and QEMU evidence against
machine-readable rules.

**Current published release:** [v1.4.0](https://github.com/irgordon/kozo/releases/tag/v1.4.0)
was published on 2026-12-05 from `a44d663d`. The [release notes](docs/releases/v1.4.0.md)
describe the post-session timer and reproducible builds.
[v1.3.0](docs/releases/v1.3.0.md) shipped wire v3 on 2026-12-04.

Start with the [wiki](docs/wiki/README.md), which routes users, maintainers,
and engineers to the right level of detail.

## What Works Today

KOZO currently boots on the governed x86-64 QEMU path, prepares a controlled
stack and memory region, initializes required CPU math state, activates
KOZO-owned page tables, executes two sequential Ring 3 sessions with fresh
kernel identities and verified reset between them, completes two internal
kernel operations, and stops in a deterministic halt loop.

On post-v1.3.0 `main`, two wire-v3 sessions make six synchronous `int 0x81`
entries, each with saved RFLAGS equal to `0x2`. After both sessions finish,
one CPL3 timer window delivers hardware vector `0x20`. A seventh `int 0x81`
completes that window, not a third session. Normal boot emits 54 ordered
markers ending in `KOZO_RUNTIME_RETURN_OK`; governed verification passes
67 checks. Post-v1.3.0 `main` also verifies whole-kernel ELF byte
identity across independent builds under the tested toolchain (`eea0dad`).
[ADR 0026](docs/adr/0026-bounded-cpl3-timer-delivery.md) (`b9cbab8`) proves
one external CPL3 timer interrupt, disarm, EOI and return in fixtures on
QEMU 8.2.2 and 11.1.2. [ADR 0027](docs/adr/0027-post-session-production-timer.md)
uses that window once after session finalization, not in the published v1.3.0 image.
Negative fault and timer-spoof probes remain fixture-only.
ADR 0028 separately qualifies two-context timer frame selection in fixtures;
normal boot still uses only the single post-session timer window.
The ADR 0029 fixture selects distinct CR3 roots and verifies separate
physical stacks at the same user address. It is not enabled in normal boot.

KOZO does not yet provide general
userspace, processes, a scheduler, a filesystem, Linux or POSIX compatibility,
or production readiness.

## Start Here

| I want to... | Start here |
| --- | --- |
| Download and run KOZO | [Getting Started](docs/wiki/GETTING_STARTED.md) |
| Understand why KOZO exists | [Why KOZO](docs/wiki/WHY_KOZO.md) |
| Understand the serial result | [User Guide](docs/wiki/USER_GUIDE.md) |
| Maintain or change KOZO | [Maintainer Guide](docs/wiki/MAINTAINER_GUIDE.md) |
| Study the implementation | [Engineering Overview](docs/wiki/ENGINEERING_OVERVIEW.md) |

From a configured development environment:

```bash
scripts/build_boot_image.sh
scripts/qemu_smoke.sh
python3 -m unittest discover -s tests
scripts/verify.sh
```

A successful QEMU run ends with `KOZO_RUNTIME_RETURN_OK`. Full verification
writes `artifacts/latest_verify.json` and reports `VERIFY: PASS`.

## Documentation

- [User and maintainer wiki](docs/wiki/README.md)
- [Detailed architecture](docs/ARCHITECTURE.md)
- [Runtime evidence](docs/RUNTIME_EVIDENCE.md)
- [Security boundaries](docs/SECURITY_MODEL.md)
- [Release checklist](docs/RELEASE_CHECKLIST.md)
- [Documentation audit](docs/DOCUMENTATION_AUDIT.md)
- [v1.0.0 documentation audit](docs/releases/v1.0.0-documentation-audit.md)

User, maintainer, and engineering entry paths start in `docs/wiki`. Detailed
architecture, contract, security, validation, and historical authority remains
under `docs`.

## Release Status

`v1.0.2` was intentionally skipped. The [v1.1.0 release](docs/releases/v1.1.0.md)
introduced the fixed execution context and bounded repeated sessions. Its
[release evidence](docs/releases/v1.1.0-evidence.md) records the immutable tag,
hosted asset hashes, and downloaded-ISO runtime result.

The earlier `v1.0.0-rc.1` prerelease remains immutable. KOZO v1.0.0 is not a
production desktop operating system.

The earlier `v1.0.1` final release remains immutable. Its
[release evidence](docs/releases/v1.0.1-evidence.md) records the patch boundary.

## Maintaining KOZO

Read the [Maintainer Guide](docs/wiki/MAINTAINER_GUIDE.md) before changing a
contract, validator, runtime marker, or generated report. Generated files are
review surfaces, not sources of truth, and must be refreshed through their
governed generators.

## License

KOZO is available under the MIT or Apache-2.0 license. See [LICENSE](LICENSE),
[LICENSE-MIT](LICENSE-MIT), and [LICENSE-APACHE](LICENSE-APACHE).
