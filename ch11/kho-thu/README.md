# kho-thu: ví dụ Rust của chương 11

Chạy thẳng mã của Agave v4.5.0 (commit `889c59a6`) qua đường dẫn `../../../code-solana/agave`:
`solana-lattice-hash`, `solana-accounts-db`, `solana-runtime`, `agave-snapshots`. Không chép và
không sửa mã Agave.

## Cách gọi mã `pub(crate)` của solana-accounts-db và solana-runtime

Dự án biên dịch thẳng nguồn của hai crate vào một crate: mỗi tệp và thư mục trong
`code-solana/agave/accounts-db/src/` và `code-solana/agave/runtime/src/` (trừ `lib.rs`) có một
liên kết tượng trưng tương đối cùng tên trong `src/` (hai crate không có tệp trùng tên);
`src/lib.rs` lặp lại hai danh sách module và thêm module `sach` của sách. `lien_ket.sh` tạo lại
các liên kết (cần chạy nếu thư mục sách được sao bằng công cụ không giữ liên kết; `chay.sh` tự
gọi).

- Bản accounts-db trong crate (`kho_thu::accounts_db`...) phục vụ các ví dụ `bam_tai_khoan`,
  `ban_ghi`, `ba_tang`, `thu_nho`: gọi được `store_accounts_unfrozen` với `BankId` tùy chọn (hai
  bank cùng slot 12), `alive_bytes_after_shrink`, `AccountsIndex::latest_slot`, đọc danh sách bản
  ghi lỗi thời và bia mộ của từng tệp, module riêng `accounts_cache`.
- Bản runtime trong crate (`kho_thu::bank`...) phục vụ `bam_bank`, `ban_chup`: gọi được
  `Bank::get_fields_to_serialize` (bản sao LtHash 2.048 byte), `Bank::clean_accounts`,
  `serde_snapshot::fields_from_stream`. Bản này vẫn dùng crate `solana_accounts_db` thật (vì
  `agave-snapshots` trao đổi kiểu của crate đó), nên kiểu của hai bản accounts-db không trộn được.
- Hàm `fn` không có `pub` vẫn riêng tư theo module: `select_candidates_by_total_usage`,
  `flush_slot_cache`, `do_load`, `write_account_hash_input`, `hash_internal_state`,
  `get_oldest_non_ancient_slot_from_slot`. Chúng chạy bên trong hàm công khai gần nhất
  (`shrink_candidate_slots`, `flush_accounts_cache`, `load`, `lt_hash_account`, `freeze`) và được
  quan sát qua kết quả, qua dòng `debug!`/`error!` của chính các hàm đó (bộ ghi log trong
  `src/sach/thu_nho.rs`) và qua gdb (`vet_kho.sh`).

## Chạy

```bash
source <thư mục solana-tools>/env.sh
./chay.sh           # kiểm thử, mọi ví dụ, đối chiếu, gdb; ghi ../ket-qua/*_agave.txt
```

Chạy phần Python của chương trước để `doi_chieu` có dữ liệu. `moi-truong.sh` đặt
`CARGO_TARGET_DIR` chung với các dự án của chương 7–10 (`target-shred`) và `KHO_THU_TMP` (gốc thư
mục tạm; mỗi ví dụ tạo `kho-thu-<tên>/` trong đó, ghi tệp tài khoản thật và xóa khi xong).
`Cargo.lock` chép từ workspace Agave và đã lược; mọi lệnh chạy `--locked`, không tải gói nào.
Kết quả tất định, trừ các dòng mang nhãn `[do]` (thời gian đo, thứ tự bản ghi trong tệp do flush
tạo, kích thước nén, số lần dừng của luồng băm).

## Thành phần

| Thành phần | Nội dung | Tệp kết quả |
|---|---|---|
| `src/lib.rs`, `lien_ket.sh` | danh sách module của hai crate, 89 liên kết tới nguồn | – |
| `src/sach/mod.rs` | ba tài khoản A, B, C (địa chỉ `[0xA1; 32]`, `[0xB2; 32]`, `[0xC3; 32]`), thư mục tạm, hàm in | – |
| `src/sach/lthash.rs` | `LtHash::identity/with/mix_in/mix_out/checksum`, vectơ `test_hello_world`, dàn thu nhỏ n = 4 | `lthash_agave.txt` |
| `src/sach/bam_tai_khoan.rs` | `AccountsDb::lt_hash_account` trên A, B, C; zero-lamport; trường nào vào băm | `bam_tai_khoan_agave.txt` |
| `src/sach/ban_ghi.rs` | `calculate_stored_size`, `AccountInfo`, mục chỉ mục, một `AppendVec` thật chứa A, B, C | `ban_ghi_agave.txt` |
| `src/sach/ba_tang.rs` | `AccountsDb` thật: slot 10, 11, 12, 12'; đọc theo nhánh; flush có dọn và không dọn; `clean_accounts`; thu nhỏ; `latest_slot` | `ba_tang_agave.txt` |
| `src/sach/thu_nho.rs` | ba tệp (100, 10), (100, 60), (100, 95) trên `AccountsDb` thật, `shrink_candidate_slots`, ngưỡng ancient | `thu_nho_agave.txt` |
| `src/sach/bam_bank.rs` | `Bank` kiểm thử ba slot: LtHash của slot, băm bank tính lại bằng SHA-256, băm lại toàn bộ | `bam_bank_agave.txt` |
| `src/sach/ban_chup.rs` | thành phần của bản chụp không cần io_uring, lỗi của hàm thật, `verify_snapshot_bank` khi tệp bị sửa, tar.zst do sách đóng | `ban_chup_agave.txt` |
| `src/sach/doi_chieu.rs` | so giá trị của mã Agave với các tệp của phần Python | `doi_chieu_python.txt` |
| `examples/ch11/main.rs` | một tệp chạy, tham số đầu là tên ví dụ, `doi_chieu <thư mục>` hoặc `vet_kho` | – |
| `tests/ch11.rs` | 14 kiểm thử | `kiem_thu_ch11.txt` |
| `vet_kho.sh` | gdb: 13 điểm dừng từ `write_accounts_to_cache` tới `hash_internal_state` | `vet_kho.txt` |

## Giới hạn

- Máy chạy ví dụ dùng nhân Linux 4.18, không có io_uring. `bank_to_full_snapshot_archive` trả lỗi
  `Function not implemented (os error 38)` (từ `IoSetupState::with_shared_sqpoll`);
  `agave_fs::dirs::remove_dir_all` dừng ở `assert!(io_uring_supported())`; bộ đọc tuần tự dùng khi
  dựng lại chỉ mục (`storage_file_buf_reader`) cũng trả lỗi. Vì vậy không có tệp `.tar.zst` do
  Agave tạo, không nạp lại được bản chụp bằng `bank_from_snapshot_archives`. Ví dụ `ban_chup` dựng
  từng thành phần bằng hàm thật và tự đóng tar (phần mang nhãn `[sach]`); phép kiểm lúc khởi động
  chạy trên Bank đang sống, nên byte `pubkey` trong tệp không được đọc lại.
- Cấu hình: `ACCOUNTS_DB_CONFIG_FOR_TESTING` (2 bin chỉ mục, không có ngưỡng ancient) với định
  dạng tệp đổi về `AppendVec` (cấu hình kiểm thử của Agave dùng `Split`). Bank kiểm thử bật mọi
  cổng tính năng từ slot 0; tick được đăng ký bằng mã băm tất định.
- `BankId` trong ví dụ `ba_tang` do sách gán (bằng số slot; bank 12' là 13); trong trình xác thực
  `BankId` do `BankIdGenerator` cấp.
- Thứ tự bản ghi trong tệp do flush tạo là thứ tự duyệt `DashMap` của `SlotCache`, đổi giữa các
  lần chạy; `AppendVec::append_accounts` gọi trực tiếp (ví dụ `ban_ghi`) giữ thứ tự đầu vào.
- gdb: bản dựng chỉ giữ bảng số dòng, nên điểm dừng trong hàm generic được đặt theo tên ký hiệu
  (xem chú thích đầu `vet_kho.sh`).
