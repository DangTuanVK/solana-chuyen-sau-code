#!/bin/bash
# Chạy kiểm thử và các ví dụ Rust của chương 8, ghi kết quả vào ../ket-qua/ (các tệp khác trong
# thư mục đó do ../chay.sh của phần Python ghi; chạy ../chay.sh trước để doi_chieu có dữ liệu).
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS và cargo 1.99.1). Xem README.md.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
KQ=../ket-qua
mkdir -p "$KQ"
cargo build -q --locked --examples
# Thứ tự dòng "test ..." đổi giữa các lần chạy (kiểm thử chạy song song) nên được sắp lại.
cargo test --locked --test ch8 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_ch8.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_ch8.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_ch8.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_ch8.txt"
[ "$dat" = 13 ] || { echo "co kiem thu khong dat" >&2; exit 1; }
for vd in poh_agave thap_agave nguong_agave genesis_agave; do
    cargo run -q --locked --example ch8 -- "$vd" | tee "$KQ/$vd.txt"
done
cargo run -q --locked --example ch8 -- tick_alpenglow | tee "$KQ/tick_alpenglow.txt"
# Máy trạng thái chuyển đổi: cấu hình sản xuất (gói chuyen-doi) và cấu hình kiểm thử (cùng mã nguồn).
cargo run -q --locked -p chuyen-doi | tee "$KQ/chuyen_doi_agave.txt"
cargo run -q --locked --example chuyen_doi_dev | tee "$KQ/chuyen_doi_agave_dev.txt"
# Đối chiếu kết quả của phần Python; thiếu tệp nào thì ghi rõ trong kết quả.
cargo run -q --locked --example ch8 -- doi_chieu "$KQ" | tee "$KQ/doi_chieu_python.txt"
# Tốc độ băm của máy: bản release, không tất định, không đưa vào so khớp giữa các lần chạy.
cargo run -q --locked --release -p toc-do-bam | tee "$KQ/toc_do_bam.txt"
# Cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_poh.sh | tee "$KQ/vet_poh.txt"
fi
