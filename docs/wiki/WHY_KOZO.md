# Why KOZO?

What happens between a program asking for something and the kernel handing it back? KOZO is a new operating system built to make that exchange understandable. In the current demo you can follow one request, see who is allowed to answer it, and watch the program use the result.

## Why Odin and Rust?

The kernel is written in Odin so the code that owns memory and controls execution can be read as a sequence of explicit decisions. At the few boundaries where the processor needs particular instructions, the project uses assembly. Rust code sits on the other side: it can ask the kernel to do work, but sending a request does not give it control of the kernel.

## Why make builds reproducible?

Being able to read the code is only half the story. You should also be able to tell what you booted. A release includes checksums for its downloads. With the pinned tools, independent builds are checked for identical kernel bytes and, at a fixed build timestamp, identical boot images. The archive also carries logs from the particular run that tested it; those logs are not expected to repeat byte for byte.

## What can I do with it?

[Boot v1.4.0](GETTING_STARTED.md) and [follow the terminal output](USER_GUIDE.md). This is a self-contained demo, not a desktop. The [roadmap](../ROADMAP.md) describes what would have to work before a user could launch an application and interact with it on screen.
