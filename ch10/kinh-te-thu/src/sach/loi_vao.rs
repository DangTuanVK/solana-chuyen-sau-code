//! Lối vào công khai tới các hàm `pub(crate)` của solana-runtime, để ví dụ (examples/) và kiểm thử
//! (tests/), vốn là crate riêng, gọi được. Mỗi hàm chỉ chuyển tham số, không tính toán gì thêm.
use {
    crate::{
        alpenglow_epoch_type::{AlpenglowEpochType, RewardEpochDelegatedStakes},
        bank::Bank,
        inflation_rewards::{
            self,
            points::{CalculationEnvironment, DelegatedVoteState, InflationPointCalculationEvent, PointValue},
        },
    },
    solana_account::AccountSharedData,
    solana_clock::Epoch,
    solana_pubkey::Pubkey,
    solana_stake_history::StakeHistory,
    solana_stake_interface::state::Stake,
    std::collections::HashMap,
};

/// `Bank::calculate_epoch_inflation_rewards` (agave:runtime/src/bank.rs:3187).
pub fn ngan_sach_epoch(bank: &Bank, cung: u64, epoch: Epoch) -> u64 {
    bank.calculate_epoch_inflation_rewards(cung, epoch)
}

/// `Bank::store_account_and_update_capitalization` (bank.rs:5088).
pub fn luu_tai_khoan(bank: &Bank, dia_chi: &Pubkey, tai_khoan: &AccountSharedData) {
    bank.store_account_and_update_capitalization(dia_chi, tai_khoan)
}

/// `Bank::vat_to_burn_per_epoch` (bank.rs:2989).
pub fn vat_moi_epoch(bank: &Bank) -> u64 {
    bank.vat_to_burn_per_epoch()
}

/// `commission_split_preserve_lamports` (agave:runtime/src/inflation_rewards/mod.rs:399): trả
/// (phần của tài khoản vote, phần của người ủy quyền, có chia hay không).
pub fn chia_hoa_hong_giu_lamport(hoa_hong_bps: u16, thuong: u64) -> (u64, u64, bool) {
    inflation_rewards::commission_split_preserve_lamports(hoa_hong_bps, thuong)
}

/// `commission_split` (inflation_rewards/mod.rs:365), bản của các epoch TowerBFT.
pub fn chia_hoa_hong_tower(hoa_hong_bps: u16, thuong: u64) -> (u64, u64, bool) {
    inflation_rewards::commission_split(hoa_hong_bps, thuong)
}

/// Kết quả của `redeem_rewards` kèm các sự kiện mà hàm báo qua bộ dò.
pub struct KetQuaDoiThuong {
    /// `Ok((phần người ủy quyền, phần tài khoản vote, credits_observed mới, delegation.stake mới))`.
    pub ket_qua: Result<(u64, u64, u64, u64), String>,
    pub su_kien: Vec<String>,
}

/// `redeem_rewards` (inflation_rewards/mod.rs:37) cho một epoch Alpenglow: `Stake` ủy quyền cho
/// tài khoản vote có mục `epoch_credits` cuối là `(epoch, cuối, đầu)` (đơn vị lamport) và tổng cổ
/// phần ủy quyền `tong_co_phan_vote` trong epoch được thưởng. Hàm này gọi
/// `calculate_stake_points_and_credits` → `calculate_alpenglow_points` → `calc_earned_credits`
/// (points.rs:146) và `commission_split_preserve_lamports`.
pub fn doi_thuong_alpenglow(
    stake: Stake,
    hoa_hong_bps: u16,
    epoch_credits: Vec<(Epoch, u64, u64)>,
    epoch_duoc_thuong: Epoch,
    tong_co_phan_vote: u64,
    lich_su: &StakeHistory,
    so_du: u64,
    so_du_toi_thieu: u64,
) -> KetQuaDoiThuong {
    let su_kien = std::cell::RefCell::new(Vec::new());
    let do_ = |sk: &InflationPointCalculationEvent| su_kien.borrow_mut().push(format!("{sk:?}"));
    let uy_quyen = RewardEpochDelegatedStakes {
        epoch: epoch_duoc_thuong,
        delegated_stakes: HashMap::from([(stake.delegation.voter_pubkey, tong_co_phan_vote)]),
    };
    let loai = AlpenglowEpochType::Alpenglow { migration_epoch: 0, reward_epoch_delegated_stakes: &uy_quyen };
    // Dưới Alpenglow `point_value` chỉ dùng để kiểm `rewards != 0` (lạm phát đang bật).
    let gia_diem = PointValue { rewards: 1, points: 0 };
    let credits = epoch_credits.last().map(|c| c.1).unwrap_or(0);
    let ket_qua = inflation_rewards::redeem_rewards(
        stake,
        hoa_hong_bps,
        DelegatedVoteState { credits, epoch_credits_iter: Box::new(epoch_credits.into_iter()) },
        CalculationEnvironment {
            rewarded_epoch: epoch_duoc_thuong,
            point_value: &gia_diem,
            stake_history: lich_su,
            new_rate_activation_epoch: Some(0),
            adjust_delegations_for_rent: false,
        },
        Some(do_),
        &loai,
        so_du,
        so_du_toi_thieu,
    )
    .map(|(nguoi_uy_quyen, vote, s)| (nguoi_uy_quyen, vote, s.credits_observed, s.delegation.stake))
    .map_err(|e| format!("{e:?}"));
    KetQuaDoiThuong { ket_qua, su_kien: su_kien.into_inner() }
}

/// Sysvar `EpochRewards` của `bank` (đọc từ tài khoản, `sysvar_account::from_account`).
pub fn doc_epoch_rewards(bank: &Bank) -> Option<solana_epoch_rewards::EpochRewards> {
    crate::sysvar_account::from_account(&bank.get_account(&solana_sdk_ids::sysvar::epoch_rewards::id())?)
}

/// Sysvar `StakeHistory` của `bank`.
pub fn doc_stake_history(bank: &Bank) -> Option<StakeHistory> {
    crate::sysvar_account::from_account(&bank.get_account(&solana_sdk_ids::sysvar::stake_history::id())?)
}

/// Tổng cổ phần ủy quyền của từng tài khoản vote trong epoch được thưởng, đọc từ tài khoản
/// `["reward_epoch_delegated_stakes"]` (`RewardEpochDelegatedStakes::get`,
/// agave:runtime/src/alpenglow_epoch_type.rs:115): (epoch, bảng địa chỉ vote → lamport).
pub fn doc_co_phan_epoch_thuong(bank: &Bank) -> Option<(Epoch, HashMap<Pubkey, u64>)> {
    RewardEpochDelegatedStakes::get(bank).map(|r| (r.epoch, r.delegated_stakes))
}

/// `Bank::calculate_reward_and_burn_fee_details` (agave:runtime/src/bank/fee_distribution.rs:118)
/// trên tổng phí cơ bản và tổng phí ưu tiên của một khối: trả (phần gửi cho người nhận, phần đốt).
pub fn chia_phi(bank: &Bank, phi_co_ban: u64, phi_uu_tien: u64) -> (u64, u64) {
    let ct = crate::bank::CollectorFeeDetails::from(solana_fee_structure::FeeDetails::new(phi_co_ban, phi_uu_tien));
    let kq = bank.calculate_reward_and_burn_fee_details(&ct);
    // Trường `burn` của `FeeDistribution` là trường riêng: phần đốt bằng tổng trừ phần gửi.
    (kq.get_deposit(), ct.total_transaction_fee() - kq.get_deposit())
}

/// Tham số theo độ dài slot (agave:runtime/src/slot_params.rs:123–181): (ns mỗi slot, số slot mỗi
/// năm, số tài khoản stake nhận thưởng mỗi khối, VAT mỗi epoch) của năm chế độ 400 → 200 ms.
pub fn tham_so_slot() -> Vec<(u128, f64, u64, u64)> {
    use crate::slot_params::*;
    [LEGACY_SLOT_PARAMS, SLOT_PARAMS_350MS, SLOT_PARAMS_300MS, SLOT_PARAMS_250MS, SLOT_PARAMS_200MS]
        .iter()
        .map(|p| (p.ns_per_slot(), p.slots_per_year(), p.partitioned_epoch_rewards_stake_account_stores_per_block(), p.vat_to_burn_per_epoch()))
        .collect()
}
