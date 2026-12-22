#!/bin/bash
# Chạy kiểm thử và các ví dụ Rust của chương 10, ghi kết quả vào ../ket-qua/. Các tệp không có hậu
# tố _agave trong thư mục đó do phần Python ghi (../chay.sh); chạy phần Python trước để doi_chieu
# có dữ liệu. Tệp của phần Rust: <tên>_agave.txt, doi_chieu_python.txt, kiem_thu_ch10.txt,
# vet_kinh_te.txt.
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS và cargo 1.99.1). Xem README.md.
# Đặt CH10_TRIEU=1 để chạy thêm một Bank với một triệu tài khoản stake (khoảng 1 phút, cần 22 GB
# bộ nhớ); kết quả ghi vào phan_vung_trieu_agave.txt.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
./lien_ket.sh > /dev/null
KQ=../ket-qua
mkdir -p "$KQ"
cargo build -q --locked --examples
# Thứ tự dòng "test ..." đổi giữa các lần chạy (kiểm thử chạy song song) nên được sắp lại.
cargo test --locked --test ch10 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_ch10.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_ch10.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_ch10.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_ch10.txt"
[ "$dat" = 17 ] || { echo "co kiem thu khong dat" >&2; exit 1; }
# Mọi ví dụ đều tất định (khóa, địa chỉ, mã khối và thời gian đều cố định).
for vd in kich_hoat lich_lanh_dao lam_phat vat thuong_slot phan_vung ranh_gioi_epoch phi; do
    cargo run -q --locked --example ch10 -- "$vd" | tee "$KQ/${vd}_agave.txt"
done
if [ -n "${CH10_TRIEU:-}" ]; then
    CH10_TRIEU=1 cargo run -q --locked --example ch10 -- phan_vung | sed -n '/^## 2/,/^(moi dong/p' | tee "$KQ/phan_vung_trieu_agave.txt"
fi
# Đối chiếu kết quả của phần Python; thiếu tệp nào thì ghi rõ trong kết quả.
cargo run -q --locked --example ch10 -- doi_chieu "$KQ" | tee "$KQ/doi_chieu_python.txt"
# Cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_kinh_te.sh | tee "$KQ/vet_kinh_te.txt"
fi
