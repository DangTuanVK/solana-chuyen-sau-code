//! Ví dụ của chương 11, sách "Solana chuyên sâu": AccountsDB, băm trạng thái và bản chụp trên mã
//! Agave v4.5.0 (commit 889c59a6).
//!
//! Crate này biên dịch thẳng các tệp nguồn của hai crate solana-accounts-db và solana-runtime:
//! mỗi tệp và thư mục trong `code-solana/agave/accounts-db/src/` và `.../runtime/src/` (trừ
//! `lib.rs`) có một liên kết tượng trưng cùng tên trong `src/` (tạo bằng `lien_ket.sh`; không
//! chép, không sửa). Hai danh sách module dưới đây là nguyên văn hai tệp `lib.rs` của Agave. Nhờ
//! nằm cùng crate, module của sách (`sach`) gọi được hàm riêng và hàm `pub(crate)`:
//! `AccountsDb::select_candidates_by_total_usage`, `AccountsDb::alive_bytes_after_shrink`,
//! `Bank::get_fields_to_serialize`, trường `Bank::accounts_lt_hash`, `fields_from_streams`...
//!
//! Lưu ý: các module runtime trong crate này (`bank`, `snapshot_utils`...) dùng crate
//! `solana_accounts_db` thật; các module accounts-db trong crate này (`accounts_db`,
//! `append_vec`...) là một bản biên dịch thứ hai của cùng mã nguồn, kiểu của hai bản không trộn
//! được với nhau.
#![allow(clippy::arithmetic_side_effects)]

/// Mã của sách (lối vào dùng chung cho ví dụ và kiểm thử).
pub mod sach;

// ---- phần lặp lại agave:accounts-db/src/lib.rs (từ dòng 4) ----
pub mod account_info;
pub mod account_locks;
pub mod account_storage;
pub mod account_storage_entry;
pub mod account_storage_reader;
pub mod accounts;
mod accounts_cache;
pub mod accounts_db;
pub mod accounts_file;
pub mod accounts_hash;
pub mod accounts_index;
pub mod accounts_scan;
pub mod accounts_update_notifier_interface;
mod active_stats;
pub mod ancestors;
mod ancient_append_vecs;
#[cfg(feature = "dev-context-only-utils")]
pub mod append_vec;
#[cfg(not(feature = "dev-context-only-utils"))]
mod append_vec;
pub mod bank_id;
pub mod blockhash_queue;
pub mod contains;
pub mod is_loadable;
mod is_zero_lamport;
mod obsolete_accounts;
pub mod partitioned_rewards;
pub mod pubkey_bins;
#[cfg(feature = "dev-context-only-utils")]
pub mod read_only_accounts_cache;
#[cfg(not(feature = "dev-context-only-utils"))]
mod read_only_accounts_cache;
mod split_file;
pub mod stake_rewards;
pub mod storable_accounts;
pub mod utils;
pub mod waitable_condvar;

pub use {
    // These two append vec functions are temporarily required by
    // the runtime crate for serialization/deserialization of
    // ObsoleteAccounts, since its impl uses append vec file offsets.
    append_vec::{
        file_offset_from_logical as append_vec_file_offset_from_logical,
        logical_offset_from_file as append_vec_logical_offset_from_file,
    },
    obsolete_accounts::{ObsoleteAccountItem, ObsoleteAccounts},
};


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
