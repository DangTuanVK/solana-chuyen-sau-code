# Biến môi trường biên dịch của kho-thu; được chay.sh và vet_kho.sh nạp (source).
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
# Thư mục tạm: AccountsDb và Bank của các ví dụ ghi tệp tài khoản thật vào
# $KHO_THU_TMP/kho-thu-<tên ví dụ>/ và xóa thư mục đó khi xong (bằng std::fs; hàm xóa thư mục của
# agave-fs đòi io_uring). Kết quả in đường dẫn ở dạng <tmp>/...
export KHO_THU_TMP="${KHO_THU_TMP:-$SOLANA_TOOLS/tmp}"
mkdir -p "$KHO_THU_TMP"
export FARF_DIR="${FARF_DIR:-$KHO_THU_TMP/farf-ch11}"
