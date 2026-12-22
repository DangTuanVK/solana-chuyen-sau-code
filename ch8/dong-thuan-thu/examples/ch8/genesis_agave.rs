//! Tìm khối genesis G của Alpenglow từ khối super-OC bằng mã thật:
//! `Tower::collect_vote_lockouts` tính `parent_is_super_oc` (agave:core/src/consensus.rs:549) và
//! `ReplayStage::compute_bank_stats` gọi `MigrationStatus::set_genesis_block`
//! (agave:core/src/replay_stage.rs:4691-4722). Phiếu là giao dịch TowerSync thật trong Bank
//! (`VoteSimulator::fill_bank_forks`). Cấu hình kiểm thử: MIGRATION_SLOT_OFFSET = 32.
use {
    agave_votor_messages::migration::{GENESIS_VOTE_THRESHOLD, MIGRATION_SLOT_OFFSET},
    dong_thuan_thu::*,
    solana_core::consensus::Tower,
    solana_pubkey::Pubkey,
    std::collections::HashMap,
    trees::tr,
};

/// Dựng chuỗi khối theo danh sách slot, tập `tap` bỏ phiếu cho mọi khối; trả về slot của G mà
/// compute_bank_stats tìm được (None nếu chưa tìm được) và việc block id có khớp Bank hay không.
fn tim_g(co_phan: &[u64], tap: &[usize], slots: &[u64]) -> (Option<u64>, bool, u64) {
    let (mut sim, nut) = cum(co_phan);
    let st = sim.bank_forks.read().unwrap().migration_status();
    let s_cd = st.record_feature_activation(0);
    let mut phieu: HashMap<Pubkey, Vec<u64>> = HashMap::new();
    for &i in tap {
        phieu.insert(nut[i], slots.to_vec());
    }
    let mut cay = tr(*slots.last().unwrap());
    for &s in slots[..slots.len() - 1].iter().rev() {
        let mut cha = tr(s);
        cha.push_front(cay);
        cay = cha;
    }
    let mut goc = tr(0u64);
    goc.push_front(cay);
    sim.fill_bank_forks(goc, &phieu, true);
    // simulate_vote chạy compute_bank_stats trên mọi Bank đã đóng băng; nút gọi là nút cuối danh sách.
    let mut tower = Tower::default();
    let _ = sim.simulate_vote(1, nut.last().unwrap(), &mut tower);
    let g = st.eligible_genesis_block();
    let khop = g
        .map(|b| sim.bank_forks.read().unwrap().get(b.slot).unwrap().block_id() == Some(b.block_id))
        .unwrap_or(false);
    (g.map(|b| b.slot), khop, s_cd)
}

pub fn chay() {
    println!("== Tim khoi genesis G tu khoi super-OC (cau hinh kiem thu: MIGRATION_SLOT_OFFSET = {MIGRATION_SLOT_OFFSET})");
    println!("GENESIS_VOTE_THRESHOLD = {GENESIS_VOTE_THRESHOLD}; cong kich hoat o slot 0 nen migration_slot S = {MIGRATION_SLOT_OFFSET}");
    println!("khoi N+1 chua phieu cua tap V cho khoi N; khoi N la super-OC khi co phan cua V >= 82% (Fraction, so sanh >=)");
    let day: Vec<u64> = (1..=35).collect();
    println!("-- chuoi lien tuc 0-1-...-35, nam nut A-E co phan 30/25/20/15/10");
    for tap in [vec![0usize, 1, 2, 3], vec![0, 1, 2, 4], vec![0, 1, 2], vec![0, 1, 3, 4], vec![0, 1, 2, 3, 4]] {
        let (ten, cp) = ten_tap(&tap, &CO_PHAN);
        let (g, khop, s) = tim_g(&CO_PHAN, &tap, &day);
        println!("  V = {ten:<11} = {cp:>3}%: eligible_genesis_block = {g:?} (S = {s}); block id trung Bank: {khop}");
    }
    println!("-- ranh gioi 82%, cum hai nut");
    for cp in [[82u64, 18], [81, 19], [83, 17]] {
        let (g, _, _) = tim_g(&cp, &[0], &day);
        println!("  co phan {}/{}; V = nut dau ({}%): eligible_genesis_block = {g:?}", cp[0], cp[1], cp[0]);
    }
    println!("-- do dai chuoi (V = {{A,B,C,D}} = 90%)");
    for cuoi in [31u64, 32, 33, 34] {
        let (g, _, _) = tim_g(&CO_PHAN, &[0, 1, 2, 3], &(1..=cuoi).collect::<Vec<u64>>());
        println!("  chuoi 0..{cuoi}: eligible_genesis_block = {g:?}");
    }
    println!("-- chuoi bo slot (V = 90%)");
    for (ten, slots) in [
        ("0..29, 33, 34 (bo 30, 31, 32)", (1..=29).chain([33, 34]).collect::<Vec<u64>>()),
        ("0..29, 33 (khoi 33 co cha la 29: khong lien ke)", (1..=29).chain([33]).collect()),
        ("0..30, 32, 33, 34 (bo 31)", (1..=30).chain([32, 33, 34]).collect()),
        ("0..31, 34, 35 (bo 32, 33)", (1..=31).chain([34, 35]).collect()),
    ] {
        let (g, _, _) = tim_g(&CO_PHAN, &[0, 1, 2, 3], &slots);
        println!("  chuoi {ten}: eligible_genesis_block = {g:?}");
    }
}
