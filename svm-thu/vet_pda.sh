#!/bin/bash
# Lần theo lời gọi sol_try_find_program_address của chương trình pda-bam (lệnh 0) bằng gdb.
#   ./vet_pda.sh <đường dẫn tới pda_bam.so>
# Ba điểm dừng:
#   1. JitProgram::invoke (solana-sbpf 0.27.0, src/jit.rs:83): nơi tiến trình nhảy vào mã
#      máy do JIT sinh;
#   2. dòng đầu thân SyscallTryFindProgramAddress::rust (agave/syscalls/src/lib.rs:860);
#   3. dòng thử một bump trong vòng lặp (lib.rs:880), chỉ để đếm số lần chạy qua.
# gdb không lần ngược được qua khung mã JIT (không có thông tin gỡ lỗi), nên ngăn xếp được
# in làm hai nửa: từ main tới JitProgram::invoke, và từ mã JIT tới thân syscall.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
so="$1"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example pda_cu
gdb -q -batch -ex "set print frame-arguments none" -ex "set width 0" \
    -ex "break solana-sbpf-0.27.0/src/jit.rs:83" \
    -ex "break syscalls/src/lib.rs:860" -ex "break syscalls/src/lib.rs:880" \
    -ex run -ex "bt 60" -ex continue -ex "bt 5" \
    -ex continue -ex continue -ex continue -ex "info breakpoints" \
    --args "$CARGO_TARGET_DIR/debug/examples/pda_cu" "$so" 0 2>/dev/null | python3 -c '
import re, sys
ten = {1: "JitProgram::invoke (vao ma JIT)", 2: "than syscall, lib.rs:860", 3: "vong lap, lib.rs:880"}
so_lan, than_jit, het = {}, False, False
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+), ", d)
    if m:
        n = int(m.group(1))
        if n in (1, 2) and n not in so_lan:
            print(f"== diem dung {n}: {ten[n]}")
        so_lan[n] = so_lan.get(n, 0) + 1
        het = False
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if m and so_lan.get(3, 0) == 0 and not het:
        than = m.group(2)
        if than.startswith("?? ()"):
            if not than_jit:
                print(f"#{m.group(1):<3}(ma may do JIT sinh; gdb khong lan nguoc tiep duoc)")
            than_jit = True
            continue
        than_jit = False
        m2 = re.match(r"(.*) at (\S+)$", than)
        if not m2:
            continue
        ham, cu = m2.group(1), None
        while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
            cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
        ham = ham.split(" (")[0]
        tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m2.group(2))
        print(f"#{m.group(1):<3}{ham}  [{tep}]")
        het = ham.endswith("::main")  # lược các khung khởi động của thư viện chuẩn
print("ghi chu: solana_syscalls::{impl#11} la impl BuiltinFunctionDefinition for SyscallTryFindProgramAddress;")
print("         duong dan src/... tinh tu thu muc crate cua ham (agave/syscalls, agave/program-runtime, agave/programs/bpf_loader).")
print("== so lan dung:")
for n in sorted(ten):
    print(f"  diem dung {n} ({ten[n]}): {so_lan.get(n, 0)} lan")
'
