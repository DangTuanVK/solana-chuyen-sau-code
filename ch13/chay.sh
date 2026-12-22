#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 13 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12). Không cần gói ngoài thư viện chuẩn.
# Bốn loại kết quả, mỗi tệp ghi rõ loại ở các dòng đầu:
#   đọc từ mã  : hang_so.py (đọc lại từng hằng số từ code-solana/ và refs/txt/, dừng nếu lệch), topo_firedancer.py
#                (bảng tile và link của Firedancer), doi_chieu_firedancer.py (cổng Firedancer <-> Agave)
#   tính tay   : dau_khoi.py (BlockHeaderV1, UpdateParentV1), rotor.py (kỳ vọng, nhị thức minh họa, PS-P)
#   mô hình    : bai_tap.py (ba nhánh trạng thái cổng; vòng mcache)
#   số đo RPC  : cong_tinh_nang.py, phien_ban_nut.py gọi RPC công khai của mạng chính (chỉ đọc, vài giây); đổi điểm RPC
#                bằng SOLANA_RPC. Kết quả là số đo tại slot và giờ UTC ghi ở dòng thứ hai của tệp .txt; chạy lại sẽ
#                cho slot khác và có thể cho số khác. Để giữ số liệu đã dùng trong sách, đặt KHONG_GOI_MANG=1: khi đó
#                hai chương trình đọc lại tệp .json đã lưu.
# Thứ tự: cong_tinh_nang.py trước (ghi cong-tinh-nang.json); phan_nhom_cong.py, doi_chieu_firedancer.py và bai_tap.py
# đọc tệp đó; bai_tap.py chạy sau cùng (đọc thêm cong_chua_bat.tsv).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 topo_firedancer.py > ket-qua/topo_firedancer.txt       # nguồn của sơ đồ khối tile
if [ "${KHONG_GOI_MANG:-0}" = "1" ]; then
  python3 cong_tinh_nang.py --doc-lai > ket-qua/cong-tinh-nang.txt
  python3 phien_ban_nut.py --doc-lai > ket-qua/phien_ban_nut.txt
else
  python3 cong_tinh_nang.py > ket-qua/cong-tinh-nang.txt       # ghi thêm cong-tinh-nang.json
  python3 phien_ban_nut.py > ket-qua/phien_ban_nut.txt         # tùy chọn; ghi thêm phien_ban_nut.json (chỉ số tổng hợp)
fi
python3 phan_nhom_cong.py > ket-qua/phan_nhom_cong.txt         # ghi thêm cong_chua_bat.tsv
python3 doi_chieu_firedancer.py > ket-qua/doi_chieu.txt
python3 dau_khoi.py > ket-qua/dau_khoi.txt                     # cả bài tập 3
python3 rotor.py > ket-qua/rotor.txt                           # cả bài tập 2 và bảng PS-P
python3 bai_tap.py > ket-qua/bai_tap.txt                       # bài toán có lời giải, bốn bài tập, kiểm chéo

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
# Cần SOLANA_TOOLS (env.sh của solana-tools); xem cong-thu/README.md.
(cd cong-thu && ./chay.sh)
