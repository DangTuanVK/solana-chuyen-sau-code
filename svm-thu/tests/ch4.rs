//! Kiểm các con số của chương 4 (mô hình chi phí, giới hạn của `CostTracker`, khóa theo
//! luồng, lô cùng ghi một tài khoản). Số đầy đủ ở ../ch4/ket-qua/.
use {
    agave_scheduling_utils::thread_aware_account_locks::{
        ThreadAwareAccountLocks, ThreadSet, TryLockError,
    },
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_cost_model::cost_tracker::{CostTracker, CostTrackerError},
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_runtime_transaction::transaction_with_meta::writable_accounts,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    solana_transaction_error::TransactionError,
    svm_thu::{GiaoDichDaDung, MoiTruong},
};

fn khoa(n: u32) -> Keypair {
    let mut hat = [0u8; 32];
    hat[..4].copy_from_slice(&n.to_le_bytes());
    hat[31] = 0xc4;
    Keypair::new_from_array(hat)
}

fn dung(mt: &MoiTruong, lenh: &[Instruction], ky: &Keypair) -> GiaoDichDaDung {
    let gd = Transaction::new_signed_with_payer(lenh, Some(&ky.pubkey()), &[ky], mt.blockhash);
    mt.dung_giao_dich(wincode::serialize(&VersionedTransaction::from(gd)).unwrap()).unwrap()
}

/// Chuyển SOL mặc định: 720 + 600 + 3 + 3.000 + 16.384 = 20.707; ưu tiên 120.726.
#[test]
fn chi_phi_chuyen_sol() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (khoa(1), khoa(2));
    let chuyen = system_instruction::transfer(&a.pubkey(), &b.pubkey(), 10_000_000);
    let gd = dung(&mt, &[chuyen.clone()], &a);
    let c = mt.chi_phi(&gd);
    assert_eq!(
        (c.signature_cost, c.write_lock_cost, c.data_bytes_cost, c.programs_execution_cost),
        (720, 600, 3, 3_000)
    );
    assert_eq!((c.loaded_accounts_data_size_cost, c.sum()), (16_384, 20_707));
    assert_eq!(mt.uu_tien_va_chi_phi(&gd).unwrap(), (120_726, 20_707, 2_500));
    // Lệnh ComputeBudget cũng được tính 3.000 CU khi không đặt giới hạn CU.
    let gd = dung(
        &mt,
        &[ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024), chuyen],
        &a,
    );
    assert_eq!(mt.chi_phi(&gd).programs_execution_cost, 6_000);
    assert_eq!(mt.uu_tien_va_chi_phi(&gd).unwrap(), (340_924, 7_332, 2_500));
    // Sau thực thi: 150 CU, 149 byte nạp (một trang).
    assert_eq!(mt.chi_phi_sau_thuc_thi(&gd, 150, 149).sum(), 720 + 600 + 4 + 150 + 8);
}

/// Giới hạn mạng chính 20M / 50M / 50 MB; 91 giao dịch 200.000 CU cùng ghi X, 229 giao dịch
/// ghi tài khoản riêng.
#[test]
fn gioi_han_khoi_va_tai_khoan() {
    let mt = MoiTruong::mainnet();
    let gh = mt.gioi_han_chi_phi();
    assert_eq!(
        (gh.account_cost, gh.block_cost, gh.allocated_data_size),
        (20_000_000, 50_000_000, 50_000_000)
    );
    let chuong_trinh = Pubkey::new_from_array([9; 32]);
    let x = Pubkey::new_from_array([0x58; 32]);
    let nap = |cung_x: bool| {
        let mut bo_dem = CostTracker::default();
        bo_dem.set_limits(gh);
        loop {
            let i = bo_dem.transaction_count() as u32;
            let ghi = if cung_x { x } else { khoa(5000 + i).pubkey() };
            let lenh =
                Instruction::new_with_bytes(chuong_trinh, &[0; 8], vec![AccountMeta::new(ghi, false)]);
            let gd = dung(&mt, &[lenh], &khoa(1000 + i));
            let chi_phi = mt.chi_phi_du_tru(&gd);
            assert_eq!(chi_phi.sum(), 217_706);
            if let Err(loi) = bo_dem.try_add(&chi_phi, writable_accounts(&gd)) {
                return (bo_dem.transaction_count(), loi);
            }
        }
    };
    assert_eq!(nap(true), (91, CostTrackerError::WouldExceedAccountMaxLimit));
    assert_eq!(nap(false), (229, CostTrackerError::WouldExceedBlockMaxLimit));
}

/// Ví dụ 2 luồng, 5 giao dịch: T1–T4 vào luồng 0, T5 vào luồng 1.
#[test]
fn khoa_theo_luong() {
    let tk = |c: u8| Pubkey::new_from_array([c; 32]);
    let (a, b, c, d) = (tk(b'A'), tk(b'B'), tk(b'C'), tk(b'D'));
    let gd = [
        vec![(a, true)],
        vec![(a, true), (b, true)],
        vec![(b, true), (c, true)],
        vec![(c, false)],
        vec![(d, true)],
    ];
    let mut khoa = ThreadAwareAccountLocks::new(2);
    let mut cu = [0u64; 2];
    let mut luong = Vec::new();
    for g in &gd {
        // Bộ chọn: ít CU nhất, hòa thì luồng có chỉ số nhỏ (như `select_thread` khi số giao dịch bằng nhau).
        let l = khoa
            .try_lock_accounts(g.iter().map(|(k, w)| (k, *w)), ThreadSet::any(2), |t| {
                t.contained_threads_iter().min_by_key(|i| cu[*i]).unwrap()
            })
            .unwrap();
        cu[l] += 5_000;
        luong.push(l);
    }
    assert_eq!(luong, [0, 0, 0, 0, 1]);
    assert_eq!(
        khoa.try_lock_accounts([(&a, true), (&d, true)].into_iter(), ThreadSet::any(2), |_| 0),
        Err(TryLockError::MultipleConflicts)
    );
    assert_eq!(
        khoa.try_lock_accounts([(&d, true)].into_iter(), ThreadSet::only(0), |_| 0),
        Err(TryLockError::ThreadNotAllowed)
    );
}

/// Một lô, hai giao dịch cùng ghi A và B: giao dịch sau thấy kết quả của giao dịch trước.
#[test]
fn lo_cung_tai_khoan() {
    let (a, b, c) = (khoa(1), khoa(2), khoa(3));
    let chuyen = |mt: &MoiTruong, tu: &Keypair, den: &Keypair, l: u64| {
        Transaction::new_signed_with_payer(
            &[system_instruction::transfer(&tu.pubkey(), &den.pubkey(), l)],
            Some(&tu.pubkey()),
            &[tu],
            mt.blockhash,
        )
    };
    let mt = MoiTruong::mainnet();
    mt.nap(a.pubkey(), 1_000_000_000);
    let kq = mt.thuc_thi(vec![chuyen(&mt, &a, &b, 10_000_000), chuyen(&mt, &a, &b, 20_000_000)]);
    assert!(kq.iter().all(|k| k.trang_thai.is_ok()));
    assert_eq!(kq[0].so_du_sau[..2], [(a.pubkey(), 989_995_000), (b.pubkey(), 10_000_000)]);
    assert_eq!(kq[1].so_du_sau[..2], [(a.pubkey(), 969_990_000), (b.pubkey(), 30_000_000)]);
    // B chưa tồn tại với giao dịch đầu (149 byte nạp), đã tồn tại với giao dịch sau (213 byte).
    assert_eq!((kq[0].kich_thuoc_tai_khoan_nap, kq[1].kich_thuoc_tai_khoan_nap), (149, 213));

    // A chỉ đủ tiền cho lần đầu: lần hai thất bại trong System Program, vẫn mất phí.
    let mt = MoiTruong::mainnet();
    mt.nap(a.pubkey(), 15_000_000);
    let kq = mt.thuc_thi(vec![chuyen(&mt, &a, &b, 10_000_000), chuyen(&mt, &a, &b, 6_000_000)]);
    assert!(matches!(kq[1].trang_thai, Err(TransactionError::InstructionError(0, _))));
    assert_eq!((mt.so_du(&a.pubkey()), mt.so_du(&b.pubkey())), (4_990_000, 10_000_000));

    // B trả phí và chuyển tiếp số tiền vừa nhận trong cùng lô; đứng trước thì bị loại.
    let mt = MoiTruong::mainnet();
    mt.nap(a.pubkey(), 1_000_000_000);
    let kq = mt.thuc_thi(vec![chuyen(&mt, &a, &b, 10_000_000), chuyen(&mt, &b, &c, 4_000_000)]);
    assert!(kq[1].trang_thai.is_ok());
    assert_eq!((mt.so_du(&b.pubkey()), mt.so_du(&c.pubkey())), (5_995_000, 4_000_000));
    let mt = MoiTruong::mainnet();
    mt.nap(a.pubkey(), 1_000_000_000);
    let kq = mt.thuc_thi(vec![chuyen(&mt, &b, &c, 4_000_000), chuyen(&mt, &a, &b, 10_000_000)]);
    assert_eq!(kq[0].trang_thai, Err(TransactionError::InvalidAccountForFee));
    assert_eq!(kq[0].loai, "bi-loai");
}
