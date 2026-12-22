//! Token-2022 với phần mở rộng TransferFeeConfig (bps 250, maximum_fee 5.000) trên SVM của
//! Agave v4.5.0. Chuyển 1.001 -> phí 26; 1.000.001 -> phí 5.000 (giữ lại ở tài khoản đích).
//! In độ dài mint/account có phần mở rộng và CU. ELF: spl_token_2022-10.0.0.so kèm Agave, hoặc
//! bản mạng chính nếu biến TOKEN2022_MAINNET trỏ tới tệp. Dùng: cargo run --example token2022
use {
    solana_account::ReadableAccount,
    solana_instruction::Instruction,
    solana_pubkey::Pubkey,
    svm_thu::{KetQua, MoiTruong},
    token_thu::{kich_ban::meta, *},
};

const TOKEN2022_ID: Pubkey = Pubkey::from_str_const("TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb");
const MINT_FEE_LEN: usize = 278; // 165 + 1 (account_type) + 2+2 (TLV header) + 108 (TransferFeeConfig)
const ACC_FEE_LEN: usize = 178;  // 165 + 1 + 2+2 + 8 (TransferFeeAmount)

fn main() {
    let (ten, elf) = match elf::token_2022_mainnet() {
        Some(e) => ("Token-2022 mang chinh", e),
        None => ("Token-2022 kem Agave (spl_token_2022-10.0.0.so)", elf::token_2022()),
    };
    println!("# Token-2022 voi TransferFeeConfig tren SVM cua Agave v4.5.0");
    println!("# ELF: {ten} ({} byte, SBPF v0)\n", elf.len());
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN2022_ID, &elf);
    let payer = khoa("payer"); mt.nap(payer.pubkey(), 10_000_000_000);
    let (mint, auth) = (lap(0xC7), khoa("ban"));
    let (a, b) = (lap(0x1A), lap(0x1B));

    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| -> KetQua {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        mt.thuc_thi(vec![solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash)]).remove(0)
    };
    let dat = |k, n| { #[allow(deprecated)] mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN2022_ID)); };

    // Mint có TransferFeeConfig: InitializeTransferFeeConfig (lệnh 26, sub 0) TRƯỚC InitializeMint2.
    dat(mint, MINT_FEE_LEN);
    let mut d = vec![26u8, 0u8]; // TransferFeeExtension, InitializeTransferFeeConfig
    d.push(1); d.extend_from_slice(auth.pubkey().as_ref()); // transfer_fee_config_authority = Some
    d.push(1); d.extend_from_slice(auth.pubkey().as_ref()); // withdraw_withheld_authority = Some
    d.extend_from_slice(&250u16.to_le_bytes()); // bps
    d.extend_from_slice(&5000u64.to_le_bytes()); // maximum_fee
    let kq = chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &d, vec![meta(mint, false, true)])], &[]);
    bc("InitializeTransferFeeConfig", &kq);
    assert!(kq.trang_thai.is_ok(), "InitTransferFee: {:?}", kq.trang_thai);
    let kq = chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint, false, true)])], &[]);
    bc("InitializeMint2", &kq);
    assert!(kq.trang_thai.is_ok());
    println!("  do dai mint co TransferFeeConfig: {} byte (ky vong 278)", mt.tai_khoan(&mint).unwrap().data().len());

    for (tk, chu) in [(a, &auth), (b, &auth)] {
        dat(tk, ACC_FEE_LEN);
        assert!(chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &ix_initialize_account3(&chu.pubkey()), vec![meta(tk, false, true), meta(mint, false, false)])], &[]).trang_thai.is_ok());
    }
    println!("  do dai account co TransferFeeAmount: {} byte (ky vong 178)", mt.tai_khoan(&a).unwrap().data().len());
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &ix_mint_to(2_000_000), vec![meta(mint, false, true), meta(a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());

    // TransferChecked tự tính phí và giữ lại ở tài khoản đích (trường withheld của TransferFeeAmount).
    println!("\n## TransferChecked (phi tu tinh, giu o tai khoan dich)");
    for amt in [1001u64, 1_000_001u64] {
        // đích mới mỗi lần để đọc riêng phí giữ lại.
        let dich = lap(if amt == 1001 { 0x1B } else { 0x1C });
        if amt != 1001 { dat(dich, ACC_FEE_LEN); assert!(chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(dich, false, true), meta(mint, false, false)])], &[]).trang_thai.is_ok()); }
        let kq = chay(vec![Instruction::new_with_bytes(TOKEN2022_ID, &ix_transfer_checked(amt, 6), vec![meta(a, false, true), meta(mint, false, false), meta(dich, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
        let t = mt.tai_khoan(&dich).unwrap();
        let dd = t.data();
        let nhan = u64::from_le_bytes(dd[64..72].try_into().unwrap());
        let withheld = if dd.len() >= 178 { u64::from_le_bytes(dd[170..178].try_into().unwrap()) } else { 0 };
        let phi_ky_vong = (amt as u128 * 250).div_ceil(10_000).min(5000) as u64;
        println!("  chuyen {amt}: {} CU={} ; dich nhan={nhan} withheld(phi)={withheld} (ky vong {phi_ky_vong})",
            ket_cuc(&kq), kq.don_vi_tinh_toan);
        assert!(kq.trang_thai.is_ok(), "{:?}", kq.trang_thai);
        assert_eq!(withheld, phi_ky_vong, "phi giu lai phai dung");
    }
    println!("\n# Ghi chu: phi = min(ceil(amount*bps/10000), maximum_fee); giu o truong withheld cua");
    println!("# phan mo rong TransferFeeAmount tai tai khoan dich (byte 170..178).");
}

fn bc(ten: &str, kq: &KetQua) {
    println!("  [{ten}] {} CU={}", ket_cuc(kq), kq.don_vi_tinh_toan);
}
