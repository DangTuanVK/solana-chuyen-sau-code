#!/bin/bash
# Chương 8: lần theo Poh và tháp phiếu bằng gdb, hai phần (tệp chạy examples/ch8, bản debug).
#   ./vet_poh.sh
# Phần 1 (tham số vet_poh: dựng slot thu nhỏ có một lần ghi, sau đó Entry::verify ba entry thật):
#   điểm dừng ở Poh::hash (agave/entry/src/poh.rs:70), Poh::record (:83), Poh::tick (:99) và
#   next_hash_with_signatures (agave/entry/src/entry.rs:417).
# Phần 2 (tham số vet_thap: Tower::record_vote cho các slot 1, 2, 3, 4, 9): điểm dừng ở
#   TowerVoteState::process_next_vote_slot (agave/core/src/consensus/tower_vote_state.rs:38),
#   pop_expired_votes (:61, dòng while; dừng mỗi vòng lặp), dòng gỡ phiếu (:63) và double_lockouts (:71), dòng tăng
#   confirmation_count (:81).
# Ngăn xếp in ở lần dừng đầu của mỗi điểm, kèm số lần dừng. Điểm dừng đặt theo tệp:dòng vì bản
# dựng chỉ giữ bảng số dòng. Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
cargo build -q --locked --example ch8
lenh="$(mktemp)"
loc="$(mktemp)"
trap 'rm -f "$lenh" "$loc"' EXIT

# Bộ lọc: rút gọn ngăn xếp (bỏ tham số kiểu, đường dẫn máy, khung của thư viện chuẩn).
cat > "$loc" <<'PY'
import re, sys
ten = dict(a.split("=", 1) for a in sys.argv[1:])


def bo_ngoac(s):
    cu = None
    while cu != s:  # bỏ tham số kiểu <...> lồng nhau
        cu, s = s, re.sub(r"<[^<>]*>", "", s)
    return s


def gon(ham):
    """Rút gọn tên hàm của gdb: bỏ mã băm của crate, tham số kiểu; '<A as B>::f' thành 'A::f'."""
    ham = re.sub(r"\[[0-9a-f]{16}\]", "", ham).split(" (")[0]
    if ham.startswith("<"):
        sau, i = 0, 0
        for i, c in enumerate(ham):
            sau += (c == "<") - (c == ">")
            if sau == 0:
                break
        trong, con = ham[1:i], ham[i + 1:]
        ham = bo_ngoac(trong).split(" as ")[0] + con
    return bo_ngoac(ham).rstrip(":")


so_lan, het = {}, True
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"(?:Thread \d+ \S+ hit )?Breakpoint (\d+)(?:\.\d+)?, ", d)
    if m:
        n = m.group(1)
        so_lan[n] = so_lan.get(n, 0) + 1
        het = so_lan[n] > 1 or n not in ten  # ngăn xếp chỉ in ở lần dừng đầu của mỗi điểm
        if not het:
            print(f"== diem dung {n}, lan 1: {ten[n]}")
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
    ham = gon(m2.group(1))
    het = ham.endswith("::main")  # lược các khung khởi động của thư viện chuẩn
    if ham.startswith(("core::", "alloc::", "std::")) or m2.group(2).startswith("/rustc/"):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/ch8/dong-thuan-thu/", "", m2.group(2))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("== so lan dung:")
for n in sorted(ten, key=int):
    print(f"  diem dung {n} ({ten[n].split(' (')[0]}): {so_lan.get(n, 0)} lan")
PY


echo "##### Phan 1: slot thu nho co mot lan ghi, sau do Entry::verify ba entry (tham so vet_poh)"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set pagination off
break entry/src/poh.rs:70
commands
  bt 40
  continue
end
break entry/src/poh.rs:83
commands
  bt 40
  continue
end
break entry/src/poh.rs:99
commands
  bt 40
  continue
end
break entry/src/entry.rs:417
commands
  bt 40
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/ch8" vet_poh 2>/dev/null |
    python3 "$loc" "1=Poh::hash (entry/src/poh.rs:70)" \
        "2=Poh::record (poh.rs:83)" \
        "3=Poh::tick (poh.rs:99)" \
        "4=next_hash_with_signatures (entry/src/entry.rs:417)"
echo "ghi chu: lan dung dau cua moi diem thuoc buoc sinh slot (dung_slot); so lan dung gom ca hai buoc:"
echo "         sinh hai slot [2g,2t,4t] (mixin tho va mixin tu chu ky): moi slot 5 lan hash(1), 1 record, 2 tick;"
echo "         kiem ba entry: moi entry mot lan next_hash_with_signatures = Poh::new + hash(n-1) + tick/record."
echo "         tong: hash 2 x 5 + 3 = 13; record 2 + 1 = 3; tick 2 x 2 + 2 = 6."

echo
echo "##### Phan 2: Tower::record_vote cho slot 1, 2, 3, 4, 9 (tham so vet_thap)"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set pagination off
break core/src/consensus/tower_vote_state.rs:38
commands
  bt 40
  continue
end
break core/src/consensus/tower_vote_state.rs:61
commands
  bt 40
  continue
end
break core/src/consensus/tower_vote_state.rs:63
commands
  bt 40
  continue
end
break core/src/consensus/tower_vote_state.rs:71
commands
  bt 40
  continue
end
break core/src/consensus/tower_vote_state.rs:81
commands
  bt 40
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/ch8" vet_thap 2>/dev/null |
    python3 "$loc" "1=TowerVoteState::process_next_vote_slot (core/src/consensus/tower_vote_state.rs:38)" \
        "2=pop_expired_votes, dong while (tower_vote_state.rs:61)" \
        "3=go phieu het han: votes.pop_back (tower_vote_state.rs:63)" \
        "4=double_lockouts (tower_vote_state.rs:71)" \
        "5=increase_confirmation_count (tower_vote_state.rs:81)"
echo "ghi chu: 5 phieu -> 5 lan process_next_vote_slot va double_lockouts; 2 lan go phieu (phieu 4 va 3 khi bo phieu 9);"
echo "         conf tang 0 + 1 + 2 + 3 + 0 = 6 lan (phieu 9 khong lam tang conf nao)."
