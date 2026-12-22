# Phiên bản mã nguồn dùng cho sách

Ghi ngày 13/12/2026. Mọi trích dẫn mã và số dòng trong sách lấy theo các commit dưới đây.

| Repo | Nhánh hoặc bản phát hành | Commit | Ngày commit |
|---|---|---|---|
| [agave](https://github.com/anza-xyz/agave) | `v4.5.0` | `889c59a6add6f8f9ee10aa604d8efd93cd788353` | 08/12/2026 |
| [sbpf](https://github.com/anza-xyz/sbpf) | `v0.27.0` | `da5dbc0f016706258c47099faabb92dd10b89c85` | 03/11/2026 |
| [solana-sdk](https://github.com/anza-xyz/solana-sdk) | nền `master`; từng crate theo thẻ ở `solana-sdk-the.tsv` | `b9434279e9a53740bd190cecc40d999494b00a4c` | 11/12/2026 |
| [docs.anza.xyz](https://github.com/anza-xyz/docs.anza.xyz) | `main` | `a76070548c25de791bf064c01cdeaee94c861301` | 28/11/2026 |
| [solana-improvement-documents](https://github.com/solana-foundation/solana-improvement-documents) | `main` | `57104715aeb8cccb499fe70890acb5722bf25614` | 11/12/2026 |
| [token](https://github.com/solana-program/token) | `main` | `ba7df652e568bce66cd36410d4782c37aca47791` | 11/12/2026 |
| [token-2022](https://github.com/solana-program/token-2022) | `main` | `bb1cb3159efda64b01f8f85d076d2c17d6a46fc7` | 11/12/2026 |
| [stake](https://github.com/solana-program/stake) | `main` | `b24552c67371aad77529a936e3abfc7e7c3d2a43` | 11/12/2026 |
| [anchor](https://github.com/otter-sec/anchor) | `v1.2.2` | `8d9d1488d9b8af41b266d7513eea2e668adf15a2` | 25/10/2026 |
| [firedancer](https://github.com/firedancer-io/firedancer) | `v26.11.3` | `de09275da5d29d4792c166fc8b64ba916b45bf53` | 08/12/2026 |

- `agave` v4.5.0 là bản ổn định được khuyến nghị cho mạng chính, phát hành 08/12/2026. Dòng 5.0 còn ở bản alpha.
- `sbpf` đặt đúng phiên bản ghi trong `agave/Cargo.toml`, không phải bản mới nhất.
- `agave` và `firedancer` tải kiểu `--filter=blob:none`: xem mã hiện tại bình thường, còn xem nội dung cũ thì Git tự tải thêm từ mạng.
- `anchor` trước đây ở `solana-foundation/anchor` (và `coral-xyz/anchor`), nay chuyển về `otter-sec/anchor`.
- Submodule của `firedancer` chưa tải vì không cần để đọc.
- Trạng thái mạng chính lấy ngày 13/12/2026, lưu ở `../phan-tich/cong-tinh-nang.txt`.

## Lấy lại đúng các phiên bản này

Chạy trong thư mục chứa file này:

```bash
[ -d agave ] || git clone --filter=blob:none https://github.com/anza-xyz/agave.git
git -C agave checkout v4.5.0
[ -d sbpf ] || git clone https://github.com/anza-xyz/sbpf.git
git -C sbpf checkout v0.27.0
[ -d solana-sdk ] || git clone https://github.com/anza-xyz/solana-sdk.git
git -C solana-sdk checkout b9434279e9a53740bd190cecc40d999494b00a4c
# solana-sdk phát hành từng crate riêng: đặt thư mục của 102 crate mà agave v4.5.0 dùng về đúng thẻ
# (cột 1: thư mục, cột 4: thẻ; làm ngày 22/12/2026, HEAD vẫn ở commit trên, cây làm việc khác HEAD)
grep -v '^#' solana-sdk-the.tsv | while IFS=$'\t' read -r thu_muc ten phien_ban the; do
  git -C solana-sdk restore --source="$the" --staged --worktree -- "$thu_muc"
done
[ -d docs.anza.xyz ] || git clone https://github.com/anza-xyz/docs.anza.xyz.git
git -C docs.anza.xyz checkout a76070548c25de791bf064c01cdeaee94c861301
[ -d solana-improvement-documents ] || git clone https://github.com/solana-foundation/solana-improvement-documents.git
git -C solana-improvement-documents checkout 57104715aeb8cccb499fe70890acb5722bf25614
[ -d token ] || git clone https://github.com/solana-program/token.git
git -C token checkout ba7df652e568bce66cd36410d4782c37aca47791
[ -d token-2022 ] || git clone https://github.com/solana-program/token-2022.git
git -C token-2022 checkout bb1cb3159efda64b01f8f85d076d2c17d6a46fc7
[ -d stake ] || git clone https://github.com/solana-program/stake.git
git -C stake checkout b24552c67371aad77529a936e3abfc7e7c3d2a43
[ -d anchor ] || git clone https://github.com/otter-sec/anchor.git
git -C anchor checkout v1.2.2
[ -d firedancer ] || git clone --filter=blob:none https://github.com/firedancer-io/firedancer.git
git -C firedancer checkout v26.11.3
```

## Khi cập nhật

Nếu đổi phiên bản repo nào thì sửa bảng trên, `chapters/appendix/main.tex`, `references.bib`, rồi kiểm tra lại các trích dẫn lấy từ repo đó.
