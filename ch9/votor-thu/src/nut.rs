//! Một nút mô phỏng: `ConsensusPool` thật (gọi đồng bộ) và `EventHandler` thật (luồng vòng sự
//! kiện của Agave, nhận `VotorEvent` qua kênh và trả phiếu qua kênh `bls_sender`), cùng một
//! `TimerManager` thật. Không có mạng, bls-sigverify, ReplayStage: ba vai đó do `mang.rs` đóng.
use {
    crate::{
        commitment::CommitmentAggregationData,
        consensus_pool::{ConsensusPool, parent_ready_tracker::BlockProductionParent},
        consensus_pool_service::{PoolMessage, PoolVote},
        cum::Cum,
        event::{LatestSwitchRequest, LeaderWindowInfo, RepairEventReceiver, VotorEvent},
        event_handler::{EventHandler, EventHandlerContext},
        root_utils::RootContext,
        slot_clock::SharedAlpenglowSlotClock,
        timer_manager::TimerManager,
        vote_history::VoteHistory,
        vote_history_storage::FileVoteHistoryStorage,
        voting_service::BLSOp,
        voting_utils::VotingContext,
        votor::SharedContext,
    },
    agave_bls_sigverify::{
        generated_cert_types::GeneratedCertTypes, metric_types::ConsensusMetricsEventReceiver, rewards::RewardInput,
        sig_verified_messages::VoteAggregate,
    },
    agave_votor_messages::{
        certificate::Certificate,
        consensus_message::{Block, VoteMessage},
        migration::MigrationStatus,
    },
    crossbeam_channel::{Receiver, Sender, bounded},
    parking_lot::RwLock as PlRwLock,
    solana_gossip::{cluster_info::ClusterInfo, contact_info::ContactInfo},
    solana_ledger::{blockstore::Blockstore, blockstore_options::BlockstoreOptions, leader_schedule_cache::LeaderScheduleCache},
    solana_net_utils::SocketAddrSpace,
    solana_pubkey::Pubkey,
    solana_runtime::{
        bank::Bank,
        bank_forks::BankForks,
        bank_forks_controller::{BankForksController, BankForksControllerError},
        installed_scheduler_pool::BankWithScheduler,
    },
    solana_signer::Signer,
    solana_streamer::evicting_sender::EvictingSender,
    std::{
        collections::HashMap,
        sync::{
            Arc, Mutex, RwLock,
            atomic::{AtomicBool, Ordering},
        },
        time::{Duration, Instant},
    },
    tempfile::TempDir,
};

/// Thay cho ReplayStage ở vai áp gốc: ghi lại lệnh đặt gốc mà `root_utils::set_root` gửi qua
/// trait `BankForksController` (agave:runtime/src/bank_forks_controller.rs:70), không áp vào
/// BankForks.
pub struct GhiLenhGoc {
    bank_forks: Arc<RwLock<BankForks>>,
    pub lenh: Mutex<Vec<Block>>,
}

impl BankForksController for GhiLenhGoc {
    fn insert_bank(&self, bank: Bank) -> Result<BankWithScheduler, BankForksControllerError> {
        Ok(self.bank_forks.write().unwrap().insert(bank))
    }
    fn enqueue_set_root(&self, new_root: Block) {
        self.lenh.lock().unwrap().push(new_root);
    }
    fn clear_bank(&self, _slot: u64) -> Result<(), BankForksControllerError> {
        Ok(())
    }
}

/// Thư mục tạm của một nút (Blockstore, lịch sử phiếu), tự xóa khi hủy. Đặt trong
/// `$VOTOR_THU_TMP` nếu biến này có, ngược lại trong thư mục tạm của hệ thống.
pub fn thu_muc_tam() -> TempDir {
    match std::env::var("VOTOR_THU_TMP") {
        Ok(d) => tempfile::Builder::new().prefix("votor-thu-").tempdir_in(d).unwrap(),
        Err(_) => tempfile::Builder::new().prefix("votor-thu-").tempdir().unwrap(),
    }
}

pub fn cluster_info(cum: &Cum, i: usize) -> Arc<ClusterInfo> {
    let kp = cum.khoa[i].node_keypair.insecure_clone();
    Arc::new(ClusterInfo::new(ContactInfo::new_localhost(&kp.pubkey(), 0), Arc::new(kp), SocketAddrSpace::Unspecified))
}

/// `ConsensusPool` của nút `i` với gốc là Bank slot 0. Mốc parent-ready ban đầu là (1, khối gốc)
/// như `ConsensusPoolContext::_initial_parent_ready` (agave:votor/src/consensus_pool_service.rs:138).
pub struct Pool {
    pub(crate) pool: ConsensusPool,
    pub goc: Arc<Bank>,
    pub so_nut: usize,
}

/// Kết quả một lần nạp thông điệp vào Pool.
#[derive(Default)]
pub struct KetQuaPool {
    pub su_kien: Vec<VotorEvent>,
    pub chung_chi: Vec<Arc<Certificate>>,
    pub chot_moi: Option<u64>,
}

impl Pool {
    pub fn moi(cum: &Cum, i: usize, goc: Arc<Bank>) -> Self {
        let goc_khoi = Block { slot: goc.slot(), block_id: goc.block_id().unwrap_or_default() };
        let pool = ConsensusPool::new(
            cluster_info(cum, i),
            &goc,
            Arc::new(GeneratedCertTypes::default()),
            Arc::new(MigrationStatus::post_migration_status()),
            (goc.slot() + 1, goc_khoi),
        );
        let so_nut = Cum::bang_rank(&goc, 0).len();
        Self { pool, goc, so_nut }
    }

    fn nap(&mut self, msg: PoolMessage) -> KetQuaPool {
        let mut su_kien = vec![];
        let (chot_moi, chung_chi) = self.pool.add_pool_msg(&self.goc, msg, &mut su_kien);
        KetQuaPool { su_kien, chung_chi, chot_moi }
    }

    /// Phiếu của chính nút (kênh `own_votes`, `PoolVote::Own`).
    pub fn phieu_cua_minh(&mut self, v: VoteMessage) -> KetQuaPool {
        self.nap(PoolMessage::Votes(vec![PoolVote::Own(v)]))
    }

    /// Phiếu của nút khác đã qua bls-sigverify (`PoolVote::External`).
    pub fn phieu_ngoai(&mut self, v: VoteMessage) -> KetQuaPool {
        let agg = VoteAggregate::new_from_verified_vote(self.so_nut, v);
        self.nap(PoolMessage::Votes(vec![PoolVote::External(agg)]))
    }

    /// Một lô phiếu giống nhau của nhiều nút, gộp thành một `VoteAggregate` như bls-sigverify làm
    /// (`VoteAggregate::new_from_verified_votes`, agave:bls-sigverify/src/sig_verified_messages.rs:62).
    pub fn phieu_ngoai_lo(&mut self, lo: &[VoteMessage], shred_version: u16) -> KetQuaPool {
        let mut ck = solana_bls_signatures::SignatureProjective::identity();
        ck.aggregate_with(lo.iter().map(|m| &m.signature)).expect("gop chu ky");
        let agg = VoteAggregate::new_from_verified_votes(
            self.so_nut,
            agave_votor_messages::wire::VotePayloadToSign::new_from_vote(lo[0].vote, shred_version),
            lo.iter().map(|m| (m.rank, m.stake)),
            ck,
        );
        self.nap(PoolMessage::Votes(vec![PoolVote::External(agg)]))
    }

    pub fn chung_chi(&mut self, c: Vec<Certificate>) -> KetQuaPool {
        self.nap(PoolMessage::Certificates(c))
    }

    /// Khối cha mà lãnh đạo của cửa sổ bắt đầu ở `slot` sẽ dùng
    /// (`ParentReadyTracker::block_production_parent`, parent_ready_tracker.rs:263).
    pub fn cha_de_dan_khoi(&self, slot: u64) -> String {
        match self.pool.parent_ready_tracker.block_production_parent(slot) {
            BlockProductionParent::MissedWindow => "MissedWindow".to_string(),
            BlockProductionParent::ParentNotReady => "ParentNotReady".to_string(),
            BlockProductionParent::Parent(b) => format!("Parent({})", crate::ten_khoi(&b)),
        }
    }

    pub fn slot_chot_cao_nhat(&self) -> Option<String> {
        self.pool.highest_finalized_slot().map(|s| format!("{s:?}"))
    }

    pub fn cho_safe_to_notar(&mut self) -> Vec<Block> {
        self.pool.take_pending_safe_to_notar()
    }

    pub fn co_notar_fallback_tro_len(&self, b: Block) -> bool {
        self.pool.block_has_notar_fallback_or_stronger(b)
    }
}

/// Nút đầy đủ: Pool và vòng sự kiện.
pub struct Nut {
    pub i: usize,
    pub ten: String,
    pub pubkey: Pubkey,
    pub bank_forks: Arc<RwLock<BankForks>>,
    pub pool: Pool,
    pub lenh_goc: Arc<GhiLenhGoc>,
    pub luu_lich_su: Arc<FileVoteHistoryStorage>,
    pub moc_cha_cao_nhat: Arc<RwLock<(u64, Block)>>,
    su_kien: Option<Sender<VotorEvent>>,
    phieu_ra: Receiver<BLSOp>,
    phieu_cua_minh: Receiver<VoteMessage>,
    cua_so: Receiver<LeaderWindowInfo>,
    /// Sự kiện do `TimerManager` thật phát (không tự chuyển vào vòng sự kiện).
    pub hen_gio: Receiver<VotorEvent>,
    pub(crate) quan_ly_hen_gio: Arc<PlRwLock<TimerManager>>,
    exit: Arc<AtomicBool>,
    xu_ly: Option<EventHandler>,
    dau_moc: u64,
    /// Slot parent-ready cao nhất mà Pool của nút đã phát (như biến cục bộ `highest_parent_ready`
    /// của `ConsensusPoolService::main_loop`, khởi đầu bằng slot gốc).
    pub pr_cao_nhat: u64,
    /// Thời điểm gửi sự kiện ParentReady gần nhất vào vòng sự kiện (mốc đo bộ hẹn giờ).
    pub moc_parent_ready: Option<Instant>,
    // Giữ đầu nhận để vòng sự kiện không gặp kênh đóng.
    _giu: (
        Receiver<CommitmentAggregationData>,
        Receiver<RewardInput>,
        ConsensusMetricsEventReceiver,
        RepairEventReceiver,
        Arc<Blockstore>,
    ),
    _tam: TempDir,
}

/// Phiếu và sự kiện sinh ra khi vòng sự kiện xử lý một `VotorEvent`.
#[derive(Default)]
pub struct KetQuaSuKien {
    /// Phiếu đẩy ra mạng (`BLSOp::PushVote`) theo thứ tự.
    pub phieu: Vec<VoteMessage>,
    /// Phiếu làm mới (`BLSOp::RefreshVotes`).
    pub lam_moi: Vec<VoteMessage>,
    /// Phiếu gửi cho Pool của chính nút (kênh `own_votes`).
    pub cua_minh: Vec<VoteMessage>,
}

impl Nut {
    pub fn moi(cum: &Cum, i: usize) -> Self {
        let tam = thu_muc_tam();
        let bank_forks = cum.bank_forks();
        let goc = bank_forks.read().unwrap().root_bank();
        let ci = cluster_info(cum, i);
        let kp = &cum.khoa[i];
        let (bls_sender, phieu_ra) = bounded(1024);
        let (commitment_sender, commitment_receiver) = bounded(1024);
        let (own_vote_sender, phieu_cua_minh) = EvictingSender::new_bounded(1024);
        let (own_reward_sender, reward_receiver) = bounded(1024);
        let (su_kien, event_receiver) = bounded(1024);
        let (timer_sender, hen_gio) = bounded(1024);
        let (consensus_metrics_sender, metrics_receiver) = bounded(4096);
        let (leader_window_info_sender, cua_so) = bounded(1024);
        let (repair_event_sender, repair_receiver) = bounded(4096);
        let exit = Arc::new(AtomicBool::new(false));
        let migration_status = Arc::new(MigrationStatus::post_migration_status());
        let quan_ly_hen_gio = Arc::new(PlRwLock::new(TimerManager::new(
            ci.clone(),
            timer_sender,
            exit.clone(),
            Arc::default(),
            migration_status.clone(),
        )));
        let blockstore = Arc::new(
            Blockstore::open_with_options(&tam.path().join("so-cai"), BlockstoreOptions::default_for_tests()).unwrap(),
        );
        let leader_schedule = Arc::new(LeaderScheduleCache::new_from_bank(&goc));
        let lenh_goc = Arc::new(GhiLenhGoc { bank_forks: bank_forks.clone(), lenh: Mutex::new(vec![]) });
        std::fs::create_dir_all(tam.path().join("lich-su")).unwrap();
        let luu_lich_su = Arc::new(FileVoteHistoryStorage::new(tam.path().join("lich-su")));
        let moc_cha_cao_nhat = Arc::new(RwLock::default());
        let shared_context = SharedContext {
            blockstore: blockstore.clone(),
            bank_forks: bank_forks.clone(),
            cluster_info: ci.clone(),
            alpenglow_slot_clock: SharedAlpenglowSlotClock::default(),
            leader_window_info_sender,
            highest_parent_ready: moc_cha_cao_nhat.clone(),
            vote_history_storage: luu_lich_su.clone(),
            repair_event_sender,
            latest_switch_request: LatestSwitchRequest::default(),
        };
        let voting_context = VotingContext {
            cluster_info: ci.clone(),
            leader_schedule,
            vote_history: VoteHistory::new(kp.node_keypair.pubkey(), 0),
            vote_account_pubkey: kp.vote_keypair.pubkey(),
            identity_keypair: Arc::new(kp.node_keypair.insecure_clone()),
            authorized_voter_keypairs: Arc::new(RwLock::new(vec![Arc::new(kp.vote_keypair.insecure_clone())])),
            vote_history_storage: luu_lich_su.clone(),
            derived_bls_keypairs: HashMap::new(),
            own_vote_sender,
            own_reward_sender,
            bls_sender,
            commitment_sender,
            wait_to_vote_slot: None,
            sharable_banks: bank_forks.read().unwrap().sharable_banks(),
            consensus_metrics_sender,
        };
        let root_context = RootContext { bank_notification_sender: None, bank_forks_controller: lenh_goc.clone() };
        let xu_ly = EventHandler::new(EventHandlerContext {
            exit: exit.clone(),
            validator_exit: Arc::default(),
            migration_status,
            event_receiver,
            timer_manager: quan_ly_hen_gio.clone(),
            shared_context,
            voting_context,
            root_context,
        });
        Self {
            i,
            ten: crate::TEN.get(i).map(|s| s.to_string()).unwrap_or_else(|| format!("N{i}")),
            pubkey: kp.node_keypair.pubkey(),
            pool: Pool::moi(cum, i, goc),
            bank_forks,
            lenh_goc,
            luu_lich_su,
            moc_cha_cao_nhat,
            su_kien: Some(su_kien),
            phieu_ra,
            phieu_cua_minh,
            cua_so,
            hen_gio,
            quan_ly_hen_gio,
            exit,
            xu_ly: Some(xu_ly),
            dau_moc: 0,
            moc_parent_ready: None,
            pr_cao_nhat: 0,
            _giu: (commitment_receiver, reward_receiver, metrics_receiver, repair_receiver, blockstore),
            _tam: tam,
        }
    }

    /// Gửi một sự kiện vào vòng sự kiện thật và chờ tới khi vòng xử lý xong. Mốc đồng bộ là một
    /// sự kiện `ProduceWindow` gửi ngay sau: `handle_event` chỉ chuyển sự kiện này sang kênh
    /// `leader_window_info` (agave:votor/src/event_handler.rs:470–479), không đổi trạng thái bỏ
    /// phiếu; khi mốc tới nơi, mọi phiếu của sự kiện trước đã nằm trong kênh `bls_sender`.
    pub fn su_kien(&mut self, ev: VotorEvent) -> KetQuaSuKien {
        let kenh = self.su_kien.as_ref().unwrap();
        if matches!(ev, VotorEvent::ParentReady { .. }) {
            self.moc_parent_ready = Some(Instant::now());
        }
        kenh.send(ev).expect("vong su kien con chay");
        self.dau_moc += 1;
        let moc = 1_000_000 + self.dau_moc;
        kenh.send(VotorEvent::ProduceWindow(LeaderWindowInfo {
                start_slot: moc,
                end_slot: moc,
                parent_block: Block::default(),
                block_timer: Instant::now(),
            }))
            .unwrap();
        loop {
            let w = self.cua_so.recv_timeout(Duration::from_secs(30)).expect("vong su kien khong tra loi");
            if w.start_slot == moc {
                break;
            }
        }
        let mut kq = KetQuaSuKien::default();
        for op in self.phieu_ra.try_iter() {
            match op {
                BLSOp::PushVote { vote } => kq.phieu.push((*vote).clone()),
                BLSOp::RefreshVotes { votes } => kq.lam_moi.extend(votes.iter().map(|v| (**v).clone())),
                BLSOp::PushCertificates { .. } | BLSOp::RefreshCertificates { .. } => {}
            }
        }
        kq.cua_minh = self.phieu_cua_minh.try_iter().collect();
        kq
    }

    /// Lịch sử phiếu đã ghi xuống đĩa (tệp `vote_history-<pubkey>.bin`); `None` nếu nút chưa bỏ
    /// phiếu nào. Tệp được ghi sau mỗi phiếu (voting_utils.rs:301–305).
    pub fn lich_su(&self) -> Option<VoteHistory> {
        VoteHistory::restore(self.luu_lich_su.as_ref(), &self.pubkey).ok()
    }

    /// Đặt bộ hẹn giờ của cửa sổ bắt đầu ở `slot` trên `TimerManager` thật
    /// (`TimerManager::set_timeouts`, agave:votor/src/timer_manager.rs:81).
    pub fn dat_hen_gio(&self, slot: u64, dung_yen: Option<u64>, delta_first_fec_set: Duration, delta_block: Duration) -> bool {
        self.quan_ly_hen_gio.write().set_timeouts(slot, dung_yen, delta_first_fec_set, delta_block)
    }

    pub fn lenh_dat_goc(&self) -> Vec<Block> {
        self.lenh_goc.lenh.lock().unwrap().clone()
    }

    pub fn moc_cha(&self) -> (u64, Block) {
        *self.moc_cha_cao_nhat.read().unwrap()
    }
}

impl Drop for Nut {
    fn drop(&mut self) {
        self.exit.store(true, Ordering::Relaxed);
        self.su_kien.take(); // đóng kênh: vòng sự kiện thoát ngay
        if let Some(x) = self.xu_ly.take() {
            let _ = x.join();
        }
    }
}
