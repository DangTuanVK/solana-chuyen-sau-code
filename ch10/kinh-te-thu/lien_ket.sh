#!/bin/bash
# Tạo (lại) các liên kết tượng trưng src/<tên> -> ../../../../code-solana/agave/runtime/src/<tên>
# cho mọi tệp và thư mục nguồn của crate solana-runtime, trừ lib.rs (src/lib.rs là tệp của sách).
# Liên kết dùng đường dẫn tương đối; không tệp nào của Agave bị chép hay sửa. Chạy lại được nhiều
# lần; cần chạy lại nếu thư mục sách được sao sang nơi khác bằng công cụ không giữ liên kết.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/src"
goc=../../../../code-solana/agave/runtime/src
[ -f "$goc/bank.rs" ] || { echo "khong thay $goc/bank.rs" >&2; exit 1; }
for duong in "$goc"/*; do
    ten="$(basename "$duong")"
    [ "$ten" = lib.rs ] && continue
    if [ -L "$ten" ]; then
        continue
    elif [ -e "$ten" ]; then
        echo "src/$ten da ton tai va khong phai lien ket" >&2; exit 1
    fi
    ln -s "$goc/$ten" "$ten"
done
echo "so lien ket trong src/: $(find . -maxdepth 1 -type l | wc -l)"
