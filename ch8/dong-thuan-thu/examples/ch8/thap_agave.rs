//! Tháp phiếu TowerBFT bằng mã thật: `Tower::record_vote` (solana-core) gọi
//! `TowerVoteState::process_next_vote_slot` (agave:core/src/consensus/tower_vote_state.rs:36), và
//! `VoteStateHandler::process_next_vote_slot` của chương trình vote
//! (agave:programs/vote/src/vote_state/handler.rs:554) để đối chiếu.
use {
    dong_thuan_thu::*,
    solana_core::consensus::Tower,
    solana_vote_program::vote_state::{
        INITIAL_LOCKOUT, Lockout, MAX_LOCKOUT_HISTORY, VOTE_CREDITS_GRACE_SLOTS,
        VOTE_CREDITS_MAXIMUM_PER_SLOT, handler::VoteStateHandler,
    },
    std::collections::HashSet,
};

fn dong_thap(tower: &Tower) -> String {
    let v: Vec<String> = khoa_cua_thap(tower)
        .iter()
        .map(|l| format!("({},{},{})", l.slot(), l.confirmation_count(), l.last_locked_out_slot()))
        .collect();
    format!("[{}]", v.join(" "))
}

pub fn chay() {
    println!("== 1. Hang so (crate solana-vote-interface 7.3.0)");
    println!("MAX_LOCKOUT_HISTORY = {MAX_LOCKOUT_HISTORY}; INITIAL_LOCKOUT = {INITIAL_LOCKOUT}");
    println!("VOTE_CREDITS_GRACE_SLOTS = {VOTE_CREDITS_GRACE_SLOTS}; VOTE_CREDITS_MAXIMUM_PER_SLOT = {VOTE_CREDITS_MAXIMUM_PER_SLOT}");
    println!("Lockout(slot, conf): lockout = INITIAL_LOCKOUT^conf; last_locked_out_slot = slot + lockout; is_locked_out_at_slot(s) = last_locked_out_slot >= s");
    for c in [1u32, 2, 3, 4, 8, 31, 32] {
        let l = Lockout::new_with_confirmation_count(0, c);
        println!("  conf = {c:>2}: lockout = {} slot", l.lockout());
    }
    println!("  (Lockout::lockout chan so mu o MAX_LOCKOUT_HISTORY = 31, nen conf = 32 van cho 2^31)");

    println!("\n== 2. Phieu 1, 2, 3, 4 va 9 (Tower::record_vote); moi phan tu la (slot, conf, slot het han = slot + 2^conf)");
    let mut tower = Tower::default();
    println!("thap rong: goc = {}", tower.root());
    let mut h = VoteStateHandler::default_v4();
    for s in [1u64, 2, 3, 4, 9] {
        let truoc = khoa_cua_thap(&tower);
        let go: Vec<u64> = truoc.iter().filter(|l| !l.is_locked_out_at_slot(s)).map(|l| l.slot()).collect();
        let goc = tower.record_vote(s, Default::default());
        h.process_next_vote_slot(s, 0, s + 1);
        println!(
            "phieu {s}: thap = {}  go = {go:?}  goc moi = {goc:?}  trung VoteStateHandler: {}",
            dong_thap(&tower),
            thap_cua(&tower) == thap_cua_handler(&h)
        );
    }
    println!("ghi chu: phieu 9 go phieu 4 (het han 6 < 9) va phieu 3 (het han 7 < 9); phieu 2 (het han 10 >= 9) con lai;");
    println!("         do sau thap = 3, khong phieu nao co do sau > chi so + conf nen khong conf nao tang.");

    println!("\n== 3. Bai tap 2: tu thap [(1,4),(2,3),(3,2),(4,1)] bo phieu 5, 6, 7, 8");
    let mut tower = Tower::default();
    bo_phieu(&mut tower, &[1, 2, 3, 4]);
    println!("thap dau: {}", dong_thap(&tower));
    for s in [5u64, 6, 7, 8] {
        tower.record_vote(s, Default::default());
        let day = khoa_cua_thap(&tower)[0];
        println!("phieu {s}: thap = {}  phieu day: slot {} conf {} het han {}", dong_thap(&tower), day.slot(), day.confirmation_count(), day.last_locked_out_slot());
    }

    println!("\n== 4. 32 phieu lien tiep 1..32");
    let mut tower = Tower::default();
    let kq = bo_phieu(&mut tower, &(1..=32).collect::<Vec<u64>>());
    for (s, t, goc) in kq.iter().filter(|x| [1u64, 2, 30, 31, 32].contains(&x.0)) {
        println!(
            "sau phieu {s}: do sau = {}, day = ({},{}), dinh = ({},{}), goc moi = {goc:?}",
            t.len(), t[0].0, t[0].1, t[t.len() - 1].0, t[t.len() - 1].1
        );
    }
    let t = thap_cua(&tower);
    println!("thap cuoi: {}", in_thap(&t));
    println!("goc = {}; phieu day slot {} conf {} -> khoa {} slot", tower.root(), t[0].0, t[0].1, khoa_cua_thap(&tower)[0].lockout());
    let goc33 = tower.record_vote(33, Default::default());
    println!("phieu 33: goc moi = {goc33:?}, do sau = {}", thap_cua(&tower).len());
    let mut tower = Tower::default();
    let mut so_phieu = 0;
    let mut s = 0u64;
    while tower.root() == 0 {
        s += 1;
        tower.record_vote(s, Default::default());
        so_phieu += 1;
    }
    println!("so phieu lien tiep toi thieu de co goc dau tien: {so_phieu} (goc = slot {})", tower.root());

    println!("\n== 5. Khoa: Tower::is_locked_out(slot, to tien cua slot)");
    println!("da bo phieu 1, 2, 3, 4 tren nhanh 0-1-2-3-4; nhanh khac tach tu slot 2: 0-1-2-s");
    let mut tower = Tower::default();
    bo_phieu(&mut tower, &[1, 2, 3, 4]);
    for s in 5u64..=11 {
        let to_tien: HashSet<u64> = [0, 1, 2].into_iter().collect();
        let khoa = tower.is_locked_out(s, &to_tien);
        let con: Vec<u64> = khoa_cua_thap(&tower).iter().filter(|l| l.is_locked_out_at_slot(s)).map(|l| l.slot()).collect();
        println!("  slot {s} tren nhanh moi: is_locked_out = {khoa}; phieu con khoa tai slot {s}: {con:?}");
    }
    let to_tien: HashSet<u64> = [0, 1, 2, 3, 4].into_iter().collect();
    println!("  slot 5 tren nhanh cu (to tien 0..4): is_locked_out = {}", tower.is_locked_out(5, &to_tien));
    println!("  slot 4 (da bo phieu): is_locked_out = {}; slot 3 (cu hon phieu cuoi): {}", tower.is_locked_out(4, &to_tien), tower.is_locked_out(3, &to_tien));
    tower.record_vote(8, Default::default());
    println!("  bo phieu slot 8 tren nhanh moi (slot som nhat duoc phep): thap = {}", dong_thap(&tower));

    println!("\n== 6. Vote credit theo do tre (VoteStateHandler::process_next_vote_slot, credit cong khi phieu thanh goc)");
    let v: Vec<String> = (1u64..=20).map(|t| format!("{t}->{}", credit_theo_do_tre(t))).collect();
    println!("do tre -> credit: {}", v.join(" "));
    println!("do tre 0 (phieu cu khong ghi do tre) -> {}; 100 -> {}; 300 (do tre bao hoa o 255) -> {}", credit_theo_do_tre(0), credit_theo_do_tre(100), credit_theo_do_tre(300));
    let mut h = VoteStateHandler::default_v4();
    for s in 1u64..=64 {
        h.process_next_vote_slot(s, 0, s + 1);
    }
    println!("64 phieu lien tiep do tre 1: goc = {:?}, epoch_credits = {:?} (33 phieu thanh goc x 16)", h.root_slot(), h.as_ref_v4().epoch_credits);
}
