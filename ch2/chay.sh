#!/bin/bash
# Chạy lại mọi ví dụ của chương 2 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python 3.12 có solders, blake3, base58).
# Phần Python không dùng mạng: đầu vào là mã nguồn cố định trong code-solana/,
# refs/txt/rfc8032.txt và phan-tich/cong-tinh-nang.txt.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
python3 ed25519_tay.py > ket-qua/ed25519.txt
python3 pda.py > ket-qua/pda.txt
python3 lthash.py > ket-qua/lthash.txt
python3 gia_cu.py > ket-qua/gia_cu.txt
python3 cap_do_choi.py > ket-qua/cap_do_choi.txt

# --- Phần Rust (bls-thu, chương trình pda-bam và các ví dụ svm-thu): thêm lệnh ở dưới dòng này ---
(cd bls-thu && ./chay.sh)
(cd ../svm-thu && ./chay.sh)  # gồm cả precompile, pda_cu và vet_pda.sh
