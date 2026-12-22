#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 11 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có blake3, base58).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/ và kịch bản A, B, C cố định trong
# kich_ban.py (số liệu minh họa của sách, không ngẫu nhiên). hang_so.py đọc lại từng hằng số và dừng nếu lệch; lthash.py so
# hai véc-tơ test_hello_world của Agave. dan_thu_nho.py, ban_ghi_appendvec.py, ancient.py là tính tay kiểm bằng Python;
# lthash.py, bam_tai_khoan.py là cài lại của sách; mo_phong_kho.py, thu_nho.py là mô phỏng của sách chép lại thuật toán
# của Agave. Mỗi tệp kết quả ghi rõ điều đó ở các dòng đầu.
# ban_chup_rpc.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 40 giây); đổi điểm RPC bằng SOLANA_RPC. Kết quả là ảnh
# chụp tại slot ghi ở dòng thứ hai của tệp .txt, chạy lại sẽ cho slot khác. Để giữ số liệu đã dùng trong sách, đặt
# KHONG_GOI_MANG=1: khi đó chương trình đọc lại tệp .json đã lưu.
# bai_tap.py nhập các chương trình khác và đọc ket-qua/ban_chup_rpc.json nên chạy sau cùng.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 dan_thu_nho.py > ket-qua/dan_thu_nho.txt               # bài toán có lời giải 2 (phần tính tay)
python3 lthash.py > ket-qua/lthash.txt
python3 bam_tai_khoan.py > ket-qua/bam_tai_khoan.txt           # phần Rust đối chiếu các giá trị ở đây
python3 ban_ghi_appendvec.py > ket-qua/ban_ghi.txt             # bài tập 1
python3 mo_phong_kho.py > ket-qua/mo_phong_kho.txt             # bài tập 2
python3 thu_nho.py > ket-qua/thu_nho.txt                       # bài toán có lời giải 1
python3 ancient.py >> ket-qua/thu_nho.txt
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 ban_chup_rpc.py --doc-lai > ket-qua/ban_chup_rpc.txt
else
  python3 ban_chup_rpc.py > ket-qua/ban_chup_rpc.txt           # ghi thêm ban_chup_rpc.json
fi
python3 bai_tap.py > ket-qua/bai_tap.txt                       # lời giải hai bài toán và bốn bài tập, kiểm chéo

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools) và thư mục dựng của chương 7; xem kho-thu/README.md.
(cd kho-thu && ./chay.sh)
