//! `ParentReadyTracker` thật, điều khiển qua `ConsensusPool::add_pool_msg` với chứng chỉ ký BLS
//! thật (các hàm của tracker là `pub(super)`; lối vào `pub(crate)` duy nhất là Pool).
use {
    agave_votor_messages::{certificate::CertificateType, consensus_message::Block},
    votor_thu::{
        khoi_b, khoi_b_phay, khoi_p,
        kich_ban::{Thu, khoi},
        ma_khoi, ten_khoi, tro,
    },
};

pub fn chay() {
    use CertificateType::{Notarize, NotarizeFallback, Skip};
    println!("ParentReadyTracker (agave:votor/src/consensus_pool/parent_ready_tracker.rs) qua ConsensusPool.");
    println!("Pool co goc slot 0, moc ban dau ParentReady(1, goc0). Chung chi do A, B, C ky va da qua verify_certificate.");
    println!("block_production_parent(s) la khoi cha ma lanh dao cua cua so bat dau o s dung.");
    println!();
    println!("== 1. Vi du cua chuong: p o slot 7 co chung chi; slot 8..11 bi bo qua");
    let mut t = Thu::moi();
    println!("  truoc moi chung chi: cha cho slot 8 = {}; cha cho slot 12 = {}", t.cha(8), t.cha(12));
    t.cc(Notarize(khoi_p()));
    println!("  cha cho slot 8 = {}; cha cho slot 12 = {}", t.cha(8), t.cha(12));
    for s in 8..=11 {
        t.cc(Skip(s));
    }
    println!("  cha cho slot 12 = {}", t.cha(12));

    println!();
    println!("== 2. Hai ung vien cha cho slot 12 (kich ban 3): b co chung chi notar-fallback, slot 8..11 co chung chi skip");
    let mut t = Thu::moi();
    t.cc(Notarize(khoi_p()));
    t.cc(NotarizeFallback(khoi_b()));
    for s in [9, 10, 11] {
        t.cc(Skip(s));
    }
    println!("  cha cho slot 12 = {}", t.cha(12));
    t.cc(Skip(8));
    println!("  cha cho slot 12 = {} (phan tu co slot nho nhat trong cac ung vien)", t.cha(12));
    println!("  ca hai khoi b va b' cung co chung chi notar-fallback:");
    t.cc(NotarizeFallback(khoi_b_phay()));
    println!("  cha cho slot 12 = {}", t.cha(12));

    println!();
    println!("== 3. Thu tu den khac: skip 11, 10, 9, 8 truoc, chung chi cua p sau cung");
    let mut t = Thu::moi();
    for s in [11, 10, 9, 8] {
        t.cc(Skip(s));
    }
    println!("  cha cho slot 12 = {}", t.cha(12));
    t.cc(Notarize(khoi_p()));
    println!("  cha cho slot 12 = {}", t.cha(12));

    println!();
    println!("== 4. Thieu mot chung chi skip: 8, 9, 11 co, 10 khong");
    let mut t = Thu::moi();
    t.cc(Notarize(khoi_p()));
    for s in [8, 9, 11] {
        t.cc(Skip(s));
    }
    println!("  cha cho slot 12 = {}", t.cha(12));
    t.cc(Skip(10));
    println!("  cha cho slot 12 = {}", t.cha(12));

    println!();
    println!("== 5. Khoi giua cua so: b (slot 8), khoi thu 9 co chung chi; slot 10, 11 skip");
    let mut t = Thu::moi();
    t.cc(Notarize(khoi_p()));
    t.cc(Notarize(khoi_b()));
    t.cc(Notarize(khoi(9)));
    t.cc(Skip(10));
    t.cc(Skip(11));
    println!("  cha cho slot 12 = {}; cha cho slot 8 = {}", t.cha(12), t.cha(8));

    println!();
    println!("== 6. Cac ca theo kiem thu co san cua Agave (cung dau vao; goc la khoi goc0 thay cho Block::default())");
    println!(" basic (parent_ready_tracker.rs:316): chung chi cho khoi o slot 1..7, moi slot mot khoi");
    let mut t = Thu::moi();
    for s in 1..8 {
        t.cc(NotarizeFallback(khoi(s)));
    }
    println!("  cha cho slot 4 = {}; cha cho slot 8 = {}", t.cha(4), t.cha(8));
    println!(" skips (:345): khoi slot 1, skip 1, 2, 3");
    let mut t = Thu::moi();
    t.cc(NotarizeFallback(khoi(1)));
    for s in 1..=3 {
        t.cc(Skip(s));
    }
    println!("  cha cho slot 4 = {}", t.cha(4));
    println!(" out_of_order (:363): skip 3, skip 2, khoi slot 1, skip 1");
    let mut t = Thu::moi();
    t.cc(Skip(3));
    t.cc(Skip(2));
    t.cc(NotarizeFallback(khoi(1)));
    println!("  cha cho slot 4 = {}", t.cha(4));
    t.cc(Skip(1));
    println!("  cha cho slot 4 = {}", t.cha(4));
    println!(" pick_more_skips (:512): voi moi slot 1..10 ca chung chi skip lan chung chi khoi; sau do skip 11");
    let mut t = Thu::moi();
    t.im_lang = true;
    for s in 1..=10 {
        t.cc(Skip(s));
        t.cc(NotarizeFallback(khoi(s)));
    }
    let truoc = t.su_kien.len();
    t.im_lang = false;
    let sk = t.cc(Skip(11));
    let mut cha: Vec<String> = sk
        .iter()
        .filter(|s| s.starts_with("ParentReady{slot 12"))
        .map(|s| s.trim_start_matches("ParentReady{slot 12, cha ").trim_end_matches('}').to_string())
        .collect();
    cha.sort_by_key(|c| c.split(':').next().and_then(|x| x.parse::<u64>().ok()).unwrap_or(0));
    println!("  {} su kien truoc do; skip 11 sinh {} su kien ParentReady cho slot 12, cha o cac slot: {}", truoc, sk.len(), cha.iter().map(|c| c.split(':').next().unwrap().to_string()).collect::<Vec<_>>().join(", "));
    println!("  cha cho slot 12 = {} (slot nho nhat)", t.cha(12));
    let _ = ten_khoi(&khoi(1));

    println!();
    println!("== 7. Qua nhieu khoi co chung chi trong mot slot (MAX_NOTAR_FALLBACK_BLOCKS = {})", tro::hang_so().max_notar_fallback_blocks);
    let mut t = Thu::moi();
    t.im_lang = true;
    for k in 0..4 {
        t.cc(NotarizeFallback(Block { slot: 1, block_id: ma_khoi(&format!("ch9 khoi thu 1.{k}")) }));
    }
    let mac_dinh = std::panic::take_hook();
    std::panic::set_hook(Box::new(|_| {}));
    let kq = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        t.cc(NotarizeFallback(Block { slot: 1, block_id: ma_khoi("ch9 khoi thu 1.4") }));
    }));
    std::panic::set_hook(mac_dinh);
    println!("  4 khoi khac nhau o slot 1: duoc nhan; khoi thu 5: {}", if kq.is_ok() { "duoc nhan" } else { "panic (assert! status.notar_fallbacks.len() <= MAX_NOTAR_FALLBACK_BLOCKS)" });
    std::mem::forget(t); // Pool đã panic giữa chừng: không chạy hàm hủy
}
