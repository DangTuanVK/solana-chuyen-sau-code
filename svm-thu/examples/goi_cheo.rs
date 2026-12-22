//! Lời gọi chéo (CPI): chương trình `simple-transfer` của Agave
//! (agave/svm/tests/example-programs/simple-transfer, ELF SBPF v3 có sẵn) nhận số lamport
//! (u64 big-endian) và gọi `invoke` tới lệnh Transfer của System Program.
//! Tài khoản của lệnh: [người gửi (ký, ghi), người nhận (ghi), System Program].
//! Dùng: cargo run --example goi_cheo -- <simple_transfer_program.so> [mot]
//! Có tham số thứ hai thì chỉ chạy giao dịch đầu và không in gì (dùng cho gdb).
use {
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_program_runtime::execution_budget::SVMTransactionExecutionCost,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{KetQua, MoiTruong, in_ket_qua},
};

/// Các số "consumed X of Y" trong nhật ký, theo thứ tự xuất hiện (tầng sâu nhất in trước).
fn cu_theo_nhat_ky(kq: &KetQua) -> Vec<(u64, u64)> {
    kq.nhat_ky
        .iter()
        .filter_map(|d| {
            let (_, sau) = d.split_once(" consumed ")?;
            let mut tu = sau.split(' ');
            let dung = tu.next()?.parse().ok()?;
            let con = tu.nth(1)?.parse().ok()?;
            Some((dung, con))
        })
        .collect()
}

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn simple_transfer_program.so");
    let chi_mot = std::env::args().nth(2).is_some();
    let elf = std::fs::read(&duong_dan).unwrap();

    let mt = MoiTruong::mainnet();
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let ct = Pubkey::new_from_array([0x51; 32]);
    mt.nap(ak, 1_000_000_000);
    mt.trien_khai(ct, &elf);

    let goi = |lamports: u64| {
        let lenh = Instruction::new_with_bytes(
            ct,
            &lamports.to_be_bytes(),
            vec![
                AccountMeta::new(ak, true),
                AccountMeta::new(bk, false),
                AccountMeta::new_readonly(solana_system_program::id(), false),
            ],
        );
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&ak), &[&a], mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };
    if chi_mot {
        goi(10_000_000);
        return;
    }

    println!("chuong trinh simple-transfer: {ct} (elf {} byte, SBPF v{})", elf.len(), elf[48]);
    println!("A = {ak}\nB = {bk}");
    println!("so_du truoc: a={} b={}", mt.so_du(&ak), mt.so_du(&bk));
    let kq = goi(10_000_000);
    print!("{}", in_ket_qua("G5 goi_cheo 10.000.000", &kq));
    println!("  so_du: a={} b={}", mt.so_du(&ak), mt.so_du(&bk));
    assert!(kq.trang_thai.is_ok());

    // Tách CU. Phí của CPI (agave/program-runtime/src/cpi.rs): invoke_units cố định, cộng
    // các khoản theo byte chia cho cpi_bytes_per_unit (chia nguyên).
    let gia = SVMTransactionExecutionCost::default();
    let (co_dinh, moi) = (gia.invoke_units, gia.cpi_bytes_per_unit);
    let du_lieu_lenh = 12u64; // lệnh Transfer: mã lệnh u32 + số lamport u64
    let mo_ta = 2 * 34u64; // hai AccountMeta, mỗi cái 34 byte
    let thong_tin = 3 * 80u64; // ba AccountInfo, mỗi cái tính 80 byte (SIMD-0339)
    let du_lieu_tk = [0u64, 0, 21]; // A, B: 0 byte; System Program: 21 byte (thực thi được)
    let phi_cpi = co_dinh
        + (du_lieu_lenh / moi + mo_ta / moi)
        + thong_tin / moi
        + du_lieu_tk.iter().map(|n| n / moi).sum::<u64>();
    let he_thong = 150u64; // DEFAULT_COMPUTE_UNITS của System Program
    let tong = kq.don_vi_tinh_toan;
    println!("bang gia: invoke_units={co_dinh} cpi_bytes_per_unit={moi}");
    println!("phi CPI = {co_dinh} + {du_lieu_lenh}/{moi} + {mo_ta}/{moi} + {thong_tin}/{moi} + (0 + 0 + 21)/{moi} = {phi_cpi}");
    println!("tach CU: tong {tong} = {phi_cpi} (CPI) + {he_thong} (System Program) + {} (lenh may ao cua simple-transfer)", tong - phi_cpi - he_thong);
    let cu = cu_theo_nhat_ky(&kq);
    println!("nhat ky: tang 1 tieu {} trong {} CU con lai", cu[0].0, cu[0].1);
    assert_eq!(cu[0].0, tong);

    // Lệnh trong chuyển quá số dư: lỗi của System Program ở tầng 2 thành lỗi của lệnh 0.
    let kq = goi(5_000_000_000);
    print!("{}", in_ket_qua("goi_cheo 5 SOL (qua so du)", &kq));
    println!("  so_du: a={} b={}", mt.so_du(&ak), mt.so_du(&bk));
    println!("  tai_khoan_ghi: {}", kq.tai_khoan_ghi.len());
}
