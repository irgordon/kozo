# ADR-0027: One post-session production timer phase

## Status

Accepted. Qualified on main at `07ab0178514a261747425e5a82b2cdac3b346115`
against reviewed page reference `b5f1379e337e6c98b555ba837bcf242b5d26d05c`.
[Step 112 in the task ledger](../../tasks/todo.json) records branch CI
`47493215950`, main CI `47494890340`, and the dual-profile ISO replay
evidence. Baseline: `2e6f3adae37f9a2b3b257df1fdb7a7f7706ac53c`. This is not a release.

## Context

ADR 0026 established one external timer delivery, EOI and return in a
fixture. The repeated service coordinator owns exactly two sessions and six
synchronous entries. A timer completion must not consume that budget.

## Decision

Run the window once, after coordinator finalization and before internal
capability dispatch. Preserve the complete 1,352-byte wire-3 code prefix;
append the 93-byte timer canary after the linked Rust section. The reviewed
reference revision, not the integrated kernel, supplies the full-page pin.
User code, data and stack mappings are unchanged.

Ring 0 owns a distinct saved stack slot and return label. Initialize and
read back the 136-byte capture slice before arming the one-shot. Only the
delivered, EOI-verified window admits the timer completion: match the exact
post-interrupt RIP, selectors, RSP and full saved flags. Compare the user
snapshot including its separate RSP witness and PUSHFQ image. Report
completion, clear and read back the entire slice, invalidate the APIC
mapping and saved continuation, and close the window before normal return.
The two timer markers follow the second wire-session return; the final
marker remains KOZO_RUNTIME_RETURN_OK. The coordinator is not incremented.

## Boundaries and evidence

The wire-3 frame still requires 0x2. For the timer interrupt and its separate
completion the guest admits 0xa97 or 0x10a97; independent QMP checks require
the exact registered pairing. PUSHFQ is checked against 0xa97, not used as
evidence of live RF. Negative timer controls remain fixture-only. This
decision supersedes ADR 0026's fixture-only activation rule, not its
per-vector frame or one-shot controller safety rules. It adds no scheduler,
third session, arbitrary callback, mapping allocation or public ABI.
