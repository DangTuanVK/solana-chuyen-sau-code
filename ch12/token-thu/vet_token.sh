#!/bin/bash
# Lần theo lời gọi chéo (CPI) sang chương trình Token bằng gdb, trên ví dụ ky_quy. Đặt điểm dừng
# ở thân CPI `cpi_common` (agave/program-runtime/src/cpi.rs:982, gdb neo vào dòng 994) và ở điểm
# vào thực thi chương trình `process_executable_chain` (invoke_context.rs:635). `ky_quy mot` chạy
# khoi_tao (1 CPI Transfer) rồi nhan (3 CPI: Transfer, Transfer, CloseAccount); các giao dịch
# dựng mint/tài khoản là lệnh Token mức giao dịch, KHÔNG có CPI nên không chạm cpi_common.
# Dự án dựng với debug "line-tables-only" nên gdb có tên hàm và dòng nhưng không có biến cục bộ;
# script chỉ in ngăn xếp (bt), đếm số lần chạm. gdb không lần ngược qua khung mã JIT của SBPF.
# Cần gdb và env.sh của solana-tools. Dùng: ./vet_token.sh
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example ky_quy
BIN="$CARGO_TARGET_DIR/debug/examples/ky_quy"
lenh="$(mktemp)"; trap 'rm -f "$lenh"' EXIT
cat > "$lenh" <<'GDB'
set pagination off
set print frame-arguments none
set width 0
break program-runtime/src/cpi.rs:982
commands
  silent
  printf "== cham cpi_common (than CPI)\n"
  bt 24
  continue
end
break program-runtime/src/invoke_context.rs:635
commands
  silent
  printf "== cham process_executable_chain (diem vao thuc thi mot chuong trinh)\n"
  bt 8
  continue
end
run mot
GDB
gdb -q -batch -x "$lenh" --args "$BIN" 2>/dev/null | python3 -I -c '
import re, sys
cpi = pec = 0
cur = None
for d in sys.stdin:
    d = d.rstrip()
    if "cham cpi_common" in d: cpi += 1; cur="cpi"; print(f"\n[cpi_common #{cpi}]"); continue
    if "cham process_executable_chain" in d: pec += 1; cur="pec"; continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if not m or cur!="cpi": continue
    than = m.group(2)
    if than.startswith("?? ()"):
        print(f"   #{m.group(1):<3}(ma JIT cua chuong trinh SBPF; gdb khong lan nguoc tiep)"); continue
    m2 = re.match(r"(.*) at (\S+)$", than)
    if not m2: continue
    ham, cu = m2.group(1), None
    while cu != ham:
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    if ham.startswith(("core::","alloc::","std::")) or "/rustc/" in m2.group(2): continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/", "", m2.group(2))
    print(f"   #{m.group(1):<3}{ham}  [{tep}]")
print(f"\n== so lan cham: cpi_common = {cpi}; process_executable_chain = {pec}")
print("ghi chu: khoi_tao goi 1 CPI; nhan goi 3 CPI (hai Token.Transfer, mot Token.CloseAccount) -> cpi_common 4 lan.")
print("process_executable_chain cham cho MOI lenh muc giao dich va MOI lan mot chuong trinh chay o tang CPI")
print("(ca cac giao dich dung mint/tai khoan). Duong di giua cpi_common va luc Token chay nam trong ma JIT,")
print("gdb khong doc duoc; xem nhat ky va CU o ky_quy_svm.txt. Du an dung line-tables-only nen khong in bien cuc bo.")
'
