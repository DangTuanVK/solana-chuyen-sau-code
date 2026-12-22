//! (1) `VoteHistory` thật qua API công khai; (2) năm nút, mỗi nút một `EventHandler` thật (vòng
//! sự kiện của Agave: `try_notar`, `try_final`, `try_skip_window`...) và một `ConsensusPool` thật,
//! nối bằng mạng mô phỏng tất định của `votor_thu::mang`.
use {
    agave_votor_messages::{consensus_message::Block, vote::Vote},
    solana_pubkey::Pubkey,
    std::panic::{AssertUnwindSafe, catch_unwind},
    votor_thu::{
        kich_ban::{chia_doi, khoi_cho, kich_ban_1, kich_ban_2, kich_ban_3, lanh_dao_hong, phieu_da_bo, shred_dau_roi_ngung, tom_tat},
        khoi_b, khoi_b_phay, khoi_p, ten_khoi, vote_history::VoteHistory,
    },
};

fn trang_thai(h: &VoteHistory, slot: u64) -> String {
    format!(
        "voted={} voted_notar={} skipped={} its_over={} bad_window={} nf(b)={} nf(b')={} skip_fallback={} notarized(b)={} parent_ready({slot},p)={}",
        h.voted(slot),
        h.voted_notar(slot).map(|id| ten_khoi(&Block { slot, block_id: id })).unwrap_or("-".into()),
        h.skipped(slot),
        h.its_over(slot),
        h.bad_window(slot),
        h.voted_notar_fallback(slot, khoi_b().block_id),
        h.voted_notar_fallback(slot, khoi_b_phay().block_id),
        h.voted_skip_fallback(slot),
        h.is_block_notarized(&khoi_b()),
        h.is_parent_ready(slot, &khoi_p()),
    )
}

fn thu(ten: &str, f: impl FnOnce()) {
    let kq = catch_unwind(AssertUnwindSafe(f));
    println!("  {ten}: {}", if kq.is_ok() { "duoc nhan" } else { "panic (assert! trong VoteHistory)" });
}

fn phan_lich_su() {
    println!("== 1. VoteHistory (agave:votor/src/vote_history.rs), goi truc tiep");
    let pk = Pubkey::new_from_array([0x10; 32]);
    let (p, b, bp) = (khoi_p(), khoi_b(), khoi_b_phay());
    println!(" (a) nut A, kich ban 1 nhanh chot cham:");
    let mut h = VoteHistory::new(pk, 0);
    println!("  ban dau                 : {}", trang_thai(&h, 8));
    println!("  add_parent_ready(8, p) -> {}", h.add_parent_ready(8, p));
    println!("  sau ParentReady         : {}", trang_thai(&h, 8));
    println!("  add_parent_ready(8, p) lan hai -> {}", h.add_parent_ready(8, p));
    h.add_vote(Vote::new_notarization_vote(b));
    println!("  sau Notarize(b)         : {}", trang_thai(&h, 8));
    h.add_block_notarized(b);
    println!("  sau BlockNotarized(b)   : {}", trang_thai(&h, 8));
    h.add_vote(Vote::new_finalization_vote(8));
    println!("  sau Finalize(8)         : {}", trang_thai(&h, 8));
    println!("  phieu da bo: {}; highest_parent_ready = {:?}", phieu_da_bo(&h), h.highest_parent_ready().map(|(s, k)| (s, ten_khoi(&k))));
    println!(" (b) nut C, kich ban 3 (notarize b', sau do hai phieu du phong):");
    let mut h = VoteHistory::new(pk, 0);
    h.add_parent_ready(8, p);
    h.add_vote(Vote::new_notarization_vote(bp));
    println!("  sau Notarize(b')        : {}", trang_thai(&h, 8));
    h.add_vote(Vote::new_notarization_fallback_vote(b));
    println!("  sau NotarizeFallback(b) : {}", trang_thai(&h, 8));
    h.add_vote(Vote::new_skip_fallback_vote(8));
    println!("  sau SkipFallback(8)     : {}", trang_thai(&h, 8));
    println!(" (c) nut D, kich ban 3 (skip, sau do notar-fallback):");
    let mut h = VoteHistory::new(pk, 0);
    h.add_parent_ready(8, p);
    h.add_vote(Vote::new_skip_vote(8));
    println!("  sau Skip(8)             : {}", trang_thai(&h, 8));
    h.add_vote(Vote::new_notarization_fallback_vote(b));
    println!("  sau NotarizeFallback(b) : {}", trang_thai(&h, 8));
    println!(" (d) bat bien chong tu mau thuan (moi dong mot VoteHistory moi; phieu truoc -> phieu thu):");
    let truoc_sau: Vec<(&str, Vec<Vote>, Vote)> = vec![
        ("Notarize(b) -> Notarize(b)", vec![Vote::new_notarization_vote(b)], Vote::new_notarization_vote(b)),
        ("Notarize(b) -> Notarize(b')", vec![Vote::new_notarization_vote(b)], Vote::new_notarization_vote(bp)),
        ("Skip(8) -> Notarize(b)", vec![Vote::new_skip_vote(8)], Vote::new_notarization_vote(b)),
        ("Notarize(b) -> Skip(8)", vec![Vote::new_notarization_vote(b)], Vote::new_skip_vote(8)),
        ("Skip(8) -> Skip(8)", vec![Vote::new_skip_vote(8)], Vote::new_skip_vote(8)),
        ("Skip(8) -> Finalize(8)", vec![Vote::new_skip_vote(8)], Vote::new_finalization_vote(8)),
        ("Notarize(b) -> Finalize(8)", vec![Vote::new_notarization_vote(b)], Vote::new_finalization_vote(8)),
        ("(chua bo phieu) -> Finalize(8)", vec![], Vote::new_finalization_vote(8)),
        ("(chua bo phieu) -> NotarizeFallback(b)", vec![], Vote::new_notarization_fallback_vote(b)),
        ("(chua bo phieu) -> SkipFallback(8)", vec![], Vote::new_skip_fallback_vote(8)),
        ("Notarize(b), Finalize(8) -> NotarizeFallback(b')", vec![Vote::new_notarization_vote(b), Vote::new_finalization_vote(8)], Vote::new_notarization_fallback_vote(bp)),
        ("Notarize(b), Finalize(8) -> SkipFallback(8)", vec![Vote::new_notarization_vote(b), Vote::new_finalization_vote(8)], Vote::new_skip_fallback_vote(8)),
        ("Notarize(b), SkipFallback(8) -> Finalize(8)", vec![Vote::new_notarization_vote(b), Vote::new_skip_fallback_vote(8)], Vote::new_finalization_vote(8)),
        ("Notarize(b) -> NotarizeFallback(b)", vec![Vote::new_notarization_vote(b)], Vote::new_notarization_fallback_vote(b)),
    ];
    let mac_dinh = std::panic::take_hook();
    std::panic::set_hook(Box::new(|_| {}));
    for (ten, truoc, sau) in truoc_sau {
        let mut h = VoteHistory::new(pk, 0);
        for v in truoc {
            h.add_vote(v);
        }
        thu(ten, || h.add_vote(sau));
    }
    let mut h = VoteHistory::new(pk, 0);
    h.add_vote(Vote::new_notarization_vote(b));
    h.set_root(9);
    println!("  sau set_root(9): root() = {} (trang thai cua slot duoi goc bi xoa; hoi lai slot duoi goc la loi lap trinh)", h.root());
    thu("goc 9 -> voted(8)", || {
        h.voted(8);
    });
    thu("goc 9 -> Skip(8)", || h.add_vote(Vote::new_skip_vote(8)));
    thu("goc 9 -> Skip(9)", || h.add_vote(Vote::new_skip_vote(9)));
    std::panic::set_hook(mac_dinh);
    println!("  ghi chu: 'duoc nhan' o tang VoteHistory khong co nghia la vong su kien se bo phieu do;");
    println!("  try_notar, try_final, try_skip_window kiem dieu kien truoc khi goi add_vote (xem phan 2).");
}

pub fn chay() {
    phan_lich_su();
    println!();
    println!("== 2. Nam nut, moi nut mot EventHandler that va mot ConsensusPool that");
    println!("moi dong: so thu tu | nut | viec xay ra. 'su kien X -> phieu [...]' la ket qua cua EventHandler::handle_event;");
    println!("'Pool nhan ...' la ket qua cua ConsensusPool::add_pool_msg (chi in khi co su kien hoac chung chi moi).");
    for (ten, m) in [
        ("Kich ban 1, nhanh chot nhanh: A, B, C, D nhan khoi b", kich_ban_1(true)),
        ("Kich ban 1, nhanh chot cham: chi A, B, C nhan khoi b", kich_ban_1(false)),
        ("Kich ban 2: E ngung chay, D bo skip truoc khi nhan khoi", kich_ban_2()),
        ("Kich ban 3: lanh dao gui hai khoi b va b'", kich_ban_3()),
    ] {
        println!(" tom tat [{ten}]:");
        tom_tat(&m);
        println!();
    }
    let (m, do_duoc) = lanh_dao_hong();
    println!(" tom tat [Lanh dao hong: khong co shred nao]:");
    tom_tat(&m);
    println!(" [do] thoi diem TimerManager that phat su kien, tinh tu luc gui ParentReady vao vong su kien (ms, moi nut mot so; khong tat dinh):");
    for (ten, ms) in &do_duoc {
        println!(" [do]   {ten}: {ms:?}");
    }
    println!();
    for (ten, m) in [
        ("Lanh dao gui shred dau cua slot 8 roi ngung", shred_dau_roi_ngung()),
        ("Mang chia doi 55/45", chia_doi()),
        ("Khoi cho (pending_blocks) o nut A", khoi_cho()),
    ] {
        println!(" tom tat [{ten}]:");
        tom_tat(&m);
        println!();
    }
}
