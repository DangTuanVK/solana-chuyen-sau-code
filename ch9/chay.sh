#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 9 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/ (hang_so.py đọc lại từng hằng
# số và dừng nếu lệch; parent_ready.py và timers.py so từng dòng kiểm thử Rust trước khi chạy lại trên Python).
# pool.py, votor_nut.py, parent_ready.py là mô phỏng của sách, tất định (không dùng số ngẫu nhiên); timers.py và
# kich_thuoc_day.py là tính tay kiểm bằng Python. Mỗi tệp kết quả ghi rõ điều đó ở các dòng đầu.
# mau_rpc.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 80 giây); đổi điểm RPC bằng SOLANA_RPC. Kết quả là ảnh
# chụp tại slot ghi ở dòng thứ hai của mau_rpc.txt, chạy lại sẽ cho slot khác. Để giữ số liệu đã dùng trong sách, đặt
# KHONG_GOI_MANG=1: khi đó chương trình đọc lại ket-qua/mau_rpc.json đã lưu.
# kich_thuoc_day.py đọc code/ch7/ket-qua/co_phan.json (số tài khoản bỏ phiếu) nếu tệp đó có.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 ma_bitmap.py > ket-qua/ma_bitmap.txt
python3 parent_ready.py > ket-qua/parent_ready.txt
python3 pool.py 1 > ket-qua/kich_ban_1.txt
python3 pool.py 2 > ket-qua/kich_ban_2.txt
python3 pool.py 3 > ket-qua/kich_ban_3.txt
python3 pool.py bai-tap > ket-qua/pool_bai_tap.txt             # bảng phiếu mâu thuẫn, bài tập 1-4, bảng giao quorum
python3 votor_nut.py binh-thuong > ket-qua/vet_binh_thuong.txt
python3 votor_nut.py lanh-dao-hong > ket-qua/vet_lanh_dao_hong.txt
python3 votor_nut.py hai-khoi > ket-qua/vet_hai_khoi.txt
python3 votor_nut.py d-cham > ket-qua/vet_d_cham.txt           # bài tập 1 (kịch bản 2) có độ trễ
python3 votor_nut.py chia-doi > ket-qua/vet_chia_doi.txt
python3 votor_nut.py bai-toan-2 > ket-qua/bai_toan_2.txt       # bài toán có lời giải 2
python3 timers.py > ket-qua/timers.txt                         # ghi thêm ket-qua/timers.csv
python3 kich_thuoc_day.py > ket-qua/kich_thuoc_day.txt
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 mau_rpc.py --doc-lai > ket-qua/mau_rpc.txt
else
  python3 mau_rpc.py > ket-qua/mau_rpc.txt                     # ghi thêm ket-qua/mau_rpc.json
fi

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools) và thư mục dựng của chương 7; xem votor-thu/README.md.
(cd votor-thu && ./chay.sh)
