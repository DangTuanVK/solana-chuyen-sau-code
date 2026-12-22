//! Kiểm thử của chương 11: khẳng định lại các con số chính của các ví dụ trên mã Agave v4.5.0.
//! Chạy: `cargo test --locked --test ch11` (hoặc `./chay.sh`).
use {
    kho_thu::{
        account_info::{AccountInfo, MAX_OFFSET},
        accounts_db::AccountsDb,
        accounts_index::BINS_DEFAULT,
        append_vec::MAXIMUM_APPEND_VEC_FILE_SIZE,
        sach::{
            self, abc, ba_tang, bam_bank, bam_tai_khoan, ban_chup, ban_ghi, khoa_a, khoa_b,
            khoa_c,
            lthash::{HELLO_4, byte_cua, lt},
            thu_nho, tk,
        },
    },
    solana_account::{ReadableAccount, WritableAccount},
    solana_lattice_hash::lt_hash::{Checksum, LtHash},
    solana_pubkey::Pubkey,
    std::sync::{Mutex, MutexGuard},
};

/// Các kiểm thử ghi đĩa dùng chung thư mục tạm và bộ ghi log nên chạy lần lượt.
static KHOA: Mutex<()> = Mutex::new(());
fn khoa() -> MutexGuard<'static, ()> {
    KHOA.lock().unwrap_or_else(|e| e.into_inner())
}

#[test]
fn t01_lthash_kich_thuoc_va_vecto() {
    assert_eq!(LtHash::NUM_ELEMENTS, 1024);
    assert_eq!(size_of::<LtHash>(), 2048);
    assert_eq!(Checksum::NUM_ELEMENTS, 32);
    assert_eq!(lt(b"hello").0[..4], HELLO_4);
    assert_eq!(lt(b"hello").checksum().to_string(), "6MmGXJNfa8JKF5XhtHuKEhnLmr38vcyqBCwEXCCFnRVN");
    assert_eq!(LtHash::identity().checksum().to_string(), "DoL6fvKuTpTQCyUh83NxQw2ewKzWYtq9gsTKp1eQiGC2");
    assert_eq!(&byte_cua(&lt(b"hello"))[..32], blake3::hash(b"hello").as_bytes());
}

#[test]
fn t02_lthash_nhom_va_dan_thu_nho() {
    let (a, b) = (lt(b"hello"), lt(b"world!"));
    let mut ab = a.clone();
    ab.mix_in(&b);
    let mut ba = b.clone();
    ba.mix_in(&a);
    assert_eq!(ab, ba);
    ab.mix_out(&b);
    assert_eq!(ab, a);
    let mut x = LtHash::identity();
    let mut y = LtHash::identity();
    x.0[..4].copy_from_slice(&[65530, 3, 40000, 7]);
    y.0[..4].copy_from_slice(&[10, 65535, 30000, 1]);
    let mut xy = x.clone();
    xy.mix_in(&y);
    assert_eq!(xy.0[..4], [4, 2, 4464, 8]);
    xy.mix_out(&y);
    assert_eq!(xy, x);
}

#[test]
fn t03_bam_tai_khoan_theo_dau_vao() {
    let do_dai: Vec<usize> = abc()
        .iter()
        .map(|(pk, acc)| {
            let dv = bam_tai_khoan::dau_vao(pk, acc);
            assert_eq!(bam_tai_khoan::bam(pk, acc), lt(&dv));
            dv.len()
        })
        .collect();
    assert_eq!(do_dai, [73, 238, 155]);
    let [(pk, a), _, _] = abc();
    assert_eq!(bam_tai_khoan::bam(&pk, &a).checksum().to_string(), "37oeiExJfAFgdqeHoQaVzKZdM9tXXkoxcZp3SCanRCcJ");
}

#[test]
fn t04_bam_tai_khoan_zero_lamport_va_rent_epoch() {
    let [_, (pk, b), _] = abc();
    let goc = bam_tai_khoan::bam(&pk, &b);
    let mut t = b.clone();
    t.set_rent_epoch(0);
    assert_eq!(bam_tai_khoan::bam(&pk, &t), goc);
    let mut t = b.clone();
    t.set_lamports(0);
    assert_eq!(bam_tai_khoan::bam(&pk, &t), LtHash::identity());
    for sua in [
        |t: &mut solana_account::AccountSharedData| t.set_lamports(1),
        |t: &mut solana_account::AccountSharedData| t.set_executable(true),
        |t: &mut solana_account::AccountSharedData| t.set_owner(Pubkey::default()),
        |t: &mut solana_account::AccountSharedData| t.data_as_mut_slice()[0] = 0xFF,
    ] {
        let mut t = b.clone();
        sua(&mut t);
        assert_ne!(bam_tai_khoan::bam(&pk, &t), goc);
    }
    assert_ne!(bam_tai_khoan::bam(&khoa_a(), &b), goc);
    assert_eq!(AccountsDb::lt_hash_account(&tk(0, vec![], Pubkey::default()), &khoa_c()).0, LtHash::identity());
}

#[test]
fn t05_kich_thuoc_ban_ghi_va_chi_muc() {
    let _g = khoa();
    assert_eq!([0, 165, 82, 200, 1000].map(ban_ghi::kich_thuoc_luu), [136, 304, 224, 336, 1136]);
    assert_eq!(size_of::<AccountInfo>(), 8);
    assert_eq!(MAX_OFFSET, (1 << 31) - 1);
    assert_eq!(MAXIMUM_APPEND_VEC_FILE_SIZE, 16 << 30);
    assert_eq!((MAX_OFFSET as u64 + 1) * 8, MAXIMUM_APPEND_VEC_FILE_SIZE);
    assert_eq!(BINS_DEFAULT, 8192);
    assert_eq!(ba_tang::kich_thuoc_muc(), 48);
}

#[test]
fn t06_tep_appendvec_ba_ban_ghi() {
    let _g = khoa();
    let t = ban_ghi::tep_abc();
    assert_eq!(t.offsets, [0, 17, 55]);
    assert_eq!((t.size, t.len), (664, 664));
    assert_eq!(t.doc_lai.iter().map(|x| x.0 * 8).collect::<Vec<_>>(), [0, 136, 440]);
    for (dau, lamport) in [(0usize, 5_000_000_000u64), (136, 2_039_280), (440, 1_461_600)] {
        let b = &t.byte_tho[dau..];
        assert_eq!(b[..8], [0; 8]); // write_version_obsolete
        assert_eq!(u64::from_le_bytes(b[48..56].try_into().unwrap()), lamport);
        assert_eq!(b[56..64], [0xFF; 8]); // rent_epoch
        assert_eq!(b[104..136], [0; 32]); // băm cũ
    }
    assert_eq!(u64::from_le_bytes(t.byte_tho[144..152].try_into().unwrap()), 165); // data_len của B
}

#[test]
fn t07_ba_tang_doc_theo_nhanh() {
    let _g = khoa();
    let db = ba_tang::kho_moi("kt-nhanh");
    ba_tang::dung_kich_ban(&db);
    let xem = |anc: &kho_thu::ancestors::Ancestors, pk: &Pubkey| ba_tang::doc(&db, anc, pk, false).map(|(a, s)| (a.lamports(), a.data().first().copied(), s));
    let (n12, n12p) = (ba_tang::nhanh_12(), ba_tang::nhanh_12p());
    #[allow(non_snake_case)]
    let (KA, KB, KC) = (khoa_a(), khoa_b(), khoa_c());
    assert_eq!(xem(&n12, &KA), Some((3_000_000_000, None, 12)));
    assert_eq!(xem(&n12, &KB), Some((2_039_280, Some(0xFF), 11)));
    assert_eq!(xem(&n12, &KC), None);
    assert_eq!(xem(&n12p, &KA), Some((4_000_000_000, None, 11)));
    assert_eq!(xem(&n12p, &KB), Some((2_039_280, Some(0xEE), 12)));
    assert_eq!(xem(&n12p, &KC), Some((1_461_600, Some(0), 10)));
    // chỉ mục chỉ chứa slot đã flush
    for pk in [khoa_a(), khoa_b(), khoa_c()] {
        let l = ba_tang::slot_list(&db, &pk).unwrap();
        assert_eq!(l.iter().map(|x| x.0).collect::<Vec<_>>(), [10]);
    }
    assert_eq!(db.accounts_cache.num_slots(), 3);
    drop(db);
    sach::don_tam("kt-nhanh");
}

#[test]
fn t08_flush_co_don() {
    let _g = khoa();
    let db = ba_tang::kho_moi("kt-don");
    ba_tang::dung_kich_ban(&db);
    assert_eq!(ba_tang::cac_tep(&db).iter().map(|t| (t.slot, t.luu)).collect::<Vec<_>>(), [(10, 664)]);
    ba_tang::chot_goc(&db);
    db.flush_accounts_cache(true, Some(12));
    let tep = ba_tang::cac_tep(&db);
    assert_eq!(tep.iter().map(|t| (t.slot, t.luu, t.song_tk)).collect::<Vec<_>>(), [(11, 304, 1), (12, 272, 2)]);
    assert_eq!(tep[0].ban_ghi.iter().map(|b| b.1.as_str()).collect::<Vec<_>>(), ["B"]);
    assert_eq!(tep[1].bia_mo.len(), 1);
    assert_eq!(tep[1].sau_thu_nho, 136);
    let sl = |pk: &Pubkey| ba_tang::slot_list(&db, pk).map(|l| l.iter().map(|x| x.0).collect::<Vec<_>>());
    assert_eq!(sl(&khoa_a()), Some(vec![12]));
    assert_eq!(sl(&khoa_b()), Some(vec![11]));
    assert_eq!(sl(&khoa_c()), None);
    db.set_latest_full_snapshot_slot(11);
    assert_eq!(ba_tang::song_sau_thu_nho(&db, 12), 272);
    db.set_latest_full_snapshot_slot(12);
    assert_eq!(ba_tang::song_sau_thu_nho(&db, 12), 136);
    drop(db);
    sach::don_tam("kt-don");
}

#[test]
fn t09_flush_khong_don_va_clean() {
    let _g = khoa();
    let db = ba_tang::kho_moi("kt-khong-don");
    ba_tang::dung_kich_ban(&db);
    ba_tang::chot_goc(&db);
    db.flush_rooted_accounts_cache_without_clean();
    let sl = |pk: &Pubkey| ba_tang::slot_list(&db, pk).map(|l| l.iter().map(|x| x.0).collect::<Vec<_>>());
    assert_eq!(sl(&khoa_a()), Some(vec![10, 11, 12]));
    assert_eq!(sl(&khoa_b()), Some(vec![10, 11]));
    assert_eq!(sl(&khoa_c()), Some(vec![10, 12]));
    assert_eq!(ba_tang::cac_tep(&db).iter().map(|t| t.luu).collect::<Vec<_>>(), [664, 440, 272]);
    db.clean_accounts(12);
    assert_eq!(sl(&khoa_a()), Some(vec![12]));
    assert_eq!(sl(&khoa_b()), Some(vec![11]));
    assert_eq!(sl(&khoa_c()), None);
    let tep = ba_tang::cac_tep(&db);
    assert_eq!(tep.iter().map(|t| (t.slot, t.luu, t.song_byte)).collect::<Vec<_>>(), [(11, 440, 304), (12, 272, 272)]);
    assert_eq!(tep[0].loi_thoi.iter().map(|x| (x.1, x.2)).collect::<Vec<_>>(), [(0, 12)]);
    drop(db);
    sach::don_tam("kt-khong-don");
}

#[test]
fn t10_thu_nho_chon_tep() {
    let _g = khoa();
    let k = thu_nho::tinh();
    assert_eq!(k.truoc[..3], [(1, 13_600, 1_360), (2, 13_600, 8_160), (3, 13_600, 12_920)]);
    assert_eq!(k.ung_vien, [1, 2, 3]);
    assert_eq!(k.ti_le.len(), 3);
    for (do_duoc, mong) in k.ti_le.iter().zip([165.0 / 300.0, 165.0 / 210.0, 165.0 / 170.0]) {
        assert!((do_duoc - mong).abs() < 1e-12, "{do_duoc} != {mong}");
    }
    assert_eq!(k.so_tep_thu_nho, 2);
    assert_eq!(k.sau.iter().map(|x| x.1).collect::<Vec<_>>()[..3], [1_360, 8_160, 13_600]);
    assert!(k.ung_vien_con_lai.is_empty());
}

#[test]
fn t11_nguong_ancient() {
    assert_eq!(thu_nho::nguong_ancient(1_000_000, Some(100_000), 432_000), 668_001);
    assert_eq!(thu_nho::nguong_ancient(480_893_299, Some(100_000), 432_000), 480_561_300);
    assert_eq!(thu_nho::nguong_ancient(331_999, Some(100_000), 432_000), 0);
    assert_eq!(thu_nho::nguong_ancient(1_000_000, Some(500_000), 432_000), 1_000_000);
    assert_eq!(thu_nho::nguong_ancient(1_000_000, None, 432_000), 568_001);
}

#[test]
fn t12_bam_bank_theo_cong_thuc() {
    let _g = khoa();
    let k = bam_bank::kich_ban("kt-bam-bank");
    let l: Vec<LtHash> = [&k.bank0, &k.bank1, &k.bank2].iter().map(|b| bam_bank::lt_cua_bank(b)).collect();
    for (b, l) in [&k.bank0, &k.bank1, &k.bank2].iter().zip(&l) {
        let (_, h1) = bam_bank::bam_bank_tinh_lai(&b.parent_hash(), b.signature_count(), &b.last_blockhash(), l);
        assert_eq!(h1, b.hash());
        assert_eq!(b.get_snapshot_hash().0.to_bytes(), l.checksum().0);
        assert_eq!(b.calculate_accounts_lt_hash_for_tests().0, *l);
        assert_eq!(bam_bank::bam_lai_toan_bo(b).0, *l);
    }
    assert_eq!([k.bank0.signature_count(), k.bank1.signature_count(), k.bank2.signature_count()], [0, 1, 0]);
    assert_eq!(k.bank1.parent_hash(), k.bank0.hash());
    let doi1 = bam_bank::da_doi(&k.bank1, &k.bank0);
    assert_eq!(doi1.len(), 7);
    assert_eq!(bam_bank::lt_du_kien(&l[0], &doi1), l[1]);
    let doi2 = bam_bank::da_doi(&k.bank2, &k.bank1);
    assert_eq!(doi2.len(), 6);
    assert_eq!(bam_bank::lt_du_kien(&l[1], &doi2), l[2]);
    assert_eq!(k.bank1.get_account(&khoa_a()).unwrap().lamports(), 6_000_000_000);
    assert!(k.bank2.get_account(&khoa_c()).is_none());
    drop(k);
    sach::don_tam("kt-bam-bank");
}

#[test]
fn t13_tep_bank_va_bam_ban_chup() {
    let _g = khoa();
    let k = bam_bank::kich_ban("kt-tep-bank");
    let bank = &k.bank2;
    ban_chup::chuan_bi_day_du(bank);
    let l = bam_bank::lt_cua_bank(bank);
    let tb = ban_chup::tep_bank(bank);
    // LtHash đủ 2.048 byte nằm ngay trước 33 byte cuối (thẻ Option và block_id)
    assert_eq!(&tb[tb.len() - 33 - 2048..tb.len() - 33], byte_cua(&l));
    assert_eq!(tb[tb.len() - 33 - 2048 - 1], 1);
    assert_eq!(ban_chup::doc_tep_bank(&tb), (2, bank.hash(), l.clone()));
    let sts = bank.get_snapshot_storages(None);
    assert_eq!(sts.len(), 3);
    let muc = ban_chup::muc_tar(&ban_chup::dong_tar(bank, &sts, 0));
    assert_eq!(muc.iter().map(|m| m.0.as_str()).collect::<Vec<_>>(), ["version", "snapshots/2/2", "snapshots/status_cache", "accounts/0.0", "accounts/1.1", "accounts/2.2"]);
    assert_eq!(muc[0].1, 5);
    assert_eq!(muc[1].1, tb.len() as u64);
    drop(sts);
    drop(k);
    sach::don_tam("kt-tep-bank");
}

#[test]
fn t14_phep_kiem_khoi_dong_bat_tep_bi_sua() {
    let _g = khoa();
    let k = bam_bank::kich_ban("kt-kiem");
    let bank = &k.bank2;
    ban_chup::chuan_bi_day_du(bank);
    assert!(bank.verify_snapshot_bank(None));
    // byte dữ liệu, lamports: bị bắt, kèm dòng error! của verify_accounts
    for lech in [136u64, 48, 64, 96] {
        let (ok, log) = ban_chup::kiem_sau_khi_sua(bank, &khoa_b(), lech);
        assert!(!ok, "lech {lech}");
        assert!(log.iter().any(|d| d.starts_with("Verifying accounts failed: accounts lattice hashes do not match")));
    }
    // rent_epoch, write_version_obsolete, băm cũ, byte đệm: không vào LtHash
    for lech in [56u64, 0, 104, 302] {
        let (ok, log) = ban_chup::kiem_sau_khi_sua(bank, &khoa_b(), lech);
        assert!(ok, "lech {lech}");
        assert!(log.is_empty());
    }
    assert!(bank.verify_snapshot_bank(None));
    drop(k);
    sach::don_tam("kt-kiem");
}
