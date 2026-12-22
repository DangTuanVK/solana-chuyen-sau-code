#!/bin/bash
# Chạy mọi ví dụ và kiểm thử Rust của chương 12, ghi kết quả *_svm.txt vào ../ket-qua/.
# Các tệp KHÔNG có hậu tố _svm trong thư mục đó do phần Python ghi (chay.sh của ../); không đè.
# Cần: source <thư mục solana-tools>/env.sh trước. Xem README.md.
#
# Bước 1 dựng bảy ELF chương trình ký quỹ (bản đúng + sáu bản lỗi) và token_gia vào
# $SOLANA_TOOLS/target-sbf/ch12/. Bản mặc định (không cờ) là bản đúng; mỗi cờ cargo bỏ một
# nhóm phép kiểm để minh họa tấn công. ELF chương trình Token KHÔNG nằm trong code/: p-token
# lấy từ mã nguồn Agave (code-solana/agave/program-binaries), Token-2022 cũng vậy; muốn dùng
# bản mạng chính thì đặt TOKEN2022_MAINNET trỏ tới tệp đã tải (sha256 ghi ở phan-tich/ch12-svm.md).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
KQ=../ket-qua
SO_KIEM_THU=16
mkdir -p "$KQ"

# --- Bước 1: biên dịch các chương trình SBPF v3 của chương (ký quỹ + token giả) ---
SBF="$SOLANA_TOOLS/target-sbf"
RA="$SBF/ch12"; mkdir -p "$RA"
sbf() { PATH="$SBF_TOOLS/rust/bin:$SBF_TOOLS/llvm/bin:/usr/bin:/bin" CARGO_HOME="$SOLANA_TOOLS/cargo-sbf" \
    CARGO_TARGET_DIR="$SBF" cargo build -q --release --offline --target sbpfv3-solana-solana "$@"; }
( cd ../../chuong-trinh/ky-quy
  for f in bo_owner bo_chu_ky bo_bump bo_cpi bo_xoa bo_quan_he; do
      sbf --features "$f"; cp "$SBF/sbpfv3-solana-solana/release/ky_quy.so" "$RA/ky_quy-$f.so"
  done
  sbf; cp "$SBF/sbpfv3-solana-solana/release/ky_quy.so" "$RA/ky_quy.so" )
( cd ../../chuong-trinh/token-gia && sbf && cp "$SBF/sbpfv3-solana-solana/release/token_gia.so" "$RA/token_gia.so" )
# Bản SDK cần 44 gói của crates.io đã có trong $SOLANA_TOOLS/cargo-sbf (danh sách ở Cargo.lock của
# ky-quy-sdk); lần đầu trên máy mới: chạy lệnh dưới không kèm --offline để tải.
( cd ../../chuong-trinh/ky-quy-sdk && sbf --locked && cp "$SBF/sbpfv3-solana-solana/release/ky_quy_sdk.so" "$RA/ky_quy_sdk.so" )
echo "ELF ky quy: $(ls "$RA"/ky_quy-*.so | wc -l) ban loi + ban dung $(stat -c%s "$RA/ky_quy.so") byte + ban SDK $(stat -c%s "$RA/ky_quy_sdk.so") byte + token_gia"

# --- Bước 2: kiểm thử (khẳng định lại các con số chính) ---
cargo test --locked --test ch12 2>&1 | grep -E "^test [a-z0-9_]+ \.\.\. " | sort | tee "$KQ/kiem_thu_ch12.txt"
dat="$(grep -c ' ok$' "$KQ/kiem_thu_ch12.txt" || true)"
echo "tong: $dat/$(wc -l < "$KQ/kiem_thu_ch12.txt") kiem thu dat" | tee -a "$KQ/kiem_thu_ch12.txt"
[ "$dat" = "$SO_KIEM_THU" ] || { echo "co kiem thu khong dat" >&2; exit 1; }

# --- Bước 3: các ví dụ, mỗi ví dụ ghi một tệp *_svm.txt (tất định, trừ dòng [do]) ---
for vd in token_co_ban ptoken_cu ky_quy ky_quy_sdk tan_cong token2022; do
    cargo run -q --locked --example "$vd" | tee "$KQ/${vd}_svm.txt"
done
# Đối chiếu với kết quả Python (đọc tệp trong ket-qua/; thiếu thì ghi rõ).
cargo run -q --locked --example doi_chieu -- "$KQ" | tee "$KQ/doi_chieu_svm.txt"
# Vết gdb: cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_token.sh | tee "$KQ/vet_token_svm.txt"
fi
echo "xong chuong 12 (phan Rust)"
