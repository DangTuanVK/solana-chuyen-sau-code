//! Ví dụ `thu_nho`: chọn tệp để thu nhỏ theo tổng dung lượng
//! (`AccountsDb::select_candidates_by_total_usage`, agave:accounts-db/src/accounts_db.rs:2127).
//! Hàm này là `fn` riêng của module `accounts_db` nên được chạy qua lối vào công khai
//! `shrink_candidate_slots` (:2247); tỉ lệ ở từng bước lấy từ chính các dòng `debug!` của hàm
//! (:2175, :2187) bằng một bộ ghi log của sách.
use {
    super::{
        ba_tang::{cac_tep, ghi, kho_moi, to_tien},
        so, tk,
    },
    crate::bank_id::BankId,
    solana_clock::Slot,
    solana_epoch_schedule::EpochSchedule,
    solana_pubkey::Pubkey,
    std::{
        fmt::Write,
        sync::{Mutex, Once},
        thread::ThreadId,
    },
};

/// Bộ ghi log của sách: giữ lại ba loại dòng log của Agave (hai dòng `debug!` của
/// `select_candidates_by_total_usage` và dòng `error!` của `Bank::verify_accounts`), kèm luồng ghi.
pub struct BoGhi;
pub static DONG: Mutex<Vec<(ThreadId, String)>> = Mutex::new(Vec::new());
pub static CAI: Once = Once::new();

impl log::Log for BoGhi {
    fn enabled(&self, m: &log::Metadata) -> bool {
        m.level() <= log::Level::Debug
    }
    fn log(&self, r: &log::Record) {
        if self.enabled(r.metadata()) {
            let s = r.args().to_string();
            if s.starts_with("alive_ratio:") || s.starts_with("Shrinking goal") || s.starts_with("Verifying accounts failed") {
                DONG.lock().unwrap().push((std::thread::current().id(), s));
            }
        }
    }
    fn flush(&self) {}
}

/// Chạy `f` và trả về các dòng log (thuộc ba loại trên) mà luồng hiện tại ghi trong lúc đó.
pub fn bat_log<R>(f: impl FnOnce() -> R) -> (R, Vec<String>) {
    CAI.call_once(|| {
        let _ = log::set_logger(&BoGhi);
        log::set_max_level(log::LevelFilter::Debug);
    });
    let toi = std::thread::current().id();
    DONG.lock().unwrap().retain(|(t, _)| *t != toi);
    let r = f();
    let mut d = DONG.lock().unwrap();
    let v = d.iter().filter(|(t, _)| *t == toi).map(|(_, s)| s.clone()).collect();
    d.retain(|(t, _)| *t != toi);
    (r, v)
}

/// Địa chỉ thứ `i` của tệp `tep` (tài khoản 0 byte dữ liệu, lưu 136 byte).
fn dia_chi(tep: u8, i: u8) -> Pubkey {
    let mut b = [0u8; 32];
    b[0] = 0xD0 + tep;
    b[1] = i;
    Pubkey::new_from_array(b)
}

#[derive(Debug, Clone, PartialEq)]
pub struct KetQua {
    /// (slot, num_stored_bytes, alive_bytes_after_shrink) trước khi thu nhỏ
    pub truoc: Vec<(Slot, u64, usize)>,
    pub ung_vien: Vec<Slot>,
    /// dòng debug! của select_candidates_by_total_usage
    pub nhat_ky: Vec<String>,
    /// tỉ lệ byte sống toàn cục ở đầu mỗi vòng lặp
    pub ti_le: Vec<f64>,
    pub so_tep_thu_nho: usize,
    pub sau: Vec<(Slot, u64, usize)>,
    pub ung_vien_con_lai: Vec<Slot>,
}

/// Dựng ba tệp (stored, alive) = (100, 10), (100, 60), (100, 95) theo đơn vị 136 byte ở slot 1,
/// 2, 3 (ghi 100 tài khoản mỗi slot, sau đó slot 4 ghi đè 90, 40 và 5 tài khoản), dọn và gọi
/// `shrink_candidate_slots`.
pub fn tinh() -> KetQua {
    let db = kho_moi("thu-nho");
    for tep in 1..=3u8 {
        let slot = tep as Slot;
        let tks: Vec<_> = (0..100u8).map(|i| (dia_chi(tep, i), tk(1_000_000 + i as u64, vec![], Pubkey::default()))).collect();
        ghi(&db, slot, slot, &to_tien(&[(slot, slot)]), &tks);
        db.add_root(BankId::new(slot));
        db.flush_accounts_cache(true, Some(slot));
    }
    // Slot 4 ghi đè: 90 tài khoản của tệp 1, 40 của tệp 2, 5 của tệp 3.
    let mut de = Vec::new();
    for (tep, n) in [(1u8, 90u8), (2, 40), (3, 5)] {
        for i in 0..n {
            de.push((dia_chi(tep, i), tk(2_000_000 + i as u64, vec![], Pubkey::default())));
        }
    }
    ghi(&db, 4, 4, &to_tien(&[(4, 4)]), &de);
    db.add_root(BankId::new(4));
    db.flush_accounts_cache(true, Some(4));
    let lay = |db: &crate::accounts_db::AccountsDb| cac_tep(db).iter().map(|t| (t.slot, t.luu, t.sau_thu_nho)).collect::<Vec<_>>();
    let truoc = lay(&db);
    let ds = |db: &crate::accounts_db::AccountsDb| {
        let mut v: Vec<Slot> = db.shrink_candidate_slots.lock().unwrap().iter().copied().collect();
        v.sort();
        v
    };
    let ung_vien = ds(&db);
    let (so_tep_thu_nho, nhat_ky) = bat_log(|| db.shrink_candidate_slots(&EpochSchedule::default()));
    let ti_le = nhat_ky
        .iter()
        .filter(|s| s.starts_with("alive_ratio:"))
        .map(|s| s["alive_ratio: ".len()..].split(' ').next().unwrap().parse().unwrap())
        .collect();
    let kq = KetQua { truoc, ung_vien, nhat_ky, ti_le, so_tep_thu_nho, sau: lay(&db), ung_vien_con_lai: ds(&db) };
    drop(db);
    super::don_tam("thu-nho");
    kq
}

/// Ngưỡng "ancient" theo `get_oldest_non_ancient_slot_from_slot` (accounts_db.rs:1163; hàm riêng,
/// công thức chép lại): min(max_root, max_root + offset − (slots_per_epoch − 1)), trừ bão hòa.
pub fn nguong_ancient(max_root: Slot, offset: Option<i64>, slots_per_epoch: u64) -> Slot {
    let mut r = max_root;
    if let Some(off) = offset {
        r = if off > 0 { r.saturating_add(off as u64) } else { r.saturating_sub(off.unsigned_abs()) };
    }
    r = r.saturating_sub(slots_per_epoch - 1);
    r.min(max_root)
}

pub fn chay(o: &mut String) {
    writeln!(o, "# thu_nho: chon tep de thu nho (select_candidates_by_total_usage) tren AccountsDb that").unwrap();
    writeln!(o, "DEFAULT_ACCOUNTS_SHRINK_RATIO = {}; kieu nguong mac dinh: TotalSpace", crate::accounts_db::DEFAULT_ACCOUNTS_SHRINK_RATIO).unwrap();
    writeln!(o, "don vi cua vi du: 1 = 136 byte (mot tai khoan 0 byte du lieu)").unwrap();
    let k = tinh();
    writeln!(o, "## 1. Truoc khi thu nho (sau flush co don cua slot 4)").unwrap();
    for (slot, luu, song) in &k.truoc {
        writeln!(o, "tep slot {slot}: num_stored_bytes = {} ({} don vi), alive_bytes_after_shrink = {} ({} don vi), ti le = {:.4}", so(*luu), luu / 136, so(*song as u64), song / 136, *song as f64 / *luu as f64).unwrap();
    }
    writeln!(o, "ung vien (shrink_candidate_slots): {:?}", k.ung_vien).unwrap();
    writeln!(o, "## 2. Dong debug! cua select_candidates_by_total_usage (accounts_db.rs:2175, :2187)").unwrap();
    for s in &k.nhat_ky {
        writeln!(o, "  {s}").unwrap();
    }
    writeln!(o, "ti le toan cuc o dau moi vong: {}", k.ti_le.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(" -> ")).unwrap();
    writeln!(o, "## 3. Sau shrink_candidate_slots()").unwrap();
    writeln!(o, "so tep duoc thu nho: {}", k.so_tep_thu_nho).unwrap();
    for (slot, luu, song) in &k.sau {
        writeln!(o, "tep slot {slot}: num_stored_bytes = {} ({} don vi), song {} don vi", so(*luu), luu / 136, song / 136).unwrap();
    }
    let (t, s): (u64, u64) = (k.truoc.iter().filter(|x| x.0 <= 3).map(|x| x.1).sum(), k.sau.iter().filter(|x| x.0 <= 3).map(|x| x.1).sum());
    let song: u64 = k.sau.iter().filter(|x| x.0 <= 3).map(|x| x.2 as u64).sum();
    writeln!(o, "ba tep slot 1..3: tong luu {} -> {} byte; ti le song {:.4} -> {:.4}", so(t), so(s), song as f64 / t as f64, song as f64 / s as f64).unwrap();
    writeln!(o, "ung vien con lai cho vong sau: {:?}", k.ung_vien_con_lai).unwrap();

    writeln!(o, "## 4. Nguong ancient = min(max_root, max_root + offset - (slots_per_epoch - 1))").unwrap();
    let es = EpochSchedule::default();
    writeln!(o, "slots_per_epoch = {}, offset mac dinh = 100.000 (ANCIENT_APPEND_VEC_DEFAULT_OFFSET, accounts_db.rs:254)", so(es.slots_per_epoch)).unwrap();
    for mr in [12u64, 331_999, 332_000, 1_000_000, 484_308_550] {
        writeln!(o, "max_root = {:>11}: slot cu nhat chua ancient = {:>11}", so(mr), so(nguong_ancient(mr, Some(100_000), es.slots_per_epoch))).unwrap();
    }
    writeln!(o, "khoang cach = slots_per_epoch - 1 - offset = {} slot", so(es.slots_per_epoch - 1 - 100_000)).unwrap();
    writeln!(o, "offset = None (cau hinh kiem thu): max_root = 1.000.000 -> {}", so(nguong_ancient(1_000_000, None, es.slots_per_epoch))).unwrap();
}
