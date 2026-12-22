# token-thu: ví dụ token và chương trình ký quỹ của chương 12

Dự án Rust chạy các ví dụ của chương 12 trên **SVM thật của Agave v4.5.0** (qua crate `svm-thu`
của các chương 3–6), cùng **chương trình Token thật** (p-token và Token-2022 của mạng chính).
Không cần trình xác thực.

## Chạy

```bash
source <thư mục solana-tools>/env.sh
./chay.sh
```

`chay.sh` làm ba bước: (1) biên dịch chương trình ký quỹ SBPF v3 (`../../chuong-trinh/ky-quy`,
bản đúng và sáu bản lỗi theo cờ cargo) cùng `token-gia` vào `$SOLANA_TOOLS/target-sbf/ch12/`;
(2) chạy `cargo test --test ch12` (16 kiểm thử); (3) chạy sáu ví dụ và ghi `*_svm.txt` vào
`../ket-qua/`. Các tệp không có hậu tố `_svm` trong thư mục đó do phần Python ghi; không đè.

## ELF chương trình Token (KHÔNG nằm trong code/)

- **p-token**: `code-solana/agave/program-binaries/src/programs/spl_p_token-1.0.0.so` — **trùng
  từng byte** với chương trình `Tokenkeg…` đang chạy trên mạng chính (SBPF v0, không bật
  logging). sha256 và cách kiểm: `phan-tich/ch12-svm.md`.
- **p-token tự biên dịch** (tùy chọn): `sbf-cargo build --release --target sbpfv3-solana-solana`
  trên `code-solana/token/pinocchio/program` (SBPF v3); `ptoken_cu` đo cả hai nếu có.
- **Token-2022**: `spl_token_2022-10.0.0.so` kèm Agave; đặt `TOKEN2022_MAINNET=<tệp>` để dùng
  bản mạng chính đã tải.

## Thành phần

| Tệp | Nội dung |
|---|---|
| `src/lib.rs` | khóa cố định, mã hóa lệnh Token, giải mã bố cục 82/165 byte, dàn cảnh ký quỹ `Van` |
| `examples/token_co_ban.rs` | vòng đời delegate, các nhánh lỗi (tên + mã), multisig 2-trong-3 |
| `examples/ptoken_cu.rs` | CU thật của Transfer/TransferChecked/MintTo/Approve/CloseAccount/Batch, cạnh SIMD-0266 |
| `examples/ky_quy.rs` | kịch bản khoi_tao→nhan và khoi_tao→huy; CU, số dư, lệnh trong, danh sách phép kiểm |
| `examples/ky_quy_sdk.rs` | bản SDK đặt cạnh bản no_std: kích thước ELF, CU từng lệnh, hiệu, tỉ lệ, số dư cuối |
| `examples/tan_cong.rs` | sáu biến thể tấn công (mỗi biến thể một ELF lỗi): khai thác trên bản lỗi, mã lỗi trên bản đúng |
| `examples/token2022.rs` | TransferFeeConfig bps 250, max 5.000; phí 26 và 5.000; độ dài mint/account có phần mở rộng |
| `examples/doi_chieu.rs` | đối chiếu số đo Rust với mô phỏng/tính tay của phần Python |
| `tests/ch12.rs` | 16 kiểm thử khẳng định các con số chính |
| `vet_token.sh` | vết gdb tại `cpi_common` khi `nhan`/`huy` gọi chéo sang Token |

Chương trình ký quỹ bản SDK (`entrypoint!` + `AccountInfo`) ở `../../chuong-trinh/ky-quy-sdk` phụ
thuộc 44 gói của crates.io (ghim trong `Cargo.lock` của thư mục đó); `chay.sh` biên dịch với
`--offline --locked`, nên trên máy mới phải tải các gói một lần (bỏ `--offline`).
