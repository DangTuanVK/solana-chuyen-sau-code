#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 12 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders, base58).
# Các chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/ và kịch bản cố định trong
# kich_ban.py (số liệu minh họa của sách, không ngẫu nhiên). hang_so.py đọc lại từng hằng số, enum và struct, dừng nếu
# lệch. vung_dau_vao.py, du_lieu_lenh.py, discriminator.py, phi_chuyen.py, tlv.py, ata.py là tính tay kiểm bằng Python;
# mo_phong_token.py là mô phỏng của sách chép lại thứ tự phép kiểm của p-token. Mỗi tệp kết quả ghi rõ điều đó ở các
# dòng đầu.
# giai_ma_token.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 15 giây); đổi điểm RPC bằng SOLANA_RPC. Kết quả là
# số đo tại slot ghi ở dòng thứ ba của tệp .txt, chạy lại sẽ cho slot và số dư khác. Để giữ số liệu đã dùng trong sách,
# đặt KHONG_GOI_MANG=1: khi đó chương trình đọc lại tệp .json đã lưu.
# ata.py và bai_tap.py đọc ket-qua/giai_ma_token.json nên chạy sau giai_ma_token.py; bai_tap.py chạy sau cùng.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 kich_ban.py > ket-qua/kich_ban.txt                     # địa chỉ cố định, phần Rust đối chiếu
python3 vung_dau_vao.py > ket-qua/vung_dau_vao.txt             # bài toán có lời giải 1
python3 du_lieu_lenh.py > ket-qua/du_lieu_lenh.txt
{ python3 discriminator.py; python3 phi_chuyen.py; python3 tlv.py; } > ket-qua/quy_uoc.txt
python3 mo_phong_token.py > ket-qua/mo_phong_token.txt         # lưu đồ chuyển token, ba giả mã; bài tập 2, 3
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 giai_ma_token.py --doc-lai > ket-qua/giai_ma_token.txt
else
  python3 giai_ma_token.py > ket-qua/giai_ma_token.txt         # ghi thêm giai_ma_token.json
fi
python3 ata.py > ket-qua/ata.txt
python3 bai_tap.py > ket-qua/bai_tap.txt                       # lời giải hai bài toán và bốn bài tập, kiểm chéo

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools); xem token-thu/README.md.
(cd token-thu && ./chay.sh)
