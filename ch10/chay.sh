#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 10 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/. hang_so.py đọc lại từng hằng số và
# dừng nếu lệch; lich_lanh_dao.py so 30 trường hợp kiểm thử có sẵn của Agave trước khi in lịch của ví dụ; phan_vung.py so
# vectơ SipHash-1-3 và kiểm thử hash_to_partition. kich_hoat.py, lich_lanh_dao.py, vat.py, phan_vung.py là mô phỏng của
# sách, tất định; lam_phat.py và thuong_slot.py là tính tay kiểm bằng Python. Mỗi tệp kết quả ghi rõ điều đó ở các dòng đầu.
# thuong_epoch_rpc.py và kinh_te_rpc.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 100 và 45 giây); đổi điểm RPC
# bằng SOLANA_RPC. Kết quả là ảnh chụp tại slot ghi ở dòng thứ hai của tệp .txt, chạy lại sẽ cho slot và epoch khác. Để giữ
# số liệu đã dùng trong sách, đặt KHONG_GOI_MANG=1: khi đó hai chương trình đọc lại tệp .json đã lưu.
# giai_ma_stake.py và mục 3 của phan_vung.py đọc ket-qua/thuong_epoch_rpc.json nên chạy sau thuong_epoch_rpc.py.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 kich_hoat.py > ket-qua/kich_hoat.txt                   # ví dụ 22, 24, 4; bài tập 1
python3 lam_phat.py > ket-qua/lam_phat.txt                     # ghi thêm ket-qua/lam_phat.csv; bài tập 2
python3 lich_lanh_dao.py > ket-qua/lich_16_slot.txt
python3 thuong_slot.py > ket-qua/thuong_slot.txt               # bài toán có lời giải 2 (phần minh họa)
python3 vat.py > ket-qua/vat.txt                               # bài tập 3
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 thuong_epoch_rpc.py --doc-lai > ket-qua/thuong_epoch_rpc.txt
  python3 kinh_te_rpc.py --doc-lai > ket-qua/kinh_te_rpc.txt
else
  python3 thuong_epoch_rpc.py > ket-qua/thuong_epoch_rpc.txt   # bài toán có lời giải 1; ghi thêm thuong_epoch_rpc.json
  python3 kinh_te_rpc.py > ket-qua/kinh_te_rpc.txt             # ghi thêm kinh_te_rpc.json; bài toán 2 (phần mạng chính)
fi
python3 giai_ma_stake.py > ket-qua/giai_ma_stake.txt
python3 phan_vung.py > ket-qua/phan_vung.txt
python3 bai_tap.py > ket-qua/bai_tap.txt                       # lời giải hai bài toán và bốn bài tập, kiểm chéo

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools) và thư mục dựng của chương 7; xem kinh-te-thu/README.md.
(cd kinh-te-thu && ./chay.sh)
