#!/bin/bash
# Chạy kiểm thử và ví dụ Rust của chương 13, ghi kết quả vào ../ket-qua/ (cong_thu_svm.txt,
# kiem_thu_ch13.txt). Cần: source <thư mục solana-tools>/env.sh trước. Xem README.md.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
KQ=../ket-qua
SO_KIEM_THU=4
mkdir -p "$KQ"
# Hai chương trình SBPF v3 không phụ thuộc crate nào: de-quy (của chương 5) và cu-con-lai.
SBF="$SOLANA_TOOLS/target-sbf"
for ct in de-quy cu-con-lai; do
    (cd "../../chuong-trinh/$ct" &&
        PATH="$SBF_TOOLS/rust/bin:$SBF_TOOLS/llvm/bin:/usr/bin:/bin" CARGO_HOME="$SOLANA_TOOLS/cargo-sbf" \
            CARGO_TARGET_DIR="$SBF" cargo build -q --release --offline --target sbpfv3-solana-solana)
done
cargo test --locked --test ch13 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_ch13.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_ch13.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_ch13.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_ch13.txt"
[ "$dat" = "$SO_KIEM_THU" ] || { echo "co kiem thu khong dat" >&2; exit 1; }
cargo run -q --locked --example cong_thu | tee "$KQ/cong_thu_svm.txt"
