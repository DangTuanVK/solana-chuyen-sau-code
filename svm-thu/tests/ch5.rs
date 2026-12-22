//! Kiểm các con số của chương 5 (kết cục giao dịch, nonce bền, gọi chéo, độ sâu ngăn xếp
//! lệnh, quy tắc sửa tài khoản, ký thay bằng PDA, kích thước dữ liệu nạp). Số đầy đủ ở
//! ../ch5/ket-qua/. Cần SOLANA_TOOLS (env.sh) và các tệp .so do chay.sh biên dịch.
use {
    solana_account::{AccountSharedData, ReadableAccount},
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_hash::Hash,
    solana_instruction::{AccountMeta, Instruction},
    solana_instruction_error::InstructionError,
    solana_keypair::Keypair,
    solana_message::{AddressLookupTableAccount, VersionedMessage, v0},
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    solana_transaction_error::TransactionError,
    svm_thu::{KetQua, MoiTruong},
};

fn sbf(ten: &str) -> Vec<u8> {
    let goc = std::env::var("SOLANA_TOOLS").expect("hãy source env.sh của solana-tools trước");
    let duong_dan = format!("{goc}/target-sbf/sbpfv3-solana-solana/release/{ten}.so");
    std::fs::read(&duong_dan).unwrap_or_else(|_| panic!("thiếu {duong_dan}: chạy ./chay.sh"))
}

fn simple_transfer() -> Vec<u8> {
    std::fs::read(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../code-solana/agave/svm/tests/example-programs/simple-transfer/simple_transfer_program.so"
    ))
    .unwrap()
}

fn a() -> Keypair {
    Keypair::new_from_array([1; 32])
}

fn moi() -> MoiTruong {
    let mt = MoiTruong::mainnet();
    mt.nap(a().pubkey(), 1_000_000_000);
    mt
}

fn chay(mt: &MoiTruong, lenh: &[Instruction]) -> KetQua {
    let a = a();
    let gd = Transaction::new_signed_with_payer(lenh, Some(&a.pubkey()), &[&a], mt.blockhash);
    mt.thuc_thi(vec![gd]).remove(0)
}

fn loi_lenh(kq: &KetQua) -> Option<InstructionError> {
    match &kq.trang_thai {
        Err(TransactionError::InstructionError(_, e)) => Some(e.clone()),
        _ => None,
    }
}

/// Lô G1–G4 và G6: bốn kiểu kết cục, số dư, phí, tài khoản được ghi.
#[test]
fn ket_cuc_cua_lo() {
    let mt = moi();
    let (a, b, c) = (a(), Keypair::new_from_array([2; 32]), Keypair::new_from_array([5; 32]));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    mt.nap(c.pubkey(), 4_000);
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let gd = |lenh: &[Instruction], tra: &Keypair| {
        Transaction::new_signed_with_payer(lenh, Some(&tra.pubkey()), &[tra], mt.blockhash)
    };
    let kq = mt.thuc_thi(vec![
        gd(&[chuyen.clone()], &a),
        gd(
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(1_000),
                ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
                chuyen,
            ],
            &a,
        ),
        gd(&[system_instruction::transfer(&ak, &bk, 5_000_000_000)], &a),
        gd(&[Instruction::new_with_bytes(Pubkey::new_from_array([0x5f; 32]), &[], vec![])], &a),
        gd(&[system_instruction::transfer(&c.pubkey(), &bk, 1)], &c),
    ]);
    let tom_tat: Vec<_> = kq
        .iter()
        .map(|k| (k.loai, k.don_vi_tinh_toan, k.phi.total_fee(), k.kich_thuoc_tai_khoan_nap))
        .collect();
    assert_eq!(
        tom_tat,
        [
            ("thuc-thi", 150, 5_000, 149),
            ("thuc-thi", 450, 7_000, 299),
            ("thuc-thi", 150, 5_000, 213),
            ("chi-thu-phi", 0, 5_000, 64),
            ("bi-loai", 0, 0, 0),
        ]
    );
    assert_eq!(kq[2].trang_thai, Err(TransactionError::InstructionError(0, InstructionError::Custom(1))));
    assert_eq!(kq[3].trang_thai, Err(TransactionError::ProgramAccountNotFound));
    assert_eq!(kq[4].trang_thai, Err(TransactionError::InsufficientFundsForFee));
    let ghi: Vec<_> = kq.iter().map(|k| k.tai_khoan_ghi.clone()).collect();
    assert_eq!(ghi, [vec![ak, bk], vec![ak, bk], vec![ak], vec![ak], vec![]]);
    assert_eq!(
        (mt.so_du(&ak), mt.so_du(&bk), mt.so_du(&c.pubkey())),
        (979_978_000, 20_000_000, 4_000)
    );
}

/// Giao dịch nonce thất bại khi thực thi: thu phí, nonce vẫn tiến, gửi lại bị loại.
#[test]
fn nonce_ben_that_bai() {
    let mt = moi();
    let a = a();
    let (ak, bk) = (a.pubkey(), Keypair::new_from_array([2; 32]).pubkey());
    let n = Pubkey::new_from_array([0x5e; 32]);
    let gia_tri = mt.dat_nonce(n, &ak, &Hash::new_from_array([9; 32]), mt.rent.minimum_balance(80));
    assert_eq!(mt.nonce(&n), Some(gia_tri));
    let gd = Transaction::new_signed_with_payer(
        &[
            system_instruction::advance_nonce_account(&n, &ak),
            system_instruction::transfer(&ak, &bk, 5_000_000_000),
        ],
        Some(&ak),
        &[&a],
        gia_tri,
    );
    let kq = mt.thuc_thi(vec![gd.clone()]).remove(0);
    assert_eq!(kq.trang_thai, Err(TransactionError::InstructionError(1, InstructionError::Custom(1))));
    assert_eq!((kq.loai, kq.don_vi_tinh_toan, kq.phi.total_fee()), ("thuc-thi", 300, 5_000));
    assert_eq!(kq.tai_khoan_ghi, [ak, n]);
    assert_eq!((mt.so_du(&ak), mt.so_du(&bk), mt.so_du(&n)), (999_995_000, 0, 535_600));
    let ke_tiep = *solana_nonce::state::DurableNonce::from_blockhash(&mt.blockhash).as_hash();
    assert_eq!(mt.nonce(&n), Some(ke_tiep));
    let kq = mt.thuc_thi(vec![gd]).remove(0);
    assert_eq!((kq.loai, kq.trang_thai), ("bi-loai", Err(TransactionError::BlockhashNotFound)));
    assert_eq!(mt.so_du(&ak), 999_995_000);
}

/// simple-transfer gọi chéo System Program: 2.274 = 946 + 150 + 1.178 CU.
#[test]
fn goi_cheo_946_150() {
    let mt = moi();
    let (ak, bk) = (a().pubkey(), Keypair::new_from_array([2; 32]).pubkey());
    let ct = Pubkey::new_from_array([0x51; 32]);
    mt.trien_khai(ct, &simple_transfer());
    let goi = |lamports: u64| {
        chay(
            &mt,
            &[Instruction::new_with_bytes(
                ct,
                &lamports.to_be_bytes(),
                vec![
                    AccountMeta::new(ak, true),
                    AccountMeta::new(bk, false),
                    AccountMeta::new_readonly(solana_system_program::id(), false),
                ],
            )],
        )
    };
    let kq = goi(10_000_000);
    assert_eq!(kq.trang_thai, Ok(()));
    assert_eq!((kq.don_vi_tinh_toan, kq.kich_thuoc_tai_khoan_nap), (946 + 150 + 1_178, 54_590));
    assert_eq!(kq.nhat_ky[1], "Program 11111111111111111111111111111111 invoke [2]");
    assert_eq!((mt.so_du(&ak), mt.so_du(&bk)), (989_995_000, 10_000_000));
    let kq = goi(5_000_000_000);
    assert_eq!(loi_lenh(&kq), Some(InstructionError::Custom(1)));
    assert_eq!(kq.don_vi_tinh_toan, 946 + 150 + 1_115);
}

/// Độ sâu tối đa 5; lời gọi thứ sáu trả CallDepth; P -> Q -> P trả ReentrancyNotAllowed.
#[test]
fn do_sau_va_goi_lai() {
    let mt = moi();
    let (p, q) = (Pubkey::new_from_array([0x52; 32]), Pubkey::new_from_array([0x53; 32]));
    let elf = sbf("de_quy");
    mt.trien_khai(p, &elf);
    mt.trien_khai(q, &elf);
    assert!(!mt.cong.snapshot().raise_cpi_nesting_limit_to_8);
    let goi = |tai_khoan: &[Pubkey], con_lai: u8, che_do: u8| {
        chay(
            &mt,
            &[Instruction::new_with_bytes(
                p,
                &[con_lai, che_do],
                tai_khoan.iter().map(|k| AccountMeta::new_readonly(*k, false)).collect(),
            )],
        )
    };
    // k lời gọi chéo: 41 + k × (946 + 90) CU.
    for k in 0..=4u64 {
        let kq = goi(&[p], k as u8, 0);
        assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Ok(()), 41 + k * 1_036));
    }
    let kq = goi(&[p], 5, 0);
    assert_eq!((loi_lenh(&kq), kq.don_vi_tinh_toan), (Some(InstructionError::CallDepth), 5 * 1_035));
    assert_eq!(kq.nhat_ky.iter().filter(|d| d.contains(" invoke [")).count(), 5);
    assert_eq!(goi(&[p, q], 1, 1).trang_thai, Ok(()));
    assert_eq!(loi_lenh(&goi(&[p, q], 2, 1)), Some(InstructionError::ReentrancyNotAllowed));
    assert_eq!(loi_lenh(&goi(&[], 1, 0)), Some(InstructionError::MissingAccount));
}

/// Bảng mã lỗi của các thao tác sửa tài khoản; vi phạm truy cập trong máy ảo tiêu hết CU.
#[test]
fn quyen_sua_tai_khoan() {
    let elf = sbf("sua_trai_phep");
    let s = Pubkey::new_from_array([0x54; 32]);
    let khac = Pubkey::new_from_array([0x55; 32]);
    let [x, y, z, w] = [0x61, 0x62, 0x63, 0x64].map(|i| Pubkey::new_from_array([i; 32]));
    let ghi = |k: Pubkey| AccountMeta::new(k, false);
    let doc = |k: Pubkey| AccountMeta::new_readonly(k, false);
    let thu = |tai_khoan: Vec<AccountMeta>, thao_tac: &[(u8, u8, i64)]| {
        let mt = moi();
        mt.trien_khai(s, &elf);
        for (dia_chi, chu, byte) in [(x, s, 1u8), (y, s, 1), (z, khac, 1), (w, s, 0)] {
            let mut tk = AccountSharedData::new(1_000_000, 8, &chu);
            tk.set_data_from_slice(&[byte; 8]);
            mt.dat_tai_khoan(dia_chi, tk);
        }
        let mut du_lieu = Vec::new();
        for (ma, chi_so, v) in thao_tac {
            du_lieu.extend_from_slice(&[*ma, *chi_so]);
            du_lieu.extend_from_slice(&v.to_le_bytes());
        }
        let kq = chay(&mt, &[Instruction::new_with_bytes(s, &du_lieu, tai_khoan)]);
        // Giao dịch lỗi không đổi tài khoản nào ngoài người trả phí.
        if kq.trang_thai.is_err() {
            assert_eq!(kq.tai_khoan_ghi, [a().pubkey()]);
            assert_eq!(mt.so_du(&x) + mt.so_du(&y) + mt.so_du(&z), 3_000_000);
        }
        (loi_lenh(&kq), kq.don_vi_tinh_toan, kq.trang_thai)
    };
    use InstructionError::*;
    let (loi, cu, _) = thu(vec![ghi(z)], &[(2, 0, 0)]);
    assert_eq!((loi, cu), (Some(ExternalAccountDataModified), 200_000));
    let (loi, cu, _) = thu(vec![doc(y)], &[(2, 0, 0)]);
    assert_eq!((loi, cu), (Some(ReadonlyDataModified), 200_000));
    for (tai_khoan, thao_tac, mong_doi, cu_mong_doi) in [
        (vec![ghi(z), ghi(x)], vec![(1, 0, -1), (1, 1, 1)], Some(ExternalAccountLamportSpend), 96),
        (vec![doc(z), ghi(x)], vec![(1, 0, -1), (1, 1, 1)], Some(ExternalAccountLamportSpend), 96),
        (vec![ghi(z), ghi(x)], vec![(1, 0, 1), (1, 1, -1)], None, 96),
        (vec![doc(y), ghi(x)], vec![(1, 0, 1), (1, 1, -1)], Some(ReadonlyLamportChange), 96),
        (vec![ghi(x), ghi(y)], vec![(1, 0, -10), (1, 1, 9)], Some(UnbalancedInstruction), 96),
        (vec![ghi(x), ghi(y)], vec![(1, 0, -10), (1, 1, 10)], None, 96),
        (vec![ghi(x)], vec![(3, 0, 0x55)], Some(ModifiedProgramId), 68),
        (vec![ghi(w)], vec![(3, 0, 0x55)], None, 68),
        (vec![ghi(z)], vec![(3, 0, 0x54)], Some(ModifiedProgramId), 68),
        (vec![ghi(x)], vec![(4, 0, 10_241)], Some(InvalidRealloc), 63),
        (vec![ghi(z)], vec![(4, 0, 1)], Some(ExternalAccountDataModified), 63),
        (vec![ghi(x)], vec![(2, 0, 0)], None, 66),
    ] {
        let (loi, cu, trang_thai) = thu(tai_khoan, &thao_tac);
        assert_eq!((loi.clone(), cu), (mong_doi.clone(), cu_mong_doi), "{thao_tac:?}");
        assert_eq!(trang_thai.is_ok(), mong_doi.is_none());
    }
    // Tăng đúng 10.240 byte qua được runtime nhưng tài khoản không còn đủ số dư tối thiểu.
    let (_, cu, trang_thai) = thu(vec![ghi(x)], &[(4, 0, 10_240)]);
    assert_eq!((trang_thai, cu), (Err(TransactionError::InsufficientFundsForRent { account_index: 1 }), 63));
}

/// PDA ["kho", U] của chương trình ky-thay: địa chỉ, bump và các lỗi khi hạt giống sai.
#[test]
fn ky_thay_bang_pda() {
    let mt = moi();
    let b = Keypair::new_from_array([2; 32]).pubkey();
    // Program id và người dùng của ../ch5/pda.py; PDA và bump khớp ../ch5/ket-qua/pda.txt.
    let k = Pubkey::from_str_const("8LLShcWKdqrZDHNghehjf19MDvfSQ1b1Z2s6gQoShsQu");
    let u = Pubkey::from_str_const("C6GtRW31n8wstWEtkE84ba7tjo6vA75XfaYrLgELX3La");
    let k2 = Pubkey::from_str_const("4omWrbMcmzY4txyFRYvAsSLyFZYfMG2xQDN94Xci1tRM");
    let v = Keypair::new_from_array([4; 32]).pubkey();
    mt.trien_khai(k, &sbf("ky_thay"));
    mt.trien_khai(k2, &sbf("ky_thay"));
    let (kho, bump) = Pubkey::find_program_address(&[b"kho", u.as_ref()], &k);
    let (kho_v, _) = Pubkey::find_program_address(&[b"kho", v.as_ref()], &k);
    assert_eq!((kho.to_string().as_str(), bump), ("6f3DXzgrwdJhzKQwc3xR68kfaSwxjZuUSLGs9HP2fegG", 254));
    mt.nap(kho, 100_000_000);
    mt.nap(kho_v, 100_000_000);
    let goi_ct = |ct: Pubkey, kho: Pubkey, che_do: u8, bump: u8| {
        let mut du_lieu = vec![che_do, bump];
        du_lieu.extend_from_slice(&1_000_000u64.to_le_bytes());
        let kq = chay(
            &mt,
            &[Instruction::new_with_bytes(
                ct,
                &du_lieu,
                vec![
                    AccountMeta::new(kho, false),
                    AccountMeta::new(b, false),
                    AccountMeta::new_readonly(u, false),
                    AccountMeta::new_readonly(solana_system_program::id(), false),
                ],
            )],
        );
        (kq.trang_thai.clone().is_ok(), loi_lenh(&kq), kq.don_vi_tinh_toan)
    };
    let goi = |kho: Pubkey, che_do: u8, bump: u8| goi_ct(k, kho, che_do, bump);
    use InstructionError::*;
    assert_eq!(goi(kho, 0, 254), (true, None, 946 + 150 + 255));
    assert_eq!((mt.so_du(&kho), mt.so_du(&b)), (99_000_000, 1_000_000));
    assert_eq!(goi(kho, 0, 251).1, Some(PrivilegeEscalation)); // PDA hợp lệ nhưng khác kho
    assert_eq!(goi(kho, 0, 255).1, Some(ProgramFailedToComplete)); // điểm trên đường cong
    assert_eq!(goi(kho, 2, 254).1, Some(MaxSeedLengthExceeded)); // một bộ 17 hạt giống
    assert_eq!(goi(kho, 3, 254).1, Some(ProgramFailedToComplete)); // 17 bộ hạt giống
    assert_eq!(goi(kho, 4, 254).1, Some(PrivilegeEscalation)); // không có bộ nào
    assert_eq!(goi(kho_v, 0, 254).1, Some(PrivilegeEscalation)); // kho của người khác
    assert_eq!(goi_ct(k2, kho, 0, 254).1, Some(PrivilegeEscalation)); // chương trình khác
    assert_eq!((mt.so_du(&kho), mt.so_du(&kho_v), mt.so_du(&b)), (99_000_000, 100_000_000, 1_000_000));
}

/// Ngưỡng của SetLoadedAccountsDataSizeLimit, và N lớn nhất của ProgramData với 32 KiB.
#[test]
fn nguong_kich_thuoc_nap() {
    let a = a();
    let (ak, bk) = (a.pubkey(), Keypair::new_from_array([2; 32]).pubkey());
    for (gioi_han, loai, nap) in [(299, "thuc-thi", 299), (298, "chi-thu-phi", 298)] {
        let mt = moi();
        mt.nap(bk, 10_000_000);
        let kq = chay(
            &mt,
            &[
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(gioi_han),
                system_instruction::transfer(&ak, &bk, 10_000_000),
            ],
        );
        assert_eq!((kq.loai, kq.kich_thuoc_tai_khoan_nap), (loai, nap));
        assert_eq!(mt.so_du(&ak), if loai == "thuc-thi" { 989_995_000 } else { 999_995_000 });
    }
    // V0: bảng tra 8.248 + A 64 + tài khoản 165 byte 229 + chương trình 100 + ProgramData
    // 64 + N + ComputeBudget 86 <= 32.768, tức N <= 23.977.
    let elf = sbf("de_quy");
    let (dq, bang_tra, token) = (
        Pubkey::new_from_array([0x52; 32]),
        Pubkey::new_from_array([0x58; 32]),
        Pubkey::new_from_array([0x59; 32]),
    );
    for (n, loai, loi) in [
        (23_977usize, "thuc-thi", Ok(())),
        (23_978, "chi-thu-phi", Err(TransactionError::MaxLoadedAccountsDataSizeExceeded)),
    ] {
        let mt = moi();
        let mut dem = elf.clone();
        dem.resize(n - 45, 0);
        mt.trien_khai(dq, &dem);
        assert_eq!(mt.tai_khoan(&solana_loader_v3_interface::get_program_data_address(&dq)).unwrap().data().len(), n);
        mt.dat_tai_khoan(token, AccountSharedData::new(2_000_000, 165, &Pubkey::new_from_array([0x5a; 32])));
        mt.dat_bang_tra(bang_tra, &[token]);
        let lenh = [
            ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024),
            Instruction::new_with_bytes(dq, &[0, 0], vec![AccountMeta::new_readonly(token, false)]),
        ];
        let bang = AddressLookupTableAccount { key: bang_tra, addresses: vec![token] };
        let msg = v0::Message::try_compile(&ak, &lenh, &[bang], mt.blockhash).unwrap();
        let gd = VersionedTransaction::try_new(VersionedMessage::V0(msg), &[&a]).unwrap();
        let kq = mt.thuc_thi_phien_ban(vec![gd]).remove(0);
        assert_eq!((kq.loai, kq.trang_thai, kq.kich_thuoc_tai_khoan_nap), (loai, loi, 32_768));
    }
}
