//! Kiểm thử chương 13: khẳng định lại các con số của ví dụ cong_thu. ELF de_quy.so và
//! cu_con_lai.so lấy từ $SOLANA_TOOLS/target-sbf do chay.sh dựng trước.
use {
    agave_feature_set::{raise_cpi_nesting_limit_to_8, remaining_compute_units_syscall_enabled},
    cong_thu::*,
    solana_signer::Signer,
    svm_thu::MoiTruong,
};

fn voi_de_quy(them: &[solana_pubkey::Pubkey]) -> MoiTruong {
    let mt = moi_truong(them);
    mt.nap(nguoi_tra_phi().pubkey(), 1_000_000_000);
    mt.trien_khai(P, &elf("de_quy.so"));
    mt
}

#[test]
fn hai_cong_chua_bat_tren_mang_chinh() {
    let cong = tap_cong(&[]);
    assert!(!cong.is_active(&raise_cpi_nesting_limit_to_8::id()));
    assert!(!cong.is_active(&remaining_compute_units_syscall_enabled::id()));
    assert!(!cong.snapshot().raise_cpi_nesting_limit_to_8);
    assert!(tap_cong(&[raise_cpi_nesting_limit_to_8::id()]).snapshot().raise_cpi_nesting_limit_to_8);
}

#[test]
fn mang_chinh_do_sau_5_dat_6_loi() {
    let mt = voi_de_quy(&[]);
    let k5 = goi_sau(&mt, 5);
    assert_eq!((ket_cuc(&k5).as_str(), k5.don_vi_tinh_toan), ("Ok", 4185));
    let k6 = goi_sau(&mt, 6);
    assert_eq!((ket_cuc(&k6).as_str(), k6.don_vi_tinh_toan), ("InstructionError(0, CallDepth)", 5175));
}

#[test]
fn them_cong_do_sau_9_dat_10_loi() {
    let mt = voi_de_quy(&[raise_cpi_nesting_limit_to_8::id()]);
    for (d, cu) in [(6u8, 5221u64), (9, 8329)] {
        let kq = goi_sau(&mt, d);
        assert_eq!((ket_cuc(&kq).as_str(), kq.don_vi_tinh_toan), ("Ok", cu), "độ sâu {d}");
    }
    let k10 = goi_sau(&mt, 10);
    assert_eq!((ket_cuc(&k10).as_str(), k10.don_vi_tinh_toan), ("InstructionError(0, CallDepth)", 9315));
    // Mỗi tầng thêm 946 CU phí CPI và 90 CU lệnh máy ảo.
    assert_eq!(goi_sau(&mt, 9).don_vi_tinh_toan - goi_sau(&mt, 8).don_vi_tinh_toan, 946 + 90);
}

#[test]
fn syscall_cu_con_lai_chi_chay_khi_bat_cong() {
    for (them, mong_doi) in [(vec![], None), (vec![remaining_compute_units_syscall_enabled::id()], Some(199_899u64))] {
        let mt = moi_truong(&them);
        mt.nap(nguoi_tra_phi().pubkey(), 1_000_000_000);
        mt.trien_khai(R, &elf("cu_con_lai.so"));
        let kq = chay(&mt, R, &[], &[]);
        let tra_ve = kq.du_lieu_tra_ve.as_ref().map(|(_, d)| u64::from_le_bytes(d[..8].try_into().unwrap()));
        assert_eq!(tra_ve, mong_doi);
        match mong_doi {
            Some(_) => assert_eq!((ket_cuc(&kq).as_str(), kq.don_vi_tinh_toan), ("Ok", 208)),
            None => assert_eq!((ket_cuc(&kq).as_str(), kq.don_vi_tinh_toan), ("InstructionError(0, ProgramFailedToComplete)", 200_000)),
        }
    }
}
