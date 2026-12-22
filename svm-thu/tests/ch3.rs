//! Kiểm các con số của chương 3 (người trả phí, SIMD-0392, V1, CreateAccount, kích thước
//! tài khoản nạp). Số đầy đủ ở ../ch3/ket-qua/.
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_message::{
        AddressLookupTableAccount, VersionedMessage, v0,
        v1::{self, TransactionConfig},
    },
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    solana_transaction_error::TransactionError,
    svm_thu::{KetQua, MoiTruong},
};

fn khoa(hat: u8) -> Keypair {
    Keypair::new_from_array([hat; 32])
}

fn chay(mt: &MoiTruong, lenh: &[Instruction], ky: &[&Keypair]) -> KetQua {
    let gd = Transaction::new_signed_with_payer(lenh, Some(&ky[0].pubkey()), ky, mt.blockhash);
    mt.thuc_thi(vec![gd]).remove(0)
}

/// `validate_fee_payer`: sau khi trừ phí, số dư phải bằng 0 hoặc không dưới mức tối thiểu.
#[test]
fn nguoi_tra_phi() {
    let mt = MoiTruong::mainnet();
    assert_eq!(mt.rent.minimum_balance(0), 329_600);
    let b = khoa(2);
    mt.nap(b.pubkey(), 1_000_000_000);
    let thieu_thue = Err(TransactionError::InsufficientFundsForRent { account_index: 0 });
    for (hat, so_du, loai, trang_thai, sau) in [
        (101, 334_600, "thuc-thi", Ok(()), 329_600),
        (102, 334_599, "bi-loai", thieu_thue.clone(), 334_599),
        (103, 10_000, "bi-loai", thieu_thue.clone(), 10_000),
        (104, 5_000, "thuc-thi", Ok(()), 0),
        (105, 4_999, "bi-loai", Err(TransactionError::InsufficientFundsForFee), 4_999),
    ] {
        let p = khoa(hat);
        mt.nap(p.pubkey(), so_du);
        let kq = chay(&mt, &[system_instruction::transfer(&p.pubkey(), &b.pubkey(), 0)], &[&p]);
        assert_eq!((kq.loai, kq.trang_thai), (loai, trang_thai), "so du {so_du}");
        assert_eq!(mt.so_du(&p.pubkey()), sau);
    }
    // Không tồn tại hoặc không thuộc System Program: bị bộ lọc nạp loại.
    let p = khoa(106);
    let kq = chay(&mt, &[system_instruction::transfer(&p.pubkey(), &b.pubkey(), 0)], &[&p]);
    assert_eq!(kq.trang_thai, Err(TransactionError::InvalidAccountForFee));
    // Cùng lỗi InsufficientFundsForRent nhưng ở bước sau thực thi: giao dịch vẫn mất phí.
    let p = khoa(107);
    mt.nap(p.pubkey(), 334_600);
    let kq = chay(&mt, &[system_instruction::transfer(&p.pubkey(), &b.pubkey(), 1)], &[&p]);
    assert_eq!((kq.loai, kq.trang_thai), ("thuc-thi", thieu_thue));
    assert_eq!(mt.so_du(&p.pubkey()), 329_600);
}

/// SIMD-0392 qua `verify_changes`.
#[test]
fn so_du_sau_thuc_thi() {
    let (f, x, u, n, b) = (khoa(1), khoa(3), khoa(4), khoa(5), khoa(2));
    let thieu_thue = Err(TransactionError::InsufficientFundsForRent { account_index: 1 });
    let moi = || {
        let mt = MoiTruong::mainnet();
        mt.nap(f.pubkey(), 1_000_000_000);
        mt.nap(b.pubkey(), 1_000_000_000);
        mt.nap(x.pubkey(), 700_000);
        mt.nap(u.pubkey(), 100_000);
        mt
    };
    let chuyen = system_instruction::transfer;
    let (fk, xk, uk, nk, bk) = (f.pubkey(), x.pubkey(), u.pubkey(), n.pubkey(), b.pubkey());
    assert_eq!(chay(&moi(), &[chuyen(&xk, &bk, 370_400)], &[&f, &x]).trang_thai, Ok(()));
    assert_eq!(chay(&moi(), &[chuyen(&xk, &bk, 370_401)], &[&f, &x]).trang_thai, thieu_thue);
    assert_eq!(chay(&moi(), &[chuyen(&xk, &bk, 700_000)], &[&f, &x]).trang_thai, Ok(()));
    assert_eq!(chay(&moi(), &[chuyen(&fk, &nk, 1)], &[&f]).trang_thai, thieu_thue);
    assert_eq!(chay(&moi(), &[chuyen(&fk, &nk, 329_600)], &[&f]).trang_thai, Ok(()));
    assert_eq!(chay(&moi(), &[chuyen(&fk, &uk, 1)], &[&f]).trang_thai, Ok(()));
    assert_eq!(chay(&moi(), &[chuyen(&uk, &bk, 1)], &[&f, &u]).trang_thai, thieu_thue);
    assert_eq!(chay(&moi(), &[chuyen(&uk, &bk, 100_000)], &[&f, &u]).trang_thai, Ok(()));
    // Tăng kích thước làm mất quyền nới lỏng.
    assert_eq!(
        chay(&moi(), &[system_instruction::allocate(&uk, 10)], &[&f, &u]).trang_thai,
        thieu_thue
    );
}

/// CreateAccount thiếu tiền bị từ chối sau khi System Program chạy xong; nạp bù trong
/// cùng giao dịch thì được.
#[test]
fn tao_tai_khoan() {
    let mt = MoiTruong::mainnet();
    let (f, n) = (khoa(1), khoa(5));
    let chu = Pubkey::new_from_array([8; 32]);
    assert_eq!(mt.rent.minimum_balance(80), 535_600);
    mt.nap(f.pubkey(), 1_000_000_000);
    let tao = system_instruction::create_account(&f.pubkey(), &n.pubkey(), 535_599, 80, &chu);
    let kq = chay(&mt, &[tao.clone()], &[&f, &n]);
    assert_eq!(
        kq.trang_thai,
        Err(TransactionError::InsufficientFundsForRent { account_index: 1 })
    );
    assert!(kq.nhat_ky.last().unwrap().ends_with("success"));
    assert_eq!(mt.so_du(&f.pubkey()), 999_990_000);
    let kq = chay(
        &mt,
        &[tao, system_instruction::transfer(&f.pubkey(), &n.pubkey(), 1)],
        &[&f, &n],
    );
    assert_eq!(kq.trang_thai, Ok(()));
    assert_eq!(mt.so_du(&n.pubkey()), 535_600);
}

/// Kích thước trên dây và ngân sách của ba định dạng; V1 thiếu giới hạn nạp chỉ bị thu phí.
#[test]
fn ba_dinh_dang() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (khoa(1), khoa(2));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let legacy = VersionedTransaction::from(Transaction::new_signed_with_payer(
        &[chuyen.clone()],
        Some(&ak),
        &[&a],
        mt.blockhash,
    ));
    let m = v0::Message::try_compile(&ak, &[chuyen.clone()], &[], mt.blockhash).unwrap();
    let v0 = VersionedTransaction::try_new(VersionedMessage::V0(m), &[&a]).unwrap();
    let v1 = |cau_hinh: TransactionConfig| {
        let m = v1::Message::try_compile_with_config(&ak, &[chuyen.clone()], mt.blockhash, cau_hinh)
            .unwrap();
        VersionedTransaction::try_new(VersionedMessage::V1(m), &[&a]).unwrap()
    };
    let dai = |g: &VersionedTransaction| wincode::serialize(g).unwrap().len();
    let cu_phi = TransactionConfig::empty().with_compute_unit_limit(1_000).with_priority_fee(2_000);
    assert_eq!(
        (dai(&legacy), dai(&v0), dai(&v1(cu_phi)), dai(&v1(cu_phi.with_loaded_accounts_data_size_limit(149)))),
        (215, 217, 232, 236)
    );
    let mut chay = |gd: VersionedTransaction| {
        mt.nap(ak, 1_000_000_000);
        mt.kho.tai_khoan.write().unwrap().remove(&bk);
        mt.thuc_thi_phien_ban(vec![gd]).remove(0)
    };
    for gd in [legacy, v0] {
        let kq = chay(gd);
        assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan, kq.phi.total_fee()), (Ok(()), 150, 5_000));
    }
    // 232 byte: không có giới hạn nạp, mặc định 0.
    let kq = chay(v1(cu_phi));
    assert_eq!(kq.loai, "chi-thu-phi");
    assert_eq!(kq.trang_thai, Err(TransactionError::MaxLoadedAccountsDataSizeExceeded));
    assert_eq!((kq.phi.transaction_fee(), kq.phi.prioritization_fee()), (5_000, 2_000));
    assert_eq!(mt.so_du(&ak), 999_993_000);
    // 236 byte: phí ưu tiên là số lamport ghi trong cấu hình, không nhân với giới hạn CU.
    let kq = chay(v1(cu_phi.with_loaded_accounts_data_size_limit(149)));
    assert_eq!((kq.loai, kq.trang_thai.clone(), kq.don_vi_tinh_toan), ("thuc-thi", Ok(()), 150));
    assert_eq!((kq.phi.prioritization_fee(), kq.kich_thuoc_tai_khoan_nap), (2_000, 149));
    assert_eq!((mt.so_du(&ak), mt.so_du(&bk)), (989_993_000, 10_000_000));
    // Không đặt giới hạn CU: 0 CU, lệnh đầu tiên vượt ngân sách.
    let kq = chay(v1(TransactionConfig::empty().with_loaded_accounts_data_size_limit(149)));
    assert_eq!(kq.loai, "thuc-thi");
    assert_eq!(
        format!("{:?}", kq.trang_thai),
        "Err(InstructionError(0, ComputationalBudgetExceeded))"
    );
}

/// Phép cộng kích thước tài khoản nạp, có và không có bảng tra địa chỉ.
#[test]
fn kich_thuoc_tai_khoan_nap() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (khoa(1), khoa(2));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    mt.nap(ak, 1_000_000_000);
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    assert_eq!(chay(&mt, &[chuyen.clone()], &[&a]).kich_thuoc_tai_khoan_nap, 64 + 0 + 64 + 21);
    assert_eq!(chay(&mt, &[chuyen.clone()], &[&a]).kich_thuoc_tai_khoan_nap, 64 + 64 + 64 + 21);
    let gioi_han = |n| ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(n);
    let kq = chay(&mt, &[gioi_han(299), chuyen.clone()], &[&a]);
    assert_eq!((kq.loai, kq.kich_thuoc_tai_khoan_nap), ("thuc-thi", 299));
    let kq = chay(&mt, &[gioi_han(298), chuyen.clone()], &[&a]);
    assert_eq!(kq.loai, "chi-thu-phi");
    assert_eq!(kq.trang_thai, Err(TransactionError::MaxLoadedAccountsDataSizeExceeded));
    // V0: B lấy từ bảng tra, cộng 8.248 byte cho bảng.
    let bang = Pubkey::new_from_array([11; 32]);
    mt.dat_bang_tra(bang, &[bk]);
    let m = v0::Message::try_compile(
        &ak,
        &[chuyen],
        &[AddressLookupTableAccount { key: bang, addresses: vec![bk] }],
        mt.blockhash,
    )
    .unwrap();
    assert_eq!(m.address_table_lookups.len(), 1);
    let gd = VersionedTransaction::try_new(VersionedMessage::V0(m), &[&a]).unwrap();
    let kq = mt.thuc_thi_phien_ban(vec![gd]).remove(0);
    assert_eq!((kq.trang_thai, kq.kich_thuoc_tai_khoan_nap), (Ok(()), 8248 + 64 + 85 + 64));
}
