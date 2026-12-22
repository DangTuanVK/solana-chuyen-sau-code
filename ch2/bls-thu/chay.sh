#!/bin/bash
# Biên dịch và chạy ví dụ BLS, ghi kết quả vào ../ket-qua/bls.txt.
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS và cargo 1.99.1).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
# Dùng chung thư mục biên dịch với svm-thu để khỏi biên dịch lại các crate của Agave.
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
mkdir -p ../ket-qua
cargo run -q --locked | tee ../ket-qua/bls.txt
