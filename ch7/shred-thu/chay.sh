#!/bin/bash
# Chạy kiểm thử và các ví dụ Rust của chương 7, ghi kết quả vào ../ket-qua/ (các tệp khác trong
# thư mục đó do ../chay.sh của phần Python ghi).
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS và cargo 1.99.1). Xem README.md
# về libclang và g++ cho lần biên dịch đầu.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
KQ=../ket-qua
mkdir -p "$KQ"
cargo build -q --locked --examples
# Thứ tự dòng "test ..." đổi giữa các lần chạy (kiểm thử chạy song song) nên được sắp lại.
cargo test --locked --test ch7 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_shred.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_shred.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_shred.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_shred.txt"
[ "$dat" = 10 ] || { echo "co kiem thu khong dat" >&2; exit 1; }
cargo run -q --locked --example hang_so | tee "$KQ/shred_thu.txt"
cargo run -q --locked --example rs_doi_chieu | tee "$KQ/rs_doi_chieu.txt"
for vd in cat_shred khoi_phuc loc_shred turbine_agave khoi_blockstore; do
    cargo run -q --locked --example "$vd" | tee "$KQ/$vd.txt"
done
# Đối chiếu kết quả của phần Python (chạy ../chay.sh trước); thiếu tệp nào thì ghi rõ trong kết quả.
cargo run -q --locked --example doi_chieu -- "$KQ" | tee "$KQ/doi_chieu_python.txt"
# Cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_shred.sh | tee "$KQ/vet_shred.txt"
fi
