#!/bin/bash
# Chạy kiểm thử và các ví dụ Rust của chương 9, ghi kết quả vào ../ket-qua/ (các tệp khác trong
# thư mục đó do phần Python ghi; chạy phần Python trước để doi_chieu có dữ liệu).
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS và cargo 1.99.1). Xem README.md.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
KQ=../ket-qua
mkdir -p "$KQ"
cargo build -q --locked --examples
# Thứ tự dòng "test ..." đổi giữa các lần chạy (kiểm thử chạy song song) nên được sắp lại.
cargo test --locked --test ch9 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_ch9.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_ch9.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_ch9.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_ch9.txt"
[ "$dat" = 16 ] || { echo "co kiem thu khong dat" >&2; exit 1; }
# Các ví dụ tất định. Dòng có tiền tố "[do]" là số đo theo đồng hồ thật (lich_su_phieu: 6 dòng).
for vd in phieu_chung_chi pool_kich_ban lich_su_phieu mau_thuan; do
    cargo run -q --locked --example ch9 -- "$vd" | tee "$KQ/$vd.txt"
done
# parent_ready.txt là tệp của phần Python (parent_ready.py); kết quả của mã thật ghi sang tên khác.
cargo run -q --locked --example ch9 -- parent_ready | tee "$KQ/parent_ready_agave.txt"
# Bộ hẹn giờ: mục 4 là phép đo trên TimerManager thật (dòng "[do]"), không tất định tới 0,1 ms.
cargo run -q --locked --example ch9 -- bo_hen_gio | tee "$KQ/bo_hen_gio.txt"
# Đối chiếu kết quả của phần Python; thiếu tệp nào thì ghi rõ trong kết quả.
cargo run -q --locked --example ch9 -- doi_chieu "$KQ" | tee "$KQ/doi_chieu_python.txt"
# Kiểm thử có sẵn của agave-votor, biên dịch từ cùng các tệp nguồn (gói con kiem-thu-agave).
if [ -d kiem-thu-agave ]; then
    ./kiem_thu_agave.sh | tee "$KQ/votor_test.txt"
fi
# Cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_votor.sh | tee "$KQ/vet_votor.txt"
fi
