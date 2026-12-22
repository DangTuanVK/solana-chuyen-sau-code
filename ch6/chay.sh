#!/bin/bash
# Chạy lại mọi ví dụ Python của chương 6 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có base58; CARGO_HOME trỏ tới registry của cargo; SOLANA_TOOLS
# trỏ tới thư mục có target-sbf/ chứa toi_thieu.so do ../svm-thu/chay.sh biên dịch).
# Bốn chương trình đầu không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/, registry của cargo
# (hang_so.py đọc lại từng hằng số, bảng opcode và danh sách syscall, dừng nếu lệch), trạng thái cổng trong
# phan-tich/cong-tinh-nang.txt và tệp toi_thieu.so.
# phien_ban_mainnet.py gọi RPC công khai của mạng chính (chỉ đọc, khoảng 25 lần gọi, nghỉ 1,5 giây giữa các lần);
# đổi điểm RPC bằng SOLANA_RPC. Kết quả là ảnh chụp tại slot ghi ở dòng đầu của tệp, chạy lại sẽ cho slot khác.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
export PYTHONDONTWRITEBYTECODE=1
python3 hang_so.py > ket-qua/hang_so.txt
python3 ma_hoa.py > ket-qua/ma_hoa.txt
python3 tra_vung.py > ket-qua/tra_vung.txt
python3 doc_elf.py > ket-qua/toi_thieu_elf.txt
python3 phien_ban_mainnet.py > ket-qua/phien_ban_mainnet.txt

# --- Phần Rust: thêm lệnh ở dưới dòng này ---
(cd ../svm-thu && ./chay.sh)  # ghi tong_n, vi_pham, syscall_cu, heap, nap_elf, so_sanh_jit, vet_sbpf vào ket-qua/ của chương 6
