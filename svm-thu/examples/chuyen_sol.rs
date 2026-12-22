//! Chuyển SOL bằng System Program, có và không có lệnh ComputeBudget.
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_keypair::Keypair,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

fn main() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    mt.nap(a.pubkey(), 1_000_000_000);
    println!(
        "slot={} epoch={} lamports_per_byte={} so_du_toi_thieu_tai_khoan_0_byte={}",
        mt.slot,
        mt.epoch,
        mt.rent.lamports_per_byte,
        mt.rent.minimum_balance(0)
    );

    let chuyen = system_instruction::transfer(&a.pubkey(), &b.pubkey(), 10_000_000);
    let gd1 = Transaction::new_signed_with_payer(
        &[chuyen.clone()],
        Some(&a.pubkey()),
        &[&a],
        mt.blockhash,
    );
    let gd2 = Transaction::new_signed_with_payer(
        &[
            ComputeBudgetInstruction::set_compute_unit_limit(1_000),
            ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
            chuyen,
        ],
        Some(&a.pubkey()),
        &[&a],
        mt.blockhash,
    );
    // Chuyển nhiều hơn số dư: lệnh thất bại nhưng phí vẫn bị thu.
    let gd3 = Transaction::new_signed_with_payer(
        &[system_instruction::transfer(&a.pubkey(), &b.pubkey(), 5_000_000_000)],
        Some(&a.pubkey()),
        &[&a],
        mt.blockhash,
    );
    for (ten, gd) in [("chuyen", gd1), ("chuyen+ngan_sach", gd2), ("chuyen_qua_so_du", gd3)] {
        let kq = mt.thuc_thi(vec![gd]);
        print!("{}", in_ket_qua(ten, &kq[0]));
        println!("  so_du: a={} b={}", mt.so_du(&a.pubkey()), mt.so_du(&b.pubkey()));
    }
}
