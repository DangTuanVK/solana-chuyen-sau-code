//! Ngưỡng bỏ phiếu 2/3 ở độ sâu 8 và ngưỡng đổi nhánh 38% bằng mã thật của solana-core:
//! `Tower::check_vote_stake_thresholds` (agave:core/src/consensus.rs:1376) gọi trực tiếp, và
//! `Tower::check_switch_threshold` (:1282, pub(crate)) quan sát qua
//! `VoteSimulator::simulate_vote` → `select_vote_and_reset_forks` (fork_choice.rs:410).
use {
    dong_thuan_thu::*,
    solana_core::{
        consensus::{SWITCH_FORK_THRESHOLD, Tower, VOTE_THRESHOLD_DEPTH, VotedStakes},
        replay_stage::{DUPLICATE_LIVENESS_THRESHOLD, DUPLICATE_THRESHOLD, SUPERMINORITY_THRESHOLD},
    },
    solana_pubkey::Pubkey,
    solana_runtime::commitment::VOTE_THRESHOLD_SIZE,
    std::collections::HashMap,
    trees::tr,
};

pub fn chay() {
    println!("== 1. Hang so");
    println!("VOTE_THRESHOLD_DEPTH = {VOTE_THRESHOLD_DEPTH} (agave:core/src/consensus.rs:161)");
    println!("VOTE_THRESHOLD_SIZE = {VOTE_THRESHOLD_SIZE:?} (f64 cua 2/3; agave:runtime/src/commitment.rs)");
    println!("SWITCH_FORK_THRESHOLD = {SWITCH_FORK_THRESHOLD:?} (consensus.rs:162)");
    println!("SUPERMINORITY_THRESHOLD = {SUPERMINORITY_THRESHOLD:?} (agave:core/src/replay_stage.rs:135)");
    println!("DUPLICATE_LIVENESS_THRESHOLD = {DUPLICATE_LIVENESS_THRESHOLD:?} (replay_stage.rs:137)");
    println!("DUPLICATE_THRESHOLD = 1 - SWITCH_FORK_THRESHOLD - DUPLICATE_LIVENESS_THRESHOLD = {DUPLICATE_THRESHOLD:?} (replay_stage.rs:138)");
    println!("phep so cua ma: co_phan as f64 / tong as f64 > nguong (bat dang thuc chat)");
    for (a, b) in [(2u64, 3u64), (66, 100), (67, 100), (66_666_666, 100_000_000), (66_666_667, 100_000_000)] {
        println!("  {a}/{b} > VOTE_THRESHOLD_SIZE: {}", (a as f64 / b as f64) > VOTE_THRESHOLD_SIZE);
    }
    for (a, b) in [(38u64, 100u64), (39, 100), (40, 100), (19, 50), (380_001, 1_000_000)] {
        println!("  {a}/{b} > SWITCH_FORK_THRESHOLD: {}", (a as f64 / b as f64) > SWITCH_FORK_THRESHOLD);
    }
    for (a, b) in [(52u64, 100u64), (53, 100)] {
        println!("  {a}/{b} > DUPLICATE_THRESHOLD: {}", (a as f64 / b as f64) > DUPLICATE_THRESHOLD);
    }

    println!("\n== 2. Tower::check_vote_stake_thresholds: thap da co phieu 1..9, xet phieu slot 10");
    println!("sau khi them phieu 10 thap co 10 phieu; phieu o do sau 8 (nth_recent_lockout(8)) la slot 2;");
    println!("voted_stakes[2] = co phan da bo phieu cho slot 2 hoac hau due. Tong co phan = 100.");
    let mut tower = Tower::default();
    bo_phieu(&mut tower, &(1..=9).collect::<Vec<u64>>());
    let thu = |tower: &Tower, slot: u64, cp: u64, tong: u64| {
        let mut vs = VotedStakes::default();
        for s in 1..=slot {
            vs.insert(s, cp);
        }
        tower.check_vote_stake_thresholds(slot, &vs, tong)
    };
    for tap in [vec![0usize, 1, 2], vec![0, 1, 3], vec![0, 1, 4], vec![0, 2, 3], vec![1, 2, 3], vec![0, 1], vec![0, 2, 3, 4], vec![0, 4], vec![0], vec![4]] {
        let (ten, cp) = ten_tap(&tap, &CO_PHAN);
        let kq = thu(&tower, 10, cp, 100);
        let do_sau_8 = !kq.iter().any(|d| matches!(d, solana_core::consensus::ThresholdDecision::FailedThreshold(8, _)));
        println!("  {ten:<10} = {cp:>2}%: {} ; ket qua = {kq:?}", if do_sau_8 { "qua nguong do sau 8" } else { "KHONG qua nguong do sau 8" });
    }
    println!("  ranh gioi: 66/99 (dung 2/3) -> {:?}; 67/100 -> {:?}; 2/3 -> {:?}", thu(&tower, 10, 66, 99), thu(&tower, 10, 67, 100), thu(&tower, 10, 2, 3));
    println!("  (FailedThreshold(do sau, co phan quan sat); do sau 4 va 5 voi nguong 38% chi de ghi nhan, khong chan phieu: fork_choice.rs:364)");
    let vs = VotedStakes::default();
    println!("  khong co muc voted_stakes nao (chua thay phieu tren nhanh): {:?}", tower.check_vote_stake_thresholds(10, &vs, 100));
    let mut t3 = Tower::default();
    bo_phieu(&mut t3, &[1, 2, 3]);
    println!("  thap moi co 3 phieu, xet slot 4 voi 0% co phan: {:?} (thap chua du sau: qua)", thu(&t3, 4, 0, 100));
    println!("  loi tat: thap 1..9, xet slot 12 (chi go phieu 9; phieu do sau 8 la slot 1, conf 9 khong doi) voi 10% co phan: {:?}", thu(&tower, 12, 10, 100));
    println!("           cung co phan 10% xet slot 10 (conf cua phieu do sau 8 tang): {:?}", thu(&tower, 10, 10, 100));

    println!("\n== 3. Nguong bo phieu qua ReplayStage::compute_bank_stats (phieu that trong Bank)");
    println!("chuoi 0-1-...-11; nut E (10%) bo phieu 1..8 bang thap rieng (khong ha canh), tap S bo phieu moi slot 1..9;");
    println!("phieu slot 9 la phieu thu 9 cua thap, nen phieu o do sau 8 la slot 1: lan dau nguong 2/3 duoc xet.");
    println!("simulate_vote(9) tra ve danh sach ly do khong bo phieu duoc (rong = bo phieu duoc).");
    for tap in [vec![0usize, 1, 2], vec![0, 1, 3], vec![0, 2, 3], vec![0, 1], vec![0, 1, 4]] {
        let (mut sim, nut) = cum(&CO_PHAN);
        let toi = nut[4];
        let mut phieu: HashMap<Pubkey, Vec<u64>> = HashMap::new();
        for &i in &tap {
            phieu.insert(nut[i], (1..=9).collect());
        }
        let mut cay = tr(11u64);
        for s in (0..=10u64).rev() {
            let mut cha = tr(s);
            cha.push_front(cay);
            cay = cha;
        }
        sim.fill_bank_forks(cay, &phieu, true);
        let mut tower = Tower::default();
        for s in 1..=8u64 {
            let loi = sim.simulate_vote(s, &toi, &mut tower);
            assert!(loi.is_empty(), "slot {s}: {loi:?}");
        }
        let loi = sim.simulate_vote(9, &toi, &mut tower);
        let (ten, cp) = ten_tap(&tap, &CO_PHAN);
        println!("  S = {ten:<8} = {cp}%: simulate_vote(9) = {loi:?}; phieu cuoi cua thap = {:?}", tower.last_voted_slot());
    }
    println!("  (FailedThreshold(slot, do sau, co phan quan sat, tong co phan); don vi lamport, 1% = 1000)");

    println!("\n== 4. Nguong doi nhanh 38% (Tower::check_switch_threshold qua simulate_vote)");
    println!("cay: 0-1-2-10-11-12-13-14 (nhanh X) va 0-1-2-43-44-45-46-47 (nhanh Y); nut C (20%) da bo phieu slot 14;");
    println!("tap S bo phieu slot 46 (ha canh trong khoi 47); C thu bo phieu slot 47.");
    let thu_doi = |co_phan: &[u64], toi_i: usize, tap: &[usize]| {
        let (mut sim, nut) = cum(co_phan);
        let toi = nut[toi_i];
        let mut phieu: HashMap<Pubkey, Vec<u64>> = HashMap::new();
        for &i in tap {
            phieu.insert(nut[i], vec![46]);
        }
        let cay = tr(0u64) / (tr(1) / (tr(2) / (tr(10) / (tr(11) / (tr(12) / (tr(13) / tr(14))))) / (tr(43) / (tr(44) / (tr(45) / tr(46))))));
        sim.fill_bank_forks(cay, &phieu, true);
        let mut tower = Tower::default();
        let loi = sim.simulate_vote(14, &toi, &mut tower);
        assert!(loi.is_empty(), "{loi:?}");
        let mut kq = sim.create_and_vote_new_branch(46, 47, &phieu, &[47].into_iter().collect(), &toi, &mut tower);
        (kq.remove(&47).unwrap(), tower.last_voted_slot())
    };
    for tap in [vec![], vec![4usize], vec![0], vec![1, 4], vec![0, 4], vec![1, 3], vec![0, 1], vec![3, 4]] {
        let (ten, cp) = ten_tap(&tap, &CO_PHAN);
        let (loi, cuoi) = thu_doi(&CO_PHAN, 2, &tap);
        println!("  S = {ten:<6} = {cp:>2}%: {} ; simulate_vote(47) = {loi:?}; phieu cuoi = {cuoi:?}", if loi.is_empty() { "doi nhanh duoc" } else { "KHONG doi nhanh" });
    }
    println!("  ranh gioi, cum bon nut co phan 38/39/3/20 (nut thu tu da bo phieu slot 14):");
    for tap in [vec![0usize], vec![1], vec![0, 2]] {
        let cp: u64 = tap.iter().map(|&i| [38u64, 39, 3, 20][i]).sum();
        let (loi, cuoi) = thu_doi(&[38, 39, 3, 20], 3, &tap);
        println!("    co phan bo phieu nhanh Y = {cp}%: simulate_vote(47) = {loi:?}; phieu cuoi = {cuoi:?}");
    }
    println!("  (FailedSwitchThreshold(slot, co phan dang khoa tren nhanh khac, tong co phan); dung 38% chua du: phep so chat)");
}
