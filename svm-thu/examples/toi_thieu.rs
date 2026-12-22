//! Gọi chương trình `toi-thieu` (SBPF v3) với 0 và 1 tài khoản.
//! Dùng: cargo run --example toi_thieu -- <đường dẫn tới toi_thieu.so>
use {
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn tệp .so");
    let elf = std::fs::read(&duong_dan).unwrap();
    println!("elf: {} byte, e_flags={:#x}", elf.len(), u32::from_le_bytes(elf[48..52].try_into().unwrap()));

    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let ct = Pubkey::new_from_array([9; 32]);
    mt.trien_khai(ct, &elf);

    let khong = Instruction::new_with_bytes(ct, &[], vec![]);
    let mot = Instruction::new_with_bytes(ct, &[], vec![AccountMeta::new_readonly(a.pubkey(), false)]);
    for (ten, lenh) in [("0_tai_khoan", khong), ("1_tai_khoan", mot)] {
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = mt.thuc_thi(vec![gd]);
        print!("{}", in_ket_qua(ten, &kq[0]));
    }
}
