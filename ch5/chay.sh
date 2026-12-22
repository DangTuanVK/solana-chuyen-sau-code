#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 5 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders, base58; CARGO_HOME trỏ tới registry của cargo).
# Ba chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/, registry của cargo
# (hang_so.py đọc lại từng hằng số và dừng nếu lệch) và code/ch2/pda.py.
# giao_dich_loi.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 23 lần gọi, nghỉ 1,5 giây giữa các lần);
# đổi điểm RPC bằng SOLANA_RPC. Mặc định lấy 20 slot đã chốt mới nhất; đặt SLOT_DAU=<slot> để lấy lại đúng
# một khoảng (kết quả trong sách: SLOT_DAU=484553376; điểm RPC công khai chỉ giữ khối cũ trong một thời gian).
# Khoảng 100 slot dùng để tìm giao dịch chỉ-thu-phí (không chạy mặc định):
#   SLOT_DAU=484553376 SO_SLOT=100 TEN_TEP=giao_dich_loi_100 python3 giao_dich_loi.py > ket-qua/giao_dich_loi_100.txt
# pda.py dùng program id tất định; đặt PROGRAM_ID và NGUOI_DUNG (base58) để tính cho chương trình ky-thay thật.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 kich_thuoc_nap.py > ket-qua/kich_thuoc_nap_tinh_tay.txt
python3 cu_mac_dinh.py > ket-qua/cu_mac_dinh.txt
python3 pda.py > ket-qua/pda.txt
python3 giao_dich_loi.py > ket-qua/giao_dich_loi.txt
python3 giao_dich_loi_csv.py > ket-qua/giao_dich_loi.csv

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
(cd ../svm-thu && ./chay.sh)  # ghi ket_cuc, goi_cheo, do_sau, quyen_sua, ky_thay, kich_thuoc_nap, vet_goi_cheo vào ket-qua/ của chương 5
