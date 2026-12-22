//! Kiểm thử khẳng định các con số chính của chương 8 trên mã thật của Agave v4.5.0.
use {
    agave_votor_messages::migration::{GENESIS_VOTE_THRESHOLD, MIGRATION_SLOT_OFFSET, MigrationStatus},
    dong_thuan_thu::*,
    solana_core::{
        consensus::{SWITCH_FORK_THRESHOLD, ThresholdDecision, Tower, VOTE_THRESHOLD_DEPTH, VotedStakes},
        replay_stage::{DUPLICATE_THRESHOLD, HeaviestForkFailures},
    },
    solana_entry::{
        entry::{self, Entry, EntrySlice, EntrySliceTickCheck, entry_views_for_tests},
        poh::Poh,
    },
    solana_hash::Hash,
    solana_leader_schedule::SlotLeader,
    solana_ledger::{
        block_error::BlockError,
        blockstore_processor::{set_alpenglow_ticks, verify_ticks},
    },
    solana_pubkey::Pubkey,
    solana_runtime::{bank::Bank, commitment::VOTE_THRESHOLD_SIZE, genesis_utils::create_genesis_config},
    std::{
        collections::{HashMap, HashSet},
        sync::Arc,
    },
    trees::tr,
};

#[test]
fn hang_so() {
    use solana_clock::*;
    assert_eq!(DEFAULT_TICKS_PER_SLOT, 64);
    assert_eq!(DEFAULT_HASHES_PER_SECOND, 10_000_000);
    assert_eq!(DEFAULT_HASHES_PER_TICK_400_MS * DEFAULT_TICKS_PER_SLOT, 4_000_000);
    assert_eq!(DEFAULT_HASHES_PER_TICK_200_MS * DEFAULT_TICKS_PER_SLOT, 2_000_000);
    assert_eq!((DEFAULT_HASHES_PER_TICK_400_MS, DEFAULT_HASHES_PER_TICK_200_MS), (62_500, 31_250));
    use solana_vote_program::vote_state::*;
    assert_eq!((MAX_LOCKOUT_HISTORY, INITIAL_LOCKOUT), (31, 2));
    assert_eq!((VOTE_CREDITS_GRACE_SLOTS, VOTE_CREDITS_MAXIMUM_PER_SLOT), (2, 16));
    assert_eq!(VOTE_THRESHOLD_DEPTH, 8);
    assert_eq!(VOTE_THRESHOLD_SIZE, 2.0 / 3.0);
    assert_eq!(SWITCH_FORK_THRESHOLD, 0.38);
    assert_eq!(DUPLICATE_THRESHOLD, 0.52);
    assert_eq!(GENESIS_VOTE_THRESHOLD.to_string(), "0.82");
    // Gói gốc bật dev-context-only-utils; cấu hình sản xuất (5000) được gói chuyen-doi in ra.
    assert_eq!(MIGRATION_SLOT_OFFSET, 32);
}

#[test]
fn poh_chuoi_thu_nho() {
    let h0 = hat_giong();
    assert_eq!(hex(h0), "caa1630b91357ae29e2e0c0b94d881d277c6d4397b3cf6f6ff9882b19bf0777a");
    let s = slot_mot_lan_ghi();
    let nh: Vec<u64> = s.muc.iter().map(|m| m.num_hashes).collect();
    assert_eq!(nh, [2, 2, 4]);
    assert_eq!(hex(s.muc[0].hash), "531cc11524b81aaef33705658c516b55b5f3ac26b9a68ad935d9c68240f97b2d");
    assert_eq!(hex(s.muc[2].hash), "5172d5bc6fda808874adc7dedfe9edc8aa84217519e4ab8dd5b1045e21104f91");
    assert!(kiem_chuoi(&h0, &s.muc).iter().all(|x| *x));
    // Slot không ghi: tick đầu là h4, tick cuối là h8 của chuỗi băm thuần.
    let mut p = Poh::new(h0, None);
    p.hash(4);
    let k = dung_slot(h0, &[]);
    assert_eq!(k.muc[0].hash, p.hash);
    assert_eq!(hex(k.muc[1].hash), "f20a67c042a01c1622f11f7ef146bf850b1cdca2370fce8979750ea45e0c4117");
}

#[test]
fn poh_record_tra_none() {
    let mut p = Poh::new(hat_giong(), Some(HASHES_PER_TICK));
    assert!(p.hash(100)); // chỉ băm 3 lần
    assert!(p.record(mixin(0)).is_none());
    assert_eq!(p.tick().unwrap().num_hashes, 4);
    assert_eq!(p.record(mixin(0)).unwrap().num_hashes, 1);
    let s = slot_hai_lan_ghi();
    assert_eq!(s.so_lan_tu_choi, 1);
    assert_eq!(s.muc.iter().map(|m| (m.num_hashes, m.loai())).collect::<Vec<_>>(), [(3, "ghi"), (1, "tick"), (1, "ghi"), (3, "tick")]);
    let s = slot_hai_lan_ghi_lien_tiep();
    assert_eq!(s.muc.iter().map(|m| m.num_hashes).collect::<Vec<_>>(), [2, 1, 1, 4]);
    // Ghi ở cuối tick cuối: slot hết, không có entry ghi.
    let s = dung_slot(hat_giong(), &[LanGhi { tick: 1, sau_bam: 3, mixin: mixin(0) }]);
    assert_eq!(s.muc.len(), 2);
}

#[test]
fn poh_sua_mot_byte() {
    let h0 = hat_giong();
    let s = slot_mot_lan_ghi();
    let sua = |i: usize| {
        let mut m = s.muc.clone();
        let mut b = m[i].hash.to_bytes();
        b[0] ^= 1;
        m[i].hash = Hash::new_from_array(b);
        kiem_chuoi(&h0, &m)
    };
    assert_eq!(sua(0), [false, false, true]);
    assert_eq!(sua(1), [true, false, false]);
    assert_eq!(sua(2), [true, true, false]);
}

#[test]
fn entry_that_va_kiem() {
    let h0 = hat_giong();
    let es = slot_entry_that();
    assert!(es.verify_cpu(&h0).status());
    let mut dem = 0;
    assert!(es.verify_tick_hash_count(&mut dem, HASHES_PER_TICK));
    assert_eq!(es.tick_count(), 2);
    assert_eq!(entry::next_entry(&h0, 2, vec![giao_dich(0)]).hash, es[0].hash);
    assert_eq!(hex(es[2].hash), "d3ea4da87c1785939c8a1e2bab3ed3cad15a4fdea8aa4fc94cf0afea149d4cc0");
    let mut sai = es.clone();
    let mut b: [u8; 64] = sai[0].transactions[0].signatures[0].into();
    b[5] ^= 1;
    sai[0].transactions[0].signatures[0] = b.into();
    assert!(!sai.verify_cpu(&h0).status());
    assert!(!sai[0].verify(&h0) && sai[1].verify(&sai[0].hash));
}

#[test]
fn alpentick_va_verify_ticks() {
    let bank_slot_1 = |tps: u64, hpt: Option<u64>| {
        let mut g = create_genesis_config(1_000_000_000).genesis_config;
        g.ticks_per_slot = tps;
        g.poh_config.hashes_per_tick = hpt;
        let b0 = Arc::new(Bank::new_for_tests(&g));
        b0.fill_bank_with_ticks_for_tests();
        b0.freeze();
        Bank::new_from_parent(b0, SlotLeader::default(), 1)
    };
    let kiem = |bank: &Bank, es: &[Entry], st: &MigrationStatus| {
        let mut dem = 0;
        verify_ticks(bank, &entry_views_for_tests(es.to_vec()), true, &mut dem, st)
    };
    let truoc = MigrationStatus::default();
    let sau = MigrationStatus::post_migration_status();
    // TowerBFT thu nhỏ.
    let bank = bank_slot_1(TICKS_PER_SLOT, Some(HASHES_PER_TICK));
    let es = slot_entry_that();
    assert!(kiem(&bank, &es, &truoc).is_ok());
    assert!(matches!(kiem(&bank, &es[..2], &truoc), Err(BlockError::TooFewTicks)));
    // Alpenglow: một tick num_hashes = 1.
    let bank = bank_slot_1(64, None);
    let t1 = Entry { num_hashes: 1, hash: entry::next_hash(&hat_giong(), 1, &[]), transactions: vec![] };
    assert!(matches!(kiem(&bank, &[t1.clone()], &sau), Err(BlockError::TooFewTicks)));
    set_alpenglow_ticks(&bank, &sau);
    assert_eq!((bank.tick_height(), bank.max_tick_height()), (127, 128));
    assert!(kiem(&bank, &[t1.clone()], &sau).is_ok());
    let t2 = Entry { num_hashes: 2, hash: entry::next_hash(&hat_giong(), 2, &[]), transactions: vec![] };
    assert!(matches!(kiem(&bank, &[t2], &sau), Err(BlockError::InvalidTickHashCount)));
    assert!(matches!(kiem(&bank, &[t1.clone(), t1], &sau), Err(BlockError::TooManyTicks)));
    let (_, muc) = khoi_alpentick();
    assert!(muc.iter().all(|m| m.num_hashes == 1));
}

#[test]
fn thap_phieu_1_2_3_4_9() {
    let mut t = Tower::default();
    let kq = bo_phieu(&mut t, &[1, 2, 3, 4, 9]);
    assert_eq!(kq[3].1, [(1, 4), (2, 3), (3, 2), (4, 1)]);
    assert_eq!(kq[4].1, [(1, 4), (2, 3), (9, 1)]);
    let mut t = Tower::default();
    bo_phieu(&mut t, &[1, 2, 3, 4]);
    let het: Vec<u64> = khoa_cua_thap(&t).iter().map(|l| l.last_locked_out_slot()).collect();
    assert_eq!(het, [17, 10, 7, 6]);
    let kq = bo_phieu(&mut t, &[5, 6, 7, 8]);
    assert_eq!(kq[3].1, [(1, 8), (2, 7), (3, 6), (4, 5), (5, 4), (6, 3), (7, 2), (8, 1)]);
    assert_eq!(khoa_cua_thap(&t)[0].last_locked_out_slot(), 257);
}

#[test]
fn thap_32_phieu_va_khoa() {
    let mut t = Tower::default();
    let kq = bo_phieu(&mut t, &(1..=32).collect::<Vec<u64>>());
    assert!(kq[..31].iter().all(|x| x.2.is_none()));
    assert_eq!(kq[31].2, Some(1));
    assert_eq!((t.root(), kq[31].1.len(), kq[31].1[0]), (1, 31, (2, 31)));
    // Bài toán 1: nhánh mới tách từ slot 2.
    let mut t = Tower::default();
    bo_phieu(&mut t, &[1, 2, 3, 4]);
    let to_tien: HashSet<u64> = [0, 1, 2].into_iter().collect();
    let khoa: Vec<bool> = (5..=9).map(|s| t.is_locked_out(s, &to_tien)).collect();
    assert_eq!(khoa, [true, true, true, false, false]);
    assert_eq!(bo_phieu(&mut t, &[8])[0].1, [(1, 4), (2, 3), (8, 1)]);
}

#[test]
fn credit_theo_do_tre_1_den_20() {
    let c: Vec<u64> = (1..=20).map(credit_theo_do_tre).collect();
    assert_eq!(c, [16, 16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1, 1, 1]);
    assert_eq!(credit_theo_do_tre(0), 1);
}

#[test]
fn nguong_bo_phieu_hai_phan_ba() {
    let mut t = Tower::default();
    bo_phieu(&mut t, &(1..=9).collect::<Vec<u64>>());
    let thu = |slot: u64, cp: u64, tong: u64| {
        let mut vs = VotedStakes::default();
        for s in 1..=slot {
            vs.insert(s, cp);
        }
        t.check_vote_stake_thresholds(slot, &vs, tong)
    };
    assert!(thu(10, 75, 100).is_empty());
    assert!(thu(10, 70, 100).is_empty());
    assert_eq!(thu(10, 65, 100), [ThresholdDecision::FailedThreshold(8, 65)]);
    assert_eq!(thu(10, 55, 100), [ThresholdDecision::FailedThreshold(8, 55)]);
    assert_eq!(thu(10, 66, 99), [ThresholdDecision::FailedThreshold(8, 66)]); // đúng 2/3: chưa đủ
    assert!(thu(10, 67, 100).is_empty());
    assert!(thu(12, 10, 100).is_empty()); // lối tắt: conf của phiếu độ sâu 8 không đổi
    assert_eq!(thu(10, 10, 100).len(), 3);
}

#[test]
fn nguong_doi_nhanh_38() {
    let thu = |co_phan: &[u64], toi_i: usize, tap: &[usize]| {
        let (mut sim, nut) = cum(co_phan);
        let mut phieu: HashMap<Pubkey, Vec<u64>> = HashMap::new();
        for &i in tap {
            phieu.insert(nut[i], vec![46]);
        }
        let cay = tr(0u64) / (tr(1) / (tr(2) / (tr(10) / (tr(11) / (tr(12) / (tr(13) / tr(14))))) / (tr(43) / (tr(44) / (tr(45) / tr(46))))));
        sim.fill_bank_forks(cay, &phieu, true);
        let mut tower = Tower::default();
        assert!(sim.simulate_vote(14, &nut[toi_i], &mut tower).is_empty());
        let mut kq = sim.create_and_vote_new_branch(46, 47, &phieu, &[47].into_iter().collect(), &nut[toi_i], &mut tower);
        (kq.remove(&47).unwrap(), tower.last_voted_slot())
    };
    assert_eq!(thu(&CO_PHAN, 2, &[0, 4]), (vec![], Some(47))); // {A,E} = 40%
    assert_eq!(thu(&CO_PHAN, 2, &[1, 4]), (vec![HeaviestForkFailures::FailedSwitchThreshold(47, 35_000, 100_000)], Some(14)));
    assert_eq!(thu(&[38, 39, 3, 20], 3, &[0]), (vec![HeaviestForkFailures::FailedSwitchThreshold(47, 38_000, 100_000)], Some(14)));
    assert_eq!(thu(&[38, 39, 3, 20], 3, &[1]), (vec![], Some(47)));
}

#[test]
fn khoi_genesis_tu_super_oc() {
    let tim = |co_phan: &[u64], tap: &[usize], slots: Vec<u64>| {
        let (mut sim, nut) = cum(co_phan);
        let st = sim.bank_forks.read().unwrap().migration_status();
        assert_eq!(st.record_feature_activation(0), 32);
        let mut phieu: HashMap<Pubkey, Vec<u64>> = HashMap::new();
        for &i in tap {
            phieu.insert(nut[i], slots.clone());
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
        let _ = sim.simulate_vote(1, nut.last().unwrap(), &mut Tower::default());
        st.eligible_genesis_block().map(|b| b.slot)
    };
    assert_eq!(tim(&CO_PHAN, &[0, 1, 2, 3], (1..=34).collect()), Some(31)); // 90%
    assert_eq!(tim(&CO_PHAN, &[0, 1, 2, 4], (1..=34).collect()), Some(31)); // 85%
    assert_eq!(tim(&CO_PHAN, &[0, 1, 2], (1..=34).collect()), None); // 75%
    assert_eq!(tim(&[82, 18], &[0], (1..=34).collect()), Some(31)); // đúng 82%: đủ
    assert_eq!(tim(&[81, 19], &[0], (1..=34).collect()), None);
    assert_eq!(tim(&CO_PHAN, &[0, 1, 2, 3], (1..=32).collect()), None);
    assert_eq!(tim(&CO_PHAN, &[0, 1, 2, 3], (1..=29).chain([33, 34]).collect()), Some(29));
}

#[test]
fn vi_tu_chuyen_doi_cau_hinh_kiem_thu() {
    // Trạng thái sau chuyển đổi của kiểm thử: AlpenglowEnabled với G = slot 0.
    let m = MigrationStatus::post_migration_status();
    assert!(m.is_alpenglow_enabled() && !m.is_full_alpenglow_epoch());
    assert!(!m.should_use_double_merkle_block_id(0) && m.should_use_double_merkle_block_id(1));
    let fs: Vec<bool> = (0..=5).map(|s| m.should_send_first_shred(s)).collect();
    assert_eq!(fs, [false, true, false, false, true, false]);
    assert!(m.should_publish_epoch_slots(0) && !m.should_publish_epoch_slots(1));
    let m = MigrationStatus::default();
    assert_eq!(m.record_feature_activation(1000), 1032);
    assert!(m.should_bank_be_vote_only(1032) && !m.should_bank_be_vote_only(1031));
    assert!(m.qualifies_for_genesis_discovery(1033) && !m.qualifies_for_genesis_discovery(1032));
}
