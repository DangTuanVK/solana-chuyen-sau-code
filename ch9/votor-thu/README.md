# votor-thu: ví dụ Rust của chương 9

Chạy thẳng mã Votor của Agave v4.5.0 (commit `889c59a6`) qua đường dẫn `../../../code-solana/agave`:
kiểu phiếu và chứng chỉ (agave-votor-messages), bitmap theo rank (solana-signer-store),
`verify_certificate` (agave-bls-cert-verify), `AggregateAccumulator`, `ConsensusPool`,
`ParentReadyTracker`, `EventHandler`, `TimerManager`, `VoteHistory` (agave-votor) và bộ lọc phiếu
mâu thuẫn của agave-bls-sigverify. Không chép và không sửa mã Agave.

## Cách gọi mã `pub(crate)`

Trong crate agave-votor, `ConsensusPool`, `EventHandler`, `TimerManager` là `pub(crate)`. Dự án này
vì thế không phụ thuộc crate agave-votor: `src/lib.rs` khai báo một khối
`#[path = "<...>/agave/votor/src"] mod agave { pub mod consensus_pool; ... }` để trình biên dịch đọc
thẳng các tệp nguồn của Agave, và xuất lại chúng ở gốc crate (`pub use agave::*`) cho khớp các đường
dẫn `crate::...` trong mã gốc. Các module của sách (`cum`, `nut`, `mang`, `kich_ban`) nằm cùng crate
nên gọi được hàm `pub(crate)`. `src/mau_thuan.rs` đưa tệp `bls-sigverify/src/vote_pool.rs` (module
riêng của crate đó) vào bằng `include!`. Hàm không có `pub` (`try_notar`, `try_final`,
`try_skip_window`, `try_produce_cert`, `is_safe_to_notar`, `calculate_timeout_multiplier`...) không
gọi trực tiếp được; chúng chạy bên trong hàm `pub(crate)` và được quan sát qua kết quả, qua gdb
(`vet_votor.sh`) và qua kiểm thử có sẵn của Agave (`kiem_thu_agave.sh`).

## Chạy

```bash
source <thư mục solana-tools>/env.sh
# phần Python của chương (ghi ../ket-qua/*.txt, *.csv) nên chạy trước để doi_chieu có dữ liệu
./chay.sh           # kiểm thử, mọi ví dụ, kiểm thử của Agave, gdb; ghi ../ket-qua/*.txt
```

`moi-truong.sh` đặt `CARGO_TARGET_DIR` chung với `code/ch7/shred-thu` và `code/ch8/dong-thuan-thu`
(`target-shred`), ba biến cho `librocksdb-sys` và `VOTOR_THU_TMP` (thư mục tạm cho Blockstore và
lịch sử phiếu của các nút mô phỏng, tự xóa). `Cargo.lock` chép từ workspace Agave và đã lược; mọi
lệnh chạy `--locked`.

## Thành phần

| Thành phần | Nội dung | Tệp kết quả |
|---|---|---|
| `src/lib.rs` | khối `mod agave` (nguồn agave-votor), tên khối p, b, b', hàm in | – |
| `src/cum.rs` | cụm A–E cổ phần 30/25/20/15/10 tỉ lamport, khóa tất định (hạt giống 0x10+i, 0x30+i, 0x50+i), genesis slot 200 ms, ký phiếu BLS | – |
| `src/nut.rs` | `Pool` (bọc `ConsensusPool`), `Nut` (Pool + luồng `EventHandler` thật + `TimerManager` thật) | – |
| `src/mang.rs` | mạng mô phỏng tất định: hàng đợi FIFO chuyển phiếu, chứng chỉ, sự kiện giữa năm nút | – |
| `src/kich_ban.rs` | các kịch bản của chương, `QuanSat` (một Pool), `CumPool` (năm Pool, mô hình phát của pool.py), `Thu` (parent-ready) | – |
| `src/mau_thuan.rs`, `src/tro.rs` | bộ lọc phiếu mâu thuẫn thật; hằng số, kích thước trên dây, dựng và kiểm chứng chỉ | – |
| `examples/ch9/` | một tệp chạy, tham số đầu là tên ví dụ: `phieu_chung_chi`, `pool_kich_ban`, `lich_su_phieu`, `parent_ready`, `bo_hen_gio`, `mau_thuan`, `doi_chieu <thư mục>`, `vet_votor` | `<tên>.txt` (riêng `parent_ready` ghi `parent_ready_agave.txt`), `doi_chieu_python.txt` |
| `tests/ch9.rs` | 16 kiểm thử | `kiem_thu_ch9.txt` |
| `kiem-thu-agave/`, `kiem_thu_agave.sh` | 160 kiểm thử có sẵn của agave-votor, biên dịch từ cùng các tệp nguồn | `votor_test.txt` |
| `vet_votor.sh` | gdb: `try_notar`, `try_final`, `insert_vote_and_create_bls_message`, dòng ký BLS, `add_pool_msg`, `try_produce_cert`, `insert_certificate`, `set_root` | `vet_votor.txt` |

Các ví dụ gộp trong một tệp chạy vì mỗi tệp chạy liên kết solana-runtime, solana-ledger, solana-rpc
(khoảng 460 MB ở bản debug).

## Giới hạn

- Không có mạng, bls-sigverify (trừ bộ lọc mâu thuẫn), ReplayStage, Turbine: khối là `Bank` rỗng đã
  đóng băng với mã khối gán sẵn; lệnh đặt gốc chỉ được ghi lại (`GhiLenhGoc`), không áp vào BankForks.
- Thứ tự toàn cục của vết là một thứ tự hợp lệ (mọi liên kết trễ như nhau), không phải số đo.
- Dòng có tiền tố `[do]` là số đo theo đồng hồ thật, thay đổi vài phần nghìn giây giữa các lần chạy;
  mọi dòng khác giống nhau ở mọi lần chạy.
- Thứ tự phiếu trong `BLSOp::RefreshVotes` theo `HashMap` của Agave; ví dụ sắp theo slot trước khi in.
- `doi_chieu` đọc các tệp `kich_ban_{1,2,3}.txt`, `parent_ready.txt`, `timers.csv`,
  `vet_hai_khoi.txt`, `vet_lanh_dao_hong.txt`, `kich_thuoc_day.txt` và mọi dòng bitmap trong các tệp
  `.txt` của `../ket-qua/`; thiếu tệp nào thì ghi "khong co tep".
