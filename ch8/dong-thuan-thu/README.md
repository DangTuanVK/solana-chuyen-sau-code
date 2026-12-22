# dong-thuan-thu: ví dụ Rust của chương 8

Gọi thẳng mã Agave v4.5.0 (commit `889c59a6`) qua đường dẫn `../../../code-solana/agave`:
`Poh`, `Entry` (solana-entry), `Tower`, `VoteSimulator`, `ReplayStage::compute_bank_stats`
(solana-core), `VoteStateHandler` (solana-vote-program), `verify_ticks`, `set_alpenglow_ticks`
(solana-ledger), `PohRecorder::tick_alpenglow` (solana-poh), `MigrationStatus`
(agave-votor-messages). Không chép mã Agave vào dự án.

## Chạy

```bash
source <thư mục solana-tools>/env.sh
../chay.sh          # phần Python (để doi_chieu có dữ liệu)
./chay.sh           # kiểm thử, mọi ví dụ, gdb; ghi ../ket-qua/*.txt
```

`moi-truong.sh` đặt `CARGO_TARGET_DIR` chung với `code/ch7/shred-thu` (`target-shred`) và ba
biến cho `librocksdb-sys` (xem README của shred-thu). `Cargo.lock` chép từ workspace Agave và
đã lược; mọi lệnh chạy `--locked`.

## Thành phần

| Thành phần | Nội dung | Tệp kết quả |
|---|---|---|
| `src/lib.rs` | tham số tất định (hạt giống, mixin, cụm A–E 30/25/20/15/10), `dung_slot`, `bo_phieu`, `cum` | – |
| `examples/ch8/` | một tệp chạy, tham số đầu là tên ví dụ: `poh_agave`, `thap_agave`, `nguong_agave`, `genesis_agave`, `tick_alpenglow`, `doi_chieu <thư mục>`, `vet_poh`, `vet_thap` | `<tên>.txt`, `doi_chieu_python.txt` |
| `chuyen-doi/` | gói con, `agave-votor-messages` không bật `dev-context-only-utils` (`MIGRATION_SLOT_OFFSET = 5000`) | `chuyen_doi_agave.txt` |
| `examples/chuyen_doi_dev.rs` | cùng mã, cấu hình kiểm thử (`MIGRATION_SLOT_OFFSET = 32`) | `chuyen_doi_agave_dev.txt` |
| `toc-do-bam/` | gói con dựng `--release`, đo băm mỗi giây bằng `Poh::hash` (không tất định) | `toc_do_bam.txt` |
| `tests/ch8.rs` | 13 kiểm thử | `kiem_thu_ch8.txt` |
| `vet_poh.sh` | gdb: `Poh::hash/record/tick`, `next_hash_with_signatures`, `process_next_vote_slot`, `pop_expired_votes`, `double_lockouts` | `vet_poh.txt` |

Các ví dụ gộp trong một tệp chạy vì mỗi tệp chạy liên kết toàn bộ solana-core (khoảng 450 MB ở
bản debug).
