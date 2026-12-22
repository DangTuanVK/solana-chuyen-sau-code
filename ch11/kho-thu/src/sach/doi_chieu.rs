//! `doi_chieu`: so các giá trị do mã Agave tính (trong crate này) với các tệp kết quả của phần
//! Python ở `code/ch11/ket-qua/`. Mỗi dòng: một giá trị được tính lại bằng mã Agave, đổi ra đúng
//! dạng chữ mà tệp Python in, và được tìm trong tệp đó. Thiếu tệp thì ghi rõ.
use {
    super::{
        ba_tang::{self, cac_tep, chot_goc, dung_kich_ban, kho_moi, slot_list},
        bam_bank::bam_bank_tinh_lai,
        bam_tai_khoan::bam,
        ban_ghi::{kich_thuoc_luu, tep_abc},
        hex, khoa_a, khoa_b, khoa_c, lthash::{byte_cua, lt}, so, thu_nho, tk,
    },
    crate::{
        account_info::{AccountInfo, MAX_OFFSET},
        accounts_index::BINS_DEFAULT,
        append_vec::{MAXIMUM_APPEND_VEC_FILE_SIZE, STORE_META_OVERHEAD},
    },
    agave_snapshots::{ArchiveFormat, ZstdConfig, paths::build_full_snapshot_archive_path, snapshot_hash::SnapshotHash},
    solana_hash::Hash,
    solana_lattice_hash::lt_hash::LtHash,
    solana_pubkey::Pubkey,
    solana_sha256_hasher::hashv,
    std::{fmt::Write, path::Path},
};

struct Dem {
    khop: usize,
    tong: usize,
    thieu: Vec<String>,
}

fn kiem(o: &mut String, d: &mut Dem, tep: &str, noi_dung: &Option<String>, nhan: &str, mong_doi: &str) {
    let Some(nd) = noi_dung else { return };
    d.tong += 1;
    let ok = nd.contains(mong_doi);
    if ok {
        d.khop += 1;
    } else {
        d.thieu.push(format!("{tep}: {nhan}"));
    }
    writeln!(o, "  [{}] {nhan}: {mong_doi}", if ok { "khop" } else { "KHAC" }).unwrap();
}

/// Như `kiem`, nhưng tìm một dòng chứa mọi mảnh của `manh` theo đúng thứ tự.
fn kiem_dong(o: &mut String, d: &mut Dem, tep: &str, noi_dung: &Option<String>, nhan: &str, manh: &[String]) {
    let Some(nd) = noi_dung else { return };
    d.tong += 1;
    let ok = nd.lines().any(|dong| {
        let mut vt = 0;
        manh.iter().all(|m| match dong[vt..].find(m.as_str()) {
            Some(i) => {
                vt += i + m.len();
                true
            }
            None => false,
        })
    });
    if ok {
        d.khop += 1;
    } else {
        d.thieu.push(format!("{tep}: {nhan}"));
    }
    writeln!(o, "  [{}] {nhan}: {}", if ok { "khop" } else { "KHAC" }, manh.join(" ... ")).unwrap();
}

fn doc(o: &mut String, thu_muc: &str, tep: &str, thieu: &mut Vec<String>) -> Option<String> {
    match std::fs::read_to_string(Path::new(thu_muc).join(tep)) {
        Ok(s) => {
            writeln!(o, "## {tep}").unwrap();
            Some(s)
        }
        Err(_) => {
            writeln!(o, "## {tep}: THIEU TEP (phan Python chua chay)").unwrap();
            thieu.push(tep.to_string());
            None
        }
    }
}

fn bon(l: &LtHash) -> String {
    format!("[{:04x}, {:04x}, {:04x}, {:04x}]", l.0[0], l.0[1], l.0[2], l.0[3])
}

pub fn chay(o: &mut String, thu_muc: &str) {
    writeln!(o, "# doi_chieu: gia tri tinh bang ma Agave v4.5.0 so voi ket qua cua phan Python").unwrap();
    let mut d = Dem { khop: 0, tong: 0, thieu: vec![] };
    let mut tep_thieu = Vec::new();

    // ---- lthash.txt
    let t = "lthash.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    for s in ["hello", "world!"] {
        let l = lt(s.as_bytes());
        kiem(o, &mut d, t, &nd, &format!("LtHash(\"{s}\") 4 phan tu dau"), &format!("\"{s}\": 4 phan tu dau = {}", bon(&l)));
        kiem(o, &mut d, t, &nd, &format!("checksum(\"{s}\") hex"), &hex(&l.checksum().0));
        kiem(o, &mut d, t, &nd, &format!("checksum(\"{s}\") Base58"), &l.checksum().to_string());
    }
    kiem(o, &mut d, t, &nd, "checksum(identity) Base58", &LtHash::identity().checksum().to_string());

    // ---- dan_thu_nho.txt
    let t = "dan_thu_nho.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    let mut x = LtHash::identity();
    let mut y = LtHash::identity();
    x.0[..4].copy_from_slice(&[65530, 3, 40000, 7]);
    y.0[..4].copy_from_slice(&[10, 65535, 30000, 1]);
    let mut xy = x.clone();
    xy.mix_in(&y);
    kiem(o, &mut d, t, &nd, "mix_in a + b", &format!("a + b     = {:?}", &xy.0[..4]));
    let mut ve = xy.clone();
    ve.mix_out(&y);
    kiem(o, &mut d, t, &nd, "mix_out (a + b) - b", &format!("(a + b) - b = {:?}", &ve.0[..4]));
    let mut c = LtHash::identity();
    c.0[..4].copy_from_slice(&[100, 65000, 12345, 65535]);
    let mut cn = xy.clone();
    cn.mix_out(&x);
    cn.mix_in(&c);
    kiem(o, &mut d, t, &nd, "(Lambda - a) + c", &format!("(Lambda - a) + c = {:?}", &cn.0[..4]));
    kiem(o, &mut d, t, &nd, "8 byte dau cua a + b", &hex(&byte_cua(&xy)[..8]));

    // ---- bam_tai_khoan.txt
    let t = "bam_tai_khoan.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    let [(_, a10), (_, b10), (_, c10)] = super::abc();
    let a11 = tk(4_000_000_000, vec![], Pubkey::default());
    let a12 = tk(3_000_000_000, vec![], Pubkey::default());
    let b11 = ba_tang::b_sua(0xFF);
    let b12p = ba_tang::b_sua(0xEE);
    for (nhan, pk, acc) in [("A slot 10", khoa_a(), &a10), ("B slot 10", khoa_b(), &b10), ("C slot 10", khoa_c(), &c10), ("A slot 11", khoa_a(), &a11), ("B slot 11", khoa_b(), &b11), ("A slot 12", khoa_a(), &a12), ("B slot 12'", khoa_b(), &b12p)] {
        let l = bam(&pk, acc);
        kiem(o, &mut d, t, &nd, &format!("lt_hash_account({nhan})"), &format!("h: 4 phan tu dau = {}", bon(&l)));
        kiem(o, &mut d, t, &nd, &format!("checksum lt_hash_account({nhan})"), &format!("checksum cua h = {}", l.checksum()));
        let dv = super::bam_tai_khoan::dau_vao(&pk, acc);
        kiem(o, &mut d, t, &nd, &format!("SHA-256 dau vao bam ({nhan})"), &hex(hashv(&[&dv]).as_ref()));
    }
    let tong = |v: &[(Pubkey, &solana_account::AccountSharedData)]| {
        let mut l = LtHash::identity();
        for (pk, acc) in v {
            l.mix_in(&bam(pk, acc));
        }
        l
    };
    let l10 = tong(&[(khoa_a(), &a10), (khoa_b(), &b10), (khoa_c(), &c10)]);
    let l11 = tong(&[(khoa_a(), &a11), (khoa_b(), &b11), (khoa_c(), &c10)]);
    let l12 = tong(&[(khoa_a(), &a12), (khoa_b(), &b11)]);
    let l12p = tong(&[(khoa_a(), &a11), (khoa_b(), &b12p), (khoa_c(), &c10)]);
    for (ten, l) in [("Lambda_10", &l10), ("Lambda_11", &l11), ("Lambda_12", &l12), ("Lambda_12'", &l12p)] {
        kiem(o, &mut d, t, &nd, &format!("{ten} 4 phan tu dau"), &format!("{ten}: 4 phan tu dau = {}", bon(l)));
        kiem(o, &mut d, t, &nd, &format!("{ten} checksum Base58"), &l.checksum().to_string());
    }
    for (ten, l) in [("Lambda_10", &l10), ("Lambda_11", &l11), ("Lambda_12", &l12)] {
        kiem(o, &mut d, t, &nd, &format!("SHA-256 cua 2.048 byte {ten}"), &format!("SHA-256 cua 2048 byte {ten} = {}", hex(hashv(&[byte_cua(l)]).as_ref())));
        kiem(o, &mut d, t, &nd, &format!("{ten} checksum hex"), &format!("checksum = {}", hex(&l.checksum().0)));
    }
    // Băm bank với bộ giá trị dựng tay của phần Python: băm cha 0x11.., số chữ ký 3/2/2,
    // blockhash 0x22../0x33../0x44..
    let mut cha = Hash::new_from_array([0x11; 32]);
    for (slot, so_ck, bh, l) in [(10, 3u64, 0x22u8, &l10), (11, 2, 0x33, &l11), (12, 2, 0x44, &l12)] {
        let (h0, h1) = bam_bank_tinh_lai(&cha, so_ck, &Hash::new_from_array([bh; 32]), l);
        kiem(o, &mut d, t, &nd, &format!("bam bank slot {slot}, buoc 1"), &format!("buoc 1: SHA-256(72 byte) = {}", hex(h0.as_ref())));
        kiem(o, &mut d, t, &nd, &format!("bam bank slot {slot}, buoc 2"), &format!("[2080 byte] = {}", hex(h1.as_ref())));
        kiem(o, &mut d, t, &nd, &format!("bam bank slot {slot}, Base58"), &format!("bam bank Base58 = {h1}"));
        cha = h1;
    }
    let ten_tep = build_full_snapshot_archive_path("", 12, &SnapshotHash::new(l12.checksum()), ArchiveFormat::TarZstd { config: ZstdConfig::default() });
    kiem(o, &mut d, t, &nd, "ten tep ban chup day du (build_full_snapshot_archive_path)", &ten_tep.display().to_string());

    // ---- ban_ghi.txt
    let t = "ban_ghi.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    for n in [0usize, 165, 82, 200, 1000, 10 * 1024 * 1024] {
        let s = kich_thuoc_luu(n);
        kiem(o, &mut d, t, &nd, &format!("calculate_stored_size({n})"), &format!("{n} byte du lieu -> 136 + {n} = {} -> {} byte ({} byte dem", STORE_META_OVERHEAD + n, so(s as u64), s - STORE_META_OVERHEAD - n));
    }
    let tep = tep_abc();
    kiem(o, &mut d, t, &nd, "SHA-256 cua tep AppendVec that chua A, B, C", &format!("SHA-256 cua tep = {}", hex(hashv(&[&tep.byte_tho]).as_ref())));
    for (off, n, _, dl) in &tep.doc_lai {
        kiem(o, &mut d, t, &nd, &format!("offset cua {n} trong tep that"), &format!("{n}: offset tep {}, offset logic {off} (= {} / 8), kich thuoc luu {}", off * 8, off * 8, kich_thuoc_luu(*dl)));
    }
    kiem(o, &mut d, t, &nd, "len() cua tep", &format!("= {} byte", tep.len));
    kiem(o, &mut d, t, &nd, "MAX_OFFSET", &format!("offset logic toi da = 2^31 - 1 = {}; x 8 = offset tep {}", so(MAX_OFFSET as u64), so(MAX_OFFSET as u64 * 8)));
    kiem(o, &mut d, t, &nd, "MAXIMUM_APPEND_VEC_FILE_SIZE", &format!("{} byte = 16 GiB", so(MAXIMUM_APPEND_VEC_FILE_SIZE)));
    kiem(o, &mut d, t, &nd, "offset logic lon nhat cua tep 1 GiB", &format!("offset logic {}", so(((1u64 << 30) - 136) / 8)));

    // ---- hang_so.txt
    let t = "hang_so.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    kiem(o, &mut d, t, &nd, "STORE_META_OVERHEAD", &format!("STORE_META_OVERHEAD = {STORE_META_OVERHEAD} "));
    kiem(o, &mut d, t, &nd, "MAXIMUM_APPEND_VEC_FILE_SIZE", &format!("MAXIMUM_APPEND_VEC_FILE_SIZE = {} ", so(MAXIMUM_APPEND_VEC_FILE_SIZE)));
    kiem(o, &mut d, t, &nd, "MAX_OFFSET", &format!("MAX_OFFSET = {} ", so(MAX_OFFSET as u64)));
    kiem(o, &mut d, t, &nd, "size_of AccountInfo", &format!("size_of::<AccountInfo> = {} ", size_of::<AccountInfo>()));
    kiem(o, &mut d, t, &nd, "size_of AccountMapEntry (do tren muc that)", &format!("size_of::<AccountMapEntry<AccountInfo>> = {} ", ba_tang::kich_thuoc_muc()));
    kiem(o, &mut d, t, &nd, "BINS_DEFAULT", &format!("BINS_DEFAULT = {} ", so(BINS_DEFAULT as u64)));
    kiem(o, &mut d, t, &nd, "DEFAULT_ACCOUNTS_SHRINK_RATIO", &format!("DEFAULT_ACCOUNTS_SHRINK_RATIO = {} ", crate::accounts_db::DEFAULT_ACCOUNTS_SHRINK_RATIO));
    kiem(o, &mut d, t, &nd, "LtHash::NUM_ELEMENTS", &format!("= {} ", so(LtHash::NUM_ELEMENTS as u64)));

    // ---- thu_nho.txt
    let t = "thu_nho.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    let k = thu_nho::tinh();
    kiem(o, &mut d, t, &nd, "day ti le (debug! cua select_candidates_by_total_usage)", &format!("day ti le S / T: {}", k.ti_le.iter().map(|x| format!("{x:.4}")).collect::<Vec<_>>().join(" -> ")));
    let chon: Vec<String> = k.truoc.iter().zip(&k.sau).filter(|(a, b)| a.1 != b.1).map(|(a, _)| format!("'tep {}'", a.0)).collect();
    kiem(o, &mut d, t, &nd, "tep duoc thu nho va tep hoan", &format!("chon: [{}]; hoan: {:?}", chon.join(", "), k.ung_vien_con_lai));
    let con: u64 = k.sau.iter().filter(|x| x.0 <= 3).map(|x| x.1 / 136).sum();
    let thu_hoi: u64 = k.truoc.iter().filter(|x| x.0 <= 3).map(|x| x.1 / 136).sum::<u64>() - con;
    kiem(o, &mut d, t, &nd, "byte thu hoi va byte con lai (don vi 136 byte)", &format!("= {thu_hoi}; byte con tren dia sau thu nho = 10 + 60 + 100 = {con}"));
    for (mr, off) in [(480_893_299u64, Some(100_000i64)), (480_893_299, None), (100_000, Some(100_000))] {
        let r = thu_nho::nguong_ancient(mr, off, 432_000);
        kiem(o, &mut d, t, &nd, &format!("nguong ancient, max_root {mr}, do lech {off:?} (cong thuc chep tu ma)"), &format!("oldest_non_ancient = {}", so(r)));
    }

    // ---- mo_phong_kho.txt
    let t = "mo_phong_kho.txt";
    let nd = doc(o, thu_muc, t, &mut tep_thieu);
    let in_tep = |tp: &ba_tang::Tep| format!("tep {}: luu {} byte, song {} ban ghi / {} byte", tp.ten_tep, tp.luu, tp.song_tk, tp.song_byte);
    // Slot list: so (slot, tệp id) của từng mục theo thứ tự; offset không so vì thứ tự bản ghi
    // trong tệp thật theo thứ tự duyệt DashMap.
    let in_sl = |db: &crate::accounts_db::AccountsDb, pk: &Pubkey| -> Vec<String> {
        match slot_list(db, pk) {
            None => vec![format!("slot list {}: khong co muc chi muc", super::ten(pk))],
            Some(l) => {
                let mut v = vec![format!("slot list {}: [", super::ten(pk))];
                v.extend(l.iter().map(|(s, id, _, _)| format!("({s}, tep {id}, offset logic ")));
                v
            }
        }
    };
    {
        // slot 10 flush riêng; flush có dọn lô {11, 12}
        let db = kho_moi("doi-chieu");
        dung_kich_ban(&db);
        for tp in cac_tep(&db) {
            kiem(o, &mut d, t, &nd, "tep sau flush slot 10", &in_tep(&tp));
        }
        for (nhan, anc, pk) in [("A nhin tu nhanh 12", ba_tang::nhanh_12(), khoa_a()), ("A nhin tu nhanh 12'", ba_tang::nhanh_12p(), khoa_a()), ("B nhin tu nhanh 12'", ba_tang::nhanh_12p(), khoa_b()), ("C nhin tu nhanh 12'", ba_tang::nhanh_12p(), khoa_c()), ("B nhin tu nhanh 12", ba_tang::nhanh_12(), khoa_b())] {
            let (acc, slot) = ba_tang::doc(&db, &anc, &pk, false).unwrap();
            use solana_account::ReadableAccount;
            let dau = acc.data().first().map(|b| format!(", byte dau {b:02x}")).unwrap_or_default();
            kiem(o, &mut d, t, &nd, &format!("load {nhan}"), &format!("{nhan}: {} lamport, {} byte{dau} (slot {slot})", acc.lamports(), acc.data().len()));
        }
        kiem(o, &mut d, t, &nd, "load C nhin tu nhanh 12 (None)", &format!("C nhin tu nhanh 12: {}", if ba_tang::doc(&db, &ba_tang::nhanh_12(), &khoa_c(), false).is_none() { "khong co" } else { "co" }));
        chot_goc(&db);
        db.flush_accounts_cache(true, Some(12));
        for tp in cac_tep(&db) {
            kiem(o, &mut d, t, &nd, "tep sau flush co don", &in_tep(&tp));
        }
        for pk in [khoa_a(), khoa_b(), khoa_c()] {
            kiem_dong(o, &mut d, t, &nd, "slot list sau flush co don", &in_sl(&db, &pk));
        }
        let st12 = db.storage.get_slot_storage_entry(12).unwrap();
        kiem(o, &mut d, t, &nd, "alive_bytes_after_shrink tep 12, chua co ban chup day du", &format!("alive_bytes_after_shrink cua tep 12 = {} khi chua co ban chup day du", db.alive_bytes_after_shrink(&st12)));
        let uv: Vec<u64> = db.shrink_candidate_slots.lock().unwrap().iter().copied().collect();
        kiem(o, &mut d, t, &nd, "ung vien thu nho sau flush co don", &format!("ung vien thu nho: {uv:?}; uncleaned_pubkeys: rong"));
        db.set_latest_full_snapshot_slot(10);
        kiem(o, &mut d, t, &nd, "alive_bytes_after_shrink tep 12, latest_full_snapshot_slot = 10", &format!("tep 12: song {} byte, alive_bytes_after_shrink = {}", st12.num_alive_bytes(), db.alive_bytes_after_shrink(&st12)));
        drop(st12);
        drop(db);
        super::don_tam("doi-chieu");
    }
    {
        // flush không dọn
        let db = kho_moi("doi-chieu");
        dung_kich_ban(&db);
        chot_goc(&db);
        db.flush_rooted_accounts_cache_without_clean();
        for tp in cac_tep(&db) {
            kiem(o, &mut d, t, &nd, "tep sau flush khong don", &in_tep(&tp));
        }
        for pk in [khoa_a(), khoa_b(), khoa_c()] {
            kiem_dong(o, &mut d, t, &nd, "slot list sau flush khong don", &in_sl(&db, &pk));
        }
        let tong: u64 = cac_tep(&db).iter().map(|x| x.luu).sum();
        kiem(o, &mut d, t, &nd, "tong byte luu sau flush khong don", &format!("tong byte luu = {tong} "));
        drop(db);
        super::don_tam("doi-chieu");
    }

    writeln!(o, "## Tong ket").unwrap();
    writeln!(o, "khop: {}/{} gia tri", d.khop, d.tong).unwrap();
    writeln!(o, "tep Python thieu: {:?}", tep_thieu).unwrap();
    if !d.thieu.is_empty() {
        writeln!(o, "gia tri KHAC hoac khong tim thay dang chu tuong ung trong tep Python:").unwrap();
        for s in &d.thieu {
            writeln!(o, "  - {s}").unwrap();
        }
    }
}
