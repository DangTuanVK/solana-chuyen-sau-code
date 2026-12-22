//! Lịch lạm phát và ngân sách của một epoch: `solana_inflation::Inflation` (bản 3.3.0 Agave ghim)
//! và `Bank::calculate_epoch_inflation_rewards` (agave:runtime/src/bank.rs:3187) trên Bank kiểm thử.
use {
    kinh_te_thu::sach::{Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TuyChon, bank_con, loi_vao, so, sol},
    solana_inflation::Inflation,
};

fn pt(x: f64) -> String {
    format!("{:.6}", x * 100.0).replace('.', ",")
}

fn tp(x: f64, n: usize) -> String {
    format!("{x:.n$}").replace('.', ",")
}

/// Epoch có thời điểm bắt đầu gần `t` năm nhất kể từ slot 0 của cụm ví dụ: epoch 0 dài
/// 432.000 slot 400 ms, các epoch sau 432.000 slot 200 ms.
pub fn epoch_gan(t: f64) -> u64 {
    let d0 = SLOT_MOI_EPOCH as f64 / 78_892_314.984;
    let d = SLOT_MOI_EPOCH as f64 / 157_784_629.968;
    if t <= d0 / 2.0 { 0 } else { 1 + ((t - d0) / d).round().max(0.0) as u64 }
}

pub fn chay() {
    println!("# lam_phat");
    println!("## 1. solana_inflation::Inflation (ban 3.3.0)");
    let day_du = Inflation::full();
    let mac_dinh = Inflation::default();
    println!(
        "Inflation::full(): initial = {}, terminal = {}, taper = {}, foundation = {}, foundation_term = {}",
        day_du.initial, day_du.terminal, day_du.taper, day_du.foundation, day_du.foundation_term
    );
    println!(
        "Inflation::default(): initial = {}, terminal = {}, taper = {}, foundation = {}, foundation_term = {}",
        mac_dinh.initial, mac_dinh.terminal, mac_dinh.taper, mac_dinh.foundation, mac_dinh.foundation_term
    );
    println!("t (nam) | full: total (%) | validator (%) | foundation (%) | default: validator (%) | foundation (%)");
    for t in [0.0, 1.0, 5.0, 5.9, 10.0, 10.3, 11.0] {
        println!(
            "{:>7} | {:>15} | {:>13} | {:>14} | {:>22} | {:>14}",
            tp(t, 1),
            pt(day_du.total(t)),
            pt(day_du.validator(t)),
            pt(day_du.foundation(t)),
            pt(mac_dinh.validator(t)),
            pt(mac_dinh.foundation(t))
        );
    }
    println!("bang cho hinh ve (t nguyen): t; total(t) %");
    for t in 0..=12 {
        println!("  {t}; {}", pt(day_du.total(t as f64)));
    }
    // Thời điểm chạm mức cuối: chia đôi trên hàm total().
    let (mut a, mut b) = (0.0f64, 20.0f64);
    for _ in 0..200 {
        let m = (a + b) / 2.0;
        if day_du.total(m) > day_du.terminal { a = m } else { b = m }
    }
    println!(
        "total(t) cham 1,5% tai t = {} nam (chia doi tren Inflation::total); ln(0,015/0,08)/ln(0,85) = {}",
        tp(b, 6),
        tp((0.015f64 / 0.08).ln() / 0.85f64.ln(), 6)
    );
    let (mut a, mut b) = (0.0f64, 20.0f64);
    let taper30 = |t: f64| (0.08 * 0.70f64.powf(t)).max(0.015);
    for _ in 0..200 {
        let m = (a + b) / 2.0;
        if taper30(m) > 0.015 { a = m } else { b = m }
    }
    println!("bai tap 2: voi taper 0,30 (SIMD-0550, chua bat) muc 1,5% cham tai t = {} nam", tp(b, 6));

    println!("\n## 2. Bank kiem thu: cum A-E, tong cung 600 trieu SOL, cong tinh nang nhu mang chinh");
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(4_000_000 * s);
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(0);
    let i0 = goc.inflation();
    println!("Bank::inflation() o slot 0: initial = {}, terminal = {}, taper = {}, foundation = {}", i0.initial, i0.terminal, i0.taper, i0.foundation);
    println!("capitalization o slot 0 = {} lamport = {} SOL", so(goc.capitalization()), sol(goc.capitalization()));
    println!("ns moi slot: epoch 0 = {}, epoch 1 = {}", so(goc.ns_per_slot_at_slot(0)), so(goc.ns_per_slot_at_slot(SLOT_MOI_EPOCH)));
    println!(
        "epoch_duration_in_years: epoch 0 = {} (432.000 / 78.892.314,984), epoch 1 = {} (432.000 / 157.784.629,968)",
        tp(goc.epoch_duration_in_years(0), 12),
        tp(goc.epoch_duration_in_years(1), 12)
    );
    let d = goc.epoch_duration_in_years(1);
    println!("d = {} nam; d x 365,25 = {} ngay; d x 365,2422 = {} ngay; 432.000 x 0,2 s = {} s", tp(d, 12), tp(d * 365.25, 9), tp(d * 365.2422, 9), 432_000 / 5);

    let cung = 600_000_000 * s;
    println!("\ncalculate_epoch_inflation_rewards(cung = 600 trieu SOL, epoch) tren Bank o dau tung epoch:");
    println!("t muc tieu | epoch | slot | slot_in_year_for_inflation | ti le validator (%) | I (lamport) | floor(rate x cung x d) bang f64 | I (SOL)");
    for t in [0.0, 1.0, 5.0, 5.9, 10.0, 10.3, 11.0] {
        let epoch = epoch_gan(t).max(1);
        let slot = epoch * SLOT_MOI_EPOCH;
        let bank = bank_con(&goc, cum.lanh_dao(0), slot);
        assert_eq!(bank.epoch(), epoch);
        let nam = bank.slot_in_year_for_inflation();
        let rate = bank.inflation().validator(nam);
        let ngan_sach = loi_vao::ngan_sach_epoch(&bank, cung, epoch);
        let cong_thuc = (rate * cung as f64 * bank.epoch_duration_in_years(epoch)) as u64;
        println!(
            "{:>10} | {epoch:>5} | {:>11} | {:>26} | {:>19} | {:>18} | {:>18} | {}",
            tp(t, 1),
            so(slot),
            tp(nam, 9),
            pt(rate),
            so(ngan_sach),
            so(cong_thuc),
            sol(ngan_sach)
        );
        assert_eq!(ngan_sach, cong_thuc);
        if t == 5.9 {
            let nguyen = bank.integer_inflation_rate().unwrap();
            println!(
                "   (ban so nguyen integer_inflation_rate() o cung Bank, thang 10^15, chi dung khi remove_runtime_float_ops bat: {} = {} %)",
                so(nguyen),
                pt(nguyen as f64 / 1e15)
            );
            let ag = agave_math_utils::inflation::epoch_reward(cung, nguyen, SLOT_MOI_EPOCH, bank.ns_per_slot_at_slot(slot)).unwrap();
            println!("   (agave_math_utils::inflation::epoch_reward voi ti le do: {} lamport; lech so voi ban f64: {} lamport)", so(ag), so_lech(ag, ngan_sach));
        }
    }
    println!("\nhe qua cua SIMD-0525 (cung Bank o epoch 1, cung = 600 trieu SOL):");
    let bank = bank_con(&goc, cum.lanh_dao(0), SLOT_MOI_EPOCH);
    let rate = bank.inflation().validator(bank.slot_in_year_for_inflation());
    let i_200 = loi_vao::ngan_sach_epoch(&bank, cung, 1);
    let i_400 = (rate * cung as f64 * goc.epoch_duration_in_years(0)) as u64;
    println!("epoch 200 ms: I = {} lamport; cung ti le voi epoch 400 ms (d gap doi): {} lamport; ti so = {}", so(i_200), so(i_400), tp(i_400 as f64 / i_200 as f64, 9));
    println!("so epoch moi nam: 400 ms = {}; 200 ms = {}", tp(78_892_314.984 / 432_000.0, 4), tp(157_784_629.968 / 432_000.0, 4));

    println!("\n## 3. So minh hoa cua chuong: cung 600 trieu SOL, t = 5,9 nam, epoch 432.000 slot 200 ms");
    let rate = Inflation::full().validator(5.9);
    let d = 432_000.0f64 / 157_784_629.968;
    let i_minh_hoa = (rate * 6e17 * d) as u64;
    println!("Inflation::full().validator(5,9) = {} %; d = {}", pt(rate), tp(d, 12));
    println!("I = floor(validator(5,9) x 6 x 10^17 x d) bang f64 (cung cong thuc voi nhanh f64 cua Bank) = {} lamport = {} SOL", so(i_minh_hoa), sol(i_minh_hoa));
    let lam_tron = (0.030666f64 * 6e17 * 0.00273791) as u64;
    println!("neu lam tron truoc (0,030666 x 6 x 10^17 x 0,00273791): {} lamport (lech {} lamport)", so(lam_tron), so_lech(i_minh_hoa, lam_tron));
}

fn so_lech(a: u64, b: u64) -> String {
    kinh_te_thu::sach::so_dau(a as i64 - b as i64)
}
