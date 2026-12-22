//! Mã dùng chung của các ví dụ chương 10: cụm năm trình xác thực A–E (cổ phần 30/25/20/15/10),
//! tập cổng tính năng của mạng chính, hàm in số.
use {
    crate::{
        bank::Bank,
        bank_forks::BankForks,
        genesis_utils::{ValidatorVoteKeypairs, create_genesis_config_with_leader_ex, create_validator},
    },
    agave_feature_set::{self as fs, FeatureSet},
    solana_account::{Account, WritableAccount, state_traits::StateMutWincode as _},
    solana_cluster_type::ClusterType,
    solana_epoch_schedule::EpochSchedule,
    solana_fee_calculator::FeeRateGovernor,
    solana_genesis_config::GenesisConfig,
    solana_keypair::Keypair,
    solana_leader_schedule::SlotLeader,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_signer::Signer,
    solana_stake_interface::state::StakeStateV2,
    solana_vote_interface::state::{VoteStateV4, VoteStateVersions},
    std::sync::{Arc, RwLock},
};

pub mod loi_vao;
pub mod thuong;

/// Tên năm trình xác thực của ví dụ xuyên suốt và cổ phần tương đối (tổng 100).
pub const TEN: [&str; 9] = ["A", "B", "C", "D", "E", "F", "G", "H", "K"];
pub const CO_PHAN: [u64; 5] = [30, 25, 20, 15, 10];
pub const LAMPORT_MOI_SOL: u64 = 1_000_000_000;
/// Số slot của một epoch trên mạng chính.
pub const SLOT_MOI_EPOCH: u64 = 432_000;
/// Hoa hồng của ví dụ xuyên suốt (điểm cơ bản).
pub const HOA_HONG_BPS: u16 = 750;

/// In số nguyên với dấu chấm ngăn nhóm ba chữ số (quy ước của sách).
pub fn so(n: impl Into<u128>) -> String {
    let s = n.into().to_string();
    let mut kq = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i) % 3 == 0 {
            kq.push('.');
        }
        kq.push(c);
    }
    kq
}

/// Số có dấu.
pub fn so_dau(n: i64) -> String {
    if n < 0 { format!("-{}", so(n.unsigned_abs())) } else { so(n as u64) }
}

/// Lamport viết thành SOL với chín chữ số thập phân (dấu phẩy thập phân).
pub fn sol(lamport: u64) -> String {
    format!("{},{:09}", so(lamport / LAMPORT_MOI_SOL), lamport % LAMPORT_MOI_SOL)
}

/// Khóa ed25519 tất định: 32 byte hạt giống đều bằng `b` (như code/ch9/votor-thu/src/cum.rs).
pub fn khoa(b: u8) -> Keypair {
    Keypair::new_from_array([b; 32])
}

/// Bộ khóa của nút thứ `i`: danh tính (hạt giống 0x10 + i), tài khoản vote (0x30 + i), tài khoản
/// stake (0x50 + i); khóa BLS dẫn xuất từ khóa tài khoản vote
/// (`ValidatorVoteKeypairs::new`, agave:runtime/src/genesis_utils.rs:106). Trùng với chương 9.
pub fn bo_khoa(i: usize) -> ValidatorVoteKeypairs {
    let i = i as u8;
    ValidatorVoteKeypairs::new(khoa(0x10 + i), khoa(0x30 + i), khoa(0x50 + i))
}

/// Cổng tính năng chưa bật trên mạng chính ngày 22/12/2026 (slot 484.308.550), theo
/// phan-tich/cong-tinh-nang.txt: 40 cổng có trong bảng FEATURE_NAMES của Agave v4.5.0.
pub fn cong_chua_bat() -> Vec<Pubkey> {
    vec![
        fs::full_inflation::devnet_and_testnet::id(),
        fs::blake3_syscall_enabled::id(),
        fs::zk_token_sdk_enabled::id(),
        fs::libsecp256k1_fail_on_bad_count::id(),
        fs::stake_raise_minimum_delegation_to_1_sol::id(),
        fs::enable_big_mod_exp_syscall::id(),
        fs::include_loaded_accounts_data_size_in_fee_calculation::id(),
        fs::remaining_compute_units_syscall_enabled::id(),
        fs::enable_loader_v4::id(),
        fs::enable_zk_transfer_with_fee::id(),
        fs::enable_zk_proof_from_account::id(),
        fs::chained_merkle_conflict_duplicate_proofs::id(),
        fs::verify_retransmitter_signature::id(),
        fs::vote_only_retransmitter_signed_fec_sets::id(),
        fs::deprecate_legacy_vote_ixs::id(),
        fs::disable_sbpf_v0_execution::id(),
        fs::reenable_sbpf_v0_execution::id(),
        fs::enable_extend_program_checked::id(),
        fs::raise_cpi_nesting_limit_to_8::id(),
        fs::stricter_shred_validation::id(),
        fs::set_lamports_per_byte_to_1322::id(),
        fs::set_lamports_per_byte_to_696::id(),
        fs::block_revenue_sharing::id(),
        fs::vote_account_initialize_v2::id(),
        fs::set_lamports_per_byte_to_6960::id(),
        fs::alpenglow_fast_leader_handover::id(),
        fs::relax_fee_payer_constraint::id(),
        fs::double_disinflation_rate::id(),
        fs::early_instruction_trace_overflow_detection::id(),
        fs::unbound_loader_v3_instruction_data::id(),
        fs::pass_input_metadata_in_vm_r3_r5::id(),
        fs::secp256r1_syscall_enabled::id(),
        fs::single_program_runtime_environment::id(),
        fs::loader_v3_allow_prefunded_programdata::id(),
        fs::core_bpf_hash_validation::id(),
        fs::loader_v3_remove_extend_program::id(),
        fs::remove_runtime_float_ops::id(),
        fs::replace_ata_with_p_ata::id(),
        fs::increase_tx_v1_account_lock_limit::id(),
        fs::invoke_signed_v2::id(),
    ]
}

/// Tập cổng của mạng chính: mọi cổng mà Agave v4.5.0 định nghĩa, trừ `cong_chua_bat()`. Mọi
/// cổng được coi là bật từ slot 0 (genesis của ví dụ).
pub fn cong_mang_chinh() -> FeatureSet {
    let mut tap = FeatureSet::all_enabled();
    for id in cong_chua_bat() {
        tap.deactivate(&id);
    }
    tap
}

/// Tùy chọn dựng cụm.
#[derive(Clone)]
pub struct TuyChon {
    /// Cổ phần ủy quyền của từng nút (lamport).
    pub co_phan: Vec<u64>,
    /// Tổng cung lúc genesis (lamport); phần chưa nằm trong tài khoản nào được nạp vào tài khoản
    /// mint.
    pub tong_cung: u64,
    /// Số dư của mỗi tài khoản vote (lamport).
    pub so_du_vote: Vec<u64>,
    /// Hoa hồng lạm phát của mọi tài khoản vote (điểm cơ bản).
    pub hoa_hong_bps: u16,
    /// Số slot của một epoch.
    pub slot_moi_epoch: u64,
    /// Phí mỗi chữ ký (lamport); 0 như phần lớn kiểm thử của Agave, 5.000 như mạng chính.
    pub phi_moi_chu_ky: u64,
    /// Chỉ số các nút có tài khoản vote không mang khóa BLS (`bls_pubkey_compressed = None`).
    pub khong_bls: Vec<usize>,
    pub cong: FeatureSet,
}

impl TuyChon {
    /// Cụm A–E với cổ phần 30/25/20/15/10 nhân `don_vi` lamport.
    pub fn chuong(don_vi: u64) -> Self {
        Self {
            co_phan: CO_PHAN.iter().map(|c| c * don_vi).collect(),
            tong_cung: 0,
            so_du_vote: vec![100 * LAMPORT_MOI_SOL; TEN.len()],
            hoa_hong_bps: HOA_HONG_BPS,
            slot_moi_epoch: SLOT_MOI_EPOCH,
            phi_moi_chu_ky: 0,
            khong_bls: vec![],
            cong: cong_mang_chinh(),
        }
    }
}

/// Cụm: khóa của từng nút và cấu hình genesis.
pub struct Cum {
    pub khoa: Vec<ValidatorVoteKeypairs>,
    pub genesis: GenesisConfig,
    pub mint: Keypair,
}

impl Cum {
    /// Dựng genesis: nút 0 qua `create_genesis_config_with_leader_ex`
    /// (agave:runtime/src/genesis_utils.rs:577), các nút còn lại qua `create_validator` (:459).
    /// Mỗi tài khoản stake giữ `cổ phần + rent_exempt_reserve` lamport nên phần ủy quyền đúng bằng
    /// cổ phần đã cho. Sau đó số dư và hoa hồng của tài khoản vote được đặt theo tùy chọn.
    pub fn moi(tc: &TuyChon) -> Self {
        let n = tc.co_phan.len();
        let khoa: Vec<ValidatorVoteKeypairs> = (0..n).map(bo_khoa).collect();
        let mint = khoa_mint();
        let rent = rent_mang_chinh();
        let du_tru = rent.minimum_balance(StakeStateV2::size_of());
        const SO_DU_NUT: u64 = 500 * LAMPORT_MOI_SOL;
        let bls = |k: &ValidatorVoteKeypairs| k.bls_keypair.public.to_bytes_compressed();
        let mut genesis = create_genesis_config_with_leader_ex(
            0,
            &mint.pubkey(),
            &khoa[0].node_keypair.pubkey(),
            &khoa[0].vote_keypair.pubkey(),
            &khoa[0].stake_keypair.pubkey(),
            Some(bls(&khoa[0])),
            tc.co_phan[0] + du_tru,
            SO_DU_NUT,
            FeeRateGovernor::new(tc.phi_moi_chu_ky, 0),
            rent.clone(),
            ClusterType::Development,
            &tc.cong,
            vec![],
        );
        for (k, &cp) in khoa.iter().zip(&tc.co_phan).skip(1) {
            let ds = create_validator(
                &rent,
                k.node_keypair.pubkey(),
                SO_DU_NUT,
                k.vote_keypair.pubkey(),
                100 * LAMPORT_MOI_SOL,
                k.stake_keypair.pubkey(),
                cp + du_tru,
                Some(bls(k)),
            );
            genesis.accounts.extend(ds.into_iter().map(|(p, a)| (p, Account::from(a))));
        }
        // Các chương trình lõi dạng BPF (trong đó có chương trình stake v5.1.0) như trên mạng chính.
        let cong = tc.cong.clone();
        genesis.accounts.extend(
            solana_program_binaries::core_bpf_programs(&rent, |id| cong.is_active(id))
                .into_iter()
                .map(|(p, a)| (p, Account::from(a))),
        );
        genesis.epoch_schedule = EpochSchedule::custom(tc.slot_moi_epoch, tc.slot_moi_epoch, false);
        // Lịch lạm phát của mạng chính: `Inflation::full()` (phần quỹ bằng 0). Trên mạng chính Bank
        // chuyển sang lịch này khi cổng full_inflation bật (agave:runtime/src/bank.rs, hàm
        // apply_feature_activations); genesis kiểm thử mặc định là `Inflation::default()` (5% cho
        // quỹ trong 7 năm đầu) nên được đặt lại ở đây.
        genesis.inflation = solana_inflation::Inflation::full();
        // Slot gốc 400 ms như genesis của mạng chính (mặc định của genesis kiểm thử là 300 ms); các
        // cổng reduce_slot_time_to_* bật từ slot 0 nên từ epoch 1 slot dài 200 ms.
        genesis.poh_config.target_tick_duration =
            std::time::Duration::from_nanos(400_000_000 / genesis.ticks_per_slot);
        // Thời điểm tạo genesis cố định (mặc định là giờ hệ thống), để mã băm genesis, blockhash và
        // do đó phân vùng chia thưởng giống nhau ở mọi lần chạy.
        genesis.creation_time = 1_700_000_000;
        let mut cum = Self { khoa, genesis, mint };
        for i in 0..n {
            cum.dat_vote(i, tc.so_du_vote[i], tc.hoa_hong_bps);
        }
        for &i in &tc.khong_bls {
            let dc = cum.vote(i);
            let tk = cum.genesis.accounts.get_mut(&dc).unwrap();
            let VoteStateVersions::V4(mut tt) = tk.state().unwrap() else { panic!("khong phai VoteStateV4") };
            tt.bls_pubkey_compressed = None;
            VoteStateV4::serialize(&VoteStateVersions::V4(tt), tk.data_as_mut_slice()).unwrap();
        }
        if tc.tong_cung > 0 {
            let da_co: u64 = cum.genesis.accounts.values().map(|a| a.lamports).sum();
            let them = tc.tong_cung.checked_sub(da_co).expect("tong cung nho hon tong cac tai khoan");
            cum.genesis.accounts.get_mut(&cum.mint.pubkey()).unwrap().lamports += them;
        }
        cum
    }

    /// Đặt số dư và hoa hồng lạm phát của tài khoản vote thứ `i` trong genesis (cùng cách với
    /// `set_commission` của kiểm thử Agave, vote_reward.rs:1047).
    pub fn dat_vote(&mut self, i: usize, lamport: u64, hoa_hong_bps: u16) {
        let dc = self.vote(i);
        let tk = self.genesis.accounts.get_mut(&dc).unwrap();
        let VoteStateVersions::V4(mut tt) = tk.state().unwrap() else { panic!("khong phai VoteStateV4") };
        tt.inflation_rewards_commission_bps = hoa_hong_bps;
        VoteStateV4::serialize(&VoteStateVersions::V4(tt), tk.data_as_mut_slice()).unwrap();
        tk.set_lamports(lamport);
    }

    /// Tài khoản stake khởi nguyên (hiệu lực từ genesis) ủy quyền `co_phan` lamport cho nút `i`,
    /// dựng bằng `stake_utils::create_stake_account` (agave:runtime/src/stake_utils.rs:68) với
    /// tham số rent của genesis.
    pub fn stake_khoi_nguyen(&self, i: usize, co_phan: u64) -> Account {
        let rent = &self.genesis.rent;
        let vote = solana_account::AccountSharedData::from(self.genesis.accounts.get(&self.vote(i)).unwrap().clone());
        Account::from(crate::stake_utils::create_stake_account(
            &self.mint.pubkey(),
            &self.vote(i),
            &vote,
            rent,
            co_phan + rent.minimum_balance(StakeStateV2::size_of()),
        ))
    }

    pub fn so_nut(&self) -> usize {
        self.khoa.len()
    }
    pub fn vote(&self, i: usize) -> Pubkey {
        self.khoa[i].vote_keypair.pubkey()
    }
    pub fn nut(&self, i: usize) -> Pubkey {
        self.khoa[i].node_keypair.pubkey()
    }
    pub fn stake(&self, i: usize) -> Pubkey {
        self.khoa[i].stake_keypair.pubkey()
    }
    pub fn lanh_dao(&self, i: usize) -> SlotLeader {
        SlotLeader { id: self.nut(i), vote_address: self.vote(i) }
    }
    /// Tên (A, B...) của một địa chỉ vote, nút hoặc stake; địa chỉ lạ in 8 ký tự đầu.
    pub fn ten(&self, dc: &Pubkey) -> String {
        for i in 0..self.so_nut() {
            let t = if i < TEN.len() { TEN[i].to_string() } else { format!("N{i}") };
            if *dc == self.vote(i) {
                return format!("vote {t}");
            } else if *dc == self.nut(i) {
                return format!("nut {t}");
            } else if *dc == self.stake(i) {
                return format!("stake {t}");
            }
        }
        if *dc == self.mint.pubkey() {
            return "mint".into();
        }
        if *dc == solana_sdk_ids::incinerator::id() {
            return "incinerator".into();
        }
        dc.to_string()[..8].to_string()
    }

    /// Bank gốc (slot 0) với lãnh đạo là nút `i`.
    pub fn bank_goc(&self, i: usize) -> (Arc<Bank>, Arc<RwLock<BankForks>>) {
        Bank::new_with_paths_for_tests(&self.genesis, None, vec![], Some(self.lanh_dao(i)))
            .wrap_with_bank_forks_for_tests()
    }
}

/// Tham số rent của mạng chính ngày 22/12/2026: 2.575 lamport mỗi byte (cổng
/// set_lamports_per_byte_to_2575, bật ở epoch 1110; hai cổng 1322 và 696 chưa bật). Trên mạng
/// chính Bank đổi `rent.lamports_per_byte` lúc cổng bật (agave:runtime/src/bank.rs:6366–6393);
/// trong genesis kiểm thử cổng được coi là bật từ slot 0 nên giá trị phải đặt sẵn ở đây.
pub fn rent_mang_chinh() -> Rent {
    let mut rent = Rent::default();
    rent.lamports_per_byte = agave_feature_set::set_lamports_per_byte_to_2575::LAMPORTS_PER_BYTE;
    rent
}

/// Khóa của tài khoản mint (hạt giống 0x01 lặp 32 lần).
pub fn khoa_mint() -> Keypair {
    khoa(0x01)
}

/// Bank con ở `slot` với lãnh đạo cho trước (`Bank::new_from_parent`, agave:runtime/src/bank.rs:1382).
pub fn bank_con(cha: &Arc<Bank>, lanh_dao: SlotLeader, slot: u64) -> Arc<Bank> {
    Arc::new(Bank::new_from_parent(cha.clone(), lanh_dao, slot))
}

/// Lệnh của chương trình stake dựng tay: thẻ biến thể `u32` LE của `StakeInstruction` và phần dữ
/// liệu theo sau (crate solana-stake-interface chỉ có hàm dựng lệnh khi bật feature `bincode`,
/// mà bản Agave biên dịch không bật).
pub fn lenh_stake(the: u32, them: &[u8], tk: Vec<solana_instruction::AccountMeta>) -> solana_instruction::Instruction {
    let mut data = the.to_le_bytes().to_vec();
    data.extend_from_slice(them);
    solana_instruction::Instruction { program_id: solana_sdk_ids::stake::id(), accounts: tk, data }
}

/// Lệnh `DelegateStake` (thẻ 2): tài khoản stake, tài khoản vote, sysvar Clock, sysvar
/// StakeHistory, tài khoản cấu hình stake (không còn được đọc), người có quyền staker (ký).
pub fn lenh_uy_quyen(stake: &Pubkey, vote: &Pubkey, quyen: &Pubkey) -> solana_instruction::Instruction {
    use solana_instruction::AccountMeta;
    lenh_stake(
        2,
        &[],
        vec![
            AccountMeta::new(*stake, false),
            AccountMeta::new_readonly(*vote, false),
            AccountMeta::new_readonly(solana_sdk_ids::sysvar::clock::id(), false),
            AccountMeta::new_readonly(solana_sdk_ids::sysvar::stake_history::id(), false),
            #[allow(deprecated)]
            AccountMeta::new_readonly(solana_sdk_ids::stake::config::id(), false),
            AccountMeta::new_readonly(*quyen, true),
        ],
    )
}

/// Tài khoản stake ở trạng thái `Initialized` với `lamport` lamport, quyền staker và withdrawer
/// thuộc `quyen`.
pub fn tai_khoan_stake_khoi_tao(lamport: u64, du_tru: u64, quyen: &Pubkey) -> solana_account::AccountSharedData {
    use solana_stake_interface::state::{Authorized, Lockup, Meta};
    #[allow(deprecated)]
    let meta = Meta { rent_exempt_reserve: du_tru, authorized: Authorized::auto(quyen), lockup: Lockup::default() };
    solana_account::AccountSharedData::new_data_with_space(
        lamport,
        &StakeStateV2::Initialized(meta),
        StakeStateV2::size_of(),
        &solana_sdk_ids::stake::id(),
    )
    .unwrap()
}

/// Trạng thái `StakeStateV2` của một tài khoản stake trong `bank`.
pub fn doc_stake(bank: &Bank, dia_chi: &Pubkey) -> StakeStateV2 {
    use solana_account::ReadableAccount;
    wincode::deserialize(bank.get_account(dia_chi).expect("co tai khoan stake").data()).expect("giai ma StakeStateV2")
}

/// Tạo trong `bank` một tài khoản stake `Initialized` giữ `phan_uy_quyen` lamport trên mức dự
/// trữ, lấy tiền từ tài khoản mint (tổng cung không đổi). Thay cho hai lệnh `CreateAccount` và
/// `Initialize` của một giao dịch thật.
pub fn tao_stake_tu_mint(cum: &Cum, bank: &Bank, dia_chi: &Pubkey, phan_uy_quyen: u64) {
    use solana_account::ReadableAccount;
    let du_tru = bank.get_minimum_balance_for_rent_exemption(StakeStateV2::size_of());
    let mut mint = bank.get_account(&cum.mint.pubkey()).expect("co tai khoan mint");
    mint.set_lamports(mint.lamports().checked_sub(phan_uy_quyen + du_tru).expect("mint du tien"));
    bank.store_account(&cum.mint.pubkey(), &mint);
    bank.store_account(dia_chi, &tai_khoan_stake_khoi_tao(phan_uy_quyen + du_tru, du_tru, &cum.mint.pubkey()));
}
