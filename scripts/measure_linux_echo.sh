#!/usr/bin/env bash
# Build in pinned musl userspace; execute the hash-checked ELF on the host.
set -euo pipefail
aux="$PWD/scripts/measure_echo_auxv.py"
receipt="$PWD/scripts/linux_reference_receipt.py"
mkdir "$1"; cd "$1"
test "$(uname -m)" = x86_64
uname -a > kernel.txt
curl -fsSLo root.tar.gz https://dl-cdn.alpinelinux.org/alpine/v3.22/releases/x86_64/alpine-minirootfs-3.22.8-x86_64.tar.gz
curl -fsSLo source.tgz https://dl.suckless.org/sbase/sbase-0.1.tar.gz
printf '%s\n' '2d7f46af9b7e86ad64ebeba3fe9b75b62dd5b259e708afb2ab21268f627696e5  root.tar.gz' '86f6bb67bcc7df3ba7a3f11da72eaeb2cf58c23e9a35a7dbcd316395d934c634  source.tgz' | sha256sum -c -
image=$(docker import root.tar.gz)
docker run --rm -v "$PWD:/out" "$image" /bin/sh -ec 'apk add gcc=14.2.0-r6 musl-dev=1.2.5-r13 binutils=2.44-r3 make=4.4.1-r3; apk info -v >/out/packages.txt; cd /; tar xzf /out/source.tgz; cd sbase-0.1; make -j2 CC="gcc -static -s" CFLAGS=-Os echo; cp echo /out/echo' > build.log
sha=7494fc2896b3c2718414d92bf93ce755e80b7536c7cae07494c663919098cd65
echo "$sha  echo" | sha256sum -c -
if [[ "${2:-}" == --build-only || "${2:-}" == --build-and-trace ]]; then
  tar -xOzf source.tgz sbase-0.1/LICENSE > sbase-LICENSE
  curl -fsSL --max-time 60 https://distfiles.alpinelinux.org/distfiles/v3.22/musl-1.2.5.tar.gz -o musl.tgz
  echo 'a9a118bbe84d8764da0ea0d28b3ab3fae8477fc7e4085d90102b8596fc7c75e4  musl.tgz' | sha256sum -c -
  tar -xOzf musl.tgz musl-1.2.5/COPYRIGHT > musl-COPYRIGHT
  if [[ "${2:-}" == --build-only ]]; then exit 0; fi
fi
rm root.tar.gz source.tgz
readelf -hlWS echo > elf.txt
for prefix in echo /e/echo; do
  for mode in good bad; do
    base=${prefix//\//_}.$mode
    rc=0
    redir='1>"$3.stdout"'; [[ $mode == good ]] || redir='1</dev/null'
    : > "$base.stdout"
    # Close inherited nonstandard fds; trace from the final execve onward.
    python3 -c 'import os,sys;os.closerange(3,os.sysconf("SC_OPEN_MAX"));os.execvp("strace",sys.argv[1:])' strace -f -n -xx -X verbose -v -s 256 -o "$base.log" bash -c "exec -c -a \"\$1\" \"\$2\" hello $redir 2>\"\$3.stderr\"" _ "$prefix" "$PWD/echo" "$base" || rc=$?
    sed -n '/\[ *59\] execve(/h; /\[ *59\] execve(/!H; ${x;p;}' "$base.log" > "$base.trace"
    rm "$base.log"
    echo "$rc" > "$base.exit"
    test "$(sed -nE 's/.*\[ *([0-9]+)\].*/\1/p' "$base.trace" | grep -vx 59 | sort -nu | xargs)" = '3 16 20 158 218 231'
    test "$rc" = "$([[ $mode == good ]] && echo 0 || echo 1)"
    if [[ $mode == good ]]; then cmp "$base.stdout" <(printf 'hello\n'); test ! -s "$base.stderr"
    else cmp "$base.stderr" <(printf '%s: ferror <stdout>: Bad file descriptor\n' "$prefix"); test ! -s "$base.stdout"; grep -q 'writev(1,.*EBADF' "$base.trace"; fi
  done
done
if [[ "${2:-}" == --build-and-trace ]]; then
  python3 "$receipt" . > linux_ref.json
  exit 0
fi
for mode in good bad; do
  target='>aux.good.stdout'; [[ $mode == good ]] || target='1</dev/null'
  gdb -nx -q -batch ./echo -ex 'set exec-wrapper env -i' -ex "starti hello $target 2>aux.$mode.stderr" -ex "source $aux" -ex continue -ex 'printf "EXIT=%d\n", $_exitcode' > "aux.$mode.log"
  grep -qx "EXIT=$(cat _e_echo.$mode.exit)" "aux.$mode.log"
  grep -q '^Retained tags' "aux.$mode.log"
done
cmp aux.good.stdout echo.good.stdout
test ! -s aux.good.stderr
grep -Fq 'ferror <stdout>: Bad file descriptor' aux.bad.stderr
sha256sum echo > candidate.sha256
rm echo
sha256sum candidate.sha256 *.trace *.stdout *.stderr *.exit *.txt aux.*.log > SHA256SUMS
