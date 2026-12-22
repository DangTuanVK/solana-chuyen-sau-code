//! Các tệp nguồn của agave-votor (Agave v4.5.0) biên dịch nguyên vẹn qua `#[path]`, kèm các module
//! `#[cfg(test)]` của chúng. Tệp này thay cho `agave:votor/src/lib.rs`: cùng danh sách module và
//! cùng module trợ giúp `tests` (hai hàm chép từ `agave:votor/src/lib.rs:26–52`, là phần duy nhất
//! viết lại, vì các kiểm thử gọi `crate::tests::...`).
#![cfg(test)]
#[macro_use]
extern crate log;

#[path = "../../../../../code-solana/agave/votor/src"]
mod agave {
    pub mod aggregate_accumulator;
    pub mod commitment;
    pub mod common;
    pub mod consensus_metrics;
    pub mod consensus_pool;
    pub(crate) mod consensus_pool_service;
    pub mod event;
    pub(crate) mod event_handler;
    pub mod peer_list_updater;
    pub mod root_utils;
    pub mod slot_clock;
    pub(crate) mod timer_manager;
    pub mod vote_history;
    pub mod vote_history_storage;
    pub mod voting_service;
    pub mod voting_utils;
    pub mod votor;
}
use agave::*;

mod tests {
    use {
        agave_bls_sigverify::sig_verified_messages::VoteAggregate,
        agave_votor_messages::consensus_message::VoteMessage,
        solana_gossip::{cluster_info::ClusterInfo, contact_info::ContactInfo},
        solana_keypair::Keypair,
        solana_net_utils::SocketAddrSpace,
        solana_runtime::bank::Bank,
        solana_signer::Signer,
        std::sync::Arc,
    };

    pub(crate) fn new_vote_aggregate(bank: &Bank, msg: VoteMessage) -> VoteAggregate {
        let rank_map = bank.epoch_stakes_from_slot(msg.vote.slot()).unwrap().bls_pubkey_to_rank_map();
        let max_validators = rank_map.len();
        VoteAggregate::new_from_verified_vote(max_validators, msg)
    }

    pub(crate) fn get_cluster_info(keypair: Keypair) -> Arc<ClusterInfo> {
        Arc::new(ClusterInfo::new(
            ContactInfo::new_localhost(&keypair.pubkey(), 0),
            Arc::new(keypair),
            SocketAddrSpace::Unspecified,
        ))
    }
}
