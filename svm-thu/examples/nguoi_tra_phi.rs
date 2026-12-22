//! Kiểm người trả phí (`validate_fee_payer`, agave/svm/src/account_loader.rs:398–446) với
//! các số dư và loại tài khoản khác nhau. Phí của mọi giao dịch là 5.000 lamport (một chữ ký).
//!
//! Loạt 1: lệnh Transfer 0 lamport từ P sang B, nên số dư của P chỉ đổi do phí.
//! Loạt 2: P là tài khoản nonce 80 byte; lệnh duy nhất là SetComputeUnitLimit (System
//!         Program không cho chuyển từ tài khoản có dữ liệu).
//! Loạt 3: lệnh Transfer 1 lamport từ P sang B, để so phép kiểm trước thực thi với phép
//!         kiểm số dư sau thực thi (`verify_changes`).
use {
    solana_account::AccountSharedData,
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{KetQua, MoiTruong, in_ket_qua},
};

/// 80 byte của một tài khoản nonce đã khởi tạo: thẻ `Versions::Current` (u32 = 1), thẻ
/// `State::Initialized` (u32 = 1), khóa có quyền, giá trị nonce, phí mỗi chữ ký.
fn du_lieu_nonce(quyen: &Pubkey) -> Vec<u8> {
    let mut d = Vec::with_capacity(80);
    d.extend_from_slice(&1u32.to_le_bytes());
    d.extend_from_slice(&1u32.to_le_bytes());
    d.extend_from_slice(quyen.as_ref());
    d.extend_from_slice(&[9u8; 32]);
    d.extend_from_slice(&5000u64.to_le_bytes());
    assert_eq!(d.len(), 80);
    d
}

struct TruongHop {
    ten: &'static str,
    mo_ta: &'static str,
    /// `None`: tài khoản không có trong kho.
    tai_khoan: Option<AccountSharedData>,
}

fn dong_bang(ten: &str, truoc: Option<u64>, kq: &KetQua, sau: u64) -> String {
    let loi = match &kq.trang_thai {
        Ok(()) => "-".to_string(),
        Err(e) => format!("{e:?}"),
    };
    let truoc = truoc.map(|t| t.to_string()).unwrap_or_else(|| "khong co".to_string());
    format!(
        "{ten:<22} | {truoc:>10} | {:<11} | {:>7} | {sau:>10} | {loi}",
        kq.loai,
        kq.phi.total_fee()
    )
}

fn main() {
    let mt = MoiTruong::mainnet();
    let he_thong = solana_system_interface::program::id();
    let b = Keypair::new_from_array([2; 32]);
    mt.nap(b.pubkey(), 1_000_000_000);
    let toi_thieu_0 = mt.rent.minimum_balance(0);
    let toi_thieu_80 = mt.rent.minimum_balance(80);
    println!(
        "lamports_per_byte={} so_du_toi_thieu: 0 byte={} 80 byte={} phi=5000",
        mt.rent.lamports_per_byte, toi_thieu_0, toi_thieu_80
    );
    let vi = |lamports: u64| Some(AccountSharedData::new(lamports, 0, &he_thong));
    let mut bang = vec![
        format!(
            "{:<22} | {:>10} | {:<11} | {:>7} | {:>10} | loi",
            "truong hop", "so du dau", "ket cuc", "phi thu", "so du sau"
        ),
    ];

    // Loạt 1: tài khoản 0 byte, lệnh Transfer 0 lamport.
    println!("== loat 1: Transfer 0 lamport tu P sang B");
    let loat_1 = [
        TruongHop { ten: "1a", mo_ta: "vi 334600", tai_khoan: vi(334_600) },
        TruongHop { ten: "1b", mo_ta: "vi 334599", tai_khoan: vi(334_599) },
        TruongHop { ten: "1c", mo_ta: "vi 329600", tai_khoan: vi(329_600) },
        TruongHop { ten: "1d", mo_ta: "vi 10000", tai_khoan: vi(10_000) },
        TruongHop { ten: "1e", mo_ta: "vi 5000", tai_khoan: vi(5_000) },
        TruongHop { ten: "1f", mo_ta: "vi 4999", tai_khoan: vi(4_999) },
        TruongHop { ten: "1g", mo_ta: "vi 0 lamport", tai_khoan: vi(0) },
        TruongHop { ten: "1h", mo_ta: "khong ton tai", tai_khoan: None },
        TruongHop {
            ten: "1i",
            mo_ta: "chu la ct khac",
            tai_khoan: Some(AccountSharedData::new(1_000_000_000, 0, &Pubkey::new_from_array([8; 32]))),
        },
        TruongHop {
            ten: "1k",
            mo_ta: "System, 10 byte",
            tai_khoan: Some(AccountSharedData::new(1_000_000_000, 10, &he_thong)),
        },
    ];
    let mut hat = 100u8;
    let mut chay = |th: &TruongHop, lenh: &dyn Fn(&Pubkey) -> Instruction, bang: &mut Vec<String>| {
        hat += 1;
        let p = Keypair::new_from_array([hat; 32]);
        if let Some(tk) = &th.tai_khoan {
            mt.dat_tai_khoan(p.pubkey(), tk.clone());
        }
        let truoc = mt.tai_khoan(&p.pubkey()).map(|_| mt.so_du(&p.pubkey()));
        let gd = Transaction::new_signed_with_payer(
            &[lenh(&p.pubkey())],
            Some(&p.pubkey()),
            &[&p],
            mt.blockhash,
        );
        let kq = &mt.thuc_thi(vec![gd])[0];
        let ten = format!("{} {}", th.ten, th.mo_ta);
        print!("{}", in_ket_qua(&ten, kq));
        let sau = mt.so_du(&p.pubkey());
        println!(
            "  so_du P: truoc={} sau={} con_trong_kho={}",
            truoc.map(|t| t.to_string()).unwrap_or_else(|| "khong co".to_string()),
            sau,
            mt.tai_khoan(&p.pubkey()).is_some()
        );
        bang.push(dong_bang(&ten, truoc, kq, sau));
    };
    let chuyen_0 = |p: &Pubkey| system_instruction::transfer(p, &b.pubkey(), 0);
    for th in &loat_1 {
        chay(th, &chuyen_0, &mut bang);
    }

    // Loạt 2: người trả phí là tài khoản nonce 80 byte.
    println!("== loat 2: P la tai khoan nonce 80 byte, lenh SetComputeUnitLimit(1000)");
    let nonce = |lamports: u64, khoi_tao: bool| {
        let mut tk = AccountSharedData::new(lamports, 80, &he_thong);
        if khoi_tao {
            tk.set_data_from_slice(&du_lieu_nonce(&b.pubkey()));
        }
        Some(tk)
    };
    let loat_2 = [
        TruongHop { ten: "2a", mo_ta: "nonce 540600", tai_khoan: nonce(toi_thieu_80 + 5_000, true) },
        TruongHop { ten: "2b", mo_ta: "nonce 540599", tai_khoan: nonce(toi_thieu_80 + 4_999, true) },
        TruongHop { ten: "2c", mo_ta: "80 byte toan 0", tai_khoan: nonce(1_000_000_000, false) },
    ];
    let ngan_sach = |_: &Pubkey| ComputeBudgetInstruction::set_compute_unit_limit(1_000);
    for th in &loat_2 {
        chay(th, &ngan_sach, &mut bang);
    }

    // Loạt 3: Transfer 1 lamport, số dư của P đổi cả do phí lẫn do lệnh.
    println!("== loat 3: Transfer 1 lamport tu P sang B");
    let loat_3 = [
        TruongHop { ten: "3a", mo_ta: "vi 334601", tai_khoan: vi(334_601) },
        TruongHop { ten: "3b", mo_ta: "vi 334600", tai_khoan: vi(334_600) },
        TruongHop { ten: "3c", mo_ta: "vi 5001", tai_khoan: vi(5_001) },
    ];
    let chuyen_1 = |p: &Pubkey| system_instruction::transfer(p, &b.pubkey(), 1);
    for th in &loat_3 {
        chay(th, &chuyen_1, &mut bang);
    }

    println!("== bang tong hop");
    for dong in &bang {
        println!("{dong}");
    }
    println!("so_du B cuoi cung: {}", mt.so_du(&b.pubkey()));
}
