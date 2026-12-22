#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 4 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders, base58).
# khoi_that.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 25 lần gọi, có nghỉ giữa các lần);
# đổi điểm RPC bằng SOLANA_RPC. Bốn chương trình còn lại không dùng mạng: đầu vào là mã nguồn cố định
# trong code-solana/, registry của cargo và các hàm đã kiểm ở code/ch3/phi.py.
# khoi_that.py lấy 20 slot đã chốt mới nhất; đặt SLOT_DAU=<slot> để lấy lại đúng một khoảng
# (kết quả trong sách: SLOT_DAU=484536260; điểm RPC công khai chỉ giữ khối cũ trong một thời gian).
# mo_phong_lap_lich.py là mô hình của sách (hạt cố định), chạy khoảng 5 giây, ghi thêm ket-qua/mo_phong.csv;
# khoi_that.py ghi thêm ket-qua/khoi_that.json và ket-qua/khoi_that.csv.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
python3 chi_phi_uu_tien.py > ket-qua/chi_phi_uu_tien.txt
python3 khoa_luong.py > ket-qua/khoa_luong_mo_phong.txt
python3 ngan_sach.py > ket-qua/ngan_sach.txt
python3 mo_phong_lap_lich.py > ket-qua/mo_phong.txt
python3 khoi_that.py > ket-qua/khoi_that.txt

# --- Phần Rust (chi_phi_that, khoa_luong, lo_cung_tai_khoan, vet_lo: các ví dụ svm-thu của chương 4): thêm lệnh ở dưới dòng này ---
(cd ../svm-thu && ./chay.sh)  # ghi chi_phi_that, khoa_luong, lo_cung_tai_khoan, vet_lo vào ket-qua/ của chương 4
