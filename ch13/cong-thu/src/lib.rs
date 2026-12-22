//! Chương 13: chạy một giao dịch trên SVM của Agave v4.5.0 với tập cổng tính năng tùy chọn.
//! `moi_truong(&[])` là tập 262 cổng đã bật trên mạng chính (slot 484.308.550, 22/12/2026);
//! `moi_truong(&[id])` bật thêm các cổng nêu ra, coi như kích hoạt ở slot hiện tại.
use {
    agave_feature_set::FeatureSet,
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{cong_mainnet, KetQua, MoiTruong, EPOCH_MAINNET, SLOT_MAINNET},
};

/// Địa chỉ hai bản triển khai của chương trình `de-quy` (như ví dụ do_sau của chương 5) và
/// của chương trình `cu-con-lai`.
pub const P: Pubkey = Pubkey::new_from_array([0x52; 32]);
pub const R: Pubkey = Pubkey::new_from_array([0x54; 32]);

pub fn tap_cong(them: &[Pubkey]) -> FeatureSet {
    let mut cong = cong_mainnet();
    for id in them {
        cong.activate(id, SLOT_MAINNET);
    }
    cong
}

pub fn moi_truong(them: &[Pubkey]) -> MoiTruong {
    MoiTruong::moi(tap_cong(them), SLOT_MAINNET, EPOCH_MAINNET)
}

pub fn nguoi_tra_phi() -> Keypair {
    Keypair::new_from_array([1; 32])
}

/// Đọc một ELF do chay.sh dựng ở $SOLANA_TOOLS/target-sbf.
pub fn elf(ten: &str) -> Vec<u8> {
    let goc = std::env::var("SOLANA_TOOLS").expect("hãy source env.sh của solana-tools");
    std::fs::read(format!("{goc}/target-sbf/sbpfv3-solana-solana/release/{ten}"))
        .unwrap_or_else(|e| panic!("không đọc được {ten}: {e}"))
}

/// Một giao dịch một lệnh do `nguoi_tra_phi` ký.
pub fn chay(mt: &MoiTruong, ct: Pubkey, du_lieu: &[u8], tai_khoan: &[Pubkey]) -> KetQua {
    let a = nguoi_tra_phi();
    let lenh = Instruction::new_with_bytes(
        ct,
        du_lieu,
        tai_khoan.iter().map(|k| AccountMeta::new_readonly(*k, false)).collect(),
    );
    let gd = Transaction::new_signed_with_payer(&[lenh], Some(&a.pubkey()), &[&a], mt.blockhash);
    mt.thuc_thi(vec![gd]).remove(0)
}

/// P tự gọi chéo `do_sau - 1` lần: ngăn xếp lệnh đạt độ sâu `do_sau`.
pub fn goi_sau(mt: &MoiTruong, do_sau: u8) -> KetQua {
    chay(mt, P, &[do_sau - 1, 0], &[P])
}

pub fn ket_cuc(kq: &KetQua) -> String {
    match &kq.trang_thai {
        Ok(()) => "Ok".to_string(),
        Err(e) => format!("{e:?}"),
    }
}
