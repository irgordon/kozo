#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C TZ=UTC

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="${KOZO_RUNTIME_OUTPUT:-$ROOT/artifacts/runtime}"
[[ "$RUNTIME_DIR" == /* ]] || RUNTIME_DIR="$PWD/$RUNTIME_DIR"
BOOT_IMAGE_DIR="$RUNTIME_DIR/boot_image"
WORK_DIR="$BOOT_IMAGE_DIR/work"
IMAGE_ROOT="$BOOT_IMAGE_DIR/image-root"
KERNEL_ELF="$IMAGE_ROOT/boot/kozo/kozo-kernel.elf"
MANIFEST="$BOOT_IMAGE_DIR/manifest.json"
PACKAGE_METADATA="$BOOT_IMAGE_DIR/package_metadata.json"
BOOT_ISO="$BOOT_IMAGE_DIR/kozo.iso"
ISO_CONTENTS="$BOOT_IMAGE_DIR/iso_contents.txt"
KERNEL_ELF_REPORT="$RUNTIME_DIR/kernel_elf_report.json"
BRIDGE_TARGET="freestanding_amd64_sysv"
LIMINE_CMD=""
XORRISO_CMD=""
BLOCKER_CATEGORY=""
MISSING_COMPONENTS=()

fail() {
  printf "FAIL: %s\n" "$*" >&2
  exit 1
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "Missing command: $1"
}

need_file() {
  [[ -f "$1" ]] || fail "Required file missing: $1"
}

find_cmd() {
  command -v "$1" 2>/dev/null || true
}

find_limine_cmd() {
  local cmd
  if [[ -n "${LIMINE:-}" && -x "$LIMINE" ]]; then
    printf "%s\n" "$LIMINE"
    return
  fi
  cmd="$(find_cmd limine)"
  if [[ -n "$cmd" ]]; then
    printf "%s\n" "$cmd"
    return
  fi
  find_cmd limine-deploy
}

find_limine_artifact() {
  local name="$1"
  local candidate
  if [[ -n "${LIMINE_DIR:-}" ]]; then
    candidate="$(find "$LIMINE_DIR" -maxdepth 5 -type f -name "$name" -print -quit 2>/dev/null || true)"
    if [[ -n "$candidate" ]]; then
      printf "%s\n" "$candidate"
      return
    fi
  fi
  if [[ -n "${LIMINE_INSTALL:-}" ]]; then
    candidate="$(find "$LIMINE_INSTALL" -maxdepth 5 -type f -name "$name" -print -quit 2>/dev/null || true)"
    if [[ -n "$candidate" ]]; then
      printf "%s\n" "$candidate"
      return
    fi
  fi
  candidate="$ROOT/boot/limine/$name"
  if [[ -f "$candidate" ]]; then
    printf "%s\n" "$candidate"
  fi
}

prepare_directories() {
  rm -rf "$BOOT_IMAGE_DIR"
  mkdir -p "$WORK_DIR" "$IMAGE_ROOT/boot/limine" "$IMAGE_ROOT/boot/kozo"
}

build_kernel_objects() {
  local rust_options=() assembly_options=() paging_options=() odin_options=()
  if [[ -n "${KOZO_PHASE3B_CONTROL:-}" ]]; then
    paging_options=(-DKOZO_P3B_G1)
    assembly_options=(-DKOZO_P3B_G1)
    odin_options=(-define:KOZO_P3B_G1=true)
    if [[ "$KOZO_PHASE3B_CONTROL" == MECHANICS || "$KOZO_PHASE3B_CONTROL" == DIFFERENTIAL ]]; then
      paging_options+=(-DKOZO_P3B_G2)
      odin_options+=(-define:KOZO_P3B_G2=true)
      if [[ "$KOZO_PHASE3B_CONTROL" == DIFFERENTIAL ]]; then
        paging_options+=(-DKOZO_P3B_G3)
        odin_options+=(-define:KOZO_P3B_G3=true)
      fi
    fi
  fi
  if [[ -n "${KOZO_PHASE3A_CONTROL:-}" ]]; then
    paging_options=(-DKOZO_P3A_DEVICES)
    assembly_options=(-DKOZO_P3A_DEVICES)
    odin_options=(-define:KOZO_P3A_DEVICES=true)
    if [[ ( "$KOZO_PHASE3A_CONTROL" == SURFACE || "$KOZO_PHASE3A_CONTROL" == INTERACTIVE ) ]]; then
      if [[ "$KOZO_PHASE3A_CONTROL" == INTERACTIVE ]]; then
        paging_options+=(-DKOZO_P3A_INTERACTIVE)
      fi
      paging_options+=(-DKOZO_P2G1 -DKOZO_P2G2 -DKOZO_P2G3 -DKOZO_P3A_SURFACE)
      assembly_options+=(-DKOZO_P2G1 -DKOZO_P3A_SURFACE)
      odin_options+=(-define:KOZO_P2G2=true -define:KOZO_P2G3=true -define:KOZO_P3A_SURFACE=true)
    fi
  fi
  if [[ -n "${KOZO_PHASE2_CONTROL:-}" ]]; then
    [[ -n "${KOZO_RUNTIME_OUTPUT:-}" ]] || fail "Phase 2 requires isolated output"
    [[ -z "${KOZO_PHASE1_CONTROL:-}${KOZO_PHASE1_CASE:-}${KOZO_SYSCALL_CONTROL:-}${KOZO_TIMER_CONTROL:-}${KOZO_FAULT_SESSION:-}${KOZO_CHAIN_CONTROL:-}${KOZO_PF_CONTROL:-}${KOZO_TERMINAL_CONTROL:-}${KOZO_FAULT_MODE:-}" ]] || fail "Gate 1 is exclusive"
    paging_options=(-DKOZO_P2G1)
    assembly_options=(-DKOZO_P2G1)
    case "$KOZO_PHASE2_CONTROL" in
      HANDOFF) ;;
      ADMISSION|EXECUTION)
        paging_options+=(-DKOZO_P2G2); odin_options+=(-define:KOZO_P2G2=true)
        if [[ "$KOZO_PHASE2_CONTROL" == EXECUTION ]]; then
          paging_options+=(-DKOZO_P2G3); odin_options+=(-define:KOZO_P2G3=true)
        fi ;;
      *) fail "Unknown Phase 2 selector" ;;
    esac
  fi
  [[ -z "${KOZO_PHASE1_CASE:-}" || "${KOZO_PHASE1_CONTROL:-}" == APERTURE ]] || fail "Phase 1 case requires APERTURE control"
  if [[ -n "${KOZO_PHASE1_CONTROL:-}" ]]; then
    [[ "$KOZO_PHASE1_CONTROL" == APERTURE && -n "${KOZO_RUNTIME_OUTPUT:-}" ]] || fail "Phase 1 APERTURE requires isolated output"
    [[ -z "${KOZO_SYSCALL_CONTROL:-}${KOZO_TIMER_CONTROL:-}${KOZO_FAULT_SESSION:-}${KOZO_FAULT_MODE:-}${KOZO_CHAIN_CONTROL:-}${KOZO_PF_CONTROL:-}${KOZO_TERMINAL_CONTROL:-}" ]] || fail "Phase 1 is exclusive"
    paging_options=(-DKOZO_PHASE1_APERTURE)
    if [[ -n "${KOZO_PHASE1_CASE:-}" ]]; then
      case "$KOZO_PHASE1_CASE" in
        seed_a_e1)             paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x10003 -DP1C_MODE=0 -DP1C_NEG=0) ;;
        seed_b_e1)             paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x20406080 -DP1C_SALT=0x10003 -DP1C_MODE=0 -DP1C_NEG=0) ;;
        seed_a_e2)             paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x20005 -DP1C_MODE=0 -DP1C_NEG=0) ;;
        exit_after_call1)      paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x10003 -DP1C_MODE=1 -DP1C_NEG=0) ;;
        fault_after_call1)     paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x10003 -DP1C_MODE=2 -DP1C_NEG=0) ;;
        neg_allowlist_control) paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x10003 -DP1C_MODE=0 -DP1C_NEG=1) ;;
        post_odin_downgrade)   paging_options+=(-DKOZO_PHASE1_LIFECYCLE -DP1C_SEED=0x10203040 -DP1C_SALT=0x10003 -DP1C_MODE=0 -DP1C_NEG=0 -DP1C_POST_ODIN_DOWNGRADE) ;;
        *) fail "Unknown Phase 1 lifecycle case" ;;
      esac
      odin_options+=(-define:KOZO_PHASE1_LIFECYCLE=true)
      assembly_options+=(-DKOZO_PHASE1_LIFECYCLE)
    fi
    python3 "$ROOT/harness/phase1_rust_client.py" build "$WORK_DIR"
  fi
  if [[ -n "${KOZO_SYSCALL_CONTROL:-}" ]]; then
    [[ -n "${KOZO_RUNTIME_OUTPUT:-}" && -z "${KOZO_TIMER_CONTROL:-}${KOZO_FAULT_SESSION:-}${KOZO_CHAIN_CONTROL:-}" ]] || fail "Syscall controls require isolated output and exclusive control"
    case "$KOZO_SYSCALL_CONTROL" in
      OWNED_SERVICE_ROUNDTRIP|WRONG_OWNER_COPYIN|WRONG_OWNER_COPYOUT|INVALID_OPERAND_NO_COPYOUT)
        assembly_options+=(-DKOZO_OBSERVE_SYSCALL -DKOZO_ISOLATED_SYSCALL -DKOZO_OWNER_ISOLATED_ROUNDTRIP -DKOZO_OWNED_SERVICE "-DKOZO_SVC_${KOZO_SYSCALL_CONTROL}") ;;
      ISOLATED_ROUNDTRIP|WRONG_CTX_RETURN_RECORD|WRONG_CTX_R11_SEED|WRONG_CTX_LIVE_CR3_AT_SYSRET|PREMATURE_MSR_TEARDOWN_UD)
        assembly_options+=(-DKOZO_OBSERVE_SYSCALL -DKOZO_ISOLATED_SYSCALL "-DKOZO_OWNER_${KOZO_SYSCALL_CONTROL}") ;;
      OBSERVE|ROUNDTRIP|NONCANONICAL_RCX|RSP_OUT_OF_BOUNDS|RSP_MISALIGNED|UNSAFE_R11_IOPL|SCE_DISABLED_UD)
        assembly_options+=(-DKOZO_OBSERVE_SYSCALL "-DKOZO_SC_${KOZO_SYSCALL_CONTROL}") ;;
      *) fail "Unknown syscall control" ;;
    esac
  fi
  if [[ -n "${KOZO_TIMER_CONTROL:-}" ]]; then
    [[ -n "${KOZO_RUNTIME_OUTPUT:-}" && -z "${KOZO_FAULT_SESSION:-}" ]] || fail "Timer controls require isolated output"
    case "$KOZO_TIMER_CONTROL" in
      RETURN|SPOOF|UNARMED|EXHAUSTED|CPL0|SWITCH_OBSERVE)
        assembly_options+=(-DKOZO_TIMER_FIXTURE "-DKOZO_TIMER_${KOZO_TIMER_CONTROL}") ;;
      SWITCH|SWITCH_BUDGET_EXCEEDED|SWITCH_INVALID_SLOT|SWITCH_WRONG_ORDER|SWITCH_SENTINEL_CORRUPT)
        assembly_options+=(-DKOZO_TIMER_FIXTURE -DKOZO_TIMER_SWITCH_OBSERVE "-DKOZO_TIMER_${KOZO_TIMER_CONTROL}") ;;
      CR3_SWITCH|CR3_CROSS_ROOT|CR3_SHARED_STACK_PFN|CR3_PTE_GLOBAL_OR_LOWBITS|CR3_UNMAPPED_DATA_PF)
        assembly_options+=(-DKOZO_TIMER_FIXTURE -DKOZO_TIMER_SWITCH_OBSERVE -DKOZO_ISOLATED_ROOTS "-DKOZO_TIMER_${KOZO_TIMER_CONTROL}") ;;
      *) fail "Unknown timer control" ;;
    esac
  fi
  if [[ -n "${KOZO_FAULT_SESSION:-}" ]]; then
    [[ "$KOZO_FAULT_SESSION" == 1 || "$KOZO_FAULT_SESSION" == 2 ]] || fail "Invalid fixture session"
    [[ -n "${KOZO_RUNTIME_OUTPUT:-}" ]] || fail "Fault fixtures require an isolated output"
    rust_options=(--fault-fixture)
    if [[ "${KOZO_FAULT_MODE:-0}" == 9 ]]; then
      rust_options=(--response-fault-fixture)
    fi
    rust_options+=(--control "${KOZO_FAULT_MODE:-0}")
    assembly_options=("-DKOZO_FAULT_SESSION=$KOZO_FAULT_SESSION" "-DKOZO_FAULT_MODE=${KOZO_FAULT_MODE:-0}" -p "$WORK_DIR/fixed_user.stack.inc")
    if [[ -n "${KOZO_PF_CONTROL:-}" ]]; then
      [[ "$KOZO_FAULT_MODE" == 37 ]] || fail "PF controls require the isolated PF fixture"
      case "$KOZO_PF_CONTROL" in
        CR2|WRITE|PRESENT|FETCH|RSVD|FLAGS_ZERO|FLAGS_RF|FLAGS_IF|FLAGS_ZP|FLAGS_RF_ZP|FLAGS_AF|CS|SS|RSP|RIP|BYTES|DISABLED|STAGE|CLEANUP|BOTH)
          assembly_options+=("-DKOZO_PF_$KOZO_PF_CONTROL") ;;
        *) fail "Unknown PF fixture control" ;;
      esac
    fi
    case "${KOZO_TERMINAL_CONTROL:-}" in
      "") ;;
      READONLY|READBACK|SUPERVISOR)
        [[ "$KOZO_FAULT_MODE" == 19 || "$KOZO_FAULT_MODE" == 20 ]] || fail "Terminal control requires GP or PF"
        assembly_options+=(-DKOZO_TERMINAL_FIXTURE "-DKOZO_TERMINAL_${KOZO_TERMINAL_CONTROL}_FIXTURE")
        ;;
      *) fail "Unknown terminal control" ;;
    esac
  fi
  if [[ -n "${KOZO_CHAIN_CONTROL:-}" ]]; then
    [[ -n "${KOZO_FAULT_SESSION:-}" && -n "${KOZO_RUNTIME_OUTPUT:-}" ]] || fail "Chain controls require an isolated fixture"
    case "$KOZO_CHAIN_CONTROL" in
      SELECTOR|PARENT|GAP|TAIL|FOURTH|LATE_QUERY|LATE_FINAL)
        assembly_options+=("-DKOZO_CHAIN_FIXTURE" "-DKOZO_CHAIN_$KOZO_CHAIN_CONTROL") ;;
      *) fail "Unknown dependent chain fixture" ;;
    esac
  fi
  python3 "$ROOT/scripts/build_fixed_rust_user.py" "$WORK_DIR/fixed_user.o" "${rust_options[@]}"
  "$ROOT/scripts/build_odin_object.sh" "$WORK_DIR/kernel.o" "$ROOT/kernel" \
    "-target:$BRIDGE_TARGET" ${odin_options[@]+"${odin_options[@]}"} \
    -disable-red-zone -source-code-locations:filename -thread-count:1
  # NASM records its source argument verbatim in the ELF symbol table.
  (
    cd "$ROOT"
    if [[ "${KOZO_PHASE2_CONTROL:-}" == EXECUTION || ( "${KOZO_PHASE3A_CONTROL:-}" == SURFACE || "${KOZO_PHASE3A_CONTROL:-}" == INTERACTIVE ) ]]; then
      if [[ ( "${KOZO_PHASE3A_CONTROL:-}" == SURFACE || "${KOZO_PHASE3A_CONTROL:-}" == INTERACTIVE ) ]]; then
        nasm -DKOZO_P2G3 -DKOZO_P3A_SURFACE -f elf64 kernel/arch/x86_64/boot.asm -o "$WORK_DIR/boot.o"
      else
        nasm -DKOZO_P2G3 -f elf64 kernel/arch/x86_64/boot.asm -o "$WORK_DIR/boot.o"
      fi
    else
      nasm -f elf64 kernel/arch/x86_64/boot.asm -o "$WORK_DIR/boot.o"
    fi
    nasm "${paging_options[@]}" -f elf64 kernel/arch/x86_64/paging.asm -o "$WORK_DIR/paging.o"
    nasm "${assembly_options[@]}" -f elf64 kernel/arch/x86_64/privilege_transition.asm -o "$WORK_DIR/privilege_transition.o"
    nasm -f elf64 kernel/arch/x86_64/syscall.asm -o "$WORK_DIR/syscall.o"
    nasm -f elf64 kernel/arch/x86_64/memory.asm -o "$WORK_DIR/memory.o"
  )
}

link_kernel_elf() {
  local fixture_link_options=()
  if [[ -n "${KOZO_PHASE1_CONTROL:-}" ]]; then
    fixture_link_options=(-T "$ROOT/linker/phase1_client.ld" "$WORK_DIR/phase1_client_bundle.o")
  fi
  if [[ -n "${KOZO_FAULT_SESSION:-}" ]]; then
    if [[ "${KOZO_FAULT_MODE:-0}" == 37 ]]; then
      if [[ "${KOZO_PF_CONTROL:-}" != DISABLED ]]; then
        fixture_link_options=(-T "$ROOT/linker/pf_fixture.ld")
      fi
      if [[ "${KOZO_PF_CONTROL:-}" == BOTH ]]; then
        fixture_link_options+=(-T "$ROOT/linker/exception_fixture.ld")
      fi
    elif [[ "${KOZO_FAULT_MODE:-0}" == 15 ]]; then
      fixture_link_options=(-T "$ROOT/linker/exception_fixture_disabled.ld")
    else
      fixture_link_options=(-T "$ROOT/linker/exception_fixture.ld")
    fi
  fi
  lld -flavor gnu \
    -nostdlib --build-id=none --threads=1 \
    -T "$ROOT/linker/kernel.ld" \
    "${fixture_link_options[@]}" \
    -T "$ROOT/linker/exception_sites.ld" \
    -o "$KERNEL_ELF" \
    "$WORK_DIR"/{boot,fixed_user,kernel,memory,paging,privilege_transition,syscall}.o
}

stage_limine_config() {
  cp "$ROOT/boot/limine.conf" "$IMAGE_ROOT/boot/limine/limine.conf"
  if [[ -n "${KOZO_PHASE3A_CONTROL:-}" ]]; then
    printf '    resolution: 640x480x32\n' >> "$IMAGE_ROOT/boot/limine/limine.conf"
  fi
}

# Reuse the linked ELF and ISO tree; only module_path lines change for A/B vs B/A.
package_module_orders() {
  local order module config="$IMAGE_ROOT/boot/limine/limine.conf"
  cp "${KOZO_MODULE_A:?}" "$IMAGE_ROOT/boot/kozo/a.bin"
  cp "${KOZO_MODULE_B:?}" "$IMAGE_ROOT/boot/kozo/b.bin"
  for order in ab ba missing single empty oversized; do
    stage_limine_config
    case "$order" in
      ab) set -- a b ;;
      ba) set -- b a ;;
      missing) set -- ;;
      single) set -- a ;;
      empty)
        : > "$IMAGE_ROOT/boot/kozo/empty.bin"
        set -- a empty ;;
      oversized)
        dd if=/dev/zero of="$IMAGE_ROOT/boot/kozo/large.bin" bs=32769 count=1 2>/dev/null
        set -- a large ;;
    esac
    for module in "$@"; do
      printf '    module_path: boot():/boot/kozo/%s.bin\n' "$module" >> "$config"
    done
    create_bootable_iso
    install_limine_bootloader
    cp "$BOOT_ISO" "$BOOT_IMAGE_DIR/p2_g1_$order.iso"
  done
  # Keep the normal build outputs describing the A/B image.
  rm -- "$IMAGE_ROOT/boot/kozo/large.bin" "$IMAGE_ROOT/boot/kozo/empty.bin"
  stage_limine_config
  printf '    module_path: boot():/boot/kozo/%s.bin\n' a b >> "$config"
  cp "$BOOT_IMAGE_DIR/p2_g1_ab.iso" "$BOOT_ISO"
}

package_admission_pairs() {
  local dir="${KOZO_PHASE2_IMAGES:?}" pair lhs rhs
  local cases=(pos_and_hdr wx_and_overlap entry_and_valid budget_reclaim)
  local prefix=p2_g2
  if [[ "${KOZO_PHASE2_CONTROL:-}" == EXECUTION ]]; then
    prefix=p2_g3
    cases=(ab_reuse ba_reuse fault_then_relaunch rollback_then_launch)
  elif [[ "${KOZO_PHASE2_INPUT_SET:-admission}" == external ]]; then
    cases=(ab_reuse ba_reuse fault_then_relaunch rollback_then_launch)
  elif [[ "${KOZO_PHASE2_INPUT_SET:-admission}" != admission ]]; then
    fail "Unknown Gate 2 module pair set"
  fi
  for pair in "${cases[@]}"; do
    case "$pair" in
      pos_and_hdr) lhs=valid_multi_seg; rhs=early_bad_header ;;
      wx_and_overlap) lhs=rb_seg1_wx; rhs=rb_seg1_overlap ;;
      entry_and_valid) lhs=rb_bad_entry_rw; rhs=valid_multi_seg ;;
      budget_reclaim) lhs=rb_budget_mid_seg; rhs=valid_multi_seg ;;
      ab_reuse) lhs=payload_a; rhs=payload_b ;;
      ba_reuse) lhs=payload_b; rhs=payload_a ;;
      fault_then_relaunch) lhs=payload_a_fault; rhs=payload_b ;;
      rollback_then_launch) lhs=bad_entry_rw; rhs=payload_b ;;
    esac
    cp "$dir/$lhs.elf" "$IMAGE_ROOT/boot/kozo/a.elf"
    cp "$dir/$rhs.elf" "$IMAGE_ROOT/boot/kozo/b.elf"
    stage_limine_config
    printf '    module_path: boot():/boot/kozo/%s.elf\n' a b >> "$IMAGE_ROOT/boot/limine/limine.conf"
    create_bootable_iso
    install_limine_bootloader
    cp "$BOOT_ISO" "$BOOT_IMAGE_DIR/${prefix}_$pair.iso"
  done
  stage_limine_config
  create_bootable_iso
  install_limine_bootloader
  cp "$BOOT_ISO" "$BOOT_IMAGE_DIR/${prefix}_missing.iso"
}

detect_iso_tooling() {
  LIMINE_CMD="$(find_limine_cmd)"
  if [[ -n "${XORRISO:-}" && -x "$XORRISO" ]]; then
    XORRISO_CMD="$XORRISO"
  else
    XORRISO_CMD="$(find_cmd xorriso)"
  fi
  MISSING_COMPONENTS=()
  local missing_limine_artifact=0

  if [[ -z "$LIMINE_CMD" ]]; then
    MISSING_COMPONENTS+=("Limine executable")
  fi
  if [[ -z "$XORRISO_CMD" ]]; then
    MISSING_COMPONENTS+=("xorriso executable")
  fi
  if [[ -z "$(find_limine_artifact limine-bios-cd.bin)" ]]; then
    missing_limine_artifact=1
    MISSING_COMPONENTS+=("Limine BIOS CD artifact")
  fi
  if [[ -z "$(find_limine_artifact limine-bios.sys)" ]]; then
    missing_limine_artifact=1
    MISSING_COMPONENTS+=("Limine BIOS system artifact")
  fi
  if [[ -z "$(find_limine_artifact limine-uefi-cd.bin)" ]]; then
    missing_limine_artifact=1
    MISSING_COMPONENTS+=("Limine UEFI CD artifact")
  fi
  if (( missing_limine_artifact )); then
    MISSING_COMPONENTS=("Limine bootloader artifacts" "${MISSING_COMPONENTS[@]}")
  fi

  if (( ${#MISSING_COMPONENTS[@]} > 0 )); then
    BLOCKER_CATEGORY="missing_iso_generation_tooling"
  else
    BLOCKER_CATEGORY=""
  fi
}

stage_limine_artifacts() {
  cp "$(find_limine_artifact limine-bios-cd.bin)" "$IMAGE_ROOT/boot/limine/limine-bios-cd.bin"
  cp "$(find_limine_artifact limine-bios.sys)" "$IMAGE_ROOT/boot/limine/limine-bios.sys"
  cp "$(find_limine_artifact limine-uefi-cd.bin)" "$IMAGE_ROOT/boot/limine/limine-uefi-cd.bin"
}

create_bootable_iso() {
  local epoch_fields iso_date disk_guid
  if [[ -z "${SOURCE_DATE_EPOCH+x}" ]]; then
    [[ "$(git -C "$ROOT" rev-parse --show-toplevel)" == "$ROOT" ]] || fail "Export SOURCE_DATE_EPOCH when building outside the source Git checkout"
    SOURCE_DATE_EPOCH="$(git -C "$ROOT" log -1 --format=%ct HEAD)"
  fi
  [[ "$SOURCE_DATE_EPOCH" =~ ^[0-9]+$ ]] || fail "Invalid SOURCE_DATE_EPOCH"
  export SOURCE_DATE_EPOCH
  epoch_fields="$(python3 - "$IMAGE_ROOT" <<'PY'
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

root = Path(sys.argv[1])
epoch = int(os.environ["SOURCE_DATE_EPOCH"])
when = datetime.fromtimestamp(epoch, timezone.utc)
if when.year > 2155:
    sys.exit("Epoch outside ISO directory-record date range")
for path in [*root.rglob("*"), root]:
    if path.is_symlink() or not (path.is_file() or path.is_dir()):
        sys.exit(f"Unexpected ISO staging entry: {path}")
    path.chmod(0o755 if path.is_dir() else 0o644)
    os.utime(path, (epoch, epoch), follow_symlinks=False)
print(when.strftime("%Y%m%d%H%M%S00"), uuid.uuid5(uuid.NAMESPACE_URL, f"kozo-iso-gpt:{epoch}"))
PY
)"
  read -r iso_date disk_guid <<<"$epoch_fields"
  "$XORRISO_CMD" -as mkisofs \
    --modification-date="$iso_date" --set_all_file_dates "$iso_date" \
    --gpt_disk_guid "$disk_guid" -uid 0 -gid 0 \
    -V KOZO -publisher KOZO -preparer KOZO -appid KOZO \
    -R \
    -J \
    -joliet-long \
    -b boot/limine/limine-bios-cd.bin \
    -no-emul-boot \
    -boot-load-size 4 \
    -boot-info-table \
    --efi-boot boot/limine/limine-uefi-cd.bin \
    -efi-boot-part \
    --efi-boot-image \
    --protective-msdos-label \
    -o "$BOOT_ISO" \
    "$IMAGE_ROOT"
}

write_iso_contents() {
  if [[ ! -f "$BOOT_ISO" ]]; then
    : >"$ISO_CONTENTS"
    return
  fi

  if command -v bsdtar >/dev/null 2>&1; then
    bsdtar -tf "$BOOT_ISO" | sort >"$ISO_CONTENTS"
    return
  fi

  (
    cd "$IMAGE_ROOT"
    find . -type f -print | sed 's#^\./##' | sort
  ) >"$ISO_CONTENTS"
}

write_kernel_elf_report() {
  (
    cd "$ROOT"
    python3 "$ROOT/scripts/kernel_elf_report.py" \
      "$KERNEL_ELF" \
      "$ROOT/linker/kernel.ld" \
      "$KERNEL_ELF_REPORT"
    python3 - "$KERNEL_ELF_REPORT" <<'PY'
import json
import sys
from pathlib import Path

sites = json.loads(Path(sys.argv[1]).read_bytes())["bounded_user_exception_recovery"]
if sites["authorized_pf_rip"] and sites["authorized_rip"]:
    raise SystemExit("PF and UD recovery sites cannot both be armed")
PY
  )
}

install_limine_bootloader() {
  if [[ "$(basename "$LIMINE_CMD")" == "limine-deploy" ]]; then
    "$LIMINE_CMD" "$BOOT_ISO"
  else
    "$LIMINE_CMD" bios-install "$BOOT_ISO"
  fi
  # Limine's hybrid conversion chooses a fresh MBR disk ID; leave boot code
  # and all partition entries exactly as installed.
  python3 - "$BOOT_ISO" <<'PY'
import hashlib
import os
import sys

epoch = int(os.environ["SOURCE_DATE_EPOCH"])
digest = hashlib.sha256(f"kozo-mbr-sig:{epoch}".encode("ascii")).digest()
signature = (int.from_bytes(digest[:4], "little") or 1).to_bytes(4, "little")
with open(sys.argv[1], "r+b") as image:
    mbr = image.read(512)
    if mbr[510:] != b"\x55\xaa" or not any(mbr[446:510]):
        sys.exit("Limine did not produce a partitioned MBR")
    image.seek(440)
    image.write(signature)
    image.seek(0)
    if image.read(512) != mbr[:440] + signature + mbr[444:]:
        sys.exit("Unexpected MBR signature readback")
PY
}

write_manifest() {
  python3 - "$MANIFEST" <<'PY'
import json
import sys
from pathlib import Path

manifest = {
    "version": 0,
    "phase": "v0.3.2",
    "artifact_type": "boot-image-skeleton",
    "image_root": "artifacts/runtime/boot_image/image-root",
    "kernel_elf": "artifacts/runtime/boot_image/image-root/boot/kozo/kozo-kernel.elf",
    "kernel_elf_report": "artifacts/runtime/kernel_elf_report.json",
    "limine_config": "artifacts/runtime/boot_image/image-root/boot/limine/limine.conf",
    "does_not_prove": [
        "QEMU boot",
        "hardware trap execution",
        "Linux compatibility",
        "POSIX compatibility",
        "userspace execution",
        "process model behavior",
        "VFS behavior",
        "scheduler maturity",
        "ELF loading",
        "file descriptor behavior",
        "production readiness"
    ]
}

Path(sys.argv[1]).write_text(json.dumps(manifest, indent=2) + "\n")
PY
}

write_package_metadata() {
  python3 - "$PACKAGE_METADATA" "$BLOCKER_CATEGORY" "$BOOT_ISO" "$ROOT/boot/limine.conf" "$ISO_CONTENTS" ${MISSING_COMPONENTS[@]+"${MISSING_COMPONENTS[@]}"} <<'PY'
import json
import sys
from pathlib import Path

metadata_path = Path(sys.argv[1])
blocker_category = sys.argv[2]
image_path = Path(sys.argv[3])
limine_config_path = Path(sys.argv[4])
iso_contents_path = Path(sys.argv[5])
missing_components = sys.argv[6:]
relative_image_path = "artifacts/runtime/boot_image/kozo.iso"
relative_iso_contents_path = "artifacts/runtime/boot_image/iso_contents.txt"


def configured_kernel_path(path: Path) -> str:
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("path:"):
            return stripped.split(":", 1)[1].strip()
        if stripped.startswith("kernel_path:"):
            return stripped.split(":", 1)[1].strip()
    return ""


def normalized_kernel_path(path: str) -> str:
    if "):" in path:
        path = path.split("):", 1)[1]
    return path.lstrip("/")


def iso_contents(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


configured_path = configured_kernel_path(limine_config_path)
normalized_path = normalized_kernel_path(configured_path)
contents = iso_contents(iso_contents_path)

metadata = {
    "version": 0,
    "phase": "v0.4.4",
    "image_type": "iso",
    "boot_protocol": "Limine",
    "architecture": "x86_64",
    "image_path": relative_image_path,
    "image_exists": image_path.is_file(),
    "iso_contents": relative_iso_contents_path,
    "configured_kernel_path": configured_path,
    "normalized_kernel_path": normalized_path,
    "kernel_path_present_in_iso": normalized_path in contents,
    "generated_by": "scripts/build_boot_image.sh",
    "does_not_prove": [
        "QEMU boot",
        "serial output",
        "hardware trap execution",
        "Linux compatibility",
        "POSIX compatibility",
        "userspace execution",
        "process model behavior",
        "VFS behavior",
        "scheduler maturity",
        "ELF loading",
        "file descriptor behavior",
        "production readiness"
    ]
}

if blocker_category:
    metadata.update(
        {
            "outcome": "blocked",
            "blocker_category": blocker_category,
            "missing_components": missing_components,
            "proves": [
                "bootable ISO generation prerequisites were checked"
            ],
        }
    )
else:
    metadata.update(
        {
            "outcome": "packaged",
            "blocker_category": "missing_qemu_serial_evidence",
            "proves": [
                "bootable ISO generation completed"
            ],
        }
    )

metadata_path.write_text(json.dumps(metadata, indent=2) + "\n")
PY
}

need_cmd odin
need_cmd nasm
need_cmd lld
need_cmd cp
need_cmd python3
need_file "$ROOT/linker/kernel.ld"
need_file "$ROOT/boot/limine.conf"

if [[ -n "${KOZO_PHASE3A_CONTROL:-}" ]]; then
  [[ ( "$KOZO_PHASE3A_CONTROL" == DEVICES || ( "$KOZO_PHASE3A_CONTROL" == SURFACE || "$KOZO_PHASE3A_CONTROL" == INTERACTIVE ) ) && -n "${KOZO_RUNTIME_OUTPUT:-}" ]] || fail "Phase 3A requires isolated output"
  [[ -z "${KOZO_PHASE2_CONTROL:-}${KOZO_PHASE1_CONTROL:-}${KOZO_PHASE1_CASE:-}${KOZO_SYSCALL_CONTROL:-}${KOZO_TIMER_CONTROL:-}${KOZO_FAULT_SESSION:-}${KOZO_CHAIN_CONTROL:-}${KOZO_PF_CONTROL:-}${KOZO_TERMINAL_CONTROL:-}${KOZO_FAULT_MODE:-}" ]] || fail "Phase 3A DEVICES is exclusive"
fi
if [[ -n "${KOZO_PHASE3B_CONTROL:-}" ]]; then
  [[ ( "$KOZO_PHASE3B_CONTROL" == ADMISSION || "$KOZO_PHASE3B_CONTROL" == MECHANICS || "$KOZO_PHASE3B_CONTROL" == DIFFERENTIAL ) && -n "${KOZO_RUNTIME_OUTPUT:-}" && -d "${KOZO_PHASE3B_IMAGES:-}" ]] || fail "Phase 3B requires isolated output and modules"
  [[ -z "${KOZO_PHASE3A_CONTROL:-}${KOZO_PHASE2_CONTROL:-}${KOZO_PHASE1_CONTROL:-}${KOZO_PHASE1_CASE:-}${KOZO_SYSCALL_CONTROL:-}${KOZO_TIMER_CONTROL:-}${KOZO_FAULT_SESSION:-}${KOZO_CHAIN_CONTROL:-}${KOZO_PF_CONTROL:-}${KOZO_TERMINAL_CONTROL:-}${KOZO_FAULT_MODE:-}" ]] || fail "Phase 3B is exclusive"
fi
prepare_directories
build_kernel_objects
link_kernel_elf
python3 "$ROOT/scripts/check_phase1_layout.py" "$KERNEL_ELF" "${KOZO_PHASE1_CONTROL:-}"
if [[ -n "${KOZO_PHASE1_CONTROL:-}" ]]; then
  python3 "$ROOT/harness/phase1_rust_client.py" validate-elf "$KERNEL_ELF"
fi
write_kernel_elf_report
stage_limine_config
detect_iso_tooling
if [[ -z "$BLOCKER_CATEGORY" ]]; then
  stage_limine_artifacts
  if [[ "${KOZO_PHASE3B_CONTROL:-}" == DIFFERENTIAL ]]; then
    cp "$KOZO_PHASE3B_IMAGES/echo" "$IMAGE_ROOT/boot/kozo/input.elf"
    for order in WR_RO RO_WR; do
      stage_limine_config
      printf '    module_path: boot():/boot/kozo/input.elf\n    module_string: %s\n' "$order" >> "$IMAGE_ROOT/boot/limine/limine.conf"
      create_bootable_iso
      install_limine_bootloader
      cp "$BOOT_ISO" "$BOOT_IMAGE_DIR/p3b_$order.iso"
    done
  elif [[ -n "${KOZO_PHASE3B_CONTROL:-}" ]]; then
    printf '    module_path: boot():/boot/kozo/input.elf\n' >> "$IMAGE_ROOT/boot/limine/limine.conf"
    cases=(oversized interp overlap wx budget echo)
    if [[ "$KOZO_PHASE3B_CONTROL" == MECHANICS ]]; then cases=(RETURN GUARD); fi
    for case_name in "${cases[@]}"; do
      cp "$KOZO_PHASE3B_IMAGES/$case_name" "$IMAGE_ROOT/boot/kozo/input.elf"
      create_bootable_iso
      install_limine_bootloader
      cp "$BOOT_ISO" "$BOOT_IMAGE_DIR/p3b_$case_name.iso"
    done
  elif [[ "${KOZO_PHASE2_CONTROL:-}" == HANDOFF ]]; then
    package_module_orders
  elif [[ ( "${KOZO_PHASE3A_CONTROL:-}" == SURFACE || "${KOZO_PHASE3A_CONTROL:-}" == INTERACTIVE ) ]]; then
    cp "${KOZO_PHASE3A_IMAGE:?}" "$IMAGE_ROOT/boot/kozo/a.elf"
    cp "${KOZO_PHASE3A_BAD_IMAGE:?}" "$IMAGE_ROOT/boot/kozo/b.elf"
    stage_limine_config
    printf '    module_path: boot():/boot/kozo/%s.elf\n' a b >> "$IMAGE_ROOT/boot/limine/limine.conf"
    create_bootable_iso
    install_limine_bootloader
  elif [[ "${KOZO_PHASE2_CONTROL:-}" == ADMISSION || "${KOZO_PHASE2_CONTROL:-}" == EXECUTION ]]; then
    package_admission_pairs
  else
    create_bootable_iso
    install_limine_bootloader
  fi
  need_file "$BOOT_ISO"
fi
write_iso_contents
write_manifest
write_package_metadata

printf "Boot image skeleton written to %s\n" "$BOOT_IMAGE_DIR"
printf "Kernel ELF written to %s\n" "$KERNEL_ELF"
printf "Kernel ELF report written to %s\n" "$KERNEL_ELF_REPORT"
printf "Boot image packaging metadata written to %s\n" "$PACKAGE_METADATA"
if [[ -f "$BOOT_ISO" ]]; then
  printf "Bootable ISO written to %s\n" "$BOOT_ISO"
else
  printf "Bootable ISO not produced: %s\n" "$BOOT_ISO"
  printf "Blocker: %s\n" "$BLOCKER_CATEGORY"
fi
printf "This phase does not prove QEMU boot.\n"
