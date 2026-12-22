# shred-thu: shred, Reed-Solomon và Turbine bằng mã của Agave v4.5.0

Dự án Rust nhỏ của chương 7. Các ví dụ gọi thẳng crate của Agave v4.5.0 (commit
`889c59a6`) qua đường dẫn tới `../../../code-solana/agave`: `agave-shred-wire-format`,
`solana-ledger` (`Shredder`, `shred::merkle_tree`, `shred::filter`, `Blockstore`),
`solana-turbine` (`cluster_nodes`), `solana-gossip` (`ClusterInfo`, `WeightedShuffle`), và
crate `reed-solomon-erasure` 6.0.0 mà Agave ghim. `Cargo.lock` chép từ workspace Agave và
để cargo lược các gói không dùng (852 gói; chỉ `shred-thu` vắng trong tệp của Agave).
Khối `[patch.crates-io]` chép của Agave (RocksDB, `crossbeam-epoch`, `blstrs` lấy từ kho
git của Anza).

## Chạy

```bash
source <thư mục solana-tools>/env.sh
./chay.sh
```

`chay.sh` chạy 10 kiểm thử (`tests/ch7.rs`), tám ví dụ và `vet_shred.sh` (cần `gdb`), ghi
kết quả vào `../ket-qua/`:

| Ví dụ | Tệp kết quả | Nội dung |
|---|---|---|
| `hang_so` | `shred_thu.txt` | hằng kích thước, offset, các vùng của payload |
| `rs_doi_chieu` | `rs_doi_chieu.txt` | mã (4,2) và (64,32) bằng `reed-solomon-erasure` |
| `cat_shred` | `cat_shred.txt` | cắt dữ liệu thành shred Merkle bằng `Shredder` |
| `khoi_phuc` | `khoi_phuc.txt` | `ShredRecoveryContext::recover`, phản ứng khi sửa một byte |
| `loc_shred` | `loc_shred.txt` | `ShredFilterContext::should_discard_shred` và bộ đếm |
| `turbine_agave` | `turbine_agave.txt` | cây Turbine từ `ClusterNodes::get_retransmit_addrs` |
| `khoi_blockstore` | `khoi_blockstore.txt` | chèn vào Blockstore, block id Merkle kép, khôi phục |
| `doi_chieu` | `doi_chieu_python.txt` | đối chiếu kết quả của phần Python (`../chay.sh` chạy trước) với mã Agave |
| `vet_cat` + `vet_shred.sh` | `vet_shred.txt` | ngăn xếp gdb của đường cắt và đường khôi phục |
| `cargo test` | `kiem_thu_shred.txt` | 10 kiểm thử |

Mọi ví dụ dùng khóa, dữ liệu và tham số tất định (`src/lib.rs`): khóa lãnh đạo có hạt giống
32 byte `0x07`, byte dữ liệu thứ i bằng (31 i + 7) mod 251, slot 1.000, shred version
`0x1234`, chained merkle root khởi đầu 32 byte `0x11`. Chạy lại cho cùng kết quả từng byte.

## Biên dịch lần đầu

Bản dựng nằm ở `$SOLANA_TOOLS/target-shred` (khoảng 12 GB với `debug = "line-tables-only"`;
xóa được, lần chạy sau biên dịch lại trong khoảng 4 phút trên máy 96 nhân). `moi-truong.sh`
đặt các biến sau, cần cho `librocksdb-sys`:

- `LIBCLANG_PATH`: thư mục chứa `libclang.so` (bindgen). Máy của sách chỉ có
  `libclang.so.17`, nên tạo một lần:
  `mkdir -p $SOLANA_TOOLS/libclang && ln -s /usr/lib64/libclang.so.17 $SOLANA_TOOLS/libclang/libclang.so`.
- `BINDGEN_EXTRA_CLANG_ARGS=-I<thư mục include của gcc>`: libclang không kèm `stdbool.h`.
- `CC=/usr/bin/gcc`, `CXX=/usr/bin/g++`: RocksDB phải được biên dịch bằng bộ g++ cùng
  `libstdc++` với trình liên kết `cc`; nếu `PATH` có một g++ mới hơn đứng trước thì bước
  liên kết báo thiếu ký hiệu `std::__cxx11::basic_string...`.

Các ví dụ không cần `io_uring`: `Bank::new_for_tests` và `Blockstore::open` chạy được trên
nhân 4.18. Sổ cái RocksDB tạm của `khoi_blockstore` tạo dưới `$SHRED_THU_TMP` (mặc định
`$SOLANA_TOOLS/tmp`) và tự xóa.

## Giới hạn

- `get_retransmit_peers` và `get_root_distance` là hàm riêng của `solana-turbine`; ví dụ đọc
  kết quả của chúng qua `ClusterNodes::get_retransmit_addrs` (địa chỉ TVU của nút con và
  `root_distance`). Dãy đã xáo trộn in ra được dựng lại bằng `WeightedShuffle` và
  `ShredId::seed` theo đúng các bước của `get_retransmit_addrs`, và được đối chiếu với kết
  quả của hàm đó ở từng vị trí.
- `DATA_PLANE_FANOUT` là `pub(crate)`; độ rộng 200 được truyền qua tham số `fanout`.
- Các bộ đếm của `ShredFetchStats` là `pub(super)`; ví dụ đọc chúng qua `Debug`.
- Ngân hàng gốc là khối nguyên thủy của kiểm thử (mọi cổng bật ở slot 0, lịch epoch có giai
  đoạn khởi động: epoch 1 bắt đầu ở slot 32); cổng `stricter_shred_validation` được tắt để
  giống mạng chính ngày 22/12/2026.
- Mọi shred do ví dụ tự dựng; không có shred của mạng chính.
