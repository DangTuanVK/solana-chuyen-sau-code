//! Tham số tất định và hàm dùng chung của các ví dụ chương 8. Mọi phép băm, cập nhật tháp phiếu
//! và chuyển pha đều do mã Agave v4.5.0 thực hiện; tệp này chỉ dựng đầu vào và in kết quả.
use {
    solana_entry::{
        entry::Entry,
        poh::{Poh, PohEntry},
    },
    solana_hash::Hash,
    solana_keypair::Keypair,
    solana_sha256_hasher::hash,
    solana_signer::Signer,
    solana_transaction::Transaction,
};

/// Chuỗi PoH thu nhỏ của chương: 4 băm mỗi tick, 2 tick mỗi slot.
pub const HASHES_PER_TICK: u64 = 4;
pub const TICKS_PER_SLOT: u64 = 2;
pub const CHUOI_HAT_GIONG: &str = "solana chuyen sau ch8";
pub const CHUOI_GIAO_DICH_1: &str = "giao dich 1";
pub const CHUOI_GIAO_DICH_2: &str = "giao dich 2";

pub fn hex(b: impl AsRef<[u8]>) -> String {
    b.as_ref().iter().map(|x| format!("{x:02x}")).collect()
}

/// Hạt giống h_0 = SHA-256("solana chuyen sau ch8").
pub fn hat_giong() -> Hash {
    hash(CHUOI_HAT_GIONG.as_bytes())
}

pub fn mixin(i: usize) -> Hash {
    hash([CHUOI_GIAO_DICH_1, CHUOI_GIAO_DICH_2][i].as_bytes())
}

/// Một entry của chuỗi thu nhỏ: `mixin` là None với tick.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Muc {
    pub num_hashes: u64,
    pub hash: Hash,
    pub mixin: Option<Hash>,
}

impl Muc {
    pub fn loai(&self) -> &'static str {
        if self.mixin.is_some() { "ghi" } else { "tick" }
    }
}

/// Một lần ghi của slot: thử ghi `mixin` khi tick thứ `tick` (đếm từ 0) đã tiêu `sau_bam`
/// băm (mỗi lần `Poh::hash(1)` hoặc `Poh::record` thành công tiêu một băm).
#[derive(Clone, Copy, Debug)]
pub struct LanGhi {
    pub tick: u64,
    pub sau_bam: u64,
    pub mixin: Hash,
}

/// Kết quả dựng một slot: các entry và nhật ký từng lệnh gọi Poh.
pub struct Slot {
    pub muc: Vec<Muc>,
    pub nhat_ky: Vec<String>,
    /// Số lần `Poh::record` trả None (còn một băm trước tick).
    pub so_lan_tu_choi: usize,
    /// Giá trị `Poh::hash` (trường công khai) sau mỗi lệnh gọi làm đổi băm.
    pub vet: Vec<Hash>,
}

/// Dựng một slot bằng `Poh` thật: với mỗi tick, băm từng bước bằng `Poh::hash(1)`, ghi các
/// `LanGhi` đúng vị trí bằng `Poh::record`, và gọi `Poh::tick` khi `Poh::hash` báo cần tick.
/// Lần ghi bị từ chối (record trả None) được thử lại ngay sau tick.
pub fn dung_slot(h0: Hash, ghi: &[LanGhi]) -> Slot {
    let mut poh = Poh::new(h0, Some(HASHES_PER_TICK));
    let mut kq = Slot { muc: vec![], nhat_ky: vec![], so_lan_tu_choi: 0, vet: vec![] };
    let mut cho: Vec<Hash> = vec![]; // mixin bị từ chối, ghi lại sau tick
    let mut xong = vec![false; ghi.len()];
    for tick in 0..TICKS_PER_SLOT {
        let mut da_bam = 0u64;
        for m in cho.drain(..) {
            let e = poh.record(m).expect("ngay sau tick luon ghi duoc");
            kq.nhat_ky.push(format!("record(lai) -> Some(num_hashes={})", e.num_hashes));
            kq.muc.push(Muc { num_hashes: e.num_hashes, hash: e.hash, mixin: Some(m) });
            kq.vet.push(e.hash);
            da_bam += 1;
        }
        loop {
            // Lần ghi chưa xử lý có vị trí trùng số băm đã tiêu của tick này.
            let tim = (0..ghi.len()).find(|&i| !xong[i] && ghi[i].tick == tick && ghi[i].sau_bam == da_bam);
            if let Some(i) = tim {
                xong[i] = true;
                match poh.record(ghi[i].mixin) {
                    Some(PohEntry { num_hashes, hash }) => {
                        kq.nhat_ky.push(format!("record -> Some(num_hashes={num_hashes})"));
                        kq.muc.push(Muc { num_hashes, hash, mixin: Some(ghi[i].mixin) });
                        kq.vet.push(hash);
                        da_bam += 1;
                    }
                    None => {
                        kq.nhat_ky.push("record -> None (con 1 bam truoc tick)".to_string());
                        kq.so_lan_tu_choi += 1;
                        cho.push(ghi[i].mixin);
                    }
                }
                continue;
            }
            // Vòng của PohService: băm cho tới khi Poh::hash báo phải tick.
            if da_bam >= HASHES_PER_TICK - 1 {
                break;
            }
            let can_tick = poh.hash(1);
            kq.vet.push(poh.hash);
            da_bam += 1;
            kq.nhat_ky.push(format!("hash(1) -> can_tick={can_tick}"));
        }
        let e = poh.tick().expect("du so bam thi tick tra Some");
        kq.nhat_ky.push(format!("tick -> Some(num_hashes={})", e.num_hashes));
        kq.muc.push(Muc { num_hashes: e.num_hashes, hash: e.hash, mixin: None });
        kq.vet.push(e.hash);
    }
    kq
}

/// Slot có một lần ghi giữa slot: ghi "giao dich 1" sau 1 băm của tick đầu.
pub fn slot_mot_lan_ghi() -> Slot {
    dung_slot(hat_giong(), &[LanGhi { tick: 0, sau_bam: 1, mixin: mixin(0) }])
}

/// Slot có hai lần ghi (bài tập 1): "giao dich 1" sau 2 băm, "giao dich 2" ngay sau đó (lúc
/// này còn một băm trước tick nên bị từ chối và được ghi lại ngay sau tick).
pub fn slot_hai_lan_ghi() -> Slot {
    dung_slot(
        hat_giong(),
        &[
            LanGhi { tick: 0, sau_bam: 2, mixin: mixin(0) },
            LanGhi { tick: 0, sau_bam: 3, mixin: mixin(1) },
        ],
    )
}

/// Hai lần ghi liên tiếp sau 1 băm của tick đầu (cả hai đều vào tick đầu).
pub fn slot_hai_lan_ghi_lien_tiep() -> Slot {
    dung_slot(
        hat_giong(),
        &[
            LanGhi { tick: 0, sau_bam: 1, mixin: mixin(0) },
            LanGhi { tick: 0, sau_bam: 2, mixin: mixin(1) },
        ],
    )
}

/// Khối kiểu Alpenglow nối sau slot một lần ghi: `Poh` ở chế độ không tick (hashes_per_tick =
/// None, như sau `PohRecorder::enable_alpenglow`), ghi m1, m2 và một tick cuối khối.
pub fn khoi_alpentick() -> (Hash, Vec<Muc>) {
    let bat_dau = slot_mot_lan_ghi().muc.last().unwrap().hash;
    let mut poh = Poh::new(bat_dau, None);
    let mut muc = vec![];
    for i in 0..2 {
        let e = poh.record(mixin(i)).unwrap();
        muc.push(Muc { num_hashes: e.num_hashes, hash: e.hash, mixin: Some(mixin(i)) });
    }
    let e = poh.tick().unwrap();
    muc.push(Muc { num_hashes: e.num_hashes, hash: e.hash, mixin: None });
    (bat_dau, muc)
}

/// Chữ ký giả 64 byte của phần Python: SHA-256("chu ky i") ‖ SHA-256("chu ky i, nua sau").
pub fn chu_ky_gia(i: u8) -> solana_signature::Signature {
    let mut b = [0u8; 64];
    b[..32].copy_from_slice(hash(format!("chu ky {i}").as_bytes()).as_ref());
    b[32..].copy_from_slice(hash(format!("chu ky {i}, nua sau").as_bytes()).as_ref());
    b.into()
}

/// Kiểm một entry có mixin thô bằng đúng các lệnh gọi của `next_hash_with_signatures`
/// (agave:entry/src/entry.rs:411; hàm riêng và chỉ nhận chữ ký): Poh::new(prev, None),
/// hash(num_hashes - 1), sau đó tick() hoặc record(mixin).
pub fn bam_ke(prev: &Hash, m: &Muc) -> Hash {
    if m.num_hashes == 0 && m.mixin.is_none() {
        return *prev;
    }
    let mut poh = Poh::new(*prev, None);
    poh.hash(m.num_hashes.saturating_sub(1));
    match m.mixin {
        None => poh.tick().unwrap().hash,
        Some(x) => poh.record(x).unwrap().hash,
    }
}

/// Trả về danh sách đúng/sai của từng entry (entry i kiểm với băm của entry i-1).
pub fn kiem_chuoi(h0: &Hash, muc: &[Muc]) -> Vec<bool> {
    let mut prev = *h0;
    muc.iter()
        .map(|m| {
            let ok = bam_ke(&prev, m) == m.hash;
            prev = m.hash;
            ok
        })
        .collect()
}

pub fn khoa(seed: u8) -> Keypair {
    Keypair::new_from_array([seed; 32])
}

/// Giao dịch chuyển 1 lamport tất định (khóa từ hạt giống 32 byte `0x08`, `0x09`; blockhash
/// là hạt giống của chuỗi), dùng để dựng Entry thật có chữ ký.
pub fn giao_dich(i: u8) -> Transaction {
    solana_system_transaction::transfer(&khoa(8), &khoa(9).pubkey(), 1 + i as u64, hat_giong())
}

/// Slot thu nhỏ bằng `Entry` thật: như `slot_mot_lan_ghi` nhưng mixin là gốc Merkle của chữ ký
/// giao dịch (`hash_transactions`), như PohRecorder::record.
pub fn slot_entry_that() -> Vec<Entry> {
    let tx = giao_dich(0);
    let m = solana_entry::entry::hash_transactions(&[tx.clone().into()]);
    let s = dung_slot(hat_giong(), &[LanGhi { tick: 0, sau_bam: 1, mixin: m }]);
    s.muc
        .iter()
        .map(|x| Entry {
            num_hashes: x.num_hashes,
            hash: x.hash,
            transactions: if x.mixin.is_some() { vec![tx.clone().into()] } else { vec![] },
        })
        .collect()
}

// ---------------------------------------------------------------------------------------------
// Tháp phiếu

use {
    solana_core::consensus::Tower,
    solana_vote::vote_transaction::VoteTransaction,
    solana_vote_program::vote_state::{Lockout, handler::VoteStateHandler},
};

/// Tháp dạng (slot, confirmation_count).
pub type Thap = Vec<(u64, u32)>;

/// Đọc tháp của `Tower` qua phiếu cuối (`TowerSync` chứa bản sao `vote_state.votes`,
/// agave:core/src/consensus.rs:692); trường `vote_state` là pub(crate).
pub fn khoa_cua_thap(tower: &Tower) -> Vec<Lockout> {
    match tower.last_vote() {
        VoteTransaction::TowerSync(t) => t.lockouts.into_iter().collect(),
        khac => panic!("phieu cuoi khong phai TowerSync: {khac:?}"),
    }
}

pub fn thap_cua(tower: &Tower) -> Thap {
    khoa_cua_thap(tower).iter().map(|l| (l.slot(), l.confirmation_count())).collect()
}

/// Tháp sau khi bỏ phiếu lần lượt các slot bằng `Tower::record_vote`
/// (→ `TowerVoteState::process_next_vote_slot`). Trả về tháp sau mỗi phiếu và gốc mới (nếu có).
pub fn bo_phieu(tower: &mut Tower, slots: &[u64]) -> Vec<(u64, Thap, Option<u64>)> {
    slots
        .iter()
        .map(|&s| {
            let goc = tower.record_vote(s, solana_hash::Hash::default());
            (s, thap_cua(tower), goc)
        })
        .collect()
}

pub fn thap_cua_handler(h: &VoteStateHandler) -> Thap {
    h.as_ref_v4().votes.iter().map(|v| (v.lockout.slot(), v.lockout.confirmation_count())).collect()
}

pub fn in_thap(t: &Thap) -> String {
    let v: Vec<String> = t.iter().map(|(s, c)| format!("({s},{c})")).collect();
    format!("[{}]", v.join(","))
}

/// Credit mà chương trình vote cấp cho một phiếu có độ trễ `tre` slot: phiếu cho slot 100 hạ
/// cánh ở slot 100 + tre, 30 phiếu kế tiếp có độ trễ 1, phiếu thứ 32 đẩy phiếu đầu thành gốc
/// và `increment_credits` cộng credit của phiếu đó (agave:programs/vote/src/vote_state/handler.rs:576).
pub fn credit_theo_do_tre(tre: u64) -> u64 {
    let mut h = VoteStateHandler::default_v4();
    h.process_next_vote_slot(100, 0, 100 + tre);
    for s in 101..=130 {
        h.process_next_vote_slot(s, 0, s + 1);
    }
    assert_eq!(h.root_slot(), None);
    assert!(h.as_ref_v4().epoch_credits.is_empty());
    h.process_next_vote_slot(131, 0, 132);
    assert_eq!(h.root_slot(), Some(100));
    let (_, tong, truoc) = h.as_ref_v4().epoch_credits[0];
    tong - truoc
}

// ---------------------------------------------------------------------------------------------
// Ngưỡng bỏ phiếu và ngưỡng đổi nhánh: cụm năm trình xác thực A–E

use {
    solana_core::{
        consensus::{
            heaviest_subtree_fork_choice::HeaviestSubtreeForkChoice,
            progress_map::{ForkProgress, ProgressMap},
        },
        replay_stage::TowerBFTStructures,
        vote_simulator::VoteSimulator,
    },
    solana_pubkey::Pubkey,
    solana_runtime::{
        bank::Bank,
        genesis_utils::{GenesisConfigInfo, ValidatorVoteKeypairs, create_genesis_config_with_tower_vote_accounts},
    },
    std::collections::HashMap,
};

/// Cổ phần của A, B, C, D, E (đơn vị nghìn lamport: 30 nghĩa là 30.000 lamport).
pub const CO_PHAN: [u64; 5] = [30, 25, 20, 15, 10];
pub const TEN: [&str; 5] = ["A", "B", "C", "D", "E"];
pub const DON_VI: u64 = 1_000;

/// Dựng `VoteSimulator` (solana-core, dev-context-only-utils) với cổ phần cho trước. Giống
/// `vote_simulator::initialize_state_with` (agave:core/src/vote_simulator.rs:404) nhưng cổ phần
/// từng nút khác nhau và khóa tất định (hạt giống 32 byte theo chỉ số nút). Trả về bộ mô phỏng và
/// khóa nút theo thứ tự cổ phần.
pub fn cum(co_phan: &[u64]) -> (VoteSimulator, Vec<Pubkey>) {
    let khoa: Vec<ValidatorVoteKeypairs> = (0..co_phan.len() as u8)
        .map(|i| ValidatorVoteKeypairs::new(khoa(0x10 + i), khoa(0x30 + i), khoa(0x50 + i)))
        .collect();
    let nut: Vec<Pubkey> = khoa.iter().map(|k| k.node_keypair.pubkey()).collect();
    let phieu: Vec<Pubkey> = khoa.iter().map(|k| k.vote_keypair.pubkey()).collect();
    let GenesisConfigInfo { mut genesis_config, mint_keypair, .. } = create_genesis_config_with_tower_vote_accounts(
        1_000_000_000,
        &khoa.iter().collect::<Vec<_>>(),
        co_phan.iter().map(|c| c * DON_VI).collect(),
    );
    genesis_config.epoch_schedule = solana_epoch_schedule::EpochSchedule::without_warmup();
    genesis_config.poh_config.hashes_per_tick = Some(HASHES_PER_TICK);
    let (bank0, bank_forks) = Bank::new_for_tests(&genesis_config).wrap_with_bank_forks_for_tests();
    bank0.set_block_id(Some(solana_hash::Hash::default().into()));
    for k in &nut {
        bank0.transfer(10_000, &mint_keypair, k).unwrap();
    }
    bank0.fill_bank_with_ticks_for_tests();
    bank0.freeze();
    let mut progress = ProgressMap::default();
    progress.insert(0, ForkProgress::new_from_bank(&bank0, bank0.leader_id(), &Pubkey::default(), None, 0, 0, None));
    let heaviest_subtree_fork_choice = HeaviestSubtreeForkChoice::new_from_bank_forks(bank_forks.clone());
    let sim = VoteSimulator {
        validator_keypairs: nut.iter().copied().zip(khoa).collect::<HashMap<_, _>>(),
        node_pubkeys: nut.clone(),
        vote_pubkeys: phieu,
        bank_forks,
        progress,
        latest_validator_votes_for_frozen_banks: Default::default(),
        tbft_structs: TowerBFTStructures {
            heaviest_subtree_fork_choice,
            duplicate_slots_tracker: Default::default(),
            duplicate_confirmed_slots: Default::default(),
            unfrozen_gossip_verified_vote_hashes: Default::default(),
            epoch_slots_frozen_slots: Default::default(),
        },
    };
    (sim, nut)
}

/// Tên tập con và tổng cổ phần, vd. "{A,B,C}" = 75.
pub fn ten_tap(tap: &[usize], co_phan: &[u64]) -> (String, u64) {
    let ten: Vec<&str> = tap.iter().map(|&i| TEN[i]).collect();
    (format!("{{{}}}", ten.join(",")), tap.iter().map(|&i| co_phan[i]).sum())
}
