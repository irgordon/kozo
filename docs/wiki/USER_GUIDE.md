# What happens when you boot KOZO?

[KOZO v1.4.0](https://github.com/irgordon/kozo/releases/tag/v1.4.0) runs a short demonstration automatically. QEMU supplies the virtual computer. The bootloader loads KOZO, and the kernel sets up memory and a protected place for a small Rust program to run.

## Follow the demonstration

Watch the lines beginning with `KOZO_` in the terminal where you started QEMU. They are progress reports, not commands to type.

1. **Startup.** The kernel prepares the processor and memory. Seeing only the bootloader's messages does not mean the demonstration finished.
2. **Two requests that depend on each other.** The user program asks the kernel for a calculation and uses the answer to choose what to ask for next. KOZO runs two sessions, clearing the first session's state before starting the second.
3. **Interrupt and return.** After the sessions finish, a timer interrupts user code once. KOZO checks that execution resumes correctly, cleans up, and finishes its remaining kernel work.

The last line of a successful run is:

```text
KOZO_RUNTIME_RETURN_OK
```

At that point the guest waits. There is no command prompt or graphics window to interact with. You can stop the emulator; you have not installed anything on your computer. If output stops **before** the final line, keep the last few lines and see [Troubleshooting](TROUBLESHOOTING.md).

[Run it yourself](GETTING_STARTED.md) · [Read the release notes](../releases/v1.4.0.md) · [See the plans for applications and graphics](../ROADMAP.md)
