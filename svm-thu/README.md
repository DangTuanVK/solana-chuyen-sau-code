# svm-thu: thực thi giao dịch bằng SVM của Agave v4.5.0

Thư viện Rust nhỏ để các ví dụ của sách chạy giao dịch qua đúng mã thực thi của
Agave v4.5.0 (commit `889c59a6`), không cần trình xác thực. Các crate của Agave
được lấy qua đường dẫn tới `../../code-solana/agave`; `Cargo.lock` chép từ
workspace Agave và để cargo lược các gói không dùng, nên mọi gói phụ thuộc
(335 gói, trong đó `solana-sbpf` 0.27.0) có cùng phiên bản với bản Agave của
sách. Khi thêm gói phụ thuộc: chép lại `Cargo.lock` của Agave vào đây, chạy
`cargo metadata` để cargo lược, sau đó so tập (tên, phiên bản) của hai tệp; chỉ
`svm-thu` được phép vắng trong tệp của Agave. Một điểm khác: Agave thay `blstrs`
bằng bản git của Anza (`[patch.crates-io]`), còn ở đây `blstrs` 0.7.1 lấy từ
crates.io.

## Chạy

```bash
source <thư mục solana-tools>/env.sh
./chay.sh
```

`chay.sh` biên dịch năm chương trình mẫu trong `../chuong-trinh/` (`toi-thieu`,
`pda-bam`, `de-quy`, `sua-trai-phep`, `ky-thay`) sang SBPF v3, chạy `cargo test`
và các ví dụ. Kết quả
của `chuyen_sol`, `toi_thieu` và kiểm thử ghi vào `ket-qua/`; kết quả của
`precompile`, `pda_cu` và `vet_pda.sh` (cần `gdb`) ghi vào `../ch2/ket-qua/`;
kết quả của `nguoi_tra_phi`, `so_du_0392`, `v1`, `tao_tai_khoan`,
`nap_tai_khoan` và `vet_phi.sh` ghi vào `../ch3/ket-qua/`; kết quả của
`chi_phi_that`, `khoa_luong`, `lo_cung_tai_khoan` và `vet_lo.sh` ghi vào
`../ch4/ket-qua/`; kết quả của `ket_cuc`, `goi_cheo`, `do_sau`, `quyen_sua`,
`ky_thay`, `kich_thuoc_nap` và `vet_goi_cheo.sh` ghi vào `../ch5/ket-qua/`; kết
quả của `tong_n`, `vi_pham`, `syscall_cu`, `heap`, `nap_elf`, `so_sanh_jit` (build
`--release`, thêm khoảng 0,6 GB) và `vet_sbpf.sh` ghi vào `../ch6/ket-qua/`.
Kiểm thử `tests/ch5.rs` đọc các tệp `.so` ở `$SOLANA_TOOLS/target-sbf`, nên phải
chạy sau bước biên dịch chương trình mẫu (`chay.sh` làm đúng thứ tự này).
Lần biên dịch đầu mất vài phút và chiếm khoảng 4 GB (bản dựng trước chương 4) ở
`$SOLANA_TOOLS/target-svm` (gồm OpenSSL biên dịch từ nguồn cho precompile
secp256r1, cần `perl` và `make`).

## Thành phần

| Tệp | Nội dung |
|---|---|
| `src/lib.rs` | `MoiTruong`: kho tài khoản, sysvar, chương trình dựng sẵn, ba precompile, `trien_khai`, `dat_bang_tra`, `dung_giao_dich`, `thuc_thi` (legacy), `thuc_thi_phien_ban` (legacy, V0, V1), `thuc_thi_byte`; `KetQua::tai_khoan_ghi` (tài khoản được ghi lại vào kho); nonce bền: `dat_nonce`, `nonce`, `dia_chi_nonce` |
| `src/may_ao.rs` | Chương 6: gọi thẳng `solana-sbpf` 0.27.0 với `Config` của Agave trên mạng chính: `NguCanh`, `hop_dich`, `dung_elf_v3` (ELF v3 dựng tay), `hop_dich_thanh_elf`, `nap_elf`, `chay` (thông dịch hoặc JIT), `voi_may_ao`, `moi_truong_agave`, `trien_khai_bang_giao_dich` (lệnh `DeployWithMaxDataLen` của loader v3) |
| `examples/tong_n.rs` | Chương 6: chương trình hợp ngữ 6 lệnh `tong_n`: 48 byte mã hóa, kiểm tra tĩnh, thông dịch và JIT với ngân sách 15, 14, vết 15 bước, điểm kiểm của đồng hồ JIT, các biến thể bị kiểm tra tĩnh từ chối, bản V0, và ELF dựng tay chạy qua SVM |
| `examples/vi_pham.rs` | Chương 6: lỗi lúc chạy của máy ảo (truy cập ngoài vùng, ghi rodata, vùng bytecode, ngăn xếp, chia cho 0, đệ quy quá 64 frame, `callx`, thiếu `exit`, syscall chưa đăng ký) ở cả hai chế độ |
| `examples/syscall_cu.rs` | Chương 6: CU của `sol_log_`, `sol_sha256`, `sol_memcpy_`, `sol_create_program_address`, `sol_get_clock_sysvar`, `sol_get_sysvar` tách khỏi CU của lệnh máy; 39 syscall đăng ký trên mạng chính; syscall chưa đăng ký |
| `examples/heap.rs` | Chương 6: phí heap theo `RequestHeapFrame` và kích thước vùng heap được ánh xạ |
| `examples/nap_elf.rs` | Chương 6: thông tin nạp và bản dịch ngược của `toi_thieu.so`; 48 bản hỏng với lỗi của `Executable::load`, của lời gọi trên SVM và của giao dịch triển khai; ELF v0 bị chặn triển khai (SIMD-0500) |
| `examples/so_sanh_jit.rs` | Chương 6: thời gian mỗi lệnh ở chế độ thông dịch và JIT, thời gian biên dịch JIT, kích thước mã máy (số đo phụ thuộc máy) |
| `vet_sbpf.sh` | Lần theo máy ảo: 15 bước của `Interpreter::step`, `MemoryMapping::map` của một lệnh `stxdw`, và `JitCompiler::compile` / `vm::execute` / `execute_program` / `JitProgram::invoke` trên đường JIT |
| `tests/ch6.rs` | Kiểm các con số của chương 6 (không gồm số đo thời gian) |
| `examples/ket_cuc.rs` | Chương 5: một lô năm giao dịch cho bốn kiểu kết cục (thành công, lỗi khi thực thi, chỉ thu phí, bị loại), tài khoản được ghi lại; giao dịch nonce bền thất bại |
| `examples/goi_cheo.rs` | Chương 5: `simple-transfer` của Agave gọi chéo System Program; tách CU thành 946 + 150 + lệnh máy ảo |
| `examples/do_sau.rs` | Chương 5: chương trình `de-quy` tự gọi tới độ sâu 5, `CallDepth` ở lời gọi thứ sáu, `ReentrancyNotAllowed`, CU từng tầng |
| `examples/quyen_sua.rs` | Chương 5: chương trình `sua-trai-phep` thử 15 thao tác sửa tài khoản; mã lỗi, CU và nơi sinh lỗi |
| `examples/ky_thay.rs` | Chương 5: chương trình `ky-thay` ký thay bằng PDA (`sol_invoke_signed_c`); hạt giống đúng, sai, quá giới hạn |
| `examples/kich_thuoc_nap.rs` | Chương 5: phép cộng kích thước dữ liệu nạp cho G1–G5 và một giao dịch V0; ngưỡng của `SetLoadedAccountsDataSizeLimit` tìm bằng tìm kiếm nhị phân |
| `vet_goi_cheo.sh` | Lần theo một lời gọi chéo: `execute_loaded_transaction`, `process_executable_chain` (hai tầng), `JitProgram::invoke`, `cpi_common`, điểm vào System Program; ngăn xếp lệnh và CU còn lại |
| `tests/ch5.rs` | Kiểm các con số của chương 5 |
| `du-lieu/cong-mainnet.tsv` | 262 cổng tính năng đã bật trên mạng chính, lấy ở slot 484.308.550 (22/12/2026) |
| `cong-cu/cong_mainnet.py` | Sinh lại tệp trên từ `phan-tich/cong-tinh-nang.txt` |
| `examples/chuyen_sol.rs` | Chuyển SOL, có và không có lệnh ComputeBudget, và một lần thất bại |
| `examples/toi_thieu.rs` | Triển khai và gọi chương trình mẫu |
| `examples/precompile.rs` | Lệnh Ed25519, secp256k1, secp256r1: chữ ký đúng, chữ ký sai, phí theo số chữ ký |
| `examples/pda_cu.rs` | Gọi chương trình `pda-bam`: CU của `sol_try_find_program_address`, `sol_create_program_address`, `sol_sha256` |
| `examples/nguoi_tra_phi.rs` | Kiểm người trả phí: 16 trường hợp số dư và loại tài khoản |
| `examples/so_du_0392.rs` | Quy tắc số dư sau thực thi (SIMD-0392), kèm một phần giả định giá 6.960 |
| `examples/v1.rs` | Chuyển SOL ở legacy, V0 và V1: kích thước, ngân sách, kết cục, phí |
| `examples/tao_tai_khoan.rs` | CreateAccount thiếu tiền, nạp bù trong cùng giao dịch, CreateAccountAllowPrefund |
| `examples/nap_tai_khoan.rs` | Phép cộng kích thước tài khoản nạp (SIMD-0186), giới hạn do người gửi đặt, bảng tra địa chỉ |
| `src/chi_phi.rs` | Chương 4: `chi_phi`, `chi_phi_du_tru`, `chi_phi_sau_thuc_thi` (gọi `solana-cost-model`), `uu_tien_va_chi_phi`, `gioi_han_chi_phi` (20M / 50M CU, 50 MB trên mạng chính) |
| `examples/chi_phi_that.rs` | `CostModel::calculate_cost` cho 11 giao dịch mẫu; nạp `CostTracker` tới giới hạn tài khoản và giới hạn khối; dự trữ trước và sửa sau thực thi |
| `examples/khoa_luong.rs` | `ThreadAwareAccountLocks::try_lock_accounts` trên ví dụ 2 luồng, 5 giao dịch; lỗi `MultipleConflicts`, `ThreadNotAllowed` |
| `examples/lo_cung_tai_khoan.rs` | Một lô nhiều giao dịch cùng ghi một tài khoản (SIMD-0083): số dư sau từng giao dịch |
| `vet_lo.sh` | Lần theo một lô hai giao dịch: một lời gọi `load_and_execute_sanitized_transactions`, chỉ số giao dịch, số dư người trả phí vừa nạp |
| `tests/ch4.rs` | Kiểm các con số của chương 4 |
| `vet_phi.sh` | Lần theo phí của giao dịch chuyển SOL: `validate_fee_payer`, `get_post_exec_account_rent_state`, `transition_allowed`, `verify_changes` |
| `tests/ch3.rs` | Kiểm các con số của chương 3 |
| `vet.sh` | In ngăn xếp lời gọi tại một hàm khi chạy một ví dụ (gdb) |
| `vet_pda.sh` | Lần theo `sol_try_find_program_address` của `pda-bam`: ngăn xếp hai nửa quanh mã JIT, số vòng lặp |
| `tests/co_ban.rs` | Kiểm tập cổng, các con số của ví dụ chuyển SOL và precompile Ed25519 |

## Phạm vi

`MoiTruong::mainnet()` đặt tập cổng, slot, epoch và giá thuê (2.575 lamport mỗi
byte) theo mạng chính ngày 22/12/2026. Giao dịch đi vào dưới dạng byte trên dây
(`wincode::serialize` của `VersionedTransaction`) và được dựng thành
`RuntimeTransaction<ResolvedTransactionView>` bằng `MoiTruong::dung_giao_dich`,
theo đúng các bước của `Bank::verify_transaction` với `FullVerification`:
kích thước tối đa theo phiên bản, `sanitize` của `agave-transaction-view`, kiểm
chữ ký, `RuntimeTransaction::try_new` (có `validate_transaction_limits`), nạp
địa chỉ từ bảng tra của giao dịch V0 và áp tập khóa dành riêng. Hai đoạn viết
lại vì hàm gốc nằm trong crate lớn: phép kiểm chữ ký (5 dòng của
`verify_transaction_view_signatures`, `perf/src/sigverify.rs`) và việc đọc bảng
tra địa chỉ (theo `Accounts::load_lookup_table_addresses_into`; bảng đặt vào
kho bằng `dat_bang_tra`, sysvar SlotHashes có một mục đặt tay). Môi trường chạy chương trình tạo bằng
`solana_syscalls::create_program_runtime_environment`, ngân sách tính toán và phí
tính như `Bank::check_compute_budget_and_limits`. Ba precompile (Ed25519,
secp256k1, secp256r1) chạy qua `is_precompile` và `process_precompile` của
`InvokeContextCallback`, cài giống `impl InvokeContextCallback for Bank`; ba tài
khoản precompile được đặt vào kho như `Bank::add_precompiled_account`.

Cho chương 4, hai crate của Agave được gọi thẳng: `solana-cost-model`
(`CostModel`, `CostTracker`) và `agave-scheduling-utils`
(`ThreadAwareAccountLocks`); cả hai không kéo theo `accounts-db`, `agave-fs`
hay io_uring. Ba đoạn chép lại vì hàm gốc nằm trong `solana-core` hoặc
`solana-runtime`: `calculate_priority_and_cost`
(`core/src/transaction_priority.rs:31–65`), `SlotParams::cost_limits` kèm hằng
`SLOT_PARAMS_200MS` (`runtime/src/slot_params.rs:94–119, 171–181`) và
`select_thread` (`core/src/banking_stage/transaction_scheduler/scheduler_common.rs:144–163`).
Một lô đưa vào `thuc_thi` đi vào SVM trong một lời gọi
`load_and_execute_sanitized_transactions`; `KetQua::so_du_sau` là số dư SVM trả
về cho từng giao dịch của lô.

Cho chương 5, việc ghi kết quả vào kho theo quy tắc của
`collect_accounts_to_store` (`runtime/src/account_saver.rs:54–162`): giao dịch
thành công ghi các tài khoản ghi được đã bị chạm tới (`touched_flags`), trừ
chương trình chỉ được gọi; giao dịch lỗi hoặc chỉ-thu-phí ghi các tài khoản hoàn
lại. Danh sách đó trả về trong `KetQua::tai_khoan_ghi`. Ba chương trình mẫu của
chương 5 dùng chung `../chuong-trinh/chung/goc.rs` (syscall tĩnh, đọc vùng tham
số ABI v1, cấu trúc của `sol_invoke_signed_c`) và không phụ thuộc crate nào.
Chương trình SBF chạy bằng mã JIT: `vm::execute` chỉ dùng trình thông dịch khi
`solana-program-runtime` biên dịch với tính năng `sbpf-debugger`.

Chưa có, vì thuộc `Bank` hoặc các tầng trên SVM:

- kiểm tuổi blockhash và status cache (mọi giao dịch được coi là có blockhash
  hợp lệ). Nonce bền có từ chương 5: giao dịch có blockhash khác blockhash của
  môi trường và mở đầu bằng `AdvanceNonceAccount` được chuyển cho SVM kèm địa chỉ
  tài khoản nonce (`dia_chi_nonce`, theo `Bank::check_nonce_semantics`); SVM tự
  kiểm tài khoản nonce. Giao dịch có blockhash lạ mà không phải giao dịch nonce
  vẫn được thực thi, khác với `Bank` (trả `BlockhashNotFound`);
- khóa tài khoản của `Bank` giữa các lô chạy song song (kể cả giới hạn 64 tài
  khoản khóa, lỗi `TooManyAccountLocks`, và phép loại giao dịch trùng
  `message_hash` trong một lô), vòng lặp lập lịch và các worker của banking
  stage; `CostTracker` chỉ được gọi riêng trong ví dụ, không gắn vào `thuc_thi`;
- chia phí cho người dẫn khối, phần thưởng, băm trạng thái của khối;
- chương trình bỏ phiếu, stake, token (chỉ đăng ký System Program, ba loader,
  ComputeBudget và ba precompile; chương trình khác nạp bằng `trien_khai` từ
  tệp `.so`);
- cổ phần của epoch: `get_epoch_stake` và `get_epoch_stake_for_vote_account`
  giữ cài đặt mặc định (trả 0);
- cập nhật bộ đệm chương trình sau khi một giao dịch triển khai hay nâng cấp
  chương trình; chỉ có bốn sysvar Clock, Rent, EpochSchedule và SlotHashes
  (`dat_nonce` đặt thêm RecentBlockhashes với một mục, vì lệnh
  `AdvanceNonceAccount` đòi sysvar này khác rỗng);
- chương trình Address Lookup Table: bảng tra chỉ được đặt sẵn vào kho, không
  tạo hay mở rộng được bằng giao dịch.

Tài khoản của ba precompile trong kho không có dữ liệu (như
`Bank::add_precompiled_account`); trên mạng chính tài khoản Ed25519 có 15 byte
dữ liệu, nên kích thước tài khoản nạp của giao dịch precompile ở đây nhỏ hơn
mạng chính 15 byte.

Phần nối với SVM viết lại theo `svm/tests/mock_bank.rs` và
`svm/tests/integration_test.rs` của Agave (Apache-2.0).
