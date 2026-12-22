# kinh-te-thu: ví dụ Rust của chương 10

Chạy thẳng mã của Agave v4.5.0 (commit `889c59a6`) qua đường dẫn `../../../code-solana/agave` và
các crate SDK mà Agave ghim (đọc trong registry của cargo): `solana-stake-interface` 5.1.1,
`solana-stake-history` 2.1.0, `solana-inflation` 3.3.0, `solana-epoch-rewards-hasher` 3.1.0.
Chương trình stake chạy trong Bank kiểm thử là tệp BPF `core_bpf_stake-5.1.0.so` đi kèm Agave
(`program-binaries/src/programs/`). Không chép và không sửa mã Agave. Dự án này thay cho hai dự án
`stake-thu/` và `lich-thu/` của dàn ý.

## Cách gọi mã `pub(crate)` của solana-runtime

Hàm tính ngân sách lạm phát, chia hoa hồng, đổi thưởng tài khoản stake và trạng thái thưởng mỗi
slot là `pub(crate)` trong crate solana-runtime. Dự án này vì thế không phụ thuộc crate
solana-runtime mà biên dịch thẳng nguồn của crate đó: mỗi tệp và thư mục trong
`code-solana/agave/runtime/src/` (trừ `lib.rs`) có một liên kết tượng trưng tương đối cùng tên trong
`src/`; `src/lib.rs` lặp lại danh sách module của `runtime/src/lib.rs` và thêm module `sach` của
sách. `lien_ket.sh` tạo lại các liên kết (cần chạy nếu thư mục sách được sao bằng công cụ không giữ
liên kết; `chay.sh` tự gọi). Cách `#[path] mod agave { ... }` của `code/ch9/votor-thu` không dùng
được ở đây vì solana-runtime có các khai báo `pub(in crate::bank)`, chỉ hợp lệ khi `bank` là
module con trực tiếp của gốc crate.

Ví dụ và kiểm thử là crate riêng nên gọi qua `src/sach/loi_vao.rs` (mỗi hàm chỉ chuyển tham số).
Hàm không có `pub` (`calculate_reward`, `calc_earned_credits`, `get_reward_distribution_num_blocks`,
`process_new_epoch`, `maybe_burn_vat_from_staked_accounts`, `stake_weighted_slot_leaders`,
`calculate_stake_change_allowance`) không gọi trực tiếp được; chúng chạy bên trong hàm công khai gần
nhất (`BlockComponentProcessor::update_bank_with_footer_fields`, `redeem_rewards`,
`Bank::new_from_parent`, `LeaderSchedule::new`, `calculate_activation_allowance`) và được quan sát
qua kết quả và qua gdb (`vet_kinh_te.sh`).

## Chạy

```bash
source <thư mục solana-tools>/env.sh
../chay.sh          # phần Python của chương, ghi ../ket-qua/*.txt (nên chạy trước)
./chay.sh           # kiểm thử, mọi ví dụ, đối chiếu, gdb; ghi ../ket-qua/*_agave.txt
```

`moi-truong.sh` đặt `CARGO_TARGET_DIR` chung với các dự án của chương 7, 8, 9 (`target-shred`).
`Cargo.lock` chép từ workspace Agave và đã lược; mọi lệnh chạy `--locked`, không tải gói nào.
`CH10_TRIEU=1 ./chay.sh` chạy thêm một Bank với một triệu tài khoản stake (khoảng một phút, cần
khoảng 22 GB bộ nhớ) và ghi `phan_vung_trieu_agave.txt`.

## Thành phần

| Thành phần | Nội dung | Tệp kết quả |
|---|---|---|
| `src/lib.rs`, `lien_ket.sh` | danh sách module của solana-runtime, liên kết tới nguồn | – |
| `src/sach/mod.rs` | cụm A–E (cổ phần 30/25/20/15/10, khóa tất định như chương 9), tập cổng của mạng chính, genesis (rent 2.575 lamport mỗi byte, `Inflation::full()`, slot gốc 400 ms), lệnh stake dựng tay | – |
| `src/sach/thuong.rs` | chứng chỉ thưởng ký BLS thật, trả thưởng một slot, đọc `epoch_credits` và ngân sách epoch | – |
| `src/sach/loi_vao.rs` | lối vào tới các hàm `pub(crate)` | – |
| `examples/ch10/` | một tệp chạy, tham số đầu là tên ví dụ: `kich_hoat`, `lich_lanh_dao`, `lam_phat`, `vat`, `thuong_slot`, `phan_vung`, `ranh_gioi_epoch`, `phi`, `doi_chieu <thư mục>`, `vet_kinh_te` | `<tên>_agave.txt`, `doi_chieu_python.txt` |
| `tests/ch10.rs` | 17 kiểm thử | `kiem_thu_ch10.txt` |
| `vet_kinh_te.sh` | gdb: 14 điểm dừng từ `process_new_epoch` tới `calculate_reward` | `vet_kinh_te.txt` |

## Giới hạn

- Không có mạng, Votor, Turbine hay sổ cái: khối là `Bank` dựng bằng `Bank::new_from_parent`; chứng
  chỉ thưởng được ví dụ ký bằng khóa BLS của A–E và đưa vào `ValidatedRewardCert::try_new`, không đi
  qua chân khối.
- Mọi cổng tính năng được coi là bật từ slot 0. Tham số mà Bank đổi lúc cổng bật (rent, lịch lạm
  phát) được đặt sẵn trong genesis theo trạng thái mạng chính ngày 22/12/2026; tham số theo độ dài
  slot có hiệu lực từ epoch 1 (epoch 0 dài 400 ms mỗi slot).
- Bank nhảy thẳng từ slot 0 tới epoch 2153 để thời điểm lạm phát gần 5,9 năm; các epoch ở giữa
  không có khối.
- Số của các cụm ví dụ (cổ phần, tổng cung 600 triệu SOL) là số minh họa, không phải số của mạng
  chính.
- Tài khoản stake mới được ghi thẳng vào Bank ở trạng thái `Initialized` (lấy tiền từ tài khoản
  mint); lệnh `DelegateStake` sau đó là giao dịch thật do chương trình stake BPF xử lý.
