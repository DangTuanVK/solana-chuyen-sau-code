#!/bin/bash
# Chương 10: lần theo các hàm kinh tế khi Bank vượt ranh giới epoch, bằng gdb (tệp chạy
# examples/ch10, bản debug).
#   ./vet_kinh_te.sh
# Chương trình được chạy với tham số vet_kinh_te: cùng kịch bản với ví dụ ranh_gioi_epoch (genesis,
# bốn ranh giới epoch, bốn khối có chứng chỉ thưởng, ba giao dịch DelegateStake).
# Điểm dừng (đường dẫn tính từ agave/; dòng là dòng lệnh đầu tiên trong thân hàm):
#   1. Bank::process_new_epoch                      runtime/src/bank.rs:1910
#   2. Bank::compute_new_epoch_caches_and_rewards   runtime/src/bank.rs:1844
#   3. Stakes::calculate_activated_stake            runtime/src/stakes.rs:443
#   4. VoteAccounts::clone_and_filter_for_vat       vote/src/vote_account.rs:218
#   5. Bank::calculate_rewards                      runtime/src/bank/partitioned_epoch_rewards/calculation.rs:361
#   6. Bank::update_epoch_stakes                    runtime/src/bank.rs:2751
#   7. Bank::maybe_burn_vat_from_staked_accounts    runtime/src/bank.rs:2798
#   8. Bank::begin_partitioned_rewards              runtime/src/bank/partitioned_epoch_rewards/calculation.rs:281
#   9. Bank::calculate_epoch_inflation_rewards      runtime/src/bank.rs:3192
#  10. Bank::distribute_partitioned_epoch_rewards   runtime/src/bank/partitioned_epoch_rewards/distribution.rs:83
#  11. calc_vote_rewards_update_vote_states         runtime/src/block_component_processor/vote_reward.rs:434
#  12. calculate_reward                             runtime/src/block_component_processor/vote_reward.rs:498
#  13. Bank::distribute_transaction_fee_details     runtime/src/bank/fee_distribution.rs:91
#  14. stake_weighted_slot_leaders                  leader-schedule/src/lib.rs:50
# Ngăn xếp in ở lần dừng đầu của mỗi điểm, kèm số lần dừng. Điểm dừng đặt theo tệp:dòng vì bản
# dựng chỉ giữ bảng số dòng. Nguồn của solana-runtime được biên dịch qua liên kết tượng trưng trong
# src/ của dự án này, nên gdb ghi đường dẫn src/<tệp>; bộ lọc đổi lại thành agave/runtime/src/<tệp>.
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
cargo build -q --locked --example ch10
lenh="$(mktemp)"
loc="$(mktemp)"
trap 'rm -f "$lenh" "$loc"' EXIT

# Bộ lọc: rút gọn ngăn xếp (bỏ tham số kiểu, đường dẫn máy, khung của thư viện chuẩn và của rayon).
cat > "$loc" <<'PY'
import os, re, sys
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


AGAVE = os.environ["AGAVE"]


def duong_dan(tep, ham):
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/ch10/kinh-te-thu/", "", tep)
    if not tep.startswith("src/") or tep.startswith("src/sach/"):
        return tep
    # Cargo ghi đường dẫn tương đối src/<tệp> cho mọi crate nằm ngoài workspace của dự án; tìm lại
    # crate của Agave chứa tệp đó. Nguồn solana-runtime nằm sau liên kết tượng trưng trong src/.
    ung_vien = ["runtime", "vote", "leader-schedule", "random", "programs/vote", "svm", "accounts-db"]
    if "leader_schedule::" in ham or ham == "stake_weighted_slot_leaders":
        ung_vien.insert(0, "leader-schedule")
    elif "solana_vote::" in ham or ham == "clone_and_filter_for_vat":
        ung_vien.insert(0, "vote")
    for c in ung_vien:
        if os.path.exists(os.path.join(AGAVE, c, tep.split(":")[0])):
            return f"agave/{c}/{tep}"
    return tep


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
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if not m or het:
        continue
    than = m.group(2)
    m2 = re.match(r"(.*) at (\S+)$", than)
    if not m2:
        continue
    ham = gon(m2.group(1))
    het = ham.endswith("::main")  # lược các khung khởi động của thư viện chuẩn
    if ham.startswith(("core::", "alloc::", "std::", "test::", "rayon", "rayon_core::")) or m2.group(2).startswith("/rustc/"):
        continue
    if "/rayon" in m2.group(2):
        continue
    print(f"#{m.group(1):<3}{ham}  [{duong_dan(m2.group(2), ham)}]")
print("== so lan dung:")
for n in sorted(ten, key=int):
    print(f"  diem dung {n} ({ten[n].split(' (')[0]}): {so_lan.get(n, 0)} lan")
PY

diem=(
    "Bank::process_new_epoch|bank.rs:1910"
    "Bank::compute_new_epoch_caches_and_rewards|bank.rs:1844"
    "Stakes::calculate_activated_stake|stakes.rs:443"
    "VoteAccounts::clone_and_filter_for_vat|vote_account.rs:218"
    "Bank::calculate_rewards|calculation.rs:361"
    "Bank::update_epoch_stakes|bank.rs:2751"
    "Bank::maybe_burn_vat_from_staked_accounts|bank.rs:2798"
    "Bank::begin_partitioned_rewards|calculation.rs:281"
    "Bank::calculate_epoch_inflation_rewards|bank.rs:3192"
    "Bank::distribute_partitioned_epoch_rewards|distribution.rs:83"
    "calc_vote_rewards_update_vote_states|vote_reward.rs:434"
    "calculate_reward|vote_reward.rs:498"
    "Bank::distribute_transaction_fee_details|fee_distribution.rs:91"
    "stake_weighted_slot_leaders|leader-schedule/src/lib.rs:50"
)
echo "##### Kich ban ranh_gioi_epoch (tham so vet_kinh_te)"
{
    echo "set print frame-arguments none"
    echo "set width 0"
    echo "set pagination off"
    echo "set print thread-events off"
    for d in "${diem[@]}"; do
        echo "break ${d#*|}"
        echo "commands"
        echo "  bt 40"
        echo "  continue"
        echo "end"
    done
    echo "run"
} > "$lenh"
ts=()
i=1
for d in "${diem[@]}"; do
    ts+=("$i=${d%|*} (${d#*|})")
    i=$((i + 1))
done
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/ch10" vet_kinh_te 2>/dev/null |
    AGAVE="$(readlink -f ../../../code-solana/agave)" python3 "$loc" "${ts[@]}"
