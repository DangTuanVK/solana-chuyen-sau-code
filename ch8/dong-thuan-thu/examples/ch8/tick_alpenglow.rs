//! Phép kiểm tick thật của Agave (`verify_ticks`, agave:ledger/src/blockstore_processor.rs:536) ở
//! hai chế độ, `set_alpenglow_ticks` (:2028) và `PohRecorder::tick_alpenglow`
//! (agave:poh/src/poh_recorder.rs:1076).
use {
    agave_votor_messages::migration::MigrationStatus,
    dong_thuan_thu::*,
    solana_entry::{
        block_component::BlockFooterV1,
        entry::{self, Entry, entry_views_for_tests},
        poh::Poh,
        recorder_message::RecorderMessage,
    },
    solana_hash::Hash,
    solana_leader_schedule::SlotLeader,
    solana_ledger::{
        blockstore::Blockstore,
        blockstore_processor::{set_alpenglow_ticks, verify_ticks},
        leader_schedule_cache::LeaderScheduleCache,
    },
    solana_poh::poh_recorder::PohRecorder,
    solana_poh_config::PohConfig,
    solana_runtime::{bank::Bank, genesis_utils::create_genesis_config},
    std::sync::{Arc, atomic::AtomicBool},
};

fn kiem(bank: &Bank, es: &[Entry], day: bool, st: &MigrationStatus) -> String {
    let views = entry_views_for_tests(es.to_vec());
    let mut dem = 0u64;
    match verify_ticks(bank, &views, day, &mut dem, st) {
        Ok(()) => "Ok".to_string(),
        Err(e) => format!("Err({e:?})"),
    }
}

fn tom_tat(es: &[Entry]) -> String {
    let v: Vec<String> = es.iter().map(|e| format!("{}{}", e.num_hashes, if e.is_tick() { "t" } else { "g" })).collect();
    format!("[{}]", v.join(","))
}

/// Bank con ở slot 1 của một khối nguyên thủy kiểm thử với tham số PoH cho trước.
fn bank_slot_1(ticks_per_slot: u64, hashes_per_tick: Option<u64>) -> Arc<Bank> {
    let mut g = create_genesis_config(1_000_000_000).genesis_config;
    g.ticks_per_slot = ticks_per_slot;
    g.poh_config.hashes_per_tick = hashes_per_tick;
    let b0 = Arc::new(Bank::new_for_tests(&g));
    b0.fill_bank_with_ticks_for_tests();
    b0.freeze();
    Arc::new(Bank::new_from_parent(b0, SlotLeader::default(), 1))
}

pub fn chay() {
    println!("== 1. verify_ticks, khoi TowerBFT: Bank co ticks_per_slot = {TICKS_PER_SLOT}, hashes_per_tick = {HASHES_PER_TICK}; MigrationStatus::default()");
    let bank = bank_slot_1(TICKS_PER_SLOT, Some(HASHES_PER_TICK));
    println!(
        "bank slot {}: ticks_per_slot = {}, hashes_per_tick = {:?}, tick_height = {}, max_tick_height = {}",
        bank.slot(), bank.ticks_per_slot(), bank.hashes_per_tick(), bank.tick_height(), bank.max_tick_height()
    );
    let truoc = MigrationStatus::default();
    let es = slot_entry_that();
    let h0 = hat_giong();
    let tick = |prev: &Hash, n: u64| Entry { num_hashes: n, hash: entry::next_hash(prev, n, &[]), transactions: vec![] };
    println!("  slot thu nho {} (g = entry co giao dich, t = tick), slot day: {}", tom_tat(&es), kiem(&bank, &es, true, &truoc));
    println!("  cung chuoi, slot chua day (slot_full = false): {}", kiem(&bank, &es, false, &truoc));
    println!("  bo tick cuoi {}, slot day: {}", tom_tat(&es[..2]), kiem(&bank, &es[..2], true, &truoc));
    println!("  bo tick cuoi, slot chua day: {} (chua du tick nhung khoi con tiep)", kiem(&bank, &es[..2], false, &truoc));
    let mut them = es.clone();
    them.push(tick(&es[2].hash, 4));
    println!("  them tick thu ba {}: {}", tom_tat(&them), kiem(&bank, &them, true, &truoc));
    let dao = vec![es[1].clone(), es[2].clone(), es[0].clone()];
    println!("  entry giao dich dung sau tick cuoi {}: {}", tom_tat(&dao), kiem(&bank, &dao, true, &truoc));
    let mut sai = es.clone();
    sai[2].num_hashes = 3;
    println!("  tick cuoi co num_hashes = 3 {}: {}", tom_tat(&sai), kiem(&bank, &sai, true, &truoc));
    let mut sai = es.clone();
    sai[1].num_hashes = 0;
    println!("  tick dau co num_hashes = 0 {}: {}", tom_tat(&sai), kiem(&bank, &sai, true, &truoc));
    let mut sai = es.clone();
    sai[0].hash = Hash::default();
    println!("  sua hash cua entry 0 (so bam van dung): {} (verify_ticks chi dem, khong kiem chuoi bam)", kiem(&bank, &sai, true, &truoc));
    let (_, muc_a) = khoi_alpentick();
    let alp: Vec<Entry> = vec![Entry { num_hashes: 1, hash: muc_a[2].hash, transactions: vec![] }];
    println!("  khoi kieu Alpenglow {} dua vao Bank TowerBFT nay: {}", tom_tat(&alp), kiem(&bank, &alp, true, &truoc));

    println!("\n== 2. verify_ticks, khoi Alpenglow: Bank mac dinh, MigrationStatus::post_migration_status() (G = slot 0)");
    let sau = MigrationStatus::post_migration_status();
    let bank = bank_slot_1(64, None);
    println!(
        "bank slot {}: ticks_per_slot = {}, tick_height = {}, max_tick_height = {}; should_have_alpenglow_ticks(1) = {}",
        bank.slot(), bank.ticks_per_slot(), bank.tick_height(), bank.max_tick_height(), sau.should_have_alpenglow_ticks(1)
    );
    let t1 = tick(&h0, 1);
    println!("  truoc set_alpenglow_ticks, khoi mot tick [1t], slot day: {}", kiem(&bank, &[t1.clone()], true, &sau));
    set_alpenglow_ticks(&bank, &truoc);
    println!("set_alpenglow_ticks voi trang thai truoc chuyen doi: tick_height = {} (khong doi)", bank.tick_height());
    set_alpenglow_ticks(&bank, &sau);
    println!("set_alpenglow_ticks voi trang thai sau chuyen doi: tick_height = {} = max_tick_height - 1", bank.tick_height());
    println!("  khoi mot tick [1t], slot day: {}", kiem(&bank, &[t1.clone()], true, &sau));
    println!("  khoi mot tick [1t], slot chua day: {}", kiem(&bank, &[t1.clone()], false, &sau));
    let tx = giao_dich(0);
    let mut p = Poh::new(h0, None);
    let m = entry::hash_transactions(&[tx.clone().into()]);
    let g1 = p.record(m).unwrap();
    let tk = p.tick().unwrap();
    let khoi = vec![
        Entry { num_hashes: g1.num_hashes, hash: g1.hash, transactions: vec![tx.clone().into()] },
        Entry { num_hashes: tk.num_hashes, hash: tk.hash, transactions: vec![] },
    ];
    println!("  khoi mot entry giao dich va alpentick {}: {}", tom_tat(&khoi), kiem(&bank, &khoi, true, &sau));
    println!("  chi entry giao dich, slot chua day {}: {}", tom_tat(&khoi[..1]), kiem(&bank, &khoi[..1], false, &sau));
    println!("  chi entry giao dich, khong co tick, slot day [1g]: {}", kiem(&bank, &khoi[..1], true, &sau));
    let t2 = tick(&h0, 2);
    println!("  tick co num_hashes = 2 [2t]: {}", kiem(&bank, &[t2], true, &sau));
    let mut k2 = khoi.clone();
    k2[0].num_hashes = 2;
    println!("  entry giao dich co num_hashes = 2 {}: {}", tom_tat(&k2), kiem(&bank, &k2, true, &sau));
    let hai = vec![t1.clone(), tick(&t1.hash, 1)];
    println!("  hai tick [1t,1t]: {}", kiem(&bank, &hai, true, &sau));
    println!("  slot thu nho kieu TowerBFT {}: {}", tom_tat(&es), kiem(&bank, &es, true, &sau));
    println!("  cung Bank (tick_height = max - 1) nhung trang thai truoc chuyen doi, khoi [1t]: {} (hashes_per_tick = None: khong kiem so bam)", kiem(&bank, &[t1], true, &truoc));

    println!("\n== 3. PohRecorder::enable_alpenglow va tick_alpenglow");
    let tmp = std::env::var("DONG_THUAN_THU_TMP").map(std::path::PathBuf::from).unwrap_or_else(|_| std::env::temp_dir());
    let thu_muc = tempfile::tempdir_in(tmp).unwrap();
    let blockstore = Arc::new(Blockstore::open(thu_muc.path()).unwrap());
    let g = solana_ledger::genesis_utils::create_genesis_config(2).genesis_config;
    let bank = Arc::new(Bank::new_for_tests(&g));
    let prev = bank.last_blockhash();
    let (mut rec, nhan) = PohRecorder::new(
        bank.tick_height(),
        prev,
        bank.clone(),
        Some((4, 4)),
        bank.ticks_per_slot(),
        blockstore,
        &Arc::new(LeaderScheduleCache::new_from_bank(&bank)),
        &PohConfig::default(),
        Arc::new(AtomicBool::default()),
    );
    println!("PohConfig::default().hashes_per_tick = {:?}; bank.hashes_per_tick() = {:?}", PohConfig::default().hashes_per_tick, bank.hashes_per_tick());
    rec.enable_alpenglow();
    bank.set_tick_height(bank.max_tick_height() - 1);
    println!("bank slot {}: tick_height = {} (dat bang max - 1), max_tick_height = {}", bank.slot(), bank.tick_height(), bank.max_tick_height());
    rec.set_bank_for_test(bank.clone());
    println!("truoc tick_alpenglow: recorder.tick_height() = {}, has_bank = {}", rec.tick_height(), rec.has_bank());
    // Replay đóng băng Bank khi tick cuối được đăng ký; tick_alpenglow chờ việc đó để điền bank_hash vào chân khối.
    let b2 = bank.clone();
    let dong_bang = std::thread::spawn(move || {
        while b2.tick_height() < b2.max_tick_height() {
            std::hint::spin_loop();
        }
        b2.freeze();
    });
    let chan = BlockFooterV1 {
        bank_hash: Hash::default(),
        block_producer_time_nanos: 0,
        block_user_agent: b"dong-thuan-thu".to_vec(),
        block_final_cert: None,
        skip_reward_cert: None,
        notar_reward_cert: None,
    };
    let kq = rec.tick_alpenglow(bank.max_tick_height(), chan);
    dong_bang.join().unwrap();
    println!("tick_alpenglow(max_tick_height = {}) -> {}", bank.max_tick_height(), if kq.is_ok() { "Ok" } else { "Err" });
    let mut i = 0;
    while let Ok((b, (msg, cao))) = nhan.try_recv() {
        i += 1;
        match msg {
            RecorderMessage::Entry(e) => println!(
                "  thong diep {i}: Entry, tick_height = {cao}, num_hashes = {}, so giao dich = {}, hash == SHA-256(blockhash cu): {}, hash == bank.last_blockhash(): {}",
                e.num_hashes,
                e.transactions.len(),
                e.hash == solana_sha256_hasher::hash(prev.as_ref()),
                e.hash == b.last_blockhash()
            ),
            RecorderMessage::Marker(m) => {
                let s = format!("{m:?}");
                println!(
                    "  thong diep {i}: Marker (chan khoi), tick_height = {cao}; chua bank_hash cua Bank da dong bang: {}",
                    s.contains(&format!("{:?}", b.hash()))
                );
            }
            RecorderMessage::SlotStart => println!("  thong diep {i}: SlotStart"),
        }
    }
    println!("sau tick_alpenglow: bank.tick_height() = {}, bank.is_frozen() = {}, recorder.has_bank() = {}, recorder.tick_height() = {}", bank.tick_height(), bank.is_frozen(), rec.has_bank(), rec.tick_height());
}
