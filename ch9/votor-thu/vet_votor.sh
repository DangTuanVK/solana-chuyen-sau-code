#!/bin/bash
# Chương 9: lần theo đường đi của một phiếu trong Votor bằng gdb (tệp chạy examples/ch9, bản debug).
#   ./vet_votor.sh
# Chương trình được chạy với tham số vet_votor: kịch bản 1 nhánh chốt chậm (năm nút, khối b tới
# A, B, C; ba phiếu Notarize(b), chứng chỉ Notarize(b), ba phiếu Finalize(8), chứng chỉ Finalize(8)).
# Điểm dừng (đường dẫn tính từ agave/votor/src/):
#   1. EventHandler::try_notar                    event_handler.rs:776
#   2. EventHandler::try_final                    event_handler.rs:862
#   3. insert_vote_and_create_bls_message         voting_utils.rs:293
#   4. generate_vote_tx, dòng ký BLS              voting_utils.rs:228
#   5. ConsensusPool::add_pool_msg                consensus_pool.rs:260
#   6. VotePool::try_produce_cert                 consensus_pool/vote_pool.rs:48
#   7. ConsensusPool::insert_certificate          consensus_pool.rs:147
#   8. root_utils::set_root                       root_utils.rs:49
# Ngăn xếp in ở lần dừng đầu của mỗi điểm, kèm số lần dừng. Điểm dừng đặt theo tệp:dòng vì bản
# dựng chỉ giữ bảng số dòng. Các điểm 1–4 và 8 dừng trong luồng vòng sự kiện (solVotorEvLoop) của
# từng nút; các điểm 5–7 dừng trong luồng chính, nơi ví dụ gọi Pool đồng bộ.
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
cargo build -q --locked --example ch9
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
    if ham.startswith(("core::", "alloc::", "std::", "test::")) or m2.group(2).startswith("/rustc/"):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/ch9/votor-thu/", "", m2.group(2))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("== so lan dung:")
for n in sorted(ten, key=int):
    print(f"  diem dung {n} ({ten[n].split(' (')[0]}): {so_lan.get(n, 0)} lan")
PY



echo "##### Kich ban 1, nhanh chot cham (tham so vet_votor)"
{
    echo "set print frame-arguments none"
    echo "set width 0"
    echo "set pagination off"
    echo "set print thread-events off"
    for d in votor/src/event_handler.rs:776 votor/src/event_handler.rs:862 votor/src/voting_utils.rs:293 \
        votor/src/voting_utils.rs:228 votor/src/consensus_pool.rs:260 consensus_pool/vote_pool.rs:48 \
        votor/src/consensus_pool.rs:147 votor/src/root_utils.rs:49; do
        echo "break $d"
        echo "commands"
        echo "  bt 40"
        echo "  continue"
        echo "end"
    done
    echo "run"
} > "$lenh"
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/ch9" vet_votor 2>/dev/null |
    python3 "$loc" "1=EventHandler::try_notar (votor/src/event_handler.rs:776)" \
        "2=EventHandler::try_final (event_handler.rs:862)" \
        "3=insert_vote_and_create_bls_message (votor/src/voting_utils.rs:293)" \
        "4=generate_vote_tx, dong ky BLS (voting_utils.rs:228)" \
        "5=ConsensusPool::add_pool_msg (votor/src/consensus_pool.rs:260)" \
        "6=VotePool::try_produce_cert (votor/src/consensus_pool/vote_pool.rs:48)" \
        "7=ConsensusPool::insert_certificate (consensus_pool.rs:147)" \
        "8=root_utils::set_root (votor/src/root_utils.rs:49)"
echo "ghi chu: phan mo dau (Pool phu dung chung chi cua p, nam nut nhan chung chi Notarize(p)) cung di qua cac diem dung:"
echo "         try_notar 3 = 3 su kien Block (A, B, C); try_final 13 = 3 (goi tu try_notar) + 5 (BlockNotarized(p)) + 5 (BlockNotarized(b));"
echo "         6 phieu (3 Notarize, 3 Finalize) -> 6 lan insert_vote_and_create_bls_message va 6 lan ky BLS;"
echo "         try_produce_cert 35 = 5 (Pool phu) + 6 phieu x 5 Pool; insert_certificate 17 = 2 (Pool phu: Notarize(p), FinalizeFast(p))"
echo "         + 5 (Notarize(p)) + 5 (Notarize(b)) + 5 (Finalize(8)); add_pool_msg 100 = 5 + 25 (chung chi cua p: 5 lan nhan dau, 20 lan phat lai)"
echo "         + 30 (phieu) + 20 + 20 (moi Pool tu dung chung chi va phat cho 4 nut con lai); set_root 3 = A, B, C (nut da bo phieu cho slot 8)."

# Phần 2: cùng các điểm dừng trong một kiểm thử có sẵn của Agave (gói con kiem-thu-agave).
if [ -d kiem-thu-agave ]; then
    echo
    echo "##### Phan 2: kiem thu co san event_handler::tests::test_received_block_event_and_parent_ready_event (agave/votor/src/event_handler.rs:1655)"
    # Như kiem_thu_agave.sh: sổ cái tạm của kiểm thử nằm trong một thư mục tạm, xóa khi xong.
    so_cai="$(mktemp -d "$VOTOR_THU_TMP/vet-votor-XXXXXX")"
    export FARF_DIR="$so_cai/1/2/3/4/5/6/7/8"
    tim="$(mktemp)"
    cat > "$tim" <<'PY'
import json, sys
for d in sys.stdin:
    try:
        j = json.loads(d)
    except ValueError:
        continue
    if j.get("executable") and j.get("target", {}).get("name") == "kiem_thu_agave":
        print(j["executable"])
PY
    tep="$(cargo test -q --locked -p kiem-thu-agave --lib --no-run --message-format=json 2>/dev/null | python3 "$tim")"
    rm -f "$tim"
    {
        echo "set print frame-arguments none"
        echo "set width 0"
        echo "set pagination off"
        echo "set print thread-events off"
        for d in votor/src/event_handler.rs:776 votor/src/event_handler.rs:862 votor/src/voting_utils.rs:293 \
            votor/src/voting_utils.rs:228; do
            echo "break $d"
            echo "commands"
            echo "  bt 40"
            echo "  continue"
            echo "end"
        done
        echo "run"
    } > "$lenh"
    gdb -q -batch -x "$lenh" --args "$tep" --exact --test-threads=1 \
        agave::event_handler::tests::test_received_block_event_and_parent_ready_event 2>/dev/null |
        python3 "$loc" "1=EventHandler::try_notar (votor/src/event_handler.rs:776)" \
            "2=EventHandler::try_final (event_handler.rs:862)" \
            "3=insert_vote_and_create_bls_message (votor/src/voting_utils.rs:293)" \
            "4=generate_vote_tx, dong ky BLS (voting_utils.rs:228)"
    rm -rf "${so_cai:?}"
    echo "ghi chu: trong kiem thu, handle_event duoc goi thang tu luong kiem thu (khong qua event_loop)."
fi
