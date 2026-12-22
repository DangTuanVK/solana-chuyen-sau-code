//! Ký thay bằng PDA: chương trình `ky-thay` (SBPF v3) giữ một kho cho mỗi người dùng tại PDA
//! có hạt giống ["kho", <khóa người dùng>, bump] và dùng `sol_invoke_signed_c` để kho ký
//! lệnh Transfer của System Program.
//! Tài khoản của lệnh: [kho (ghi), người nhận (ghi), người dùng, System Program].
//! Dữ liệu lệnh: [che_do, bump, số lamport (u64 little-endian)]; che_do xem
//! ../chuong-trinh/ky-thay/src/lib.rs.
//! Dùng: cargo run --example ky_thay -- <đường dẫn tới ky_thay.so>
use {
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_program_runtime::execution_budget::SVMTransactionExecutionCost,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn ky_thay.so");
    let elf = std::fs::read(&duong_dan).unwrap();
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]); // người trả phí
    let b = Keypair::new_from_array([2; 32]).pubkey(); // người nhận
    // Program id và người dùng lấy theo ../ch5/pda.py (khóa tất định dẫn từ SHA-256 của
    // b"ky-thay-chuong-5", b"nguoi-dung-chuong-5", b"chuong-trinh-khac") để hai bên đối chiếu.
    let k = Pubkey::from_str_const("8LLShcWKdqrZDHNghehjf19MDvfSQ1b1Z2s6gQoShsQu"); // chương trình ky-thay
    let u = Pubkey::from_str_const("C6GtRW31n8wstWEtkE84ba7tjo6vA75XfaYrLgELX3La"); // người dùng có kho
    let k2 = Pubkey::from_str_const("4omWrbMcmzY4txyFRYvAsSLyFZYfMG2xQDN94Xci1tRM"); // cùng ELF, địa chỉ khác
    let v = Keypair::new_from_array([4; 32]).pubkey(); // người dùng khác
    mt.nap(a.pubkey(), 1_000_000_000);
    mt.trien_khai(k, &elf);
    mt.trien_khai(k2, &elf);

    let (kho, bump) = Pubkey::find_program_address(&[b"kho", u.as_ref()], &k);
    let kho_u = kho;
    let (kho_v, bump_v) = Pubkey::find_program_address(&[b"kho", v.as_ref()], &k);
    mt.nap(kho, 100_000_000);
    mt.nap(kho_v, 100_000_000);
    println!("chuong trinh K = {k} (ky_thay.so, {} byte)", elf.len());
    println!("nguoi dung U = {u}");
    println!("kho cua U = PDA([\"kho\", U], K) = {kho}, bump = {bump}");
    println!("nguoi dung V = {v}");
    println!("kho cua V = PDA([\"kho\", V], K) = {kho_v}, bump = {bump_v}");
    println!("nguoi nhan B = {b}");
    // Giá trị do solders tính (../ch5/ket-qua/pda.txt).
    assert_eq!((kho.to_string().as_str(), bump), ("6f3DXzgrwdJhzKQwc3xR68kfaSwxjZuUSLGs9HP2fegG", 254));
    println!("  khop voi solders (code/ch5/ket-qua/pda.txt): 6f3DXzgrwdJhzKQwc3xR68kfaSwxjZuUSLGs9HP2fegG, bump 254");
    let (kho_k2, bump_k2) = Pubkey::find_program_address(&[b"kho", u.as_ref()], &k2);
    println!("chuong trinh K2 = {k2} (cung ELF); PDA([\"kho\", U], K2) = {kho_k2}, bump = {bump_k2}");

    // Hai bump sai: bump lớn nhất dưới bump chuẩn cho một địa chỉ ngoài đường cong (PDA hợp
    // lệ nhưng khác kho) và bump lớn nhất cho một điểm trên đường cong (không phải PDA).
    let thu = |bump: u8| Pubkey::create_program_address(&[b"kho", u.as_ref(), &[bump]], &k);
    let bump_khac = (0..bump).rev().find(|x| thu(*x).is_ok()).unwrap();
    let bump_tren = (0..=255u8).rev().find(|x| thu(*x).is_err()).unwrap();
    println!(
        "bump {bump_khac} -> {} (PDA khac); bump {bump_tren} -> {:?}",
        thu(bump_khac).unwrap(),
        thu(bump_tren).unwrap_err()
    );
    println!(
        "hat giong [\"khO\", U, {bump}] -> {:?}",
        Pubkey::create_program_address(&[b"khO", u.as_ref(), &[bump]], &k)
    );

    let chay = |ten: &str, ct: Pubkey, kho: Pubkey, nguoi_dung: Pubkey, che_do: u8, bump: u8, lamports: u64| {
        let mut du_lieu = vec![che_do, bump];
        du_lieu.extend_from_slice(&lamports.to_le_bytes());
        let lenh = Instruction::new_with_bytes(
            ct,
            &du_lieu,
            vec![
                AccountMeta::new(kho, false),
                AccountMeta::new(b, false),
                AccountMeta::new_readonly(nguoi_dung, false),
                AccountMeta::new_readonly(solana_system_program::id(), false),
            ],
        );
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = mt.thuc_thi(vec![gd]).remove(0);
        print!("{}", in_ket_qua(ten, &kq));
        println!("  so_du: kho_U={} kho_V={} b={}", mt.so_du(&kho_u), mt.so_du(&kho_v), mt.so_du(&b));
        kq
    };

    let mut bang = vec![format!("{:<44}| {:<46}| {:>6}", "truong hop", "ket qua", "CU")];
    let mut ghi = |ten: &str, kq: &svm_thu::KetQua| {
        let loi = match &kq.trang_thai {
            Ok(()) => "Ok".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!("{ten:<44}| {loi:<46}| {:>6}", kq.don_vi_tinh_toan));
    };
    let dung = chay("1 hat giong dung", k, kho, u, 0, bump, 1_000_000);
    ghi("1 hat giong dung", &dung);
    let gia = SVMTransactionExecutionCost::default();
    println!(
        "  tach CU: {} = {} (CPI) + 150 (System Program) + {} (lenh may ao cua ky-thay)",
        dung.don_vi_tinh_toan,
        gia.invoke_units,
        dung.don_vi_tinh_toan - gia.invoke_units - 150
    );
    for (ten, ct, kho_, nd, che_do, bump_, lamports) in [
        ("2 bump sai (PDA khac)", k, kho, u, 0u8, bump_khac, 1_000_000u64),
        ("3 bump sai (diem tren duong cong)", k, kho, u, 0, bump_tren, 1_000_000),
        ("4 hat giong dau sai (\"khO\")", k, kho, u, 1, bump, 1_000_000),
        ("5 mot bo 17 hat giong", k, kho, u, 2, bump, 1_000_000),
        ("6 17 bo hat giong", k, kho, u, 3, bump, 1_000_000),
        ("7 khong co bo hat giong", k, kho, u, 4, bump, 1_000_000),
        ("8 kho cua V, hat giong cua U", k, kho_v, u, 0, bump, 1_000_000),
        ("9 kho cua V, hat giong va bump cua V", k, kho_v, v, 0, bump_v, 1_000_000),
        ("10 chuyen qua so du cua kho", k, kho, u, 0, bump, 1_000_000_000),
        ("11 chuong trinh K2 ky cho kho cua K", k2, kho, u, 0, bump, 1_000_000),
    ] {
        let kq = chay(ten, ct, kho_, nd, che_do, bump_, lamports);
        ghi(ten, &kq);
    }
    println!("== bang tong hop");
    for d in &bang {
        println!("{d}");
    }
}
