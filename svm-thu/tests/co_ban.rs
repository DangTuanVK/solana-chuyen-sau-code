//! Kiểm thử khói: các con số mà sách dẫn từ thư viện này.
use {
    solana_keypair::Keypair,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{CONG_MAINNET, MoiTruong, cong_mainnet},
};

#[test]
fn tap_cong_mainnet() {
    let cong = cong_mainnet();
    let so_dong = CONG_MAINNET.lines().filter(|d| !d.starts_with('#')).count();
    assert_eq!(so_dong, 262);
    assert_eq!(cong.active().len(), 262);
    // Mọi địa chỉ trong tệp phải là cổng mà Agave v4.5.0 khai báo.
    assert_eq!(cong.active().len() + cong.inactive().len(), agave_feature_set::FEATURE_NAMES.len());
    let tinh_nang = cong.runtime_features();
    assert!(tinh_nang.direct_account_pointers_in_program_input);
    assert!(!tinh_nang.raise_cpi_nesting_limit_to_8);
}

#[test]
fn chuyen_sol_150_cu() {
    let mt = MoiTruong::mainnet();
    assert_eq!(mt.rent.lamports_per_byte, 2575);
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    mt.nap(a.pubkey(), 1_000_000_000);
    let gd = Transaction::new_signed_with_payer(
        &[system_instruction::transfer(&a.pubkey(), &b.pubkey(), 10_000_000)],
        Some(&a.pubkey()),
        &[&a],
        mt.blockhash,
    );
    let kq = &mt.thuc_thi(vec![gd])[0];
    assert_eq!(kq.trang_thai, Ok(()));
    assert_eq!(kq.don_vi_tinh_toan, 150);
    assert_eq!(kq.phi.total_fee(), 5000);
    assert_eq!(mt.so_du(&a.pubkey()), 989_995_000);
    assert_eq!(mt.so_du(&b.pubkey()), 10_000_000);
}

/// Precompile Ed25519 chạy qua `InvokeContextCallback` của `KhoTaiKhoan`: không tốn CU,
/// phí tính cả chữ ký nằm trong lệnh; chữ ký sai cho lỗi `InvalidSignature` (mã 2).
#[test]
fn precompile_ed25519() {
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let thong_diep = b"abc";
    let chu_ky: [u8; 64] = a.sign_message(thong_diep).into();
    let dung = solana_ed25519_program::new_ed25519_instruction_with_signature(
        thong_diep,
        &chu_ky,
        &a.pubkey().to_bytes(),
    );
    let mut sai = dung.clone();
    *sai.data.last_mut().unwrap() ^= 1;
    for (lenh, mong_doi) in [
        (dung, "Ok(())"),
        (sai, "Err(InstructionError(0, Custom(2)))"),
    ] {
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = &mt.thuc_thi(vec![gd])[0];
        assert_eq!(format!("{:?}", kq.trang_thai), mong_doi);
        assert_eq!(kq.don_vi_tinh_toan, 0);
        assert_eq!(kq.phi.total_fee(), 10_000);
    }
}
