#!/bin/bash
# Chương 7: lần theo đường cắt shred và đường khôi phục bằng gdb, hai phần.
#   ./vet_shred.sh
# Phần 1 (ví dụ vet_cat, tham số cat: cắt 30.817 byte thành 2 nhóm FEC): điểm dừng ở
#   merkle::make_shreds_from_data (agave/ledger/src/shred/merkle.rs:1184),
#   finish_erasure_batch (:1341, sau các debug_assert đầu hàm), ReedSolomon::encode
#   (reed-solomon-erasure-6.0.0/src/core.rs:602), dòng dựng cây MerkleTree::try_new
#   (merkle.rs:1355), join_nodes (merkle_tree.rs:113) và dòng ký gốc Merkle
#   (merkle.rs:1357). Ngăn xếp in ở lần dừng đầu của mỗi điểm, kèm số lần dừng.
# Phần 2 (tham số khoi_phuc: bỏ 5 shred dữ liệu của một nhóm và khôi phục): điểm dừng ở
#   ShredRecoveryContext::rebuild_erasure_batch (filter.rs:638),
#   merkle::rebuild_erasure_batch_with_buffer (merkle.rs:852), hai dòng gọi Reed-Solomon trong
#   reconstruct_and_check_parity (reconstruct_data ở merkle.rs:981, encode_sep ở :1010) và
#   phép so gốc Merkle (merkle.rs:931). Các điểm dừng chỉ bật sau khi nhóm
#   mẫu đã được cắt xong (điểm dừng tạm ở dòng in "bat dau khoi phuc").
# Điểm dừng đặt theo tệp:dòng vì bản dựng chỉ giữ bảng số dòng (debug = "line-tables-only").
# Với hàm tổng quát (vd. MerkleTree::try_new_with_len) gdb chỉ đặt điểm dừng ở một bản đơn hình
# hóa, có thể không phải bản được gọi; vì vậy điểm dừng đặt ở dòng gọi trong hàm không tổng quát.
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
cargo build -q --locked --example vet_cat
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
    if ham.startswith(("core::", "alloc::", "std::")):
        continue
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/ch7/shred-thu/", "", m2.group(2))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
print("== so lan dung:")
for n in sorted(ten, key=int):
    print(f"  diem dung {n} ({ten[n].split(' (')[0]}): {so_lan.get(n, 0)} lan")
PY

echo "##### Phan 1: cat 30.817 byte thanh 2 nhom FEC (Shredder::make_shreds_from_data_slice)"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set pagination off
break ledger/src/shred/merkle.rs:1184
commands
  bt 40
  continue
end
break ledger/src/shred/merkle.rs:1341
commands
  bt 40
  continue
end
break reed-solomon-erasure-6.0.0/src/core.rs:602
commands
  bt 40
  continue
end
break ledger/src/shred/merkle.rs:1355
commands
  bt 40
  continue
end
break ledger/src/shred/merkle_tree.rs:113
commands
  bt 40
  continue
end
break ledger/src/shred/merkle.rs:1357
commands
  bt 40
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/vet_cat" cat 2>/dev/null |
    python3 "$loc" "1=merkle::make_shreds_from_data (ledger/src/shred/merkle.rs:1184)" \
        "2=finish_erasure_batch, truoc khi ghi header (merkle.rs:1341)" \
        "3=ReedSolomon::encode (reed-solomon-erasure core.rs:602)" \
        "4=dung cay Merkle: MerkleTree::try_new (merkle.rs:1355)" \
        "5=join_nodes (merkle_tree.rs:113)" \
        "6=ky goc Merkle: keypair.sign_message (merkle.rs:1357)"
echo "ghi chu: moi nhom FEC mot lan finish_erasure_batch, mot lan ma hoa RS, mot cay Merkle, mot chu ky."
echo "         MerkleTree::try_new va try_new_with_len la khung #2, #1 trong ngan xep cua join_nodes."
echo "         join_nodes: 2 x 63 lan khi dung hai cay 64 la (32 + 16 + 8 + 4 + 2 + 1 = 63 nut trong), va"
echo "         2 x 64 x 6 = 768 lan trong debug_assert!(shred.verify(..)) cua ban dung debug (merkle.rs:1363: moi"
echo "         shred tinh lai goc tu proof 6 muc); ban dung release khong co 768 lan nay."

echo
echo "##### Phan 2: bo 5 shred du lieu cua mot nhom va khoi phuc (ShredRecoveryContext::recover)"
cat > "$lenh" <<'GDB'
set print frame-arguments none
set width 0
set pagination off
tbreak examples/vet_cat.rs:24
commands
  break ledger/src/shred/filter.rs:638
  commands
    bt 40
    continue
  end
  break ledger/src/shred/merkle.rs:852
  commands
    bt 40
    continue
  end
  break ledger/src/shred/merkle.rs:981
  commands
    bt 40
    continue
  end
  break ledger/src/shred/merkle.rs:1010
  commands
    bt 40
    continue
  end
  break ledger/src/shred/merkle.rs:931
  commands
    bt 40
    continue
  end
  continue
end
run
GDB
gdb -q -batch -x "$lenh" --args "$CARGO_TARGET_DIR/debug/examples/vet_cat" khoi_phuc 2>/dev/null |
    python3 "$loc" "2=ShredRecoveryContext::rebuild_erasure_batch (ledger/src/shred/filter.rs:638)" \
        "3=merkle::rebuild_erasure_batch_with_buffer (merkle.rs:852)" \
        "4=REED_SOLOMON.reconstruct_data trong reconstruct_and_check_parity (merkle.rs:981)" \
        "5=REED_SOLOMON.encode_sep: ma hoa lai de so voi shred ma da nhan (merkle.rs:1010)" \
        "6=so goc Merkle dung lai voi goc tham chieu (merkle.rs:931)"
echo "ghi chu: diem dung 1 la diem dung tam o examples/vet_cat.rs:24 (sau khi nhom mau da cat xong)."
echo "         59 shred nhan duoc > 32 nen duong di qua reconstruct_and_check_parity (merkle.rs:972): dung lai"
echo "         cac shred du lieu thieu, sau do ma hoa lai 32 manh ma va so voi cac shred ma da nhan;"
echo "         khi chi co dung 32 shred, ham goi REED_SOLOMON.reconstruct (merkle.rs:898) va khong so."
