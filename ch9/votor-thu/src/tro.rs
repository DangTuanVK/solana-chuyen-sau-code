//! Hàm trợ giúp: hằng số `pub(crate)` của agave-votor, kích thước thông điệp trên dây, chứng chỉ
//! dựng từ khóa của cụm.
use {
    crate::{common, cum::Cum},
    agave_bls_cert_verify::cert_verify::{
        self, Error as LoiKiem, test_create_base2_unverified_certificate, test_create_base3_unverified_certificate,
    },
    agave_votor_messages::{
        certificate::{Certificate, CertificateType},
        consensus_message::VoteMessage,
        fraction::Fraction,
        unverified_vote_message::UnverifiedCertificate,
        wire::VersionedWireConsensusMessage,
    },
    solana_bls_signatures::keypair::Keypair as BLSKeypair,
    solana_runtime::bank::Bank,
    std::time::Duration,
};

/// Hằng số của agave:votor/src/common.rs (phần lớn là `pub(crate)`).
pub struct HangSo {
    pub delta: Duration,
    pub delta_timeout: Duration,
    pub delta_standstill: Duration,
    pub max_notar_fallback_blocks: usize,
    pub safe_to_notar_min_notarize_only: Fraction,
    pub safe_to_notar_min_notarize_for_notarize_or_skip: Fraction,
    pub safe_to_notar_min_notarize_and_skip: Fraction,
    pub safe_to_skip_threshold: Fraction,
}

pub fn hang_so() -> HangSo {
    HangSo {
        delta: common::DELTA,
        delta_timeout: common::DELTA_TIMEOUT,
        delta_standstill: common::DELTA_STANDSTILL,
        max_notar_fallback_blocks: common::MAX_NOTAR_FALLBACK_BLOCKS,
        safe_to_notar_min_notarize_only: common::SAFE_TO_NOTAR_MIN_NOTARIZE_ONLY,
        safe_to_notar_min_notarize_for_notarize_or_skip: common::SAFE_TO_NOTAR_MIN_NOTARIZE_FOR_NOTARIZE_OR_SKIP,
        safe_to_notar_min_notarize_and_skip: common::SAFE_TO_NOTAR_MIN_NOTARIZE_AND_SKIP,
        safe_to_skip_threshold: common::SAFE_TO_SKIP_THRESHOLD,
    }
}

/// Byte trên dây của một phiếu: `VersionedWireConsensusMessage` tuần tự hóa bằng wincode
/// (cùng lệnh với VotingService, agave:votor/src/voting_service.rs).
pub fn day_phieu(p: &VoteMessage, shred_version: u16) -> Vec<u8> {
    wincode::serialize(&VersionedWireConsensusMessage::new_from_vote(p.clone(), shred_version)).unwrap()
}

pub fn day_chung_chi(c: &Certificate, shred_version: u16) -> Vec<u8> {
    wincode::serialize(&VersionedWireConsensusMessage::new_from_cert(c.clone(), shred_version)).unwrap()
}

/// Khóa BLS theo rank (ở cụm của chương rank i là nút i vì cổ phần giảm dần).
pub fn khoa_bls_theo_rank(cum: &Cum, bank: &Bank) -> Vec<BLSKeypair> {
    let mut v: Vec<(u16, BLSKeypair)> =
        (0..cum.so_nut()).map(|i| (cum.rank(bank, i), cum.khoa_bls(i).clone())).collect();
    v.sort_by_key(|x| x.0);
    v.into_iter().map(|x| x.1).collect()
}

/// Chứng chỉ chưa kiểm, chữ ký gộp BLS thật của các rank cho trước, không xét ngưỡng
/// (`test_create_base2_unverified_certificate`, agave:bls-cert-verify/src/cert_verify.rs:321).
pub fn cc_base2(cum: &Cum, bank: &Bank, loai: CertificateType, rank: &[usize]) -> UnverifiedCertificate {
    test_create_base2_unverified_certificate(&khoa_bls_theo_rank(cum, bank), cum.shred_version, loai, rank)
}

/// Chứng chỉ base3 (Skip hoặc NotarizeFallback): `chinh` ký phiếu chính, `du_phong` ký phiếu dự phòng.
pub fn cc_base3(
    cum: &Cum,
    bank: &Bank,
    loai: CertificateType,
    chinh: &[usize],
    du_phong: &[usize],
) -> UnverifiedCertificate {
    test_create_base3_unverified_certificate(&khoa_bls_theo_rank(cum, bank), cum.shred_version, loai, chinh, du_phong)
}

pub fn bo_kiem(c: &UnverifiedCertificate) -> Certificate {
    Certificate { cert_type: c.cert_type, signature: c.signature, bitmap: c.bitmap.clone() }
}

pub fn chua_kiem(c: &Certificate, shred_version: u16) -> UnverifiedCertificate {
    UnverifiedCertificate { cert_type: c.cert_type, signature: c.signature, bitmap: c.bitmap.clone(), shred_version }
}

/// Kiểm chứng chỉ bằng `agave_bls_cert_verify::cert_verify::verify_certificate` với bảng rank của Bank.
pub fn kiem(bank: &Bank, c: UnverifiedCertificate) -> Result<Certificate, LoiKiem> {
    let bang = Cum::bang_rank(bank, c.cert_type.slot());
    cert_verify::verify_certificate(c, bang.len(), bang.total_stake(), Cum::tra_rank(bank), None)
}

/// Mô tả ngắn kết quả kiểm.
pub fn ten_kq_kiem(r: &Result<Certificate, LoiKiem>) -> String {
    match r {
        Ok(_) => "Ok".to_string(),
        Err(LoiKiem::NotEnoughStake { aggregate_stake, cert_fraction, required_fraction }) => {
            format!("Err(NotEnoughStake {{ aggregate_stake: {aggregate_stake}, {cert_fraction} < {required_fraction} }})")
        }
        Err(e) => format!("Err({e:?})"),
    }
}
