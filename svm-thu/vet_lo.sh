#!/bin/bash
# Lần theo lô đầu tiên của ví dụ lo_cung_tai_khoan (A có 1 SOL chuyển cho B hai lần trong một
# lô: 10.000.000 và 20.000.000 lamport) bằng gdb, để thấy cả lô nằm trong MỘT lời gọi
# load_and_execute_sanitized_transactions và giao dịch thứ hai nạp số dư do giao dịch thứ
# nhất để lại.
#   ./vet_lo.sh
# Bốn điểm dừng, đều trong agave/svm/src/:
#   1. transaction_processor.rs:477  câu lệnh đầu của load_and_execute_sanitized_transactions
#   2. transaction_processor.rs:526  đầu thân vòng lặp trên các giao dịch của lô (dòng 525);
#                                    chỉ số giao dịch đọc từ processing_results.len
#   3. account_loader.rs:406         validate_fee_payer: số dư người trả phí vừa nạp
#   4. transaction_processor.rs:648  giao dịch thành công: ghi tài khoản vào bộ đệm của lô
#                                    (update_accounts_for_successful_tx)
# Script thoát khi điểm dừng 1 chạy lần thứ hai (lô kế tiếp của ví dụ).
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example lo_cung_tai_khoan
lenh="$(mktemp)"
trap 'rm -f "$lenh"' EXIT
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set $lan = 0
break svm/src/transaction_processor.rs:477
commands
  if $lan == 1
    quit
  end
  set $lan = 1
  bt 40
  printf "GT so_giao_dich_trong_lo=%lu\n", sanitized_txs.length
  continue
end
break svm/src/transaction_processor.rs:526
commands
  printf "CS %lu\n", processing_results.len
  continue
end
break svm/src/account_loader.rs:406
commands
  bt 4
  printf "GT fee=%lu so_du_nguoi_tra_phi_vua_nap=%lu\n", fee, payer_account.lamports
  continue
end
break svm/src/transaction_processor.rs:648
commands
  bt 2
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/lo_cung_tai_khoan" 2>/dev/null | python3 -c '
import re, sys
ten = {1: "load_and_execute_sanitized_transactions (transaction_processor.rs:477)",
       2: "dau than vong lap tren giao dich (transaction_processor.rs:526)",
       3: "validate_fee_payer (account_loader.rs:406)",
       4: "ghi vao bo dem cua lo sau giao dich thanh cong (transaction_processor.rs:648)"}
so_lan, het, n, chi_so = {}, False, 0, None
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+)(?:\.\d+)?, ", d)
    if m:
        n = int(m.group(1))
        if n == 1 and so_lan.get(1, 0) == 1:
            break
        het = False
        if n != 2:
            so_lan[n] = so_lan.get(n, 0) + 1
            print(f"== diem dung {n}, lan {so_lan[n]}: {ten[n]}")
        continue
    if d.startswith("CS "):
        # Dòng 526 có hai vị trí mã máy (measure_us!), gdb dừng hai lần mỗi vòng: in một lần.
        if d[3:] != chi_so:
            chi_so = d[3:]
            so_lan[2] = so_lan.get(2, 0) + 1
            print(f"== diem dung 2, lan {so_lan[2]}: {ten[2]}")
            print(f"   chi_so_giao_dich (processing_results.len) = {chi_so}")
        continue
    if d.startswith("GT "):
        print("   " + d[3:])
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*) at (\S+)$", d)
    if not m or het or n == 2:
        continue
    ham, cu = m.group(2), None
    while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    het = ham.endswith("::main")
    if ham.startswith(("core::", "alloc::")):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m.group(3))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("ghi chu: src/lib.rs va examples/... tinh tu code/svm-thu; src/account_loader.rs tinh tu agave/svm.")
print("         Phia tren load_and_execute_sanitized_transactions la ma cua vi du, khong phai Consumer cua")
print("         banking stage. Giua hai lan dung cua diem dung 1 khong co lan nao khac: ca lo la mot loi goi.")
print("== so lan dung trong lo dau tien (2 giao dich):")
for k in sorted(ten):
    print(f"  diem dung {k}: {so_lan.get(k, 0)} lan")
'
