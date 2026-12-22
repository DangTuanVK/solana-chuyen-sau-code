# Mã nguồn của sách "Solana chuyên sâu"

Chương trình ví dụ, thư viện dùng chung và công cụ kiểm chứng của sách. Mọi con số
trong sách lấy từ các tệp `ket-qua/` ở đây; mỗi chương trình chạy lại được bằng một lệnh.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `ch1/` … `ch13/` | Ví dụ của từng chương; kết quả chạy ở `chN/ket-qua/` |
| `svm-thu/` | Thư viện Rust thực thi giao dịch bằng crate `solana-svm` của Agave v4.5.0, với tập cổng tính năng của mạng chính |
| `chuong-trinh/` | Chương trình trên chuỗi dùng trong các ví dụ (biên dịch sang SBPF v3) |
| `phuluc/` | Công cụ kiểm mã trích và sơ đồ của bản thảo |
| `VERSIONS.md` | Phiên bản và commit của các kho mã mà sách trích |

Ví dụ viết bằng Python; chương trình trên chuỗi và các kiểm thử gọi thẳng mã Agave viết bằng Rust.

## Chuẩn bị

1. Tải các kho mã ở đúng commit theo `VERSIONS.md` vào thư mục `code-solana/` nằm cạnh
   thư mục này (`svm-thu/Cargo.toml` trỏ tới `../../code-solana/agave`).
2. Cài Rust 1.99.1 (phiên bản Agave v4.5.0 ghim), platform-tools v1.57 để biên dịch
   chương trình trên chuỗi, và Python từ 3.10 với các gói `solders`, `blake3`, `base58`.
3. Đặt biến `SOLANA_TOOLS` và `SBF_TOOLS` như tệp `env.sh` của môi trường sách, sau đó
   chạy `svm-thu/chay.sh` để kiểm môi trường.

`solana-test-validator` của Agave v4.5.0 cần `io_uring` (nhân Linux từ 5.11). Các ví dụ
của sách không cần trình xác thực: phần thực thi dùng `svm-thu`, phần dữ liệu mạng dùng
RPC công khai và ghi kèm slot cùng ngày lấy.

## Công cụ trong `phuluc/`

Chạy từ thư mục gốc của sách (thư mục chứa `chapters/`):

| Lệnh | Việc |
|---|---|
| `python3 code/phuluc/nguonma.py [--kiem]` | Tìm nguồn của mỗi khối mã trích và chèn dòng `\nguonma`; cập nhật số dòng của `\nguonalg`, `\nguondn` |
| `python3 code/phuluc/kiemtrich.py [--sua]` | Kiểm khối trích đúng nguyên văn, đúng thứ tự, chỗ lược có đánh dấu |
| `python3 code/phuluc/kiemalg.py` | Kiểm mỗi giả mã trỏ đúng dòng khai báo hàm |
| `python3 code/phuluc/muiten.py [--json tệp]` | Trích mũi tên của sơ đồ khối thành cặp (A, B) để đối chiếu với mã |
| `python3 code/phuluc/ma_gia_ma.py` | Đối chiếu hai chiều: mỗi giả mã có khối mã trích cùng hàm, mỗi khối mã dài có giả mã, lưu đồ hoặc công thức đi kèm |
| `python3 code/phuluc/bangtra.py > chapters/phuluc-e/bang.tex` | Sinh bảng tra từ tệp mã về mục của sách (Phụ lục E) |
| `python3 code/phuluc/caugoi.py [tệp ...]` | Trích các câu "A gọi B" trong văn để rà với mã |

Bảng kho mã dùng chung nằm ở `phuluc/kho.py`.

## Giấy phép

Mã của sách theo giấy phép MIT (`LICENSE`). Các đoạn viết lại theo mã kiểm thử của Agave
ghi nguồn ngay trong tệp; Agave theo giấy phép Apache-2.0.
