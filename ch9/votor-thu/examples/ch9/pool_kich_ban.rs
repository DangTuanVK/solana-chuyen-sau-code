//! `ConsensusPool` thật của một nút quan sát trên ba kịch bản của chương: nạp từng phiếu (ký BLS
//! thật) theo thứ tự nêu trong kịch bản, in sự kiện và chứng chỉ mà Pool sinh ra sau mỗi phiếu.
use {
    agave_votor_messages::vote::Vote,
    votor_thu::{TEN, khoi_b, khoi_b_phay, kich_ban::QuanSat},
};

fn notar(b: bool) -> Vote {
    Vote::new_notarization_vote(if b { khoi_b_phay() } else { khoi_b() })
}

pub fn chay() {
    println!("ConsensusPool::add_pool_msg (agave:votor/src/consensus_pool.rs:254) tren cum A-E 30/25/20/15/10.");
    println!("Moi Pool co goc slot 0; phieu ky BLS that; 'cong don' la tong co phan do vi du tu cong de doi chieu.");
    println!();
    println!("== Kich ban 1a: A, B, C, D notarize b (Pool cua A)");
    let mut q = QuanSat::moi(0);
    for i in 0..4 {
        q.phieu(i, notar(false));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());
    println!("  them: A, B, C finalize slot 8 sau khi da co chung chi FinalizeFast");
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());

    println!();
    println!("== Kich ban 1b: chi A, B, C notarize b, sau do A, B, C finalize (Pool cua A)");
    let mut q = QuanSat::moi(0);
    for i in 0..3 {
        q.phieu(i, notar(false));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());

    println!();
    println!("== Kich ban 1c: thu tu khac: D, C, B, A notarize b (Pool cua A)");
    let mut q = QuanSat::moi(0);
    for i in (0..4).rev() {
        q.phieu(i, notar(false));
    }

    println!();
    println!("== Kich ban 1a': bon phieu A, B, C, D den Pool cua E trong mot lo (mot VoteAggregate cua bls-sigverify)");
    let mut q = QuanSat::moi(4);
    let lo: Vec<_> = (0..4).map(|i| q.cum.ky(&q.pool.goc, i, notar(false))).collect();
    let kq = q.pool.phieu_ngoai_lo(&lo, q.cum.shred_version);
    println!(
        "  + Notarize(b) cua A+B+C+D (90) | su kien: [{}] | chung chi moi: [{}]",
        kq.su_kien.iter().map(votor_thu::ten_su_kien).collect::<Vec<_>>().join(", "),
        kq.chung_chi.iter().map(|c| votor_thu::ten_chung_chi(c)).collect::<Vec<_>>().join("; ")
    );
    println!("  (try_produce_cert thu FinalizeFast truoc va tra ve ngay: khong co chung chi Notarize(b), khong co BlockNotarized)");

    println!();
    println!("== Kich ban 1d: phieu finalize den truoc chung chi Notarize (Pool cua A)");
    let mut q = QuanSat::moi(0);
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());
    for i in 0..3 {
        q.phieu(i, notar(false));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());

    println!();
    println!("== Nguong dung bang: A, C, E = 60 %; A, B, D, E = 80 % (Pool cua A)");
    let mut q = QuanSat::moi(0);
    for i in [0, 2, 4] {
        q.phieu(i, notar(false));
    }
    let mut q = QuanSat::moi(0);
    for i in [0, 1, 3, 4] {
        q.phieu(i, notar(false));
    }

    println!();
    println!("== Kich ban 2: E ngung chay, D bo Skip(8) truoc khi nhan khoi (Pool cua D)");
    let mut q = QuanSat::moi(3);
    q.phieu(3, Vote::new_skip_vote(8));
    for i in 0..3 {
        q.phieu(i, notar(false));
    }
    println!("  D bo phieu du phong sau su kien SafeToNotar(b); A, B, C finalize:");
    q.phieu(3, Vote::new_notarization_fallback_vote(khoi_b()));
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());
    println!("  cung cac phieu, Pool cua A (A da notarize b):");
    let mut q = QuanSat::moi(0);
    q.phieu(3, Vote::new_skip_vote(8));
    for i in 0..3 {
        q.phieu(i, notar(false));
    }

    println!();
    println!("== Kich ban 3: A, B notarize b; C notarize b'; D, E skip. Phieu vong mot, lan luot Pool cua tung nut");
    for qs in 0..5 {
        println!(" Pool cua {}:", TEN[qs]);
        let mut q = QuanSat::moi(qs);
        q.phieu(0, notar(false));
        q.phieu(1, notar(false));
        q.phieu(2, notar(true));
        q.phieu(3, Vote::new_skip_vote(8));
        q.phieu(4, Vote::new_skip_vote(8));
    }
    println!(" Pool cua C, them phieu du phong: C, D, E notar-fallback b; A, B, C skip-fallback 8");
    let mut q = QuanSat::moi(2);
    q.im_lang = true;
    q.phieu(0, notar(false));
    q.phieu(1, notar(false));
    q.phieu(2, notar(true));
    q.phieu(3, Vote::new_skip_vote(8));
    q.phieu(4, Vote::new_skip_vote(8));
    q.im_lang = false;
    for i in [2, 3, 4] {
        q.phieu(i, Vote::new_notarization_fallback_vote(khoi_b()));
    }
    for i in [0, 1, 2] {
        q.phieu(i, Vote::new_skip_fallback_vote(8));
    }
    println!("  slot chot cao nhat: {:?}; cha de dan khoi cho slot 12: {}", q.pool.slot_chot_cao_nhat(), q.pool.cha_de_dan_khoi(12));
    println!("  phieu finalize cua A, B (55 %) va ca C (75 %) neu co nut bo (nut dung khong bo vi da bo phieu du phong):");
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    println!("  slot chot cao nhat: {:?}", q.pool.slot_chot_cao_nhat());

    println!();
    println!("== SafeToNotar theo dieu kien thu hai (notar(b) >= 20 % va skip + notar(b) >= 60 %, notar(b) < 40 %)");
    println!(" B notarize b (25); A, E skip (40); Pool cua A:");
    let mut q = QuanSat::moi(0);
    q.phieu(1, notar(false));
    q.phieu(0, Vote::new_skip_vote(8));
    q.phieu(4, Vote::new_skip_vote(8));
    println!(" C notarize b (20); A, E skip (40): tong dung 60 %; Pool cua A:");
    let mut q = QuanSat::moi(0);
    q.phieu(2, notar(false));
    q.phieu(0, Vote::new_skip_vote(8));
    q.phieu(4, Vote::new_skip_vote(8));
    println!(" D notarize b (15 < 20); A, B skip (55): Pool cua A:");
    let mut q = QuanSat::moi(0);
    q.phieu(3, notar(false));
    q.phieu(0, Vote::new_skip_vote(8));
    q.phieu(1, Vote::new_skip_vote(8));
    println!(" A, E notarize b (dung 40 %); Pool cua B, B notarize b' sau cung:");
    let mut q = QuanSat::moi(1);
    q.phieu(0, notar(false));
    q.phieu(4, notar(false));
    q.phieu(1, notar(true));
    println!(" SafeToSkip dung 40 %: A notarize b (30); B notarize b' (25); D skip (15): 15 + 55 - 30 = 40; Pool cua A:");
    let mut q = QuanSat::moi(0);
    q.phieu(0, notar(false));
    q.phieu(1, notar(true));
    q.phieu(3, Vote::new_skip_vote(8));

    println!();
    println!("== Phieu lap va phieu mau thuan dua thang vao Pool (bo qua bls-sigverify), Pool cua E");
    println!("  ConsensusPool khong tu loc phieu lap cua nut khac: PoolVote::External duoc cong thang vao bo gop;");
    println!("  viec loc thuoc bls-sigverify (xem vi du mau_thuan). 'cong don' duoi day trung voi cach Pool dem.");
    let mut q = QuanSat::moi(4);
    q.phieu(0, notar(false));
    q.phieu(0, notar(false));
    q.phieu(0, notar(true));
    q.phieu(1, notar(false));
    println!("  phieu cua chinh nut (PoolVote::Own) lap lai thi bi tu choi (AggregateAccumulatorError::Duplicate):");
    let mut q = QuanSat::moi(4);
    q.phieu(4, notar(false));
    q.phieu(4, notar(false));
    q.phieu(0, notar(false));
    q.phieu(2, notar(false));
    println!("  (cong don cua vi du ghi 80; Pool chi tinh 60 nen chi co chung chi Notarize, khong co FinalizeFast)");
}
