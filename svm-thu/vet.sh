#!/bin/bash
# In ngăn xếp lời gọi tại một hàm khi chạy một ví dụ của svm-thu, dùng cho các tiểu mục
# "Thực hành: lần theo ..." của sách.
#   ./vet.sh <ví dụ> <hàm đặt điểm dừng> [số khung, mặc định 20] [-- tham số của ví dụ]
#   ./vet.sh chuyen_sol solana_system_program::system_processor::transfer
# Cần gdb và env.sh của solana-tools (đặt SOLANA_TOOLS). Chỉ in lần dừng đầu tiên.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
vd="$1"; ham="$2"; shift 2
khung=20
if [ $# -gt 0 ] && [ "$1" != "--" ]; then khung="$1"; shift; fi
[ "${1:-}" = "--" ] && shift
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo build -q --locked --example "$vd"
# Mỗi khung in "#n hàm at tệp:dòng"; lược địa chỉ, tham số và tham số kiểu cho dễ đọc.
gdb -q -batch -ex "set print frame-arguments none" -ex "set width 0" -ex "break $ham" -ex run -ex "bt $khung" \
    --args "$CARGO_TARGET_DIR/debug/examples/$vd" "$@" 2>/dev/null | python3 -c '
import re, sys
for d in sys.stdin:
    m = re.match(r"#(\d+)\s+(?:0x[0-9a-f]+ in )?(.*) at (\S+)$", d.rstrip())
    if not m:
        continue
    ham, cu = m.group(2), None
    while cu != ham:  # bỏ tham số kiểu <...> lồng nhau
        cu, ham = ham, re.sub(r"<[^<>]*>", "", ham)
    ham = ham.split(" (")[0]
    tep = re.sub(r"^.*/code-solana/|^.*/registry/src/[^/]*/|^.*/code/svm-thu/", "", m.group(3))
    print(f"#{m.group(1):<3}{ham}  [{tep}]")
'
