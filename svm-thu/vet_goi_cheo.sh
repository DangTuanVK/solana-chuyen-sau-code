#!/bin/bash
# Lần theo một lời gọi chéo (CPI) bằng gdb trên ví dụ goi_cheo: chương trình simple-transfer
# (SBPF v3, chạy bằng mã máy do JIT sinh; svm-thu không tắt được JIT vì vm::execute chỉ
# chuyển sang trình thông dịch khi biên dịch với tính năng sbpf-debugger) gọi lệnh Transfer
# của System Program.
#   ./vet_goi_cheo.sh <đường dẫn tới simple_transfer_program.so>
# Năm điểm dừng (đặt ở câu lệnh đầu tiên của thân hàm):
#   1. agave/svm/src/transaction_processor.rs:1115     execute_loaded_transaction
#   2. agave/program-runtime/src/invoke_context.rs:635 process_executable_chain (dừng hai
#      lần: lệnh mức giao dịch ở tầng 1 và lệnh Transfer ở tầng 2)
#   3. solana-sbpf-0.27.0/src/jit.rs:83                JitProgram::invoke, nơi tiến trình
#      nhảy vào mã máy của simple-transfer
#   4. agave/program-runtime/src/cpi.rs:994            cpi_common
#   5. agave/programs/system/src/system_processor.rs:320  thân điểm vào của System Program
# gdb không lần ngược được qua khung mã JIT (không có thông tin gỡ lỗi), nên ngăn xếp ở các
# điểm dừng 4, 5 và lần dừng thứ hai của điểm 2 đứt tại đó; nửa dưới (từ main tới
# JitProgram::invoke) là ngăn xếp in ở điểm dừng 3. Tại mỗi điểm dừng trong program-runtime
# script in độ sâu ngăn xếp lệnh (instruction_stack.len), các phần tử của instruction_stack
# (chỉ số trong vết lệnh), độ dài vết lệnh và số CU còn lại của giao dịch.
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
so="$1"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example goi_cheo
lenh="$(mktemp)"
trap 'rm -f "$lenh"' EXIT
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
define trang_thai
  set $tc = $arg0
  set $n = $tc.instruction_stack.len
  set $p = $tc.instruction_stack.buf.inner.ptr.pointer.pointer as *const [usize; 2]
  if $n == 0
    printf "GT do_sau=0 instruction_stack=[] do_dai_vet=%lu cu_con_lai=%lu\n", $tc.instruction_trace.len, $tc.compute_meter.0.value.value
  end
  if $n == 1
    printf "GT do_sau=1 instruction_stack=[%lu] do_dai_vet=%lu cu_con_lai=%lu\n", (*$p)[0], $tc.instruction_trace.len, $tc.compute_meter.0.value.value
  end
  if $n == 2
    printf "GT do_sau=2 instruction_stack=[%lu, %lu] do_dai_vet=%lu cu_con_lai=%lu\n", (*$p)[0], (*$p)[1], $tc.instruction_trace.len, $tc.compute_meter.0.value.value
  end
end
break svm/src/transaction_processor.rs:1115
commands
  bt 60
  continue
end
break program-runtime/src/invoke_context.rs:635
commands
  bt 60
  trang_thai self.transaction_context
  continue
end
break solana-sbpf-0.27.0/src/jit.rs:83
commands
  bt 60
  continue
end
break program-runtime/src/cpi.rs:994
commands
  bt 60
  trang_thai invoke_context.transaction_context
  printf "GT account_infos_len=%lu signers_seeds_len=%lu\n", account_infos_len, signers_seeds_len
  continue
end
break programs/system/src/system_processor.rs:320
commands
  bt 60
  trang_thai invoke_context.transaction_context
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/goi_cheo" "$so" mot 2>/dev/null | python3 -c '
import re, sys
ten = {1: "execute_loaded_transaction (transaction_processor.rs:1115)",
       2: "process_executable_chain (invoke_context.rs:635)",
       3: "JitProgram::invoke, vao ma JIT cua simple-transfer (jit.rs:83)",
       4: "cpi_common (cpi.rs:994)",
       5: "than diem vao cua System Program (system_processor.rs:320)"}
so_lan, than_jit, het = {}, False, False
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+)(?:\.\d+)?, ", d)
    if m:
        n = int(m.group(1))
        so_lan[n] = so_lan.get(n, 0) + 1
        print(f"== diem dung {n}, lan {so_lan[n]}: {ten[n]}")
        het = than_jit = False
        continue
    if d.startswith("GT "):
        print("   " + d[3:])
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if not m or het:
        continue
    than = m.group(2)
    if than.startswith("?? ()"):
        if not than_jit:
            print(f"#{m.group(1):<3}(ma may do JIT sinh; gdb khong lan nguoc tiep duoc)")
        than_jit = het = True
        continue
    m2 = re.match(r"(.*) at (\S+)$", than)
    if not m2:
        continue
    ham, cu = m2.group(1), None
    while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    het = ham.endswith("::main")  # lược các khung khởi động của thư viện chuẩn
    # Lược các khung của thư viện chuẩn (Result::and_then, FnOnce::call_once, ...).
    if ham.startswith(("core::", "alloc::")):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m2.group(2))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("ghi chu: duong dan src/... tinh tu thu muc crate cua ham (agave/program-runtime, agave/programs/system,")
print("         agave/programs/bpf_loader, agave/syscalls); cac khung core:: va alloc:: da luoc (so khung giu nguyen cua gdb).")
print("         solana_syscalls::cpi::{impl#0} la impl BuiltinFunctionDefinition for SyscallInvokeSignedRust;")
print("         solana_system_program::system_processor::{impl#6} va solana_bpf_loader_program::{impl#0} la diem vao")
print("         Entrypoint do macro declare_process_instruction! sinh ra.")
print("         Ngan xep day du o tang 2 = ngan xep cua diem dung 5 (toi khung ma JIT) noi voi ngan xep cua diem dung 3.")
print("== so lan dung:")
for n in sorted(ten):
    print(f"  diem dung {n}: {so_lan.get(n, 0)} lan")
'
