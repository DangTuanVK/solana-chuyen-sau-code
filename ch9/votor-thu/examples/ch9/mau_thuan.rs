//! Bảng quyết định phiếu mâu thuẫn của bls-sigverify (`SlotEntry::try_add_vote`,
//! agave:bls-sigverify/src/vote_pool.rs:44–160) và các giới hạn liên quan.
use {
    agave_bls_sigverify::bls_sigverifier::{MAX_VOTE_SLOT_DISTANCE_FROM_ROOT, NUM_SLOTS_FOR_VERIFY},
    agave_votor_messages::{consensus_message::Block, reward_certificate::NUM_SLOTS_FOR_REWARD, vote::Vote},
    votor_thu::{
        khoi_b, khoi_b_phay, ma_khoi,
        mau_thuan::{BoLoc, KetQua, SO_NOTAR_FALLBACK_TOI_DA},
        ten_phieu, tro,
    },
};

pub fn cac_phieu() -> Vec<Vote> {
    let (b, bp) = (khoi_b(), khoi_b_phay());
    vec![
        Vote::new_notarization_vote(b),
        Vote::new_notarization_vote(bp),
        Vote::new_skip_vote(8),
        Vote::new_notarization_fallback_vote(b),
        Vote::new_notarization_fallback_vote(bp),
        Vote::new_skip_fallback_vote(8),
        Vote::new_finalization_vote(8),
        Vote::new_genesis_vote(b),
    ]
}

pub fn ky_hieu(k: KetQua) -> &'static str {
    match k {
        KetQua::Nhan => "nhan",
        KetQua::TrungLap => "Duplicate",
        KetQua::MauThuan => "Invalid",
    }
}

/// Kết quả khi phiếu `den` tới sau phiếu `co` của cùng một nút (rank 0 trong 5 nút).
pub fn o(co: Vote, den: Vote) -> KetQua {
    let mut loc = BoLoc::default();
    assert_eq!(loc.them(co, 0, 5), KetQua::Nhan);
    loc.them(den, 0, 5)
}

/// Giới hạn slot của phiếu được nhận (`max_admitted_vote_slot`, bls_sigverifier.rs:75–80; hàm
/// riêng nên viết lại theo đúng bốn dòng của mã, hằng 40 suy từ hai hằng công khai).
pub fn slot_phieu_toi_da(goc: u64, parent_ready_cao_nhat: u64) -> u64 {
    let xa_parent_ready = MAX_VOTE_SLOT_DISTANCE_FROM_ROOT - NUM_SLOTS_FOR_VERIFY - 1;
    goc.max(parent_ready_cao_nhat).saturating_add(xa_parent_ready).min(goc.saturating_add(MAX_VOTE_SLOT_DISTANCE_FROM_ROOT))
}

pub fn chay() {
    println!("== 1. Bang quyet dinh: hang = phieu da co cua nut, cot = phieu den sau (cung nut, cung slot 8)");
    let ds = cac_phieu();
    let ten: Vec<String> = ds.iter().map(ten_phieu).collect();
    println!("{:<20} | {}", "da co \\ den", ten.iter().map(|t| format!("{t:<19}")).collect::<Vec<_>>().join(" | "));
    for (i, co) in ds.iter().enumerate() {
        let hang: Vec<String> = ds.iter().map(|den| format!("{:<19}", ky_hieu(o(*co, *den)))).collect();
        println!("{:<20} | {}", ten[i], hang.join(" | "));
    }
    println!("nhan: phieu duoc chuyen tiep sang kiem chu ky; Duplicate: bo, khong phat; Invalid: bo va cam ket noi cua nguoi gui (BAN_TIMEOUT = 10 s, bls_sigverifier.rs:84)");

    println!();
    println!("== 2. Thu tu den quyet dinh ket qua");
    let (b, bp) = (khoi_b(), khoi_b_phay());
    for (a, c) in [
        (Vote::new_notarization_fallback_vote(b), Vote::new_notarization_vote(b)),
        (Vote::new_notarization_vote(b), Vote::new_notarization_fallback_vote(b)),
        (Vote::new_notarization_vote(b), Vote::new_notarization_fallback_vote(bp)),
        (Vote::new_notarization_fallback_vote(bp), Vote::new_notarization_vote(b)),
        (Vote::new_notarization_vote(b), Vote::new_skip_vote(8)),
        (Vote::new_notarization_vote(b), Vote::new_skip_fallback_vote(8)),
        (Vote::new_skip_fallback_vote(8), Vote::new_notarization_vote(b)),
        (Vote::new_skip_vote(8), Vote::new_skip_fallback_vote(8)),
        (Vote::new_skip_fallback_vote(8), Vote::new_skip_vote(8)),
        (Vote::new_notarization_vote(b), Vote::new_finalization_vote(8)),
        (Vote::new_finalization_vote(8), Vote::new_notarization_vote(b)),
        (Vote::new_finalization_vote(8), Vote::new_notarization_vote(bp)),
    ] {
        println!("  {:<20} truoc, {:<20} sau -> {}", ten_phieu(&a), ten_phieu(&c), ky_hieu(o(a, c)));
    }

    println!();
    println!("== 3. Toi da {SO_NOTAR_FALLBACK_TOI_DA} phieu notar-fallback moi nut moi slot (MAX_NOTAR_FALLBACK_ENTRIES)");
    let mut loc = BoLoc::default();
    for k in 0..5 {
        let v = Vote::new_notarization_fallback_vote(Block { slot: 8, block_id: ma_khoi(&format!("ch9 khoi thu 8.{k}")) });
        println!("  NotarizeFallback cho khoi thu {} cua slot 8 -> {}", k + 1, ky_hieu(loc.them(v, 0, 5)));
    }
    println!("  (tang Votor: ParentReadyTracker nhan toi da MAX_NOTAR_FALLBACK_BLOCKS = {} khoi co chung chi moi slot)", tro::hang_so().max_notar_fallback_blocks);

    println!();
    println!("== 4. Mot chuoi phieu hop le cua nut dung trong kich ban 3 (nut C)");
    let mut loc = BoLoc::default();
    for v in [Vote::new_notarization_vote(bp), Vote::new_notarization_fallback_vote(b), Vote::new_skip_fallback_vote(8)] {
        println!("  {:<20} -> {}", ten_phieu(&v), ky_hieu(loc.them(v, 2, 5)));
    }
    println!("  va cua nut D (skip truoc):");
    let mut loc = BoLoc::default();
    for v in [Vote::new_skip_vote(8), Vote::new_notarization_fallback_vote(b), Vote::new_finalization_vote(8)] {
        println!("  {:<20} -> {}", ten_phieu(&v), ky_hieu(loc.them(v, 3, 5)));
    }

    println!();
    println!("== 5. Rank ngoai bang va cat tia");
    let mut loc = BoLoc::default();
    println!("  rank 5 trong bang 5 nut -> {}", ky_hieu(loc.them(Vote::new_skip_vote(8), 5, 5)));
    for s in [1u64, 8, 9, 16, 17, 40] {
        loc.them(Vote::new_skip_vote(s), 0, 5);
    }
    println!("  co phieu cho slot 1, 8, 9, 16, 17, 40: {} slot duoc giu", loc.so_slot());
    loc.tia(17);
    println!("  prune(goc = 17): giu slot >= 17 - NUM_SLOTS_FOR_REWARD ({NUM_SLOTS_FOR_REWARD}) = 9: con {} slot", loc.so_slot());

    println!();
    println!("== 6. Gioi han slot tuong lai (bls_sigverifier.rs:55-80)");
    println!("NUM_SLOTS_FOR_VERIFY = {NUM_SLOTS_FOR_VERIFY} (chung chi: goc + {NUM_SLOTS_FOR_VERIFY})");
    println!("MAX_VOTE_SLOT_DISTANCE_FROM_ROOT = {MAX_VOTE_SLOT_DISTANCE_FROM_ROOT} = {NUM_SLOTS_FOR_VERIFY} + 1 + {}", MAX_VOTE_SLOT_DISTANCE_FROM_ROOT - NUM_SLOTS_FOR_VERIFY - 1);
    println!("slot phieu lon nhat duoc nhan = min(max(goc, parent-ready cao nhat) + 40, goc + {MAX_VOTE_SLOT_DISTANCE_FROM_ROOT}):");
    for (g, pr) in [(0u64, 8u64), (7, 8), (7, 12), (100, 8), (100, 40_000)] {
        println!("  goc {g}, parent-ready cao nhat {pr} -> {}", slot_phieu_toi_da(g, pr));
    }
}
