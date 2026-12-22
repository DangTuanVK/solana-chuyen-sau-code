// Máy trạng thái chuyển đổi TowerBFT -> Alpenglow bằng `MigrationStatus` thật
// (agave:votor-messages/src/migration.rs). Tệp này được biên dịch hai lần: gói chuyen-doi (cấu
// hình sản xuất, MIGRATION_SLOT_OFFSET = 5000) và ví dụ chuyen_doi_dev của gói gốc (bật
// dev-context-only-utils như mọi kiểm thử của Agave, MIGRATION_SLOT_OFFSET = 32).
use {
    agave_votor_messages::{
        certificate::{CertSignature, GenesisCert},
        consensus_message::{Block, BlockId},
        migration::{
            AG_MIGRATION_EPOCH_CREDIT, GENESIS_CERTIFICATE_ACCOUNT, GENESIS_VOTE_REFRESH,
            GENESIS_VOTE_THRESHOLD, MIGRATION_MALICIOUS_THRESHOLD, MIGRATION_SLOT_OFFSET,
            MigrationStatus,
        },
    },
    solana_bls_signatures::{BLS_SIGNATURE_AFFINE_SIZE, Signature as BLSSignature},
    solana_epoch_schedule::EpochSchedule,
    solana_leader_schedule::NUM_CONSECUTIVE_LEADER_SLOTS,
    solana_sha256_hasher::hash,
    std::sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
};

/// Slot kích hoạt cổng `alpenglow` của ví dụ (số minh họa).
const SLOT_KICH_HOAT: u64 = 1000;

fn khoi(slot: u64, ten: &str) -> Block {
    Block { slot, block_id: BlockId::from(hash(ten.as_bytes())) }
}

fn chung_chi(block: Block) -> Arc<GenesisCert> {
    // Chữ ký gộp toàn số 0 và bitmap rỗng: MigrationStatus không kiểm chữ ký (việc của
    // ConsensusPool trước khi gọi set_genesis_certificate).
    Arc::new(GenesisCert {
        block,
        signature: CertSignature { signature: BLSSignature([0; BLS_SIGNATURE_AFFINE_SIZE]), bitmap: vec![] },
    })
}

fn pha(m: &MigrationStatus) -> &'static str {
    match (
        m.is_pre_feature_activation(),
        m.is_in_migration(),
        m.is_ready_to_enable(),
        m.is_alpenglow_enabled(),
        m.is_full_alpenglow_epoch(),
    ) {
        (true, false, false, false, false) => "PreFeatureActivation",
        (false, true, false, false, false) => "Migration",
        (false, false, true, false, false) => "ReadyToEnable",
        (false, false, false, true, false) => "AlpenglowEnabled",
        (false, false, false, true, true) => "FullAlpenglowEpoch",
        khac => panic!("to hop co pha khong hop le: {khac:?}"),
    }
}

type ViTu = (&'static str, fn(&MigrationStatus, u64) -> bool);

const VI_TU: [ViTu; 11] = [
    ("qualifies_for_genesis_discovery", |m, s| m.qualifies_for_genesis_discovery(s)),
    ("should_bank_be_vote_only", |m, s| m.should_bank_be_vote_only(s)),
    ("should_report_commitment_or_root", |m, s| m.should_report_commitment_or_root(s)),
    ("should_root_during_startup", |m, s| m.should_root_during_startup(s)),
    ("should_publish_epoch_slots", |m, s| m.should_publish_epoch_slots(s)),
    ("should_respond_to_ancestor_hashes_requests", |m, s| m.should_respond_to_ancestor_hashes_requests(s)),
    ("should_send_votor_event", |m, s| m.should_send_votor_event(s)),
    ("should_send_first_shred", |m, s| m.should_send_first_shred(s)),
    ("should_have_alpenglow_ticks", |m, s| m.should_have_alpenglow_ticks(s)),
    ("should_allow_block_markers", |m, s| m.should_allow_block_markers(s)),
    ("should_use_double_merkle_block_id", |m, s| m.should_use_double_merkle_block_id(s)),
];

fn bang(m: &MigrationStatus, slots: &[(u64, &str)]) {
    println!(
        "  pha = {}; co: pre={} migration={} ready={} enabled={} full={}",
        pha(m),
        m.is_pre_feature_activation() as u8,
        m.is_in_migration() as u8,
        m.is_ready_to_enable() as u8,
        m.is_alpenglow_enabled() as u8,
        m.is_full_alpenglow_epoch() as u8
    );
    println!(
        "  migration_slot() = {:?}; eligible_genesis_block() = {:?}; genesis_block() = {:?}; shutdown_poh = {}",
        m.migration_slot(),
        m.eligible_genesis_block().map(|b| b.slot),
        m.genesis_block().map(|b| b.slot),
        m.shutdown_poh.load(Ordering::Acquire)
    );
    print!("  {:<44}", "vi tu \\ slot");
    for (s, nhan) in slots {
        print!(" {:>9}", format!("{s}{nhan}"));
    }
    println!();
    for (ten, f) in VI_TU {
        print!("  {ten:<44}");
        for (s, _) in slots {
            print!(" {:>9}", f(m, *s) as u8);
        }
        println!();
    }
}

/// ReplayStage gọi `enable_alpenglow` và chờ; PohService thấy cờ `shutdown_poh`, dừng và gọi
/// `poh_service_is_shutting_down`. Ở đây một luồng phụ đóng vai PohService.
fn bat_alpenglow(m: &Arc<MigrationStatus>) {
    let m2 = m.clone();
    let poh = std::thread::spawn(move || {
        while !m2.shutdown_poh.load(Ordering::Acquire) {
            std::thread::yield_now();
        }
        m2.poh_service_is_shutting_down();
    });
    m.enable_alpenglow(&AtomicBool::new(false));
    poh.join().unwrap();
}

fn hoang_loan(ten: &str, f: impl FnOnce() + std::panic::UnwindSafe) {
    let kq = std::panic::catch_unwind(f);
    println!("  {ten}: {}", if kq.is_err() { "panic" } else { "khong panic" });
}

fn main() {
    std::panic::set_hook(Box::new(|_| {})); // các panic dưới đây là chủ ý; không in ngăn xếp
    println!("== 1. Hang so (agave:votor-messages/src/migration.rs:67-97)");
    println!(
        "cau hinh bien dich: {}",
        if MIGRATION_SLOT_OFFSET == 5000 { "san xuat (khong bat dev-context-only-utils)" } else { "kiem thu (bat dev-context-only-utils)" }
    );
    println!("MIGRATION_SLOT_OFFSET = {MIGRATION_SLOT_OFFSET}");
    println!("GENESIS_VOTE_THRESHOLD = {GENESIS_VOTE_THRESHOLD} (Fraction::from_percentage(82))");
    println!("MIGRATION_MALICIOUS_THRESHOLD = {MIGRATION_MALICIOUS_THRESHOLD}");
    println!("GENESIS_VOTE_REFRESH = {} ms", GENESIS_VOTE_REFRESH.as_millis());
    println!("AG_MIGRATION_EPOCH_CREDIT = (Epoch::MAX, u64::MAX, u64::MAX): {}", AG_MIGRATION_EPOCH_CREDIT == (u64::MAX, u64::MAX, u64::MAX));
    println!("NUM_CONSECUTIVE_LEADER_SLOTS = {NUM_CONSECUTIVE_LEADER_SLOTS}");
    println!("cong alpenglow (agave_feature_set::alpenglow::id) = {}", agave_feature_set::alpenglow::id());
    println!("GENESIS_CERTIFICATE_ACCOUNT = find_program_address([\"carlgration\"], cong alpenglow) = {}", *GENESIS_CERTIFICATE_ACCOUNT);
    println!(
        "{MIGRATION_SLOT_OFFSET} slot x 0,4 s = {:.1} phut; x 0,2 s = {:.1} phut",
        MIGRATION_SLOT_OFFSET as f64 * 0.4 / 60.0,
        MIGRATION_SLOT_OFFSET as f64 * 0.2 / 60.0
    );

    let s_cd = SLOT_KICH_HOAT + MIGRATION_SLOT_OFFSET; // migration_slot S
    let g = s_cd - 3; // slot của khối genesis G (tổ tiên lớn nhất < S của khối super-OC)
    // Làm tròn lên bội của 4 để có một slot đầu cửa sổ lãnh đạo phía sau S.
    let dau_cua_so = (s_cd + 4) / 4 * 4;
    let slots: Vec<(u64, &str)> = vec![
        (SLOT_KICH_HOAT, "=A"),
        (g - 1, ""),
        (g, "=G"),
        (g + 1, ""),
        (g + 2, ""),
        (s_cd, "=S"),
        (s_cd + 1, ""),
        (dau_cua_so, ""),
        (dau_cua_so + 1, ""),
    ];
    println!("\n== 2. Nam pha: cong kich hoat o slot A = {SLOT_KICH_HOAT}, S = A + {MIGRATION_SLOT_OFFSET} = {s_cd}, G = {g}");
    println!("(G mod 4 = {}, (G+1) mod 4 = {}, S mod 4 = {}, {dau_cua_so} mod 4 = 0)", g % 4, (g + 1) % 4, s_cd % 4);
    let m = Arc::new(MigrationStatus::default());
    println!("-- pha 1: MigrationStatus::default()");
    bang(&m, &slots);
    let tra = m.record_feature_activation(SLOT_KICH_HOAT);
    println!("-- pha 2: record_feature_activation({SLOT_KICH_HOAT}) tra ve {tra}");
    bang(&m, &slots);
    let kg = khoi(g, "khoi genesis G");
    m.set_genesis_block(kg);
    println!("-- pha 2 (da tim thay G): set_genesis_block(slot {g})");
    bang(&m, &slots);
    m.set_genesis_certificate(chung_chi(kg));
    println!("-- pha 3: set_genesis_certificate(chung chi cho G)");
    bang(&m, &slots);
    bat_alpenglow(&m);
    println!("-- pha 4: enable_alpenglow (ReplayStage) + poh_service_is_shutting_down (PohService)");
    bang(&m, &slots);
    println!("  wait_for_migration_or_exit() tra ve khoi slot {:?}", m.wait_for_migration_or_exit(&AtomicBool::new(false)).map(|b| b.slot));
    m.alpenglow_rooted_new_epoch(1);
    println!("-- pha 5: alpenglow_rooted_new_epoch(1)");
    bang(&m, &slots);

    println!("\n== 3. Thu tu khac va cac truong hop bi chan");
    let m = MigrationStatus::default();
    m.record_feature_activation(SLOT_KICH_HOAT);
    m.set_genesis_certificate(chung_chi(kg));
    println!("  chung chi den truoc khoi: sau set_genesis_certificate pha = {}, eligible_genesis_block = {:?}", pha(&m), m.eligible_genesis_block().map(|b| b.slot));
    m.set_genesis_block(kg);
    println!("  sau set_genesis_block(G) pha = {}", pha(&m));
    let truoc = pha(&m);
    m.set_genesis_block(khoi(g - 1, "khoi khac"));
    println!("  set_genesis_block(khoi khac) khi da {truoc}: bo qua, pha = {}, genesis_block = {:?}", pha(&m), m.genesis_block().map(|b| b.slot));
    println!("  enable_alpenglow_during_startup() (PohService chua chay) tra ve G = {}; pha = {}", m.enable_alpenglow_during_startup(), pha(&m));
    hoang_loan("set_genesis_block khi PreFeatureActivation", move || MigrationStatus::default().set_genesis_block(kg));
    hoang_loan("record_feature_activation lan thu hai", || {
        let m = MigrationStatus::default();
        m.record_feature_activation(SLOT_KICH_HOAT);
        m.record_feature_activation(SLOT_KICH_HOAT);
    });
    hoang_loan("set_genesis_block voi slot = S (khong nho hon migration_slot)", move || {
        let m = MigrationStatus::default();
        m.record_feature_activation(SLOT_KICH_HOAT);
        m.set_genesis_block(khoi(s_cd, "khoi tai S"));
    });
    hoang_loan("set_genesis_block(G) sau do set_genesis_block(G') cung slot khac block id", move || {
        let m = MigrationStatus::default();
        m.record_feature_activation(SLOT_KICH_HOAT);
        m.set_genesis_block(kg);
        m.set_genesis_block(khoi(g, "khoi genesis khac"));
    });
    hoang_loan("khoi G da chon, chung chi Genesis cho khoi khac", move || {
        let m = MigrationStatus::default();
        m.record_feature_activation(SLOT_KICH_HOAT);
        m.set_genesis_block(kg);
        m.set_genesis_certificate(chung_chi(khoi(g, "khoi genesis khac")));
    });
    hoang_loan("alpenglow_rooted_new_epoch khi chua AlpenglowEnabled", || {
        let m = MigrationStatus::default();
        m.record_feature_activation(SLOT_KICH_HOAT);
        m.alpenglow_rooted_new_epoch(1);
    });

    println!("\n== 4. Khoi dong lai: MigrationStatus::initialize(root_epoch, slot kich hoat, chung chi, lich epoch)");
    let lich = EpochSchedule::without_warmup();
    let ky = lich.get_epoch(s_cd);
    println!("  lich epoch: {} slot moi epoch; S = {s_cd} thuoc epoch {ky}", lich.slots_per_epoch);
    for (ten, goc, kh, cc) in [
        ("chua kich hoat, khong chung chi", ky, None, None),
        ("da kich hoat, khong chung chi", ky, Some(SLOT_KICH_HOAT), None),
        ("da kich hoat, co chung chi, goc cung epoch voi S", ky, Some(SLOT_KICH_HOAT), Some(kg)),
        ("da kich hoat, co chung chi, goc o epoch sau", ky + 1, Some(SLOT_KICH_HOAT), Some(kg)),
    ] {
        let m = MigrationStatus::initialize(goc, kh, cc.map(|b| (*chung_chi(b)).clone()), &lich);
        println!("  {ten}: pha = {}, migration_slot = {:?}, shutdown_poh = {}", pha(&m), m.migration_slot(), m.shutdown_poh.load(Ordering::Acquire));
    }

    println!("\n== 5. Bai tap 4: pha AlpenglowEnabled voi G = 100");
    if MIGRATION_SLOT_OFFSET > 100 {
        let m = Arc::new(MigrationStatus::default());
        let s = m.record_feature_activation(0);
        let kg = khoi(100, "khoi genesis G = 100");
        m.set_genesis_block(kg);
        m.set_genesis_certificate(chung_chi(kg));
        bat_alpenglow(&m);
        println!("  cong kich hoat o slot 0, S = {s}, G = 100");
        bang(&m, &[(99, ""), (100, "=G"), (101, ""), (102, ""), (103, ""), (104, ""), (105, ""), (108, "")]);
    } else {
        println!("  bo qua: G = 100 khong nho hon migration_slot khi MIGRATION_SLOT_OFFSET = {MIGRATION_SLOT_OFFSET}");
    }
}
