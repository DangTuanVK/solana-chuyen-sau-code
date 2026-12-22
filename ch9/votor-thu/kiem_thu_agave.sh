#!/bin/bash
# Chạy các kiểm thử có sẵn của crate agave-votor (Agave v4.5.0): gói con kiem-thu-agave biên dịch
# chính các tệp nguồn code-solana/agave/votor/src/*.rs ở chế độ kiểm thử (xem kiem-thu-agave/src/lib.rs).
#   ./kiem_thu_agave.sh [bộ lọc tên kiểm thử]
# In các dòng "test <tên> ... ok" đã sắp thứ tự và dòng tổng; mã thoát khác 0 nếu có kiểm thử không đạt.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
. ./moi-truong.sh
tam="$(mktemp)"
# Kiểm thử của Agave mở Blockstore ở $FARF_DIR/ledger/<file!()>-<dòng>-<khóa> và không xóa. Ở đây
# file!() chứa "../" (đường dẫn #[path]), nên FARF_DIR đặt sâu trong một thư mục tạm, xóa khi xong.
so_cai="$(mktemp -d "$VOTOR_THU_TMP/kiem-thu-agave-XXXXXX")"
export FARF_DIR="$so_cai/1/2/3/4/5/6/7/8"
trap 'rm -f "$tam"; rm -rf "${so_cai:?}"' EXIT
cargo test -q --locked -p kiem-thu-agave --lib --no-run 2>/dev/null
ma=0
cargo test --locked -p kiem-thu-agave --lib -- "$@" > "$tam" 2>&1 || ma=$?
grep -E "^test .* \.\.\. " "$tam" | sed 's/^test agave::/test /' | sort
dat="$(grep -cE "^test .* \.\.\. ok$" "$tam" || true)"
tong="$(grep -cE "^test .* \.\.\. " "$tam" || true)"
echo "tong: $dat/$tong kiem thu cua agave-votor dat (nguon: agave/votor/src, 160 thuoc tinh #[test] va #[test_case])"
[ "$ma" = 0 ] && [ "$dat" = "$tong" ] || { echo "co kiem thu cua agave-votor khong dat" >&2; exit 1; }
