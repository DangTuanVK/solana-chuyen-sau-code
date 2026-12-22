//! Lối vào dùng chung để trả thưởng bỏ phiếu mỗi slot và đọc trạng thái thưởng của một Bank.
use {
    super::Cum,
    crate::{
        bank::Bank,
        block_component_processor::{
            BlockComponentProcessor, vote_reward::epoch_inflation_account_state::EpochInflationAccountState,
        },
        validated_reward_certificate::ValidatedRewardCert,
    },
    agave_votor_messages::{
        consensus_message::{Block, BlockId},
        reward_certificate::{NotarRewardCertificate, SkipRewardCertificate},
        vote::Vote,
        wire::get_vote_payload_to_sign,
    },
    bitvec::prelude::*,
    solana_account::ReadableAccount,
    solana_bls_signatures::{
        Signature as BLSSignature, SignatureCompressed as BLSSignatureCompressed, SignatureProjective,
        signature::SignatureAffine,
    },
    solana_clock::{Epoch, Slot},
    solana_hash::Hash,
    solana_pubkey::Pubkey,
    solana_signer_store::encode_base2,
    solana_vote_interface::state::VoteStateVersions,
};

/// `shred_version` của cụm ví dụ.
pub const SHRED_VERSION: u16 = 0;

/// Mã khối tất định của slot `s` (SHA-256 của nhãn "ch10 khoi <s>").
pub fn ma_khoi(s: Slot) -> BlockId {
    let h: Hash = solana_sha256_hasher::hash(format!("ch10 khoi {s}").as_bytes());
    wincode::deserialize(h.as_ref()).expect("BlockId la 32 byte")
}

/// Rank của nút `i` trong bảng rank của epoch chứa `slot`.
pub fn rank(cum: &Cum, bank: &Bank, slot: Slot, i: usize) -> Option<u16> {
    bank.epoch_stakes_from_slot(slot)?.bls_pubkey_to_rank_map().get_rank_for_vote_pubkey(&cum.vote(i)).copied()
}

/// Gộp chữ ký BLS thật của các nút `ds` trên phiếu `vote` thành (chữ ký nén, bitmap theo rank),
/// như phía lãnh đạo dựng chứng chỉ thưởng.
fn gop(cum: &Cum, bank: &Bank, slot: Slot, vote: Vote, ds: &[usize]) -> Option<(BLSSignatureCompressed, Vec<u8>)> {
    if ds.is_empty() {
        return None;
    }
    let payload = get_vote_payload_to_sign(vote, SHRED_VERSION);
    let ranks: Vec<usize> = ds.iter().map(|&i| rank(cum, bank, slot, i).expect("nut co rank") as usize).collect();
    let mut bit = BitVec::<u8, Lsb0>::repeat(false, ranks.iter().max().unwrap() + 1);
    let mut tong = SignatureProjective::identity();
    for (&i, &r) in ds.iter().zip(&ranks) {
        let ck: SignatureAffine = cum.khoa[i].bls_keypair.sign(&payload).into();
        tong.aggregate_with(std::iter::once(&ck)).unwrap();
        bit.set(r, true);
    }
    Some((BLSSignature::from(tong).try_into().unwrap(), encode_base2(&bit).unwrap()))
}

/// Hai chứng chỉ thưởng của `slot_thuong`: các nút `notar` ký Notarize(khối của slot đó), các
/// nút `skip` ký Skip.
pub fn chung_chi_thuong(
    cum: &Cum,
    bank: &Bank,
    slot_thuong: Slot,
    notar: &[usize],
    skip: &[usize],
) -> (Option<SkipRewardCertificate>, Option<NotarRewardCertificate>) {
    let block_id = ma_khoi(slot_thuong);
    let n = gop(cum, bank, slot_thuong, Vote::new_notarization_vote(Block { slot: slot_thuong, block_id }), notar)
        .map(|(ck, bm)| NotarRewardCertificate::try_new(slot_thuong, block_id, ck, bm).unwrap());
    let s = gop(cum, bank, slot_thuong, Vote::new_skip_vote(slot_thuong), skip)
        .map(|(ck, bm)| SkipRewardCertificate::try_new(slot_thuong, ck, bm).unwrap());
    (s, n)
}

/// Trả thưởng bỏ phiếu của slot `bank.slot() - 8` trong `bank` như khi xử lý chân khối:
/// `ValidatedRewardCert::try_new` (kiểm chữ ký BLS gộp, agave:runtime/src/validated_reward_certificate.rs:85)
/// và `BlockComponentProcessor::update_bank_with_footer_fields` (block_component_processor.rs:783), hàm
/// này gọi `calc_vote_rewards_update_vote_states` (vote_reward.rs:428). Trả về số tài khoản vote
/// được ghi lại.
pub fn tra_thuong_slot(cum: &Cum, bank: &Bank, notar: &[usize], skip: &[usize], thoi_gian_ns: i64) -> Result<usize, String> {
    let slot_thuong = bank.slot() - agave_votor_messages::reward_certificate::NUM_SLOTS_FOR_REWARD;
    let (s, n) = chung_chi_thuong(cum, bank, slot_thuong, notar, skip);
    let cc = ValidatedRewardCert::try_new(bank, SHRED_VERSION, &s, &n).map_err(|e| format!("{e}"))?;
    BlockComponentProcessor::update_bank_with_footer_fields(bank, thoi_gian_ns, None, cc, None)
        .map(|tk| tk.vote_accounts_updated)
        .map_err(|e| format!("{e}"))
}

/// `epoch_credits` của một tài khoản vote, đọc từ tài khoản trong `bank`.
pub fn epoch_credits(bank: &Bank, vote: &Pubkey) -> Vec<(Epoch, u64, u64)> {
    let tk = bank.get_account(vote).expect("co tai khoan vote");
    match wincode::deserialize::<VoteStateVersions>(tk.data()).expect("giai ma vote state") {
        VoteStateVersions::V4(tt) => tt.epoch_credits,
        _ => panic!("khong phai VoteStateV4"),
    }
}

/// Số lamport thưởng (credit) mà tài khoản vote ghi nhận trong `epoch`: hiệu hai trường của mục
/// `epoch_credits` tương ứng; 0 nếu không có mục.
pub fn credit_epoch(bank: &Bank, vote: &Pubkey, epoch: Epoch) -> u64 {
    epoch_credits(bank, vote).iter().find(|(e, _, _)| *e == epoch).map(|(_, c, d)| c - d).unwrap_or(0)
}

/// Ngân sách lạm phát I của `epoch` mà Bank đã ghi vào tài khoản `["vote_reward_account"]`
/// (`EpochInflationAccountState::new_from_bank`, vote_reward/epoch_inflation_account_state.rs:96).
pub fn ngan_sach(bank: &Bank, epoch: Epoch) -> Option<u64> {
    EpochInflationAccountState::new_from_bank(bank)?.inflation_rewards_for_epoch(epoch)
}

/// Ghi đè ngân sách I của epoch hiện tại trong tài khoản `["vote_reward_account"]` (dùng cho ví
/// dụ số minh họa của chương). Bố cục wincode: (I, số slot mỗi epoch, epoch) của epoch hiện tại,
/// sau đó 1 byte thẻ `Option` (0 = không có epoch trước).
pub fn dat_ngan_sach(bank: &Bank, ngan_sach: u64) {
    let dc = dia_chi_ngan_sach();
    let mut tk = bank.get_account(&dc).expect("co tai khoan vote_reward_account");
    let mut dl = Vec::new();
    dl.extend_from_slice(&ngan_sach.to_le_bytes());
    dl.extend_from_slice(&bank.epoch_schedule().slots_per_epoch.to_le_bytes());
    dl.extend_from_slice(&bank.epoch().to_le_bytes());
    dl.push(0);
    tk.set_data_from_slice(&dl);
    bank.store_account(&dc, &tk);
}

/// Địa chỉ PDA `["vote_reward_account"]` dưới địa chỉ cổng alpenglow.
pub fn dia_chi_ngan_sach() -> Pubkey {
    Pubkey::find_program_address(&[b"vote_reward_account"], &agave_feature_set::alpenglow::id()).0
}
