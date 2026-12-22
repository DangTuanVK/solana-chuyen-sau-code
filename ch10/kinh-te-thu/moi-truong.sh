# Biến môi trường biên dịch của kinh-te-thu; được chay.sh và vet_kinh_te.sh nạp (source).
# Cần SOLANA_TOOLS (source env.sh của solana-tools trước).
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-shred"
# librocksdb-sys dùng bindgen: cần libclang.so và tệp tiêu đề C (stdbool.h, stddef.h). Trên máy
# của sách chỉ có libclang.so.17 không kèm clang, nên trỏ LIBCLANG_PATH tới một thư mục chứa
# liên kết libclang.so và mượn tệp tiêu đề của gcc hệ thống. Bỏ qua nếu máy đã có clang đủ.
if [ -z "${LIBCLANG_PATH:-}" ] && [ -e "$SOLANA_TOOLS/libclang/libclang.so" ]; then
    export LIBCLANG_PATH="$SOLANA_TOOLS/libclang"
fi
if [ -z "${BINDGEN_EXTRA_CLANG_ARGS:-}" ]; then
    for d in /usr/lib/gcc/x86_64-redhat-linux/*/include; do
        [ -e "$d/stdbool.h" ] && export BINDGEN_EXTRA_CLANG_ARGS="-I$d"
    done
fi
# RocksDB (C++) phải được biên dịch bằng cùng bộ g++ với trình liên kết cc của hệ thống; nếu
# PATH có một g++ khác đứng trước thì liên kết thiếu ký hiệu libstdc++.
[ -x /usr/bin/gcc ] && export CC="${CC:-/usr/bin/gcc}"
[ -x /usr/bin/g++ ] && export CXX="${CXX:-/usr/bin/g++}"
# Thư mục tạm (sổ cái và tài khoản của Bank kiểm thử nằm trong bộ nhớ; biến này chỉ để các hàm
# kiểm thử của Agave, nếu có ghi đĩa, không ghi cạnh thư mục dự án).
export KINH_TE_THU_TMP="${KINH_TE_THU_TMP:-$SOLANA_TOOLS/tmp}"
mkdir -p "$KINH_TE_THU_TMP"
export FARF_DIR="${FARF_DIR:-$KINH_TE_THU_TMP/farf-ch10}"
