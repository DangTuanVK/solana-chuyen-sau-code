#!/bin/bash
# Chương 11: lần theo đường ghi, đọc, flush và băm tài khoản của một Bank kiểm thử, bằng gdb (tệp
# chạy examples/ch11, bản debug).
#   ./vet_kho.sh
# Chương trình được chạy với tham số vet_kho: genesis, slot 0 ghi A, B, C; slot 1 có một giao dịch
# chuyển lamport; slot 2 sửa B và đóng C; sau đó slot 2 thành gốc, bộ đệm ghi được flush và A được
# đọc hai lần (src/sach/bam_bank.rs, hàm vet).
# Điểm dừng (đường dẫn tính từ agave/):
#   1. AccountsDb::write_accounts_to_cache               accounts-db/src/accounts_db.rs:4208  (ký hiệu)
#   2. AccountsDb::do_load, mọi lần gọi                  accounts-db/src/accounts_db.rs:2622  (ký hiệu)
#   3. AccountsDb::do_load, trúng bộ đệm ghi             accounts-db/src/accounts_db.rs:2633
#   4. AccountsDb::do_load, trúng bộ đệm đọc             accounts-db/src/accounts_db.rs:2654
#   5. AccountsDb::do_load, qua chỉ mục và tệp           accounts-db/src/accounts_db.rs:2675
#   6. AccountsDb::flush_slot_cache                      accounts-db/src/accounts_db.rs:3430
#   7. AccountsDb::store_accounts_for_flush              accounts-db/src/accounts_db.rs:4099  (ký hiệu)
#   8. AccountsDb::lt_hash_account_with_hasher           accounts-db/src/accounts_db.rs:3027  (ký hiệu)
#   9. Bank::enqueue_on_chain_accounts_lt_hash_updates   runtime/src/bank/accounts_lt_hash.rs:59   (ký hiệu)
#  10. Bank::enqueue_off_chain_accounts_lt_hash_updates  runtime/src/bank/accounts_lt_hash.rs:106  (ký hiệu)
#  11. AccountsLtHashAsyncProgress::process              runtime/src/bank/accounts_lt_hash.rs:424
#  12. Bank::finish_accounts_lt_hash_updates             runtime/src/bank/accounts_lt_hash.rs:192
#  13. Bank::hash_internal_state                         runtime/src/bank.rs:5593
# Ngăn xếp in ở lần dừng đầu của mỗi điểm; số lần dừng đếm bằng biến của gdb.
# Bản dựng chỉ giữ bảng số dòng, nên với hàm generic (nhận `impl StorableAccounts`, `impl
# ReadableAccount`, `impl Fn`) gdb chỉ đặt được một vị trí cho mỗi đơn vị biên dịch và bỏ sót các
# bản đơn hình hóa khác. Các điểm ghi "(ký hiệu)" vì vậy được đặt ở đầu MỌI bản đơn hình hóa, tìm
# bằng `nm` theo tên đã mã hóa (v0) của hàm trong crate solana_accounts_db thật hoặc trong module
# bank của dự án; các điểm còn lại đặt theo tệp:dòng. `do_load` của crate thật có hai bản đơn
# hình hóa nằm ở hai đơn vị biên dịch khác nhau, nên ba điểm 3–5 đếm đủ; kiểm lại bằng
# (điểm 2) = (điểm 3) + (điểm 4) + (điểm 5) + số lần không tìm thấy.
# Nguồn solana-runtime và solana-accounts-db được biên dịch thêm một lần qua liên kết tượng trưng
# trong src/ của dự án này (gdb ghi đường dẫn src/<tệp>); Bank của kịch bản này gọi bản
# solana-accounts-db thật. Bộ lọc đổi src/<tệp> thành agave/<gói>/src/<tệp>.
# Số lần dừng của điểm 8 và 11 phụ thuộc cách luồng băm gộp việc, nên mang nhãn [do].
# Cần gdb, nm và env.sh của solana-tools (đặt SOLANA_TOOLS).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
cargo build -q --locked --example ch11
lenh="$(mktemp)"
loc="$(mktemp)"
trap 'rm -f "$lenh" "$loc"' EXIT

# Bộ lọc: rút gọn ngăn xếp (bỏ tham số kiểu, đường dẫn máy, khung của thư viện chuẩn và của rayon).
cat > "$loc" <<'PY'
import os, re, sys
ten = dict(a.split("=", 1) for a in sys.argv[1:])
KHONG_TAT_DINH = {"8", "11"}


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


def duong_dan(tep):
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/ch11/kho-thu/", "", tep)
    if not tep.startswith("src/") or tep.startswith("src/sach/"):
        return tep
    # Tệp sau liên kết tượng trưng trong src/: tìm lại crate của Agave chứa tệp đó.
    for c in ["runtime", "accounts-db", "svm", "lattice-hash"]:
        if os.path.exists(os.path.join(AGAVE, c, tep.split(":")[0])):
            return f"agave/{c}/{tep}"
    return tep


so_lan, het = {}, True
for d in sys.stdin:
    d = d.rstrip()
    m = re.match(r"@@DIEM (\d+)$", d)
    if m:
        het = False
        print(f"== diem dung {m.group(1)}, lan 1: {ten[m.group(1)]}")
        continue
    m = re.match(r"@@DEM (\d+) (\d+)$", d)
    if m:
        so_lan[m.group(1)] = int(m.group(2))
        continue
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*)$", d)
    if not m or het:
        continue
    than = m.group(2)
    m2 = re.match(r"(.*) at (\S+)$", than)
    if not m2:
        continue
    ham = gon(m2.group(1))
    if ham.endswith("::main"):
        het = True  # lược các khung khởi động của thư viện chuẩn
    if ham.startswith(("core::", "alloc::", "std::", "test::", "rayon", "rayon_core::")) or m2.group(2).startswith("/rustc/"):
        continue
    if "/rayon" in m2.group(2):
        continue
    print(f"#{m.group(1):<3}{ham}  [{duong_dan(m2.group(2))}]")
print("== so lan dung:")
for n in sorted(ten, key=int):
    nhan = "[do] " if n in KHONG_TAT_DINH else ""
    print(f"  {nhan}diem dung {n} ({ten[n].split(' (')[0]}): {so_lan.get(n, 0)} lan")
print(f"  do_load khong tim thay tai khoan = (2) - (3) - (4) - (5) = {so_lan.get('2', 0) - so_lan.get('3', 0) - so_lan.get('4', 0) - so_lan.get('5', 0)} lan")
PY

# Mỗi mục: "tên|tệp:dòng" hoặc "tên|sym:<biểu thức chính quy trên tên ký hiệu đã mã hóa>".
ADB='^_RINvM[0-9a-z_]*NtCs[0-9A-Za-z]+_18solana_accounts_db11accounts_dbNt[0-9A-Za-z]+_10AccountsDb'
BANK='^_RINvM[0-9a-z_]*NtNtCs[0-9A-Za-z]+_7kho_thu4bank16accounts_lt_hashNt[0-9A-Za-z]+_4Bank'
diem=(
    "AccountsDb::write_accounts_to_cache|sym:${ADB}23write_accounts_to_cache"
    "AccountsDb::do_load, moi lan goi|sym:${ADB}7do_load"
    "AccountsDb::do_load, trung bo dem ghi|accounts-db/src/accounts_db.rs:2633"
    "AccountsDb::do_load, trung bo dem doc|accounts-db/src/accounts_db.rs:2654"
    "AccountsDb::do_load, qua chi muc va tep|accounts-db/src/accounts_db.rs:2675"
    "AccountsDb::flush_slot_cache|accounts-db/src/accounts_db.rs:3430"
    "AccountsDb::store_accounts_for_flush|sym:${ADB}24store_accounts_for_flush"
    "AccountsDb::lt_hash_account_with_hasher|sym:${ADB}27lt_hash_account_with_hasher"
    "Bank::enqueue_on_chain_accounts_lt_hash_updates|sym:${BANK}41enqueue_on_chain_accounts_lt_hash_updates"
    "Bank::enqueue_off_chain_accounts_lt_hash_updates|sym:${BANK}42enqueue_off_chain_accounts_lt_hash_updates"
    "AccountsLtHashAsyncProgress::process|accounts_lt_hash.rs:424"
    "Bank::finish_accounts_lt_hash_updates|accounts_lt_hash.rs:192"
    "Bank::hash_internal_state|bank.rs:5593"
)
tep_chay="$CARGO_TARGET_DIR/debug/examples/ch11"
ky_hieu="$(mktemp)"
nm "$tep_chay" | awk '{print $3}' > "$ky_hieu"
echo "##### Kich ban vet_kho (Bank kiem thu: slot 0, 1, 2; flush; doc A hai lan)"
{
    echo "set print frame-arguments none"
    echo "set width 0"
    echo "set pagination off"
    echo "set print thread-events off"
    i=1
    for d in "${diem[@]}"; do
        echo "set \$c$i = 0"
        vi_tri="${d#*|}"
        if [ "${vi_tri#sym:}" != "$vi_tri" ]; then
            mapfile -t ds < <(grep -E "${vi_tri#sym:}" "$ky_hieu")
        else
            ds=("$vi_tri")
        fi
        for b in "${ds[@]}"; do
            echo "break $b"
            echo "commands"
            echo "  silent"
            echo "  if \$c$i == 0"
            echo "    echo @@DIEM $i\\n"
            echo "    bt 40"
            echo "  end"
            echo "  set \$c$i = \$c$i + 1"
            echo "  continue"
            echo "end"
        done
        i=$((i + 1))
    done
    echo "run"
    i=1
    for d in "${diem[@]}"; do
        echo "printf \"@@DEM $i %d\\n\", \$c$i"
        i=$((i + 1))
    done
} > "$lenh"
rm -f "$ky_hieu"
ts=()
i=1
for d in "${diem[@]}"; do
    vi_tri="${d#*|}"
    [ "${vi_tri#sym:}" != "$vi_tri" ] && vi_tri="ky hieu"
    ts+=("$i=${d%|*} ($vi_tri)")
    i=$((i + 1))
done
gdb -q -batch -x "$lenh" --args "$tep_chay" vet_kho 2>/dev/null |
    AGAVE="$(readlink -f ../../../code-solana/agave)" python3 "$loc" "${ts[@]}"
