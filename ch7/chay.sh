#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 7 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders; CARGO_HOME trỏ tới registry của cargo).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/, registry của cargo
# (hang_so.py đọc lại từng hằng số và dừng nếu lệch) và trạng thái cổng trong phan-tich/cong-tinh-nang.txt.
# merkle_shred.py 64 ký gốc Merkle bằng Ed25519 của solders (khóa của sách, hạt giống 32 byte 0x07).
# co_phan_rpc.py gọi RPC công khai của mạng chính (chỉ đọc, 3 lần gọi); đổi điểm RPC bằng SOLANA_RPC. Kết quả là
# ảnh chụp tại slot ghi ở dòng đầu của ket-qua/co_phan.txt, chạy lại sẽ cho slot khác. Để giữ số liệu đã dùng trong
# sách, đặt KHONG_GOI_MANG=1: khi đó co_phan_rpc.py đọc lại ket-qua/co_phan.json đã lưu.
# turbine_cay.py mainnet đọc ket-qua/co_phan.json nên phải chạy sau co_phan_rpc.py.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 bo_cuc_shred.py > ket-qua/bo_cuc_shred.txt
python3 rs_gf256.py 4_2 > ket-qua/rs_4_2.txt
python3 rs_gf256.py 64_32 > ket-qua/rs_64_32.txt
python3 mat_goi.py > ket-qua/mat_goi.txt        # ghi thêm ket-qua/mat_goi.csv
python3 merkle_shred.py 4 > ket-qua/merkle_4_la.txt
python3 merkle_shred.py 64 > ket-qua/merkle_64_la.txt
python3 merkle_kep.py > ket-qua/merkle_kep.txt
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 co_phan_rpc.py --doc-lai > ket-qua/co_phan.txt
else
  python3 co_phan_rpc.py > ket-qua/co_phan.txt  # ghi thêm ket-qua/co_phan.json
fi
python3 turbine_cay.py 11 > ket-qua/turbine_11_nut.txt
python3 turbine_cay.py mainnet > ket-qua/turbine_mainnet.txt

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
(cd shred-thu && ./chay.sh)  # mã thật của Agave: cat_shred, khoi_phuc, loc_shred, turbine_agave, khoi_blockstore, doi_chieu, vet_shred
