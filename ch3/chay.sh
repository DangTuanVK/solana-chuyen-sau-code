#!/bin/bash
# Chạy lại mọi ví dụ của chương 3 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders, blake3, base58).
# so_du_toi_thieu.py và phi_that.py gọi RPC công khai của mạng chính (chỉ đọc); đổi điểm RPC bằng SOLANA_RPC.
# Các chương trình còn lại không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/,
# phan-tich/cong-tinh-nang.txt và code/svm-thu/ket-qua/chuyen_sol.txt.
# phi_that.py lấy một khối đã chốt mới nhất; đặt SLOT_KHOI=<slot> để lấy lại đúng một khối
# (kết quả trong sách: slot 484522320; điểm RPC công khai chỉ giữ khối cũ trong một thời gian).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
python3 compact_u16.py > ket-qua/compact_u16.txt
python3 dung_giao_dich.py > ket-qua/giao_dich_byte.txt
python3 so_du_toi_thieu.py > ket-qua/so_du.txt
python3 phi.py > ket-qua/phi.txt
python3 khoa_lo.py > ket-qua/khoa_lo.txt
python3 phi_that.py ${SLOT_KHOI:-} > ket-qua/phi_that.txt

# --- Phần Rust (các ví dụ svm-thu của chương 3: nguoi_tra_phi, so_du_0392, v1, tao_tai_khoan, nap_tai_khoan, vet_phi): thêm lệnh ở dưới dòng này ---
(cd ../svm-thu && ./chay.sh)  # ghi các tệp kết quả của chương 3 vào ket-qua/, gồm cả vet_phi
