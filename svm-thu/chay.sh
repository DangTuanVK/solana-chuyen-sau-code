#!/bin/bash
# Biên dịch năm chương trình mẫu, chạy kiểm thử và các ví dụ, ghi kết quả vào ket-qua/
# (ví dụ của chương 2 ghi vào ../ch2/ket-qua/, của chương 3 ghi vào ../ch3/ket-qua/, của
# chương 4 ghi vào ../ch4/ket-qua/, của chương 5 ghi vào ../ch5/ket-qua/, của chương 6 ghi vào
# ../ch6/ket-qua/).
# Cần: source <thư mục solana-tools>/env.sh (đặt SOLANA_TOOLS, cargo 1.99.1 và sbf-cargo).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
: "${SOLANA_TOOLS:?hãy source env.sh của solana-tools trước}"
SBF="$SOLANA_TOOLS/target-sbf"
# sbf-cargo của env.sh là hàm shell nên không gọi được từ script; viết lại lệnh tương đương.
for ct in toi-thieu pda-bam de-quy sua-trai-phep ky-thay; do
    (cd "../chuong-trinh/$ct" &&
        PATH="$SBF_TOOLS/rust/bin:$SBF_TOOLS/llvm/bin:/usr/bin:/bin" CARGO_HOME="$SOLANA_TOOLS/cargo-sbf" \
            CARGO_TARGET_DIR="$SBF" cargo build --release --target sbpfv3-solana-solana)
done
export CARGO_TARGET_DIR="$SOLANA_TOOLS/target-svm"
cargo test --locked 2>&1 | grep -E "^test |test result" | tee ket-qua/kiem-thu.txt
cargo run -q --locked --example chuyen_sol | tee ket-qua/chuyen_sol.txt
cargo run -q --locked --example toi_thieu -- \
    "$SBF/sbpfv3-solana-solana/release/toi_thieu.so" | tee ket-qua/toi_thieu.txt
# Ví dụ của chương 2: kết quả ghi vào ../ch2/ket-qua/.
CH2=../ch2/ket-qua
mkdir -p "$CH2"
cargo run -q --locked --example precompile | tee "$CH2/precompile.txt"
cargo run -q --locked --example pda_cu -- \
    "$SBF/sbpfv3-solana-solana/release/pda_bam.so" | tee "$CH2/pda_cu.txt"
# Cần gdb; bỏ qua nếu máy không có.
if command -v gdb >/dev/null; then
    ./vet_pda.sh "$SBF/sbpfv3-solana-solana/release/pda_bam.so" | tee "$CH2/vet_pda.txt"
fi
# Ví dụ của chương 3: kết quả ghi vào ../ch3/ket-qua/.
CH3=../ch3/ket-qua
mkdir -p "$CH3"
for vd in nguoi_tra_phi so_du_0392 v1 tao_tai_khoan; do
    cargo run -q --locked --example "$vd" | tee "$CH3/$vd.txt"
done
cargo run -q --locked --example nap_tai_khoan -- \
    "$SBF/sbpfv3-solana-solana/release/toi_thieu.so" \
    "$SBF/sbpfv3-solana-solana/release/pda_bam.so" | tee "$CH3/nap_tai_khoan.txt"
if command -v gdb >/dev/null; then
    ./vet_phi.sh | tee "$CH3/vet_phi.txt"
fi
# Ví dụ của chương 4: kết quả ghi vào ../ch4/ket-qua/.
CH4=../ch4/ket-qua
mkdir -p "$CH4"
cargo run -q --locked --example chi_phi_that -- \
    "$SBF/sbpfv3-solana-solana/release/toi_thieu.so" | tee "$CH4/chi_phi_that.txt"
for vd in khoa_luong lo_cung_tai_khoan; do
    cargo run -q --locked --example "$vd" | tee "$CH4/$vd.txt"
done
if command -v gdb >/dev/null; then
    ./vet_lo.sh | tee "$CH4/vet_lo.txt"
fi
# Ví dụ của chương 5: kết quả ghi vào ../ch5/ket-qua/. simple-transfer là ELF SBPF v3 có
# sẵn trong mã nguồn Agave.
CH5=../ch5/ket-qua
mkdir -p "$CH5"
CHUYEN=../../code-solana/agave/svm/tests/example-programs/simple-transfer/simple_transfer_program.so
cargo run -q --locked --example ket_cuc | tee "$CH5/ket_cuc.txt"
cargo run -q --locked --example goi_cheo -- "$CHUYEN" | tee "$CH5/goi_cheo.txt"
cargo run -q --locked --example do_sau -- \
    "$SBF/sbpfv3-solana-solana/release/de_quy.so" | tee "$CH5/do_sau.txt"
cargo run -q --locked --example quyen_sua -- \
    "$SBF/sbpfv3-solana-solana/release/sua_trai_phep.so" | tee "$CH5/quyen_sua.txt"
cargo run -q --locked --example ky_thay -- \
    "$SBF/sbpfv3-solana-solana/release/ky_thay.so" | tee "$CH5/ky_thay.txt"
# kich_thuoc_nap.txt là số SVM trả về; phép tính tay bằng Python ở ../ch5/kich_thuoc_nap.py.
cargo run -q --locked --example kich_thuoc_nap -- "$CHUYEN" \
    "$SBF/sbpfv3-solana-solana/release/de_quy.so" | tee "$CH5/kich_thuoc_nap.txt"
if command -v gdb >/dev/null; then
    ./vet_goi_cheo.sh "$CHUYEN" | tee "$CH5/vet_goi_cheo.txt"
fi
# Ví dụ của chương 6: kết quả ghi vào ../ch6/ket-qua/ (các tệp khác trong thư mục đó do
# ../ch6/chay.sh của phần Python ghi). tong_n và vi_pham gọi thẳng solana-sbpf; syscall_cu,
# heap và nap_elf đi qua SVM. spl_memo-4.0.0.so là một ELF SBPF v0 có sẵn trong mã nguồn Agave.
CH6=../ch6/ket-qua
mkdir -p "$CH6"
TOI_THIEU="$SBF/sbpfv3-solana-solana/release/toi_thieu.so"
MEMO_V0=../../code-solana/agave/program-binaries/src/programs/spl_memo-4.0.0.so
for vd in tong_n vi_pham syscall_cu; do
    cargo run -q --locked --example "$vd" | tee "$CH6/$vd.txt"
done
cargo run -q --locked --example heap -- "$TOI_THIEU" | tee "$CH6/heap.txt"
cargo run -q --locked --example nap_elf -- "$TOI_THIEU" "$MEMO_V0" | tee "$CH6/nap_elf.txt"
if command -v gdb >/dev/null; then
    ./vet_sbpf.sh "$TOI_THIEU" | tee "$CH6/vet_sbpf.txt"
fi
# Số đo thời gian (build --release, thêm khoảng 0,6 GB ở target-svm/release): tệp kết quả đổi
# giữa các lần chạy và phụ thuộc máy; không có kiểm thử nào so khớp các số này.
cargo run -q --release --locked --example so_sanh_jit -- "$CH6/so_sanh_jit.csv" "$(date +%F)" \
    "$TOI_THIEU" "$CHUYEN" \
    ../../code-solana/agave/program-binaries/src/programs/spl_token_2022-10.0.0.so | tee "$CH6/so_sanh_jit.txt"
