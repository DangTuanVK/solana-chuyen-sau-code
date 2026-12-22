//! Luật phiếu mâu thuẫn của bls-sigverify. Module `vote_pool` của crate agave-bls-sigverify là
//! riêng (`mod vote_pool;`, agave:bls-sigverify/src/lib.rs:17), nên tệp nguồn được đưa thẳng vào
//! đây bằng `include!` (không chép, không sửa) và gọi qua `VotePool::try_add_vote`.
mod goc {
    include!("../../../../code-solana/agave/bls-sigverify/src/vote_pool.rs");

    /// Số phiếu notar-fallback tối đa mỗi nút mỗi slot ở tầng bls-sigverify.
    pub const SO_NOTAR_FALLBACK_TOI_DA: usize = MAX_NOTAR_FALLBACK_ENTRIES;

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub enum KetQua {
        Nhan,
        TrungLap,
        MauThuan,
    }

    #[derive(Default)]
    pub struct BoLoc(VotePool);

    impl BoLoc {
        /// Thử thêm phiếu của nút có rank `rank` (trong `n` nút) vào bộ lọc thật.
        pub fn them(&mut self, vote: Vote, rank: u16, n: usize) -> KetQua {
            let msg = UnverifiedVoteMessage {
                vote,
                signature: solana_bls_signatures::Signature([0; solana_bls_signatures::BLS_SIGNATURE_AFFINE_SIZE]),
                shred_version: 0,
            };
            match self.0.try_add_vote(&msg, rank, n) {
                Ok(()) => KetQua::Nhan,
                Err(VotePoolError::Duplicate) => KetQua::TrungLap,
                Err(VotePoolError::Invalid) => KetQua::MauThuan,
            }
        }

        pub fn tia(&mut self, goc: u64) {
            self.0.prune(goc)
        }

        pub fn so_slot(&self) -> usize {
            self.0.entries.len()
        }
    }
}
pub use goc::{BoLoc, KetQua, SO_NOTAR_FALLBACK_TOI_DA};
