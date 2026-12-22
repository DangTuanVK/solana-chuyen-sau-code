#!/bin/bash
# Chương 6: lần theo máy ảo SBPF bằng gdb, ba phần.
#   ./vet_sbpf.sh <đường dẫn tới toi_thieu.so>
# Phần 1 (ví dụ tong_n, tham số thong_dich: tong_n với n = 4 trên solana-sbpf, chế độ thông
#   dịch): điểm dừng ở câu lệnh đầu của Interpreter::step (solana-sbpf-0.27.0/src/
#   interpreter.rs:213, nơi kiểm ngân sách); in pc, r0, r1, số lệnh đã tính (due_insn_count)
#   và ngân sách (previous_instruction_meter) ở cả 15 lần dừng, ngăn xếp lời gọi ở lần đầu.
# Phần 2 (ví dụ tong_n, tham số ghi_ngan_xep: mov64 r1, 4 / stxdw [r10-8], r1 /
#   ldxdw r0, [r10-8] / exit): điểm dừng trong MemoryMapping::map ở dòng 828 của
#   memory_region.rs, sau khi find_region đã trả vùng và điều kiện quyền ghi đã qua; in loại
#   truy cập, địa chỉ ảo, độ dài, địa chỉ đầu và độ dài của vùng tìm được.
# Phần 3 (ví dụ toi_thieu trên svm-thu, đường thật của Agave, mã máy do JIT sinh): điểm dừng
#   ở JitCompiler::compile (jit.rs:353), solana_program_runtime::vm::execute
#   (agave/program-runtime/src/vm.rs:192), EbpfVm::execute_program (sbpf vm.rs:427) và
#   JitProgram::invoke (jit.rs:83); in ngăn xếp lời gọi rút gọn tại mỗi lần dừng.
# Hàm step và map có #[inline(always)], nên điểm dừng đặt theo tệp:dòng, không theo tên hàm.
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
so="$1"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example tong_n --example toi_thieu
lenh="$(mktemp)"
loc="$(mktemp)"
trap 'rm -f "$lenh" "$loc"' EXIT

# Bộ lọc chung: rút gọn ngăn xếp (bỏ tham số kiểu, đường dẫn máy, khung của thư viện chuẩn).
cat > "$loc" <<'PY'
import re, sys
ten = dict(a.split("=", 1) for a in sys.argv[1:])
so_lan, het = {}, False
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+)(?:\.\d+)?, ", d)
    if m:
        n = m.group(1)
        so_lan[n] = so_lan.get(n, 0) + 1
        lap = so_lan[n] > 1  # ngăn xếp chỉ in ở lần dừng đầu của mỗi điểm
        print(f"== diem dung {n}, lan {so_lan[n]}: {ten.get(n, '')}" + (" (ngan xep nhu lan 1)" if lap and ten.get("rut") else ""))
        het = lap
        continue
    if d.startswith("GT "):
        print("   " + d[3:])
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if not m or het:
        continue
    than = m.group(2)
    m2 = re.match(r"(.*) at (\S+)$", than)
    if not m2:
        continue
    ham, cu = m2.group(1), None
    while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    het = ham.endswith("::main")  # lược các khung khởi động của thư viện chuẩn
    if ham.startswith(("core::", "alloc::", "std::")):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m2.group(2))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("== so lan dung:")
for n in sorted(k for k in ten if k != "rut"):
    print(f"  diem dung {n}: {so_lan.get(n, 0)} lan")
PY

echo "##### Phan 1: tong_n (n = 4), che do thong dich, tung buoc cua Interpreter::step"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set $lan = 0
break solana-sbpf-0.27.0/src/interpreter.rs:213
commands
  set $lan = $lan + 1
  if $lan == 1
    bt 30
  end
  set $vpc = self.reg[11]
  set $v0 = self.reg[0]
  set $v1 = self.reg[1]
  printf "GT buoc=%d pc=%lu r0=%lu r1=%lu da_tinh=%lu ngan_sach=%lu\n", $lan, $vpc, $v0, $v1, self.vm.due_insn_count, self.vm.previous_instruction_meter
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/tong_n" thong_dich 2>/dev/null |
    python3 "$loc" "1=Interpreter::step, truoc khi kiem ngan sach (interpreter.rs:213)"
echo "ghi chu: r1 truoc buoc 2 la MM_INPUT_START = 0x400000000 = 17179869184 (may_ao.rs dat nhu vm::execute cua Agave);"
echo "         da_tinh la due_insn_count TRUOC khi buoc do tang bo dem; buoc 15 (exit) ket thuc voi da_tinh = 15."

echo
echo "##### Phan 2: mov64 r1, 4 / stxdw [r10-8], r1 / ldxdw r0, [r10-8] / exit: MemoryMapping::map"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set $lan = 0
break solana-sbpf-0.27.0/src/interpreter.rs:213
commands
  silent
  set $vpc = self.reg[11]
  set $v0 = self.reg[0]
  set $v10 = self.reg[10]
  printf "GT [step] pc=%lu r0=%lu r10=%#lx\n", $vpc, $v0, $v10
  continue
end
break solana-sbpf-0.27.0/src/memory_region.rs:828
commands
  set $lan = $lan + 1
  if $lan == 1
    bt 30
  end
  set $vung = **region
  printf "GT vm_addr=%#lx len=%lu\n", vm_addr, len
  printf "GT vung tim duoc: vm_addr=%#lx vm_gap_shift=%d\n", $vung.vm_addr, $vung.vm_gap_shift
  printf "GT offset trong vung = vm_addr - vung.vm_addr = %lu\n", vm_addr - $vung.vm_addr
  output access_type
  echo \n
  output $vung.host
  echo \n
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/tong_n" ghi_ngan_xep 2>/dev/null |
    python3 -c '
import re, sys
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"solana_sbpf::memory_region::AccessType::(\w+)$", d)
    if m:
        print("GT access_type=" + m.group(1)); continue
    m = re.match(r"solana_sbpf::memory_region::HostBuffer::(\w+)\(\*(?:mut|const) \[u8\] \[(.*)\]\)$", d)
    if m:
        n = len(m.group(2).split(",")) if m.group(2) else 0
        duoi = "" if "..." not in m.group(2) else " (gdb chi in 200 phan tu dau)"
        print(f"GT vung tim duoc: HostBuffer::{m.group(1)}{duoi}"); continue
    print(d)
' | python3 "$loc" "2=MemoryMapping::map, vung da tim thay va qua kiem quyen ghi (memory_region.rs:828)"
echo "ghi chu: vm_gap_shift = 63 nghia la vung lien tuc (khong co khoang trong giua cac frame);"
echo "         0x200000ff8 = r10 - 8 voi r10 = 0x200001000; offset 4088 = 4096 - 8 trong vung ngan xep 262144 byte."

echo
echo "##### Phan 3: toi_thieu tren svm-thu (duong that cua Agave, JIT)"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
break solana-sbpf-0.27.0/src/jit.rs:353
commands
  bt 60
  continue
end
break program-runtime/src/vm.rs:192
commands
  bt 60
  continue
end
break solana-sbpf-0.27.0/src/vm.rs:427
commands
  bt 60
  continue
end
break solana-sbpf-0.27.0/src/jit.rs:83
commands
  bt 60
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/toi_thieu" "$so" 2>/dev/null |
    python3 "$loc" rut=1 "1=JitCompiler::compile (jit.rs:353)" \
        "2=solana_program_runtime::vm::execute (program-runtime/src/vm.rs:192)" \
        "3=EbpfVm::execute_program (sbpf vm.rs:427)" \
        "4=JitProgram::invoke, vao ma may cua toi_thieu (jit.rs:83)"
echo "ghi chu: duong dan src/... tinh tu thu muc crate cua ham (agave/program-runtime, agave/programs/bpf_loader);"
echo "         cac khung core::, alloc::, std:: da luoc (so khung giu nguyen cua gdb). solana_bpf_loader_program::{impl#0}"
echo "         la diem vao Entrypoint do macro declare_process_instruction! sinh ra, duoc goi nhu mot ham dung san"
echo "         qua EbpfVm::invoke_function; may ao cua chuong trinh toi_thieu duoc tao ben trong vm::execute."
echo "         Vi du toi_thieu gui hai giao dich toi cung mot chuong trinh. JitCompiler::compile chi chay mot lan,"
echo "         trong ProgramCacheEntry::load khi chuong trinh duoc nap vao bo dem o giao dich dau (truoc khi thuc thi),"
echo "         khong chay trong vm::execute; giao dich thu hai dung lai muc bo dem da bien dich."
