//! Ví dụ `ba_tang`: một `AccountsDb` thật với A, B, C ở slot 10 (gốc), 11, 12 và 12' (hai bank
//! cùng số slot 12, khác `BankId`): bộ đệm ghi, bộ đệm đọc, chỉ mục và tệp; flush có dọn và không
//! dọn; `clean_accounts`; thu nhỏ.
//!
//! Hàm của Agave được gọi (agave:accounts-db/src/accounts_db.rs): `new_with_config` (:826),
//! `store_accounts_unfrozen` (:3967), `load` (:2611), `add_root` (:4389), `purge_slot` (:2772),
//! `flush_accounts_cache` (:3092), `flush_rooted_accounts_cache_without_clean` (:3217),
//! `clean_accounts` (:1402), `shrink_candidate_slots` (:2247), `alive_bytes_after_shrink`
//! (:3816), `set_latest_full_snapshot_slot` (:4431); `AccountsCache::load_latest`
//! (accounts_cache.rs:349); `AccountsIndex::get_and_then` (accounts_index.rs:263), `latest_slot`
//! (:416).
use {
    super::{
        LAMPORT_B, abc, du_lieu_b, khoa_a, khoa_b, khoa_c, rut_gon, ten, thu_muc_tam, tk,
        token_program,
    },
    crate::{
        account_info::{AccountInfo, StorageLocation},
        accounts_db::{
            ACCOUNTS_DB_CONFIG_FOR_TESTING, AccountsDb, AccountsDbConfig, PopulateReadCache,
        },
        accounts_file::{AccountsFile, AccountsFileProvider},
        accounts_index::SlotList,
        ancestors::Ancestors,
        bank_id::BankId,
        is_zero_lamport::IsZeroLamport,
    },
    solana_account::{AccountSharedData, ReadableAccount},
    solana_clock::Slot,
    solana_epoch_schedule::EpochSchedule,
    solana_pubkey::Pubkey,
    std::{fmt::Write, ops::ControlFlow, sync::Arc, time::Instant},
};

/// `BankId` của bank thứ hai ở slot 12 (bank 12'); các bank khác dùng `BankId` bằng số slot.
pub const BANK_12P: u64 = 13;

/// Cấu hình kiểm thử của Agave, đổi định dạng tệp về `AppendVec` (mặc định của trình xác thực;
/// cấu hình kiểm thử dùng `Split`).
pub fn cau_hinh() -> AccountsDbConfig {
    AccountsDbConfig {
        accounts_file_provider: AccountsFileProvider::AppendVec,
        ..ACCOUNTS_DB_CONFIG_FOR_TESTING
    }
}

pub fn kho_moi(ten_thu_muc: &str) -> AccountsDb {
    let thu_muc = thu_muc_tam(ten_thu_muc);
    AccountsDb::new_with_config(vec![thu_muc], cau_hinh(), None, Arc::default())
}

pub fn to_tien(v: &[(Slot, u64)]) -> Ancestors {
    Ancestors::from(v.iter().map(|&(s, b)| (s, BankId::new(b))).collect::<Vec<_>>())
}

pub fn ghi(db: &AccountsDb, slot: Slot, bank: u64, anc: &Ancestors, tks: &[(Pubkey, AccountSharedData)]) {
    let cap: Vec<_> = tks.iter().map(|(k, a)| (k, a)).collect();
    db.store_accounts_unfrozen((slot, &cap[..]), BankId::new(bank), anc);
}

pub fn doc(db: &AccountsDb, anc: &Ancestors, pk: &Pubkey, nap_bo_dem_doc: bool) -> Option<(AccountSharedData, Slot)> {
    let p = if nap_bo_dem_doc { PopulateReadCache::True } else { PopulateReadCache::False };
    db.load(anc, pk, p, None::<fn(u64, &Pubkey, usize) -> bool>)
}

/// Slot list của một địa chỉ trong chỉ mục: (slot, store_id, offset logic, cờ zero-lamport).
pub fn slot_list(db: &AccountsDb, pk: &Pubkey) -> Option<Vec<(Slot, u32, u32, bool)>> {
    db.accounts_index.get_and_then(pk, |muc| {
        let r = muc.map(|m| {
            let l: SlotList<AccountInfo> = m.slot_list_read_lock().iter().copied().collect();
            l.iter()
                .map(|(s, i)| (*s, i.store_id(), i.offset(), i.is_zero_lamport()))
                .collect()
        });
        (false, r)
    })
}

/// Kích thước một mục chỉ mục thật (`AccountMapEntry<AccountInfo>`), đo bằng `size_of_val`.
pub fn kich_thuoc_muc() -> usize {
    let db = kho_moi("muc");
    let anc = to_tien(&[(10, 10)]);
    ghi(&db, 10, 10, &anc, &abc()[..1]);
    db.add_root(BankId::new(10));
    db.flush_accounts_cache(true, Some(10));
    let n = db.accounts_index.get_and_then(&khoa_a(), |muc| (false, muc.map(|m| size_of_val(m)).unwrap_or(0)));
    drop(db);
    super::don_tam("muc");
    n
}

/// `alive_bytes_after_shrink` (accounts_db.rs:3816, `pub(crate)`) của tệp ở `slot`.
pub fn song_sau_thu_nho(db: &AccountsDb, slot: Slot) -> usize {
    db.alive_bytes_after_shrink(&db.storage.get_slot_storage_entry(slot).unwrap())
}

#[derive(Debug, Clone, PartialEq)]
pub struct Tep {
    pub slot: Slot,
    pub id: u32,
    pub ten_tep: String,
    pub dinh_dang: &'static str,
    pub len: usize,
    pub luu: u64,
    pub song_byte: usize,
    pub song_tk: usize,
    pub sau_thu_nho: usize,
    /// (offset logic, tên, lamports, data_len) của mọi bản ghi có trong tệp
    pub ban_ghi: Vec<(u32, String, u64, usize)>,
    /// (offset logic, data_len, slot đánh dấu)
    pub loi_thoi: Vec<(u32, usize, Slot)>,
    pub bia_mo: Vec<u32>,
}

pub fn cac_tep(db: &AccountsDb) -> Vec<Tep> {
    let mut v: Vec<Tep> = db
        .storage
        .iter()
        .map(|(slot, st)| {
            let mut ban_ghi = Vec::new();
            st.accounts
                .scan_accounts_without_data(|off, acc| {
                    ban_ghi.push((off, ten(acc.pubkey).to_string(), acc.lamports, acc.data_len));
                    ControlFlow::Continue(())
                })
                .unwrap();
            let mut loi_thoi: Vec<_> = st.obsolete_accounts_read_lock().accounts.iter().map(|i| (i.offset, i.data_len, i.slot)).collect();
            loi_thoi.sort();
            let mut bia_mo: Vec<u32> = st.tombstone_offsets_read_lock().iter().copied().collect();
            bia_mo.sort();
            Tep {
                slot,
                id: st.id(),
                ten_tep: st.path().file_name().unwrap().to_string_lossy().into_owned(),
                dinh_dang: match &st.accounts {
                    AccountsFile::AppendVec(_) => "AppendVec",
                    AccountsFile::Split(_) => "Split",
                },
                len: st.accounts.len(),
                luu: st.num_stored_bytes(),
                song_byte: st.num_alive_bytes(),
                song_tk: st.num_alive_accounts(),
                sau_thu_nho: db.alive_bytes_after_shrink(&st),
                ban_ghi,
                loi_thoi,
                bia_mo,
            }
        })
        .collect();
    v.sort_by_key(|t| t.slot);
    v
}

pub fn in_tep(o: &mut String, db: &AccountsDb) {
    let v = cac_tep(db);
    writeln!(o, "so tep luu tru: {}", v.len()).unwrap();
    for t in &v {
        writeln!(o, "  tep \"{}\" (slot {}, id {}, {}): len = {}, num_stored_bytes = {}, song = {} byte / {} tai khoan, alive_bytes_after_shrink = {}", t.ten_tep, t.slot, t.id, t.dinh_dang, t.len, t.luu, t.song_byte, t.song_tk, t.sau_thu_nho).unwrap();
        // Thứ tự bản ghi trong tệp do flush tạo là thứ tự duyệt DashMap của SlotCache (bộ băm khởi
        // tạo ngẫu nhiên), đổi giữa các lần chạy: dòng tất định liệt kê theo tên, dòng [do] ghi
        // offset của lần chạy này.
        let mut theo_ten = t.ban_ghi.clone();
        theo_ten.sort_by(|x, y| x.1.cmp(&y.1));
        let nhan = |off: &u32| {
            if t.loi_thoi.iter().any(|x| x.0 == *off) {
                " [loi thoi]"
            } else if t.bia_mo.contains(off) {
                " [bia mo]"
            } else {
                ""
            }
        };
        for (off, n, lam, dl) in &theo_ten {
            writeln!(o, "    ban ghi {n}: lamports = {lam}, data_len = {dl}, luu {} byte{}", crate::append_vec::AppendVec::calculate_stored_size(*dl), nhan(off)).unwrap();
        }
        let thu_tu: Vec<String> = t.ban_ghi.iter().map(|(off, n, _, _)| format!("{n}@{}", off * 8)).collect();
        writeln!(o, "    [do] thu tu trong tep (ten@offset byte): {}", thu_tu.join(", ")).unwrap();
        if !t.loi_thoi.is_empty() {
            let mut v: Vec<String> = t.loi_thoi.iter().map(|(off, dl, sl)| format!("({}, data_len {dl}, danh dau o slot {sl})", t.ban_ghi.iter().find(|b| b.0 == *off).map(|b| b.1.clone()).unwrap_or_default())).collect();
            v.sort();
            writeln!(o, "    obsolete_accounts = [{}]", v.join(", ")).unwrap();
        }
        if !t.bia_mo.is_empty() {
            let mut v: Vec<String> = t.bia_mo.iter().map(|off| t.ban_ghi.iter().find(|b| b.0 == *off).map(|b| b.1.clone()).unwrap_or_default()).collect();
            v.sort();
            writeln!(o, "    tombstone_offsets tro toi ban ghi cua: [{}]", v.join(", ")).unwrap();
        }
    }
}

pub fn in_slot_list(o: &mut String, db: &AccountsDb) {
    for pk in [khoa_a(), khoa_b(), khoa_c()] {
        match slot_list(db, &pk) {
            None => writeln!(o, "  slot list {}: (khong co muc trong chi muc)", ten(&pk)).unwrap(),
            Some(l) => {
                let s: Vec<String> = l.iter().map(|(s, id, _, z)| format!("({s}, tep id {id}{})", if *z { ", zero-lamport" } else { "" })).collect();
                let off: Vec<String> = l.iter().map(|(_, _, off, _)| (off * 8).to_string()).collect();
                writeln!(o, "  slot list {}: [{}]", ten(&pk), s.join(", ")).unwrap();
                writeln!(o, "    [do] offset byte tuong ung: [{}]", off.join(", ")).unwrap();
            }
        }
    }
}

fn in_bo_dem_ghi(o: &mut String, db: &AccountsDb) {
    let goc: Vec<String> = db.accounts_cache.roots_to_flush(None).iter().map(|(s, b)| format!("slot {s} (BankId {})", u64::from(*b))).collect();
    writeln!(o, "  bo dem ghi: {} SlotCache, {} byte; goc chua flush = [{}]; max_root = {}", db.accounts_cache.num_slots(), db.accounts_cache.size(), goc.join(", "), db.max_root()).unwrap();
}

/// Mô tả kết quả đọc; tầng trả lời được suy bằng cách thăm dò `AccountsCache::load_latest`
/// (trường thống kê `load_account_stats` là riêng tư; `vet_kho.sh` đếm trực tiếp bằng gdb).
pub fn mo_ta(db: &AccountsDb, anc: &Ancestors, pk: &Pubkey) -> String {
    let trong_bo_dem_ghi = db.accounts_cache.load_latest(pk, anc).map(|(c, s)| (c.account.lamports(), s));
    let kq = doc(db, anc, pk, false);
    let gia_tri = match &kq {
        Some((a, s)) => format!("lamports = {}, data_len = {}{}, slot {s}", a.lamports(), a.data().len(), a.data().first().map(|b| format!(", byte dau 0x{b:02X}")).unwrap_or_default()),
        None => "None".to_string(),
    };
    let tang = match (trong_bo_dem_ghi, &kq) {
        (Some((0, s)), None) => format!("bo dem ghi co ban zero-lamport o slot {s}; load loc thanh None"),
        (Some(_), _) => "bo dem ghi".to_string(),
        (None, Some(_)) => "chi muc + tep (hoac bo dem doc)".to_string(),
        (None, None) => "khong co o tang nao".to_string(),
    };
    format!("{}: {gia_tri}  <- {tang}", ten(pk))
}

fn in_doc(o: &mut String, db: &AccountsDb, nhan: &str, anc: &Ancestors) {
    writeln!(o, "  load voi to tien {nhan}:").unwrap();
    for pk in [khoa_a(), khoa_b(), khoa_c()] {
        writeln!(o, "    {}", mo_ta(db, anc, &pk)).unwrap();
    }
}

pub fn b_sua(byte_dau: u8) -> AccountSharedData {
    let mut d = du_lieu_b();
    d[0] = byte_dau;
    tk(LAMPORT_B, d, token_program())
}

/// Bước 1–3 của kịch bản: slot 10 thành gốc và flush riêng; ghi slot 11, 12, 12'.
pub fn dung_kich_ban(db: &AccountsDb) {
    let a10 = to_tien(&[(10, 10)]);
    ghi(db, 10, 10, &a10, &abc());
    db.add_root(BankId::new(10));
    db.flush_accounts_cache(true, Some(10));
    ghi_nhanh(db);
}

/// Slot 11 (A, B), slot 12 (A, đóng C), slot 12' (B) vào bộ đệm ghi.
pub fn ghi_nhanh(db: &AccountsDb) {
    let a11 = to_tien(&[(10, 10), (11, 11)]);
    ghi(db, 11, 11, &a11, &[(khoa_a(), tk(4_000_000_000, vec![], Pubkey::default())), (khoa_b(), b_sua(0xFF))]);
    ghi(db, 12, 12, &nhanh_12(), &[(khoa_a(), tk(3_000_000_000, vec![], Pubkey::default())), (khoa_c(), tk(0, vec![], Pubkey::default()))]);
    ghi(db, 12, BANK_12P, &nhanh_12p(), &[(khoa_b(), b_sua(0xEE))]);
}

pub fn nhanh_12() -> Ancestors {
    to_tien(&[(10, 10), (11, 11), (12, 12)])
}
pub fn nhanh_12p() -> Ancestors {
    to_tien(&[(10, 10), (11, 11), (12, BANK_12P)])
}

/// 11 và 12 thành gốc, bank 12' bị loại.
pub fn chot_goc(db: &AccountsDb) {
    db.add_root(BankId::new(11));
    db.add_root(BankId::new(12));
    db.purge_slot(BankId::new(BANK_12P), true);
}

fn do_ns(lap: u32, mut f: impl FnMut()) -> u128 {
    let t = Instant::now();
    for _ in 0..lap {
        f();
    }
    t.elapsed().as_nanos() / lap as u128
}

pub fn chay(o: &mut String) {
    writeln!(o, "# ba_tang: AccountsDb that cua Agave v4.5.0 voi A, B, C o slot 10, 11, 12 va 12'").unwrap();
    writeln!(o, "cau hinh: ACCOUNTS_DB_CONFIG_FOR_TESTING, doi accounts_file_provider thanh AppendVec; BankId = so slot, rieng bank 12' co BankId {BANK_12P}").unwrap();
    let db = kho_moi("ba-tang");
    writeln!(o, "thu muc tai khoan: {}", rut_gon(&db.paths[0])).unwrap();
    writeln!(o, "so bin cua chi muc (cau hinh kiem thu): {}", db.accounts_index.bins()).unwrap();

    writeln!(o, "## 1. Slot 10: ghi A, B, C vao bo dem ghi").unwrap();
    let a10 = to_tien(&[(10, 10)]);
    ghi(&db, 10, 10, &a10, &abc());
    in_bo_dem_ghi(o, &db);
    in_slot_list(o, &db);
    in_tep(o, &db);
    in_doc(o, &db, "{10}", &a10);
    let t_ghi = do_ns(2000, || {
        doc(&db, &a10, &khoa_b(), false);
    });

    writeln!(o, "## 2. Slot 10 thanh goc (add_root) va duoc flush rieng (flush_accounts_cache(true, Some(10)))").unwrap();
    db.add_root(BankId::new(10));
    writeln!(o, "sau add_root, truoc flush:").unwrap();
    in_bo_dem_ghi(o, &db);
    in_slot_list(o, &db);
    db.flush_accounts_cache(true, Some(10));
    writeln!(o, "sau flush:").unwrap();
    in_bo_dem_ghi(o, &db);
    in_tep(o, &db);
    in_slot_list(o, &db);
    writeln!(o, "kich thuoc mot muc chi muc (size_of_val): {} byte", db.accounts_index.get_and_then(&khoa_a(), |m| (false, m.map(|m| size_of_val(m)).unwrap_or(0)))).unwrap();
    in_doc(o, &db, "{10}", &a10);
    // Đọc từ tệp: PopulateReadCache::False để lần đọc sau vẫn đi qua chỉ mục và tệp.
    let t_tep = do_ns(2000, || {
        doc(&db, &a10, &khoa_b(), false);
    });
    // Nạp bộ đệm đọc một lần, sau đó mọi lần đọc trúng bộ đệm đọc.
    doc(&db, &a10, &khoa_b(), true);
    let t_doc = do_ns(2000, || {
        doc(&db, &a10, &khoa_b(), true);
    });
    writeln!(o, "[do] thoi gian load B (trung binh 2.000 lan, ns): bo dem ghi = {t_ghi}, chi muc + tep = {t_tep}, bo dem doc = {t_doc}").unwrap();

    writeln!(o, "## 3. Slot 11 (A, B), slot 12 (A, dong C), slot 12' (B): chua slot nao thanh goc").unwrap();
    ghi_nhanh(&db);
    in_bo_dem_ghi(o, &db);
    writeln!(o, "  chi muc chi chua slot da flush:").unwrap();
    in_slot_list(o, &db);
    in_doc(o, &db, "nhanh 12 = {10, 11, 12}", &nhanh_12());
    in_doc(o, &db, "nhanh 12' = {10, 11, 12'}", &nhanh_12p());
    in_doc(o, &db, "{10, 11}", &to_tien(&[(10, 10), (11, 11)]));
    in_doc(o, &db, "{10}", &a10);

    writeln!(o, "## 4. 11 va 12 thanh goc, bank 12' bi loai (purge_slot), flush CO DON ca lo {{11, 12}}").unwrap();
    chot_goc(&db);
    in_bo_dem_ghi(o, &db);
    in_doc(o, &db, "{12} (truoc flush)", &to_tien(&[(12, 12)]));
    db.flush_accounts_cache(true, Some(12));
    writeln!(o, "sau flush_accounts_cache(true, Some(12)):").unwrap();
    in_bo_dem_ghi(o, &db);
    in_tep(o, &db);
    in_slot_list(o, &db);
    in_doc(o, &db, "{12} (sau flush)", &to_tien(&[(12, 12)]));
    let st12 = db.storage.get_slot_storage_entry(12).unwrap();
    writeln!(o, "tep slot 12: latest_full_snapshot_slot = {:?}: alive_bytes_after_shrink = {}", db.latest_full_snapshot_slot(), db.alive_bytes_after_shrink(&st12)).unwrap();
    db.set_latest_full_snapshot_slot(11);
    writeln!(o, "tep slot 12: latest_full_snapshot_slot = {:?}: alive_bytes_after_shrink = {}", db.latest_full_snapshot_slot(), db.alive_bytes_after_shrink(&st12)).unwrap();
    db.set_latest_full_snapshot_slot(12);
    writeln!(o, "tep slot 12: latest_full_snapshot_slot = {:?}: alive_bytes_after_shrink = {}", db.latest_full_snapshot_slot(), db.alive_bytes_after_shrink(&st12)).unwrap();
    writeln!(o, "ung vien thu nho (shrink_candidate_slots): {:?}", { let mut v: Vec<_> = db.shrink_candidate_slots.lock().unwrap().iter().copied().collect(); v.sort(); v }).unwrap();
    let n = db.shrink_candidate_slots(&EpochSchedule::default());
    writeln!(o, "shrink_candidate_slots() thu nho {n} tep; sau do:").unwrap();
    in_tep(o, &db);
    in_slot_list(o, &db);
    drop(st12);
    drop(db);

    writeln!(o, "## 5. Bien the: cung kich ban, flush KHONG DON (flush_rooted_accounts_cache_without_clean)").unwrap();
    let db = kho_moi("ba-tang-khong-don");
    dung_kich_ban(&db);
    chot_goc(&db);
    db.flush_rooted_accounts_cache_without_clean();
    in_bo_dem_ghi(o, &db);
    in_tep(o, &db);
    in_slot_list(o, &db);
    in_doc(o, &db, "{12}", &to_tien(&[(12, 12)]));
    in_doc(o, &db, "{11} (max_root cua phep tra = 11)", &to_tien(&[(11, 11)]));
    writeln!(o, "sau clean_accounts(12):").unwrap();
    db.clean_accounts(12);
    in_tep(o, &db);
    in_slot_list(o, &db);
    writeln!(o, "ung vien thu nho: {:?}", { let mut v: Vec<_> = db.shrink_candidate_slots.lock().unwrap().iter().copied().collect(); v.sort(); v }).unwrap();
    let truoc: u64 = cac_tep(&db).iter().map(|t| t.luu).sum();
    let n = db.shrink_candidate_slots(&EpochSchedule::default());
    let sau: u64 = cac_tep(&db).iter().map(|t| t.luu).sum();
    writeln!(o, "shrink_candidate_slots() thu nho {n} tep: tong num_stored_bytes {truoc} -> {sau}").unwrap();
    in_tep(o, &db);
    in_slot_list(o, &db);
    in_doc(o, &db, "{12}", &to_tien(&[(12, 12)]));

    writeln!(o, "## 6. latest_slot (bai tap 2): slot list [(10, x), (12, y)]").unwrap();
    let x = AccountInfo::new(StorageLocation::AccountsFile(0, 0), false);
    let y = AccountInfo::new(StorageLocation::AccountsFile(1, 0), false);
    let l = [(10u64, x), (12u64, y)];
    for (nhan, anc, max_root) in [
        ("to tien {10, 11}, max_root = 10", to_tien(&[(10, 10), (11, 11)]), Some(10)),
        ("to tien {10, 12}, max_root = 10", to_tien(&[(10, 10), (12, 12)]), Some(10)),
        ("to tien {11}, max_root = 11", to_tien(&[(11, 11)]), Some(11)),
        ("to tien {13}, max_root = 13", to_tien(&[(13, 13)]), Some(13)),
        ("to tien {9}, max_root = 9", to_tien(&[(9, 9)]), Some(9)),
    ] {
        let i = db.accounts_index.latest_slot(Some(&anc), &l, max_root);
        writeln!(o, "  {nhan}: latest_slot = {:?} -> {}", i, i.map(|i| format!("muc cua slot {}", l[i].0)).unwrap_or("khong co".into())).unwrap();
    }
    writeln!(o, "  (get_with_and_then dat max_root = ancestors.min_slot(), accounts_index.rs:279)").unwrap();
    drop(db);
    super::don_tam("ba-tang");
    super::don_tam("ba-tang-khong-don");
}
