"""Host-derived expectations for the bounded module transport (not ELF admission)."""
import re

PREFIX = "KOZO_P2G1_"
CAPACITY = 32768
BOUNDS = ("KOZO_POST_SESSION_TIMER_SCRUBBED", "KOZO_CAPABILITY_DISPATCH_ENTER",
          "KOZO_RUNTIME_RETURN_OK")
TAIL = [
    PREFIX + "ISOLATION legacy_user_ok=1 module_user_leaf_count=0 staging_nx_sup_ok=1 app_root_created=0 grant_state=NONE",
    PREFIX + "SCRUB staging_qwords=8192 staging_or=0x0 limine_ptrs_zero=1",
]
REASONS = {"REJECT_NO_RESPONSE", "REJECT_BAD_COUNT", "REJECT_NULL_DESC",
           "REJECT_EMPTY_MODULE", "REJECT_OVERSIZED_MODULE"}


class OracleError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise OracleError(message)


def fnv1a64(data):
    h = 0xcbf29ce484222325
    for byte in data:
        h = ((h ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return h


def expected_handoff_lines(slot0, slot1):
    slots = slot0, slot1
    require(all(isinstance(s, bytes) and 1 <= len(s) <= CAPACITY for s in slots), "payload bounds")
    return [PREFIX + f"HANDOFF status=OK module_count=2 staged_bytes={sum(map(len, slots))} limine_ptrs_zero=1",
            *(PREFIX + f"SLOT slot={i} len={len(s)} digest=0x{fnv1a64(s):016x}" for i,s in enumerate(slots)),
            *TAIL]


def expected_reject_lines(reason, count):
    require(reason in REASONS and type(count) is int and 0 <= count < 1 << 64, "reject expectation")
    return [PREFIX + f"HANDOFF status={reason} module_count={count} staged_bytes=0 limine_ptrs_zero=1", *TAIL]


def verify_window(case, serial, expected):
    lines = serial.split('\n')
    # Legacy marker writers use CRLF. Gate 1 records themselves are LF only.
    legacy = [line.removesuffix('\r') for line in lines]
    require(all(legacy.count(b) == 1 for b in BOUNDS), case + ": missing or duplicate boundary")
    start,end,done = map(legacy.index, BOUNDS)
    require(start < end < done, case + ": window order")
    require(lines[start+1:end] == expected and
            [line for line in lines if line.lstrip().startswith(PREFIX)] == expected,
            case + ": record mismatch")


def verify_gate1_boot(case, serial, a, b):
    verify_window(case, serial, expected_handoff_lines(a, b))


def verify_gate1_reject(case, serial, reason, count):
    verify_window(case, serial, expected_reject_lines(reason, count))


def verify_gate1_pair(a, b, ab, ba, kernel_ab, kernel_ba, iso_ab, iso_ba):
    require(a != b and fnv1a64(a) != fnv1a64(b), "indistinguishable payload pair")
    require(all(re.fullmatch('[0-9a-f]{64}', h) for h in (kernel_ab,kernel_ba,iso_ab,iso_ba)), "invalid SHA-256")
    require(kernel_ab == kernel_ba and iso_ab != iso_ba, "image identity")
    verify_gate1_boot('ab', ab, a, b)
    verify_gate1_boot('ba', ba, b, a)
