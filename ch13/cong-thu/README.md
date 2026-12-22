# cong-thu: hiệu ứng của cổng tính năng chưa bật (chương 13)

Dự án Rust nhỏ dùng lại `svm-thu` (crate của các chương 3–6) qua đường dẫn: cùng một giao dịch
được chạy trên SVM của Agave v4.5.0 với tập 262 cổng đã bật trên mạng chính (slot 484.308.550,
22/12/2026) và với tập đó thêm một cổng chưa bật.

```bash
source <thư mục solana-tools>/env.sh
./chay.sh
```

`chay.sh` biên dịch `../../chuong-trinh/de-quy` và `../../chuong-trinh/cu-con-lai` (SBPF v3), chạy
4 kiểm thử (`tests/ch13.rs`) và ví dụ `cong_thu`, ghi `../ket-qua/kiem_thu_ch13.txt` và
`../ket-qua/cong_thu_svm.txt`. Kết quả tất định.

| Cổng | Hiệu ứng đo được |
|---|---|
| `raise_cpi_nesting_limit_to_8` (SIMD-0268) | độ sâu ngăn xếp lệnh lớn nhất 5 → 9; lời gọi vượt giới hạn nhận `CallDepth` |
| `remaining_compute_units_syscall_enabled` | syscall `sol_remaining_compute_units` được đăng ký; khi tắt, chương trình gọi syscall này dừng với `ProgramFailedToComplete` |

Giới hạn: chương trình được đặt thẳng vào kho tài khoản (`MoiTruong::trien_khai`), không qua lệnh
triển khai của loader; cổng được coi là kích hoạt ở slot hiện tại, không mô phỏng ranh giới epoch.
