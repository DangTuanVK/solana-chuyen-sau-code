//! Ví dụ của chương 10, sách "Solana chuyên sâu": cổ phần, phần thưởng và kinh tế trên mã Agave
//! v4.5.0 (commit 889c59a6).
//!
//! Crate này biên dịch thẳng các tệp nguồn của crate solana-runtime: mỗi tệp và thư mục trong
//! `code-solana/agave/runtime/src/` (trừ `lib.rs`) có một liên kết tượng trưng cùng tên trong
//! `src/` (tạo bằng `lien_ket.sh`; không chép, không sửa). Danh sách module từ dòng
//! "phần lặp lại agave:runtime/src/lib.rs" trở xuống là nguyên văn tệp `lib.rs` của Agave. Nhờ nằm
//! cùng crate, các module của sách (`sach`) gọi được hàm `pub(crate)` của solana-runtime:
//! `Bank::calculate_epoch_inflation_rewards`, `commission_split_preserve_lamports`,
//! `redeem_rewards`, `EpochInflationAccountState::new_from_bank`...
//!
//! Vì sao không dùng `#[path]` như `code/ch9/votor-thu`: mã của solana-runtime có các khai báo
//! `pub(in crate::bank)`, chỉ hợp lệ khi `bank` là module con trực tiếp của gốc crate.
#![allow(clippy::arithmetic_side_effects)]

/// Mã của sách (cụm A–E, hàm in, các lối vào dùng chung cho ví dụ và kiểm thử).
pub mod sach;

// ---- phần lặp lại agave:runtime/src/lib.rs (từ dòng 4) ----
#[cfg(not(feature = "dev-context-only-utils"))]
mod account_saver;
#[cfg(feature = "dev-context-only-utils")]
pub mod account_saver;
pub mod accounts_background_service;
mod alpenglow_epoch_type;
pub mod bank;
pub mod bank_client;
pub mod bank_forks;
pub mod bank_forks_controller;
pub mod bank_utils;
pub mod block_component_processor;
pub mod commitment;
pub mod dependency_tracker;
pub mod epoch_stakes;
pub mod genesis_utils;
pub mod inflation_rewards;
pub mod installed_scheduler_pool;
pub mod leader_schedule_utils;
pub mod loader_utils;
pub mod non_circulating_supply;
pub mod prioritization_fee;
pub mod prioritization_fee_cache;
#[cfg(feature = "dev-context-only-utils")]
pub mod program_cache_utils;
mod read_optimized_dashmap;
pub mod rent_collector;
mod reward_info;
pub mod runtime_config;
pub mod serde_snapshot;
pub mod slot_params;
pub mod snapshot_bank_utils;
pub mod snapshot_controller;
pub mod snapshot_minimizer;
pub mod snapshot_package;
pub mod snapshot_utils;
#[cfg(not(feature = "dev-context-only-utils"))]
mod stake_account;
#[cfg(feature = "dev-context-only-utils")]
pub mod stake_account;
pub mod stake_history;
pub mod stake_utils;
pub mod stake_weighted_timestamp;
pub mod stakes;
pub mod static_ids;
pub mod status_cache;
#[cfg(not(feature = "dev-context-only-utils"))]
mod sysvar_account;
#[cfg(feature = "dev-context-only-utils")]
pub mod sysvar_account;
pub mod test_utils;
pub mod transaction_balances;
pub mod transaction_batch;
pub mod transaction_execution;
pub mod validated_block_finalization;
pub mod validated_reward_certificate;
pub mod vote_sender_types;

#[macro_use]
extern crate solana_metrics;
