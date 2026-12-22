//! Cụm năm trình xác thực A–E của chương (cổ phần 30/25/20/15/10), khóa tất định, cấu hình
//! genesis và các khối p, b, b' dưới dạng `Bank` đã đóng băng.
use {
    crate::{CO_PHAN, DON_VI, SLOT_CHA, SLOT_DAU, khoi_b, khoi_b_phay, khoi_p},
    agave_votor_messages::{
        consensus_message::{Block, VoteMessage},
        stake::NonZeroStake,
        vote::Vote,
        wire::get_vote_payload_to_sign,
    },
    solana_bls_signatures::{
        keypair::Keypair as BLSKeypair,
        pubkey::{PopVerified, PubkeyAffine},
        signature::SignatureAffine,
    },
    solana_genesis_config::GenesisConfig,
    solana_keypair::Keypair,
    solana_leader_schedule::SlotLeader,
    solana_pubkey::Pubkey,
    solana_runtime::{
        bank::Bank,
        bank_forks::BankForks,
        epoch_stakes::BLSPubkeyToRankMap,
        genesis_utils::{GenesisConfigInfo, ValidatorVoteKeypairs, create_genesis_config_with_vote_accounts},
    },
    solana_signer::Signer,
    std::sync::{Arc, RwLock},
};

/// Thời lượng slot của cụm mô phỏng (ms), bằng mạng chính sau cổng reduce_slot_time_to_200ms.
pub const MS_MOI_SLOT: u64 = 200;

/// Khóa ed25519 tất định: 32 byte hạt giống đều bằng `b`.
pub fn khoa(b: u8) -> Keypair {
    Keypair::new_from_array([b; 32])
}

/// Bộ khóa của nút thứ `i`: danh tính (hạt giống 0x10 + i), tài khoản phiếu (0x30 + i), tài
/// khoản cổ phần (0x50 + i). Khóa BLS dẫn xuất từ khóa tài khoản phiếu với hạt giống
/// "alpenglow" (`ValidatorVoteKeypairs::new`, agave:runtime/src/genesis_utils.rs:106).
pub fn bo_khoa(i: usize) -> ValidatorVoteKeypairs {
    let i = i as u8;
    ValidatorVoteKeypairs::new(khoa(0x10 + i), khoa(0x30 + i), khoa(0x50 + i))
}

/// Cụm: khóa của từng nút và cấu hình genesis dùng chung.
pub struct Cum {
    pub khoa: Vec<ValidatorVoteKeypairs>,
    pub genesis: GenesisConfig,
    pub shred_version: u16,
}

impl Cum {
    /// Cụm A–E của chương.
    pub fn chuong() -> Self {
        Self::moi(&CO_PHAN.map(|c| c * DON_VI))
    }

    /// Cụm với cổ phần (lamport) cho trước; nút i có bộ khóa `bo_khoa(i)`.
    pub fn moi(co_phan: &[u64]) -> Self {
        let khoa: Vec<ValidatorVoteKeypairs> = (0..co_phan.len()).map(bo_khoa).collect();
        let GenesisConfigInfo { mut genesis_config, .. } =
            create_genesis_config_with_vote_accounts(1_000_000_000_000, &khoa.iter().collect::<Vec<_>>(), co_phan.to_vec());
        // Slot 200 ms như mạng chính: Bank lấy thời lượng slot gốc từ genesis
        // (target_tick_duration x ticks_per_slot, agave:runtime/src/bank.rs:2910); cấu hình kiểm
        // thử mặc định cho 300 ms.
        genesis_config.poh_config.target_tick_duration =
            std::time::Duration::from_nanos(MS_MOI_SLOT * 1_000_000 / genesis_config.ticks_per_slot);
        Self { khoa, genesis: genesis_config, shred_version: 0 }
    }

    pub fn so_nut(&self) -> usize {
        self.khoa.len()
    }

    /// Bank gốc (slot 0) dựng từ genesis; mỗi nút mô phỏng có một bản riêng.
    pub fn bank_goc(&self) -> Bank {
        Bank::new_for_tests(&self.genesis)
    }

    pub fn bank_forks(&self) -> Arc<RwLock<BankForks>> {
        BankForks::new_rw_arc(self.bank_goc())
    }

    /// Bảng rank của epoch chứa `slot`, đọc từ Bank gốc.
    pub fn bang_rank(bank: &Bank, slot: u64) -> Arc<BLSPubkeyToRankMap> {
        bank.epoch_stakes_from_slot(slot).expect("co epoch stakes").bls_pubkey_to_rank_map().clone()
    }

    /// Rank của nút `i` (theo khóa tài khoản phiếu).
    pub fn rank(&self, bank: &Bank, i: usize) -> u16 {
        *Self::bang_rank(bank, 0).get_rank_for_vote_pubkey(&self.khoa[i].vote_keypair.pubkey()).expect("co rank")
    }

    pub fn khoa_bls(&self, i: usize) -> &BLSKeypair {
        &self.khoa[i].bls_keypair
    }

    /// Hàm tra rank → (cổ phần, khóa BLS) dùng cho `agave_bls_cert_verify::verify_certificate`.
    pub fn tra_rank(bank: &Bank) -> impl FnMut(usize) -> Option<(NonZeroStake, PopVerified<PubkeyAffine>)> {
        let bang = Self::bang_rank(bank, 0);
        move |r| bang.get_pubkey_stake_entry(r).map(|e| (e.stake, e.bls_pubkey))
    }

    /// Nút `i` ký phiếu `vote` bằng khóa BLS thật trên `VotePayloadToSign` (cùng các bước với
    /// `generate_vote_tx`, agave:votor/src/voting_utils.rs:226–233).
    pub fn ky(&self, bank: &Bank, i: usize, vote: Vote) -> VoteMessage {
        let rank = self.rank(bank, i);
        let stake = Self::bang_rank(bank, vote.slot()).get_pubkey_stake_entry(rank as usize).unwrap().stake;
        let payload = get_vote_payload_to_sign(vote, self.shred_version);
        VoteMessage { vote, signature: SignatureAffine::from(self.khoa_bls(i).sign(&payload)), rank, stake }
    }
}

/// Người dẫn khối tất định cho các Bank của ví dụ (không ảnh hưởng tới Votor).
pub fn nguoi_dan() -> SlotLeader {
    SlotLeader { id: Pubkey::new_from_array([0xd1; 32]), vote_address: Pubkey::new_from_array([0xd2; 32]) }
}

/// Thêm Bank đã đóng băng ở `khoi.slot` với cha là Bank ở `slot_cha`, gán mã khối `khoi.block_id`.
pub fn them_khoi(bank_forks: &RwLock<BankForks>, slot_cha: u64, khoi: Block) -> Arc<Bank> {
    let cha = bank_forks.read().unwrap().get(slot_cha).expect("co Bank cha");
    let bank = Bank::new_from_parent(cha, nguoi_dan(), khoi.slot);
    bank.set_block_id(Some(khoi.block_id));
    bank.freeze();
    let mut w = bank_forks.write().unwrap();
    w.insert(bank);
    w.get(khoi.slot).unwrap()
}

/// Thêm khối p (slot 7, cha là gốc) vào `bank_forks`.
pub fn them_p(bank_forks: &RwLock<BankForks>) -> Arc<Bank> {
    them_khoi(bank_forks, 0, khoi_p())
}

/// Thêm khối b hoặc b' (slot 8, cha p).
pub fn them_b(bank_forks: &RwLock<BankForks>, phay: bool) -> Arc<Bank> {
    debug_assert_eq!(khoi_b().slot, SLOT_DAU);
    them_khoi(bank_forks, SLOT_CHA, if phay { khoi_b_phay() } else { khoi_b() })
}
