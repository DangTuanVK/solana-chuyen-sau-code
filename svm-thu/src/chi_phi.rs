//! Chi phí theo mô hình chi phí (cost model) và ưu tiên của bộ lập lịch, cho chương 4.
//!
//! `solana-cost-model` (agave/cost-model) được gọi thẳng. Ba đoạn dưới đây viết lại vì hàm
//! gốc nằm trong crate lớn (`solana-core`, `solana-runtime`); mỗi đoạn ghi nguồn tệp:dòng.
use {
    crate::{GiaoDichDaDung, LAMPORTS_PER_SIGNATURE, MoiTruong},
    agave_feature_set as feature_set,
    solana_cost_model::{
        cost_model::CostModel, cost_tracker::CostTrackerLimits, transaction_cost::TransactionCost,
    },
    solana_fee::{FeeFeatures, calculate_fee_details},
    solana_runtime_transaction::transaction_meta::TransactionMeta as _,
    solana_transaction_error::TransactionError,
};

/// `SLOT_PARAMS_200MS.cost_tracker_limits` (agave/runtime/src/slot_params.rs:175): giới hạn
/// CU của một tài khoản ghi, của cả khối, và số byte cấp phát mới mỗi khối, cho slot 200 ms.
pub const GIOI_HAN_GOC_200MS: (u64, u64, u64) = (12_000_000, 30_000_000, 50_000_000);
/// Phần phí cơ bản bị đốt, `solana_fee_calculator::DEFAULT_BURN_PERCENT`
/// (agave/runtime/src/bank/fee_distribution.rs:129–136).
pub const PHAN_TRAM_DOT: u64 = 50;
/// `MULTIPLIER` của agave/core/src/transaction_priority.rs:58.
pub const HE_SO_UU_TIEN: u64 = 1_000_000;

/// Chép `SlotParams::cost_limits` (agave/runtime/src/slot_params.rs:94–119): hai giới hạn CU
/// nhân 100/60 khi cổng `raise_block_limits_to_100m` bật; giới hạn cấp phát giữ nguyên.
pub fn gioi_han_chi_phi(goc: (u64, u64, u64), raise_block_limits_to_100m: bool) -> CostTrackerLimits {
    let (tai_khoan, khoi) = if raise_block_limits_to_100m {
        (
            goc.0.saturating_mul(100).saturating_div(60),
            goc.1.saturating_mul(100).saturating_div(60),
        )
    } else {
        (goc.0, goc.1)
    };
    CostTrackerLimits::new(tai_khoan, khoi, goc.2)
}

impl MoiTruong {
    /// Giới hạn của `CostTracker` theo tập cổng của môi trường, như
    /// `Bank::apply_cost_tracker_limits_for_active_features` (agave/runtime/src/bank.rs:5139–5146).
    /// Chỉ hỗ trợ tập cổng đã bật `reduce_slot_time_to_200ms` (mạng chính).
    pub fn gioi_han_chi_phi(&self) -> CostTrackerLimits {
        assert!(
            self.cong.is_active(&feature_set::reduce_slot_time_to_200ms::id()),
            "chỉ có bảng tham số của slot 200 ms"
        );
        gioi_han_chi_phi(GIOI_HAN_GOC_200MS, self.cong.snapshot().raise_block_limits_to_100m)
    }

    /// Chi phí theo ngân sách khai báo: `CostModel::calculate_cost`.
    pub fn chi_phi(&self, gd: &GiaoDichDaDung) -> TransactionCost {
        CostModel::calculate_cost(gd, &self.cong)
    }

    /// Chi phí mà worker dự trữ trước khi thực thi, chép từ
    /// `QosService::compute_transaction_costs` (agave/core/src/banking_stage/qos_service.rs:67–75):
    /// `calculate_cost`, sau đó nâng chi phí nạp dữ liệu lên ít nhất một trang.
    pub fn chi_phi_du_tru(&self, gd: &GiaoDichDaDung) -> TransactionCost {
        let mut chi_phi = CostModel::calculate_cost(gd, &self.cong);
        chi_phi.loaded_accounts_data_size_cost = chi_phi
            .loaded_accounts_data_size_cost
            .max(CostModel::calculate_pages_cost(1));
        chi_phi
    }

    /// Chi phí sau thực thi: `CostModel::calculate_cost_for_executed_transaction` với CU đã
    /// dùng và số byte tài khoản đã nạp (hàm mà đường phát lại gọi,
    /// agave/runtime/src/transaction_execution.rs:217–222).
    pub fn chi_phi_sau_thuc_thi(&self, gd: &GiaoDichDaDung, cu: u64, byte_nap: u32) -> TransactionCost {
        CostModel::calculate_cost_for_executed_transaction(gd, cu, byte_nap, &self.cong)
    }

    /// (ưu tiên, chi phí, phần thưởng của lãnh đạo), chép từ `calculate_priority_and_cost`
    /// (agave/core/src/transaction_priority.rs:31–65) và
    /// `Bank::calculate_reward_and_burn_fee_details`
    /// (agave/runtime/src/bank/fee_distribution.rs:118–127).
    pub fn uu_tien_va_chi_phi(&self, gd: &GiaoDichDaDung) -> Result<(u64, u64, u64), TransactionError> {
        let cau_hinh = gd.transaction_configuration(&self.cong)?;
        let chi_phi = CostModel::calculate_cost_for_executed_transaction(
            gd,
            u64::from(cau_hinh.compute_unit_limit),
            cau_hinh.loaded_accounts_data_size_limit,
            &self.cong,
        )
        .sum();
        let phi = calculate_fee_details(
            gd,
            LAMPORTS_PER_SIGNATURE,
            cau_hinh.priority_fee_lamports,
            FeeFeatures {},
        );
        let dot = phi.transaction_fee() * PHAN_TRAM_DOT / 100;
        let thuong = phi
            .prioritization_fee()
            .saturating_add(phi.transaction_fee().saturating_sub(dot));
        Ok((
            thuong
                .saturating_mul(HE_SO_UU_TIEN)
                .saturating_div(chi_phi.saturating_add(1)),
            chi_phi,
            thuong,
        ))
    }
}
