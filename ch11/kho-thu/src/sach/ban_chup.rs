//! Ví dụ `ban_chup`: phần của bản chụp chạy được trên máy không có io_uring.
//!
//! Đường tạo và nạp bản chụp của Agave (`bank_to_full_snapshot_archive`,
//! agave:runtime/src/snapshot_bank_utils.rs:694; `bank_from_snapshot_archives`, :142) đọc ghi
//! tệp qua io_uring nên không chạy được trên nhân 4.18. Ví dụ này: (1) gọi hàm thật và in lỗi;
//! (2) dựng từng thành phần của bản chụp bằng các hàm thật không chạm io_uring: tệp bank
//! (`serialize_bank_snapshot_into`, serde_snapshot.rs:668, theo đúng đoạn 512–529 của
//! snapshot_utils.rs), tệp status_cache (`serialize_status_cache_into`), danh sách tệp tài khoản
//! (`Bank::get_snapshot_storages`, bank.rs:5697), tên tệp lưu trữ (`build_*_archive_path`,
//! agave:snapshots/src/paths.rs:53, :70), `SnapshotHash`; (3) đọc lại tệp bank
//! (`fields_from_stream`, serde_snapshot.rs:537); (4) chạy phép kiểm lúc khởi động
//! (`Bank::verify_snapshot_bank`, bank.rs:5842) trước và sau khi sửa một byte của tệp tài khoản;
//! (5) [sach] tự đóng một tệp tar.zst theo bố cục của `archive_snapshot` (snapshots/src/archive.rs)
//! để liệt kê các mục.
use {
    super::{
        bam_bank::{bank_con, dong_bang, kich_ban, lt_cua_bank, mint},
        goc_tam, hex, khoa_b, rut_gon, so, thu_muc_tam, thu_nho::bat_log, tk,
    },
    crate::{
        bank::Bank,
        serde_snapshot::{self, ExtraFieldsToSerialize},
        snapshot_bank_utils,
    },
    agave_snapshots::{
        ArchiveFormat, SnapshotVersion, ZstdConfig,
        paths::{build_full_snapshot_archive_path, build_incremental_snapshot_archive_path},
        snapshot_config::SnapshotConfig,
    },
    solana_accounts_db::{account_storage_entry::AccountStorageEntry, accounts_file::AccountsFile},
    solana_pubkey::Pubkey,
    std::{
        fmt::Write,
        io::{BufReader, Read, Seek, SeekFrom, Write as _},
        ops::ControlFlow,
        panic::{AssertUnwindSafe, catch_unwind},
        sync::Arc,
    },
};

/// Nội dung tệp bank `snapshots/<slot>/<slot>`: cùng các bước với `bank_snapshot_serializer`
/// (snapshot_utils.rs:512–529), ghi vào bộ nhớ thay cho `large_file_buf_writer`.
pub fn tep_bank(bank: &Bank) -> Vec<u8> {
    let mut bank_fields = bank.get_fields_to_serialize();
    let bank_hash_stats = bank.get_bank_hash_stats();
    let versioned_epoch_stakes = std::mem::take(&mut bank_fields.versioned_epoch_stakes);
    let extra_fields = ExtraFieldsToSerialize {
        lamports_per_signature: bank_fields.fee_rate_governor.lamports_per_signature,
        unused_incremental_snapshot_persistence: None,
        unused_epoch_accounts_hash: None,
        versioned_epoch_stakes,
        accounts_lt_hash: Some(bank_fields.accounts_lt_hash.clone().into()),
        block_id: Some(bank_fields.block_id),
    };
    let mut v = Vec::new();
    serde_snapshot::serialize_bank_snapshot_into(&mut v, bank_fields, bank_hash_stats, extra_fields).unwrap();
    v
}

/// Đọc lại tệp bank bằng `fields_from_stream` (serde_snapshot.rs:537): (slot, băm bank, LtHash).
pub fn doc_tep_bank(tb: &[u8]) -> (u64, solana_hash::Hash, solana_lattice_hash::lt_hash::LtHash) {
    let (bf, _) = serde_snapshot::fields_from_stream(&mut BufReader::new(tb)).unwrap();
    (bf.slot, bf.hash, bf.accounts_lt_hash.0)
}

pub fn tep_status_cache(bank: &Bank) -> Vec<u8> {
    let deltas = bank.status_cache.read().unwrap().root_slot_deltas();
    let mut v = Vec::new();
    serde_snapshot::serialize_status_cache_into(&mut v, &deltas).unwrap();
    v
}

/// Các bước chuẩn bị của `bank_to_full_snapshot_archive` (snapshot_bank_utils.rs:707–714).
pub fn chuan_bi_day_du(bank: &Bank) {
    if bank.block_id().is_none() {
        bank.set_block_id(Some(Default::default()));
    }
    bank.rc.accounts.accounts_db.set_latest_full_snapshot_slot(bank.slot());
    bank.squash();
    bank.rehash();
    bank.force_flush_accounts_cache();
    bank.clean_accounts();
}

/// (offset logic, pubkey, lamports, data_len) của mọi bản ghi trong một tệp.
pub fn ban_ghi_cua(st: &AccountStorageEntry) -> Vec<(u32, Pubkey, u64, usize)> {
    let mut v = Vec::new();
    st.accounts
        .scan_accounts_without_data(|off, acc| {
            v.push((off, *acc.pubkey, acc.lamports, acc.data_len));
            ControlFlow::Continue(())
        })
        .unwrap();
    v
}

fn in_storages(o: &mut String, sts: &[Arc<AccountStorageEntry>]) {
    let mut sts: Vec<_> = sts.to_vec();
    sts.sort_by_key(|s| s.slot());
    let tong: usize = sts.iter().map(|s| s.accounts.len()).sum();
    writeln!(o, "  {} tep tai khoan, tong {} byte", sts.len(), so(tong as u64)).unwrap();
    for st in &sts {
        let bg = ban_ghi_cua(st);
        let zero = bg.iter().filter(|b| b.2 == 0).count();
        let dd = match &st.accounts {
            AccountsFile::AppendVec(_) => "AppendVec",
            AccountsFile::Split(_) => "Split",
        };
        writeln!(o, "    accounts/{} ({dd}): {} byte, {} ban ghi ({} ban 0 lamport), song {} byte", st.path().file_name().unwrap().to_string_lossy(), so(st.accounts.len() as u64), bg.len(), zero, so(st.num_alive_bytes() as u64)).unwrap();
    }
}

fn che(s: &str) -> String {
    let goc = goc_tam().canonicalize().unwrap_or_else(|_| goc_tam());
    s.replace(&goc.display().to_string(), "<tmp>").replace(&goc_tam().display().to_string(), "<tmp>")
}

/// Gọi `f`; trả về mô tả kết quả: `Ok`, `Err(...)` hoặc thông báo panic kèm vị trí.
fn thu<T, E: std::fmt::Display>(f: impl FnOnce() -> Result<T, E>) -> String {
    use std::sync::Mutex;
    static VI_TRI: Mutex<String> = Mutex::new(String::new());
    let cu = std::panic::take_hook();
    std::panic::set_hook(Box::new(|info| {
        let loc = info.location().map(|l| format!("{}:{}", l.file(), l.line())).unwrap_or_default();
        let msg = info.payload().downcast_ref::<&str>().map(|s| s.to_string()).or_else(|| info.payload().downcast_ref::<String>().cloned()).unwrap_or_default();
        *VI_TRI.lock().unwrap() = format!("panic tai {loc}: {msg}");
    }));
    let r = catch_unwind(AssertUnwindSafe(f));
    std::panic::set_hook(cu);
    match r {
        Ok(Ok(_)) => "Ok".to_string(),
        Ok(Err(e)) => che(&format!("Err: {e}")),
        Err(_) => {
            let s = VI_TRI.lock().unwrap().clone();
            // đường dẫn nguồn trong thông báo panic: chỉ giữ phần từ "agave/" hoặc "src/"
            let s = match s.find("code-solana/") {
                Some(i) => format!("panic tai {}", &s[i + "code-solana/".len()..]),
                None => s,
            };
            che(&s)
        }
    }
}

/// Đảo một byte của tệp tại `vi_tri` (XOR 0x01).
pub fn dao_byte(duong: &std::path::Path, vi_tri: u64) {
    let mut f = std::fs::OpenOptions::new().read(true).write(true).open(duong).unwrap();
    let mut b = [0u8; 1];
    f.seek(SeekFrom::Start(vi_tri)).unwrap();
    f.read_exact(&mut b).unwrap();
    b[0] ^= 0x01;
    f.seek(SeekFrom::Start(vi_tri)).unwrap();
    f.write_all(&b).unwrap();
    f.sync_all().unwrap();
}

/// Kết quả `verify_snapshot_bank` sau khi đảo một byte ở `lech` trong bản ghi của `pk`; byte được
/// trả lại như cũ trước khi hàm kết thúc. Trả về (kết quả, dòng error! nếu có).
pub fn kiem_sau_khi_sua(bank: &Bank, pk: &Pubkey, lech: u64) -> (bool, Vec<String>) {
    let sts = bank.get_snapshot_storages(None);
    let (st, off) = sts
        .iter()
        .rev()
        .find_map(|st| ban_ghi_cua(st).into_iter().find(|b| b.1 == *pk && b.2 > 0).map(|b| (st.clone(), b.0)))
        .expect("khong thay ban ghi");
    let vi_tri = off as u64 * 8 + lech;
    dao_byte(st.path(), vi_tri);
    let r = bat_log(|| bank.verify_snapshot_bank(None));
    dao_byte(st.path(), vi_tri);
    r
}

/// [sach] Đóng tar.zst theo bố cục của `archive_snapshot` (archive.rs:137–225): `version`,
/// `snapshots/<slot>/<slot>`, `snapshots/status_cache`, sau đó `accounts/<slot>.<id>`. Tệp tài
/// khoản được chép nguyên `len()` byte đầu (mã thật đọc qua `AccountStorageReader`, lược các bản
/// ghi lỗi thời); nén một khung zstd (mã thật nén nhiều khung 32 MiB).
pub fn dong_tar(bank: &Bank, sts: &[Arc<AccountStorageEntry>], muc_nen: i32) -> Vec<u8> {
    let enc = zstd::Encoder::new(Vec::new(), muc_nen).unwrap();
    let mut tar = tar::Builder::new(enc);
    let mut them = |ten: String, du_lieu: &[u8]| {
        let mut h = tar::Header::new_gnu();
        h.set_path(&ten).unwrap();
        h.set_size(du_lieu.len() as u64);
        h.set_mode(0o644);
        h.set_mtime(0);
        h.set_cksum();
        tar.append(&h, du_lieu).unwrap();
    };
    let slot = bank.slot();
    them("version".into(), SnapshotVersion::default().as_str().as_bytes());
    them(format!("snapshots/{slot}/{slot}"), &tep_bank(bank));
    them("snapshots/status_cache".into(), &tep_status_cache(bank));
    let mut sts: Vec<_> = sts.to_vec();
    sts.sort_by_key(|s| s.slot());
    for st in &sts {
        st.flush().unwrap();
        let mut d = std::fs::read(st.path()).unwrap();
        d.truncate(st.accounts.len());
        them(format!("accounts/{}", st.path().file_name().unwrap().to_string_lossy()), &d);
    }
    tar.into_inner().unwrap().finish().unwrap()
}

/// Các mục (đường dẫn, kích thước) của một tệp tar.zst.
pub fn muc_tar(nen: &[u8]) -> Vec<(String, u64)> {
    let mut a = tar::Archive::new(zstd::Decoder::new(nen).unwrap());
    a.entries().unwrap().map(|e| {
        let e = e.unwrap();
        (e.path().unwrap().display().to_string(), e.header().size().unwrap())
    }).collect()
}

fn vi_tri_cua(day: &[u8], mau: &[u8]) -> Option<usize> {
    day.windows(mau.len()).position(|w| w == mau)
}

pub fn chay(o: &mut String) {
    writeln!(o, "# ban_chup: cac thanh phan cua ban chup tren Bank kiem thu (may khong co io_uring)").unwrap();
    let k = kich_ban("ban-chup");
    let bank = &k.bank2;
    let adb = bank.rc.accounts.accounts_db.clone();

    writeln!(o, "## 1. Chuan bi nhu bank_to_full_snapshot_archive: squash, rehash, flush, clean (slot {})", bank.slot()).unwrap();
    let bam_truoc = bank.hash();
    chuan_bi_day_du(bank);
    writeln!(o, "bam bank khong doi sau rehash: {}", bank.hash() == bam_truoc).unwrap();
    writeln!(o, "latest_full_snapshot_slot = {:?}", adb.latest_full_snapshot_slot()).unwrap();
    let sts = bank.get_snapshot_storages(None);
    writeln!(o, "get_snapshot_storages(None):").unwrap();
    in_storages(o, &sts);
    let l = lt_cua_bank(bank);
    let sh = bank.get_snapshot_hash();
    writeln!(o, "SnapshotHash = {} ; checksum LtHash = {} ; bang nhau: {}", sh.0, l.checksum(), sh.0.to_bytes() == l.checksum().0).unwrap();
    let dinh_dang = ArchiveFormat::TarZstd { config: ZstdConfig::default() };
    writeln!(o, "ZstdConfig::default().compression_level = {}", ZstdConfig::default().compression_level).unwrap();
    writeln!(o, "SnapshotVersion::default() = \"{}\"", SnapshotVersion::default().as_str()).unwrap();
    let ten_day_du = build_full_snapshot_archive_path("", bank.slot(), &sh, dinh_dang);
    writeln!(o, "ten tep ban chup day du: {}", ten_day_du.display()).unwrap();

    writeln!(o, "## 2. Tep bank snapshots/{0}/{0} (serialize_bank_snapshot_into, wincode)", bank.slot()).unwrap();
    let tb = tep_bank(bank);
    writeln!(o, "kich thuoc: {} byte", so(tb.len() as u64)).unwrap();
    let vt = vi_tri_cua(&tb, super::lthash::byte_cua(&l));
    writeln!(o, "2.048 byte LtHash nam o offset {:?}; sau no con {} byte (the Option + block_id 32 byte)", vt, vt.map(|v| tb.len() - v - 2048).unwrap_or(0)).unwrap();
    writeln!(o, "byte ngay truoc LtHash (the Some): 0x{:02x}; 33 byte cuoi tep: {}", vt.map(|v| tb[v - 1]).unwrap_or(0), hex(&tb[tb.len() - 33..])).unwrap();
    writeln!(o, "bam bank (32 byte) xuat hien trong tep o offset {:?}", vi_tri_cua(&tb, bank.hash().as_ref())).unwrap();
    writeln!(o, "checksum 32 byte cua LtHash xuat hien trong tep: {}", vi_tri_cua(&tb, &l.checksum().0).is_some()).unwrap();
    let (bf, _adb_fields) = serde_snapshot::fields_from_stream(&mut BufReader::new(&tb[..])).unwrap();
    writeln!(o, "doc lai bang fields_from_stream: slot = {}, hash = {}, parent_hash = {}, signature_count = {}, capitalization = {}", bf.slot, bf.hash, bf.parent_hash, bf.signature_count, so(bf.capitalization)).unwrap();
    writeln!(o, "  hash doc lai == bank.hash(): {}; accounts_lt_hash doc lai == LtHash cua bank: {}", bf.hash == bank.hash(), bf.accounts_lt_hash.0 == l).unwrap();
    let sc = tep_status_cache(bank);
    writeln!(o, "tep snapshots/status_cache (serialize_status_cache_into): {} byte, {} slot delta", so(sc.len() as u64), bank.status_cache.read().unwrap().root_slot_deltas().len()).unwrap();

    let muc = ZstdConfig::default().compression_level;
    let tar_day_du = dong_tar(bank, &sts, muc);

    writeln!(o, "## 3. Goi ham that cua Agave").unwrap();
    let td = thu_muc_tam("ban-chup-luu");
    let cau_hinh = SnapshotConfig {
        full_snapshot_archives_dir: td.join("archives"),
        incremental_snapshot_archives_dir: td.join("archives"),
        bank_snapshots_dir: td.join("snapshots"),
        ..SnapshotConfig::default()
    };
    std::fs::create_dir_all(td.join("archives")).unwrap();
    std::fs::create_dir_all(td.join("snapshots")).unwrap();
    writeln!(o, "io_uring_supported() = {}", agave_io_uring_ho_tro()).unwrap();
    writeln!(o, "SnapshotConfig mac dinh: use_direct_io = {}, use_registered_io_uring_buffers = {}", cau_hinh.use_direct_io, cau_hinh.use_registered_io_uring_buffers).unwrap();
    writeln!(o, "bank_to_full_snapshot_archive(mac dinh)            -> {}", thu(|| snapshot_bank_utils::bank_to_full_snapshot_archive(&cau_hinh, bank))).unwrap();
    let khong_dio = SnapshotConfig { use_direct_io: false, use_registered_io_uring_buffers: false, ..cau_hinh.clone() };
    writeln!(o, "bank_to_full_snapshot_archive(khong direct I/O)    -> {}", thu(|| snapshot_bank_utils::bank_to_full_snapshot_archive(&khong_dio, bank))).unwrap();
    let con_lai: Vec<String> = walk(&td).into_iter().map(|p| rut_gon(&p)).collect();
    writeln!(o, "tep con lai trong thu muc ban chup sau hai lan goi: {con_lai:?}").unwrap();
    writeln!(o, "agave_fs::dirs::remove_dir_all(thu muc rong)       -> {}", thu(|| agave_fs::dirs::remove_dir_all(td.join("archives")))).unwrap();
    writeln!(o, "storage_file_buf_reader (dung khi dung lai chi muc) -> {}", thu(|| solana_accounts_db::account_storage_reader::storage_file_buf_reader(1 << 20, false, &agave_fs::io_setup::IoSetupState::default()).map(|_| ()))).unwrap();

    writeln!(o, "## 4. Phep kiem luc khoi dong: verify_snapshot_bank (verify_accounts + verify_hash)").unwrap();
    let (ok, log) = bat_log(|| bank.verify_snapshot_bank(None));
    writeln!(o, "tep nguyen ven: {ok} (so dong error!: {})", log.len()).unwrap();
    writeln!(o, "calculate_accounts_lt_hash_at_startup_from_index == LtHash cua bank: {}", bank.calculate_accounts_lt_hash_for_tests().0 == l).unwrap();
    for (lech, nhan) in [(136u64, "byte du lieu dau"), (48, "lamports"), (64, "owner"), (16, "pubkey; chi muc dang song van giu khoa dung"), (96, "executable"), (8, "data_len"), (56, "rent_epoch"), (0, "write_version_obsolete"), (104, "bam cu 32 byte"), (300, "byte du lieu cuoi"), (302, "byte dem cuoi ban ghi")] {
        let r = catch_unwind(AssertUnwindSafe(|| kiem_sau_khi_sua(bank, &khoa_b(), lech)));
        match r {
            Ok((ok, log)) => {
                writeln!(o, "dao 1 bit o byte {lech:>3} cua ban ghi B ({nhan}): verify_snapshot_bank = {ok}").unwrap();
                for d in log {
                    writeln!(o, "    error!: {d}").unwrap();
                }
            }
            Err(_) => writeln!(o, "dao 1 bit o byte {lech:>3} cua ban ghi B ({nhan}): panic khi doc tep").unwrap(),
        }
    }
    let (ok, _) = bat_log(|| bank.verify_snapshot_bank(None));
    writeln!(o, "sau khi tra lai cac byte: {ok}").unwrap();

    writeln!(o, "## 5. Ban chup tang dan: slot 3 (dong B, mint chuyen 1 lamport cho A), goc day du = slot 2").unwrap();
    let bank3 = bank_con(bank, 3);
    bank3.transfer(1, &mint(), &super::khoa_a()).unwrap();
    bank3.store_account(&khoa_b(), &tk(0, vec![], Pubkey::default()));
    dong_bang(&bank3);
    bank3.set_block_id(Some(Default::default()));
    // các bước của bank_to_incremental_snapshot_archive: squash, rehash, flush, clean
    bank3.squash();
    bank3.rehash();
    bank3.force_flush_accounts_cache();
    bank3.clean_accounts();
    let sts3 = bank3.get_snapshot_storages(Some(2));
    writeln!(o, "get_snapshot_storages(Some(2)):").unwrap();
    in_storages(o, &sts3);
    let b3: Vec<_> = sts3.iter().flat_map(|s| ban_ghi_cua(s)).filter(|b| b.1 == khoa_b()).collect();
    writeln!(o, "ban ghi cua B trong tep slot 3: {:?}", b3.iter().map(|b| (b.2, b.3)).collect::<Vec<_>>()).unwrap();
    writeln!(o, "get_account(B) o slot 3: {:?}", bank3.get_account(&khoa_b()).map(|_| ())).unwrap();
    let sh3 = bank3.get_snapshot_hash();
    writeln!(o, "ten tep ban chup tang dan: {}", build_incremental_snapshot_archive_path("", 2, 3, &sh3, dinh_dang).display()).unwrap();
    let tat_ca = bank3.get_snapshot_storages(None);
    writeln!(o, "de so sanh, get_snapshot_storages(None) o slot 3:").unwrap();
    in_storages(o, &tat_ca);
    writeln!(o, "verify_snapshot_bank o slot 3: {}", bank3.verify_snapshot_bank(None)).unwrap();

    writeln!(o, "## 6. [sach] Tep tar.zst dong bang ma cua sach theo bo cuc cua archive_snapshot").unwrap();
    for (nhan, nen) in [("day du, slot 2", tar_day_du), ("tang dan, slot 3", dong_tar(&bank3, &sts3, muc))] {
        let ms = muc_tar(&nen);
        let tong: u64 = ms.iter().map(|m| m.1).sum();
        writeln!(o, "{nhan}: {} muc, tong noi dung {} byte", ms.len(), so(tong)).unwrap();
        for (ten, kt) in &ms {
            writeln!(o, "    {ten:<28} {:>9} byte", so(*kt)).unwrap();
        }
        writeln!(o, "    [do] kich thuoc sau khi nen zstd muc {muc}: {} byte", so(nen.len() as u64)).unwrap();
    }
    writeln!(o, "(phep kiem o muc 4 chay tren chi muc dang song: byte pubkey trong tep khong duoc doc lai. Khi nap ban chup that,").unwrap();
    writeln!(o, " generate_index doc pubkey tu tep va tinh LtHash tu noi dung tep, nen pubkey sai cung lam lech LtHash.)").unwrap();
    drop(bank3);
    drop(sts);
    drop(sts3);
    drop(tat_ca);
    drop(k);
    super::don_tam("ban-chup");
    super::don_tam("ban-chup-luu");
}

fn agave_io_uring_ho_tro() -> bool {
    // Phép thử của agave-io-uring (agave:io-uring/src/lib.rs:11) không được xuất cho crate ngoài
    // agave-fs; ở đây gọi thẳng lời gọi hệ thống io_uring_setup (425) như phép thử đó.
    let mut p = [0u8; 120];
    let r = unsafe { libc::syscall(425, 1u32, p.as_mut_ptr()) };
    if r >= 0 {
        unsafe { libc::close(r as i32) };
        true
    } else {
        false
    }
}

fn walk(d: &std::path::Path) -> Vec<std::path::PathBuf> {
    let mut v = Vec::new();
    if let Ok(rd) = std::fs::read_dir(d) {
        for e in rd.flatten() {
            let p = e.path();
            if p.is_dir() {
                v.extend(walk(&p));
            } else {
                v.push(p);
            }
        }
    }
    v.sort();
    v
}
