#!/bin/bash
# Chạy lại mọi ví dụ của chương 1 và ghi kết quả vào ket-qua/.
# Cần: source env.sh của solana-tools (Python có solders, base58; gdb cho vet.sh).
# Các chương trình gọi RPC công khai của mạng chính (chỉ đọc); đổi điểm RPC bằng SOLANA_RPC.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/pki/tls/certs/ca-bundle.crt}"
python3 epoch.py > ket-qua/epoch.txt
python3 cong.py > ket-qua/cong.txt
python3 moc_slot.py > ket-qua/moc_slot.txt
python3 toc_do_slot.py > ket-qua/toc_do.txt
python3 chuyen_sol.py > ket-qua/chuyen_sol_byte.txt
python3 trang_thai_chot.py > ket-qua/chot.txt
../svm-thu/vet.sh chuyen_sol solana_system_program::system_processor::transfer 18 > ket-qua/vet_chuyen_sol.txt
