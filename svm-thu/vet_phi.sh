#!/bin/bash
# Lần theo phí và số dư của giao dịch đầu tiên trong ví dụ chuyen_sol (A có 1 SOL chuyển
# 0,01 SOL cho B chưa tồn tại, phí 5.000 lamport) bằng gdb.
#   ./vet_phi.sh
# Sáu điểm dừng, đều trong agave/svm/src/ (đặt ở câu lệnh đầu tiên của thân hàm):
#   1. transaction_processor.rs:768           validate_transaction_nonce_and_fee_payer
#   2. account_loader.rs:406                  validate_fee_payer, trước khi trừ phí
#   3. account_loader.rs:438                  validate_fee_payer, sau khi trừ phí
#   4. rent_calculator.rs:127                 get_post_exec_account_rent_state
#   5. rent_calculator.rs:189                 transition_allowed
#   6. transaction_account_state_info.rs:110  verify_changes
# Điểm dừng 4 và 5 chạy ba lần: một lần cho người trả phí trước khi thực thi, hai lần sau
# khi thực thi (A và B); từ lần thứ hai chỉ in sáu khung gần nhất. Script thoát khi điểm dừng 1 chạy lần thứ hai (giao dịch kế tiếp).
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example chuyen_sol
lenh="$(mktemp)"
trap 'rm -f "$lenh"' EXIT
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set $lan = 0
break svm/src/transaction_processor.rs:768
commands
  if $lan == 1
    quit
  end
  set $lan = 1
  bt 40
  continue
end
break svm/src/account_loader.rs:406
commands
  bt 3
  printf "GT fee=%lu so_du_nguoi_tra_phi=%lu lamports_per_byte=%lu relax_post_exec_min_balance_check=%d\n", fee, payer_account.lamports, rent.lamports_per_byte, relax_post_exec_min_balance_check
  continue
end
break svm/src/account_loader.rs:438
commands
  printf "GT min_balance=%lu pre_balance=%lu post_balance=%lu\n", min_balance, pre_balance, post_balance
  continue
end
break svm/src/rent_calculator.rs:127
commands
  bt 40
  printf "GT account_lamports=%lu account_size=%lu min_balance=%lu pre_exec_balance=%lu relax_rent_exempt_criteria=%d\n", account_lamports, account_size, min_balance, pre_exec_balance, relax_rent_exempt_criteria
  continue
end
break svm/src/rent_calculator.rs:189
commands
  bt 40
  continue
end
break svm/src/transaction_account_state_info.rs:110
commands
  bt 40
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/chuyen_sol" 2>/dev/null | python3 -c '
import re, sys
ten = {1: "validate_transaction_nonce_and_fee_payer (transaction_processor.rs:768)",
       2: "validate_fee_payer, truoc khi tru phi (account_loader.rs:406)",
       3: "validate_fee_payer, sau khi tru phi (account_loader.rs:438)",
       4: "get_post_exec_account_rent_state (rent_calculator.rs:127)",
       5: "transition_allowed (rent_calculator.rs:189)",
       6: "verify_changes (transaction_account_state_info.rs:110)"}
so_lan, het, con_lai = {}, False, 40
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+), ", d)
    if m:
        n = int(m.group(1))
        so_lan[n] = so_lan.get(n, 0) + 1
        if n == 1 and so_lan[n] == 2:
            break
        # Dòng 110 là đầu vòng for của verify_changes: gdb dừng lại ở mỗi vòng, chỉ in lần đầu.
        het = n == 6 and so_lan[n] > 1
        if not het:
            print(f"== diem dung {n}, lan {so_lan[n]}: {ten[n]}")
        # Từ lần dừng thứ hai của một điểm, chỉ in các khung trong crate solana_svm gần nhất.
        con_lai = 40 if so_lan[n] == 1 else 6
        continue
    if d.startswith("GT "):
        print("   " + d[3:])
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*) at (\S+)$", d)
    if not m or het:
        continue
    ham, cu = m.group(2), None
    while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    het = ham.endswith("::main")
    # Lược các khung của thư viện chuẩn (Option::and_then, Iterator::fold, ...).
    if ham.startswith(("core::", "alloc::")):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m.group(3))
    if con_lai > 0:
        print(f"#{m.group(1):<3}{ham}  [{tep}]")
    con_lai -= 1
print("ghi chu: duong dan src/... tinh tu thu muc crate agave/svm; cac khung core:: va alloc:: da luoc")
print("         (so khung giu nguyen cua gdb); {impl#0} trong transaction_account_state_info la")
print("         impl TransactionAccountStateInfo, {impl#3} trong transaction_processor la")
print("         impl TransactionBatchProcessor.")
print("== so lan dung trong giao dich dau tien:")
for n in sorted(ten):
    them = " (mot loi goi; dong 110 la dau vong for nen gdb dung o moi vong)" if n == 6 else ""
    print(f"  diem dung {n}: {so_lan.get(n, 0) - (1 if n == 1 else 0)} lan{them}")
'
