#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 8 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders và base58).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/ (hang_so.py đọc lại từng hằng
# số và dừng nếu lệch), trạng thái cổng trong phan-tich/cong-tinh-nang.txt và code/ch7/ket-qua/co_phan.json
# (so_thoi_gian_chot.py; là mô phỏng của sách với hạt giống cố định).
# genesis_cert_rpc.py và mau_hieu_nang_rpc.py gọi RPC công khai của mạng chính (chỉ đọc); đổi điểm RPC bằng SOLANA_RPC.
# Kết quả là ảnh chụp tại slot ghi ở dòng đầu của tệp .txt, chạy lại sẽ cho slot khác. Để giữ số liệu đã dùng trong
# sách, đặt KHONG_GOI_MANG=1: khi đó hai chương trình đọc lại ket-qua/*.json đã lưu.
# chuyen_doi.py đọc ket-qua/genesis_cert.json nên phải chạy sau genesis_cert_rpc.py.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 poh_thu_nho.py > ket-qua/poh_thu_nho.txt
python3 thap_phieu.py > ket-qua/thap_phieu.txt
python3 nguong_tower.py > ket-qua/nguong_tower.txt
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 genesis_cert_rpc.py --doc-lai > ket-qua/genesis_cert.txt
  python3 mau_hieu_nang_rpc.py --doc-lai > ket-qua/mau_hieu_nang.txt
else
  python3 genesis_cert_rpc.py > ket-qua/genesis_cert.txt        # ghi thêm ket-qua/genesis_cert.json
  python3 mau_hieu_nang_rpc.py > ket-qua/mau_hieu_nang.txt      # ghi thêm ket-qua/mau_hieu_nang.json
fi
python3 chuyen_doi.py > ket-qua/chuyen_doi.txt
python3 so_thoi_gian_chot.py > ket-qua/so_thoi_gian_chot.txt   # ghi thêm so_thoi_gian_chot.csv và so_thoi_gian_chot_cdf.csv

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools) và thư mục dựng của chương 7; xem dong-thuan-thu/README.md.
(cd dong-thuan-thu && ./chay.sh)
