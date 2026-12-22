//! Hằng số thời gian của Votor và `TimerManager` thật (luồng hẹn giờ của Agave, đồng hồ thật).
use {
    std::time::{Duration, Instant},
    votor_thu::{cum::Cum, event::VotorEvent, nut::Nut, ten_su_kien, tro},
};

/// Đặt hẹn giờ cho cửa sổ bắt đầu ở `slot` trên `TimerManager` của một nút mới và đo thời điểm
/// từng sự kiện (ms kể từ lúc đặt). Trả về (tên sự kiện, ms).
pub fn do_cua_so(cum: &Cum, slot: u64, dung_yen: Option<u64>, delta_block: Duration) -> Vec<(String, f64)> {
    let nut = Nut::moi(cum, 0);
    let t0 = Instant::now();
    assert!(nut.dat_hen_gio(slot, dung_yen, delta_block, delta_block));
    let mut kq = vec![];
    while kq.len() < 5 {
        let e: VotorEvent = nut.hen_gio.recv_timeout(Duration::from_secs(30)).expect("co su kien");
        kq.push((ten_su_kien(&e), t0.elapsed().as_secs_f64() * 1000.0));
    }
    kq
}

/// Hệ số giãn theo công thức của `calculate_timeout_multiplier` (timers.rs:19–32): 1,05^w với
/// w = (slot − slot đứng yên) / 4 (chia nguyên). Hàm gốc là hàm riêng nên công thức được viết
/// lại ở đây; giá trị được đối chiếu với phép đo trên `TimerManager` thật.
pub fn he_so(slot: u64, dung_yen: Option<u64>) -> f64 {
    match dung_yen {
        None => 1.0,
        Some(s0) => 1.05_f64.powi((slot.saturating_sub(s0) / 4) as i32),
    }
}

/// `TimeoutConfig::scaled` (timers.rs:42–54): delta_timeout nhân hệ số, chặn trên 3.600 s.
pub fn delta_timeout_gian(delta_timeout: Duration, he_so: f64) -> Duration {
    const MAX_TIMEOUT: Duration = Duration::from_secs(3600);
    Duration::try_from_secs_f64((delta_timeout.as_secs_f64() * he_so).clamp(0.0, MAX_TIMEOUT.as_secs_f64()))
        .unwrap_or(MAX_TIMEOUT)
}

pub fn chay() {
    let h = tro::hang_so();
    println!("== 1. Hang so (agave:votor/src/common.rs)");
    println!("DELTA = {} ms", h.delta.as_millis());
    println!("DELTA_TIMEOUT = {} ms", h.delta_timeout.as_millis());
    println!("DELTA_STANDSTILL = {} ms", h.delta_standstill.as_millis());
    println!("SAFE_TO_NOTAR_MIN_NOTARIZE_ONLY = {:?}", h.safe_to_notar_min_notarize_only);
    println!("SAFE_TO_NOTAR_MIN_NOTARIZE_FOR_NOTARIZE_OR_SKIP = {:?}", h.safe_to_notar_min_notarize_for_notarize_or_skip);
    println!("SAFE_TO_NOTAR_MIN_NOTARIZE_AND_SKIP = {:?}", h.safe_to_notar_min_notarize_and_skip);
    println!("SAFE_TO_SKIP_THRESHOLD = {:?}", h.safe_to_skip_threshold);
    println!("MAX_NOTAR_FALLBACK_BLOCKS = {}", h.max_notar_fallback_blocks);
    let cum = Cum::chuong();
    let goc = cum.bank_goc();
    println!("Bank cua cum mo phong: ns_per_slot_at_slot(8) = {} ns (delta_block va delta_first_fec_set ma handle_parent_ready_event dung)", goc.ns_per_slot_at_slot(8));
    println!("Bank kiem thu mac dinh (khong sua genesis): ns_per_slot = {} ns", {
        let g = solana_runtime::genesis_utils::create_genesis_config(1_000_000).genesis_config;
        solana_runtime::bank::Bank::new_for_tests(&g).ns_per_slot_at_slot(8)
    });

    println!();
    println!("== 2. Lich het gio cua cua so slot 8..11 theo may trang thai TimerState (timers.rs:88-160)");
    println!("T la luc dat hen gio (xu ly ParentReady). TimeoutCrashedLeader(s) tai T + delta_timeout + delta_first_fec_set;");
    println!("Timeout(s + i) tai T + delta_timeout + (i + 1) * delta_block, i = 0..3.");
    for (ten, db) in [("mang chinh, delta_block = 200 ms", 200u64), ("sach trang, delta_block = 400 ms", 400)] {
        let dt = h.delta_timeout.as_millis() as u64;
        let ds: Vec<String> = (0..4).map(|i| format!("Timeout({}) {} ms", 8 + i, dt + (i + 1) * db)).collect();
        println!("  {ten}: TimeoutCrashedLeader(8) {} ms; {}", dt + db, ds.join("; "));
    }

    println!();
    println!("== 3. He so gian khi dung yen: 1,05^w, w = so cua so ke tu slot dung yen (cong thuc cua timers.rs:19-32)");
    println!("cot: w | he so | delta_timeout (ms) | Timeout cua bon slot voi delta_block = 200 ms (ms)");
    let dt = h.delta_timeout;
    for w in [0u64, 1, 2, 5, 10, 20, 50, 100, 150, 186, 187, 200] {
        let k = he_so(8 + 4 * w, Some(8));
        let d = delta_timeout_gian(dt, k);
        let ms = d.as_secs_f64() * 1000.0;
        println!("  {w:>3} | {k:>14.6} | {ms:>14.3} | {:.3}, {:.3}, {:.3}, {:.3}", ms + 200.0, ms + 400.0, ms + 600.0, ms + 800.0);
    }
    let w_tran = (0u64..).find(|&w| dt.as_secs_f64() * 1.05_f64.powi(w as i32) >= 3600.0).unwrap();
    println!("so cua so nho nhat de delta_timeout cham tran 3.600 s: w = {w_tran} (400 ms x 1,05^{} = {:.1} s; x 1,05^{w_tran} = {:.1} s truoc khi chan)", w_tran - 1, 0.4 * 1.05_f64.powi(w_tran as i32 - 1), 0.4 * 1.05_f64.powi(w_tran as i32));
    println!("thoi gian that de di het {w_tran} cua so khong tinh o day (moi cua so dai them 5 %)");
    println!("chia nguyen: slot 8 + 4w + 3 van thuoc cua so w: he_so(11, Some(8)) = {}; he_so(12, Some(8)) = {}", he_so(11, Some(8)), he_so(12, Some(8)));

    println!();
    println!("== 4. [do] TimerManager that (dong ho that; so do thay doi vai phan nghin giay giua cac lan chay)");
    for (ten, slot, dy, db) in [
        ("cua so 8..11, khong dung yen, delta_block = 200 ms", 8u64, None, 200u64),
        ("cua so 8..11, khong dung yen, delta_block = 400 ms", 8, None, 400),
        ("cua so 88..91, dung yen tu slot 8 (w = 20), delta_block = 200 ms", 88, Some(8u64), 200),
    ] {
        let kq = do_cua_so(&cum, slot, dy, Duration::from_millis(db));
        let k = he_so(slot, dy);
        let dtg = delta_timeout_gian(dt, k).as_secs_f64() * 1000.0;
        println!(" [do] {ten}: du kien delta_timeout = {dtg:.1} ms");
        for (i, (e, ms)) in kq.iter().enumerate() {
            let du_kien = dtg + (i.max(1) as f64) * db as f64;
            println!(" [do]   {e:<26} do {ms:>8.1} ms | du kien {du_kien:>7.1} ms | lech {:>5.1} ms", ms - du_kien);
        }
    }
}
