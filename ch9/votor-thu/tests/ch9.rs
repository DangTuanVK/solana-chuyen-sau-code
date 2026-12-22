//! Khẳng định lại các con số chính của chương 9 trên mã Agave v4.5.0 (xem ../README.md).
use {
    agave_bls_sigverify::bls_sigverifier::{MAX_VOTE_SLOT_DISTANCE_FROM_ROOT, NUM_SLOTS_FOR_VERIFY},
    agave_votor_messages::{
        certificate::{Certificate, CertificateType},
        fraction::Fraction,
        migration::GENESIS_VOTE_THRESHOLD,
        vote::Vote,
        wire::get_vote_payload_to_sign,
    },
    bitvec::vec::BitVec,
    solana_bls_signatures::{BLS_SIGNATURE_AFFINE_SIZE, Signature as BLSSignature},
    solana_signer_store::{encode_base2, encode_base3},
    std::{
        sync::Arc,
        time::{Duration, Instant},
    },
    votor_thu::{
        aggregate_accumulator::AggregateAccumulator,
        cum::Cum,
        event::VotorEvent,
        hex, khoi_b, khoi_b_phay, khoi_p,
        kich_ban::{CumPool, QuanSat, Thu, chia_doi, khoi_cho, kich_ban_1, kich_ban_2, kich_ban_3, lanh_dao_hong, phieu_da_bo, shred_dau_roi_ngung},
        mang::Mang,
        mau_thuan::{BoLoc, KetQua, SO_NOTAR_FALLBACK_TOI_DA},
        nut::Nut,
        tro,
        vote_history::VoteHistory,
    },
};

fn bits(n: usize, dat: &[usize]) -> BitVec<u8> {
    let mut v: BitVec<u8> = BitVec::repeat(false, n);
    for &i in dat {
        v.set(i, true);
    }
    v
}

fn notar(phay: bool) -> Vote {
    Vote::new_notarization_vote(if phay { khoi_b_phay() } else { khoi_b() })
}

fn phieu(m: &Mang, i: usize) -> String {
    m.nut[i].lich_su().map(|h| phieu_da_bo(&h)).unwrap_or_default()
}

#[test]
fn hang_so() {
    let h = tro::hang_so();
    assert_eq!(h.delta, Duration::from_millis(250));
    assert_eq!(h.delta_timeout, Duration::from_millis(400));
    assert_eq!(h.delta_standstill, Duration::from_secs(10));
    assert_eq!(h.max_notar_fallback_blocks, 4);
    assert_eq!(SO_NOTAR_FALLBACK_TOI_DA, 3);
    assert_eq!(h.safe_to_notar_min_notarize_only, Fraction::from_percentage(40));
    assert_eq!(h.safe_to_notar_min_notarize_for_notarize_or_skip, Fraction::from_percentage(20));
    assert_eq!(h.safe_to_notar_min_notarize_and_skip, Fraction::from_percentage(60));
    assert_eq!(h.safe_to_skip_threshold, Fraction::from_percentage(40));
    assert_eq!((NUM_SLOTS_FOR_VERIFY, MAX_VOTE_SLOT_DISTANCE_FROM_ROOT), (30_000, 30_041));
    let b = khoi_b();
    for (c, pct) in [
        (CertificateType::Notarize(b), 60),
        (CertificateType::NotarizeFallback(b), 60),
        (CertificateType::Skip(8), 60),
        (CertificateType::Finalize(8), 60),
        (CertificateType::FinalizeFast(b), 80),
        (CertificateType::Genesis(b), 82),
    ] {
        assert_eq!(c.threshold(), Fraction::from_percentage(pct));
    }
    assert_eq!(GENESIS_VOTE_THRESHOLD, Fraction::from_percentage(82));
    assert_eq!(Cum::chuong().bank_goc().ns_per_slot_at_slot(8), 200_000_000);
}

#[test]
fn noi_dung_ky_11_va_43_byte() {
    let b = khoi_b();
    let ds = [
        (Vote::new_notarization_vote(b), 1u8, 43usize, true),
        (Vote::new_finalization_vote(8), 2, 11, false),
        (Vote::new_skip_vote(8), 3, 11, true),
        (Vote::new_notarization_fallback_vote(b), 4, 43, false),
        (Vote::new_skip_fallback_vote(8), 5, 11, false),
        (Vote::new_genesis_vote(b), 6, 43, false),
    ];
    for (v, the, dai, thuong) in ds {
        let p = get_vote_payload_to_sign(v, 0x0102);
        assert_eq!((p[0], p.len(), v.counts_for_rewards()), (the, dai, thuong));
        assert_eq!(&p[1..9], &8u64.to_le_bytes());
        assert_eq!(&p[p.len() - 2..], &[0x02, 0x01]);
    }
}

#[test]
fn kich_thuoc_tren_day() {
    let cum = Cum::chuong();
    let goc = cum.bank_goc();
    assert_eq!(BLS_SIGNATURE_AFFINE_SIZE, 192);
    assert_eq!(tro::day_phieu(&cum.ky(&goc, 0, Vote::new_skip_vote(8)), 0).len(), 204);
    assert_eq!(tro::day_phieu(&cum.ky(&goc, 0, notar(false)), 0).len(), 236);
    let tat_ca: Vec<usize> = (0..2000).collect();
    let bm2 = encode_base2(&bits(2000, &tat_ca)).unwrap();
    let bm3 = encode_base3(&bits(2000, &tat_ca), &bits(2000, &[])).unwrap();
    assert_eq!((bm2.len(), bm3.len()), (253, 403));
    let ck = BLSSignature([0; BLS_SIGNATURE_AFFINE_SIZE]);
    let dai = |c: CertificateType, bm: &Vec<u8>| tro::day_chung_chi(&Certificate { cert_type: c, signature: ck, bitmap: bm.clone() }, 0).len();
    assert_eq!(dai(CertificateType::NotarizeFallback(khoi_b()), &bm3), 647);
    assert_eq!(dai(CertificateType::Skip(8), &bm3), 615);
    assert_eq!(dai(CertificateType::Notarize(khoi_b()), &bm2), 497);
    assert_eq!(dai(CertificateType::Finalize(8), &bm2), 465);
}

#[test]
fn bitmap_base2_base3() {
    assert_eq!(hex(encode_base2(&bits(3, &[0, 1, 2])).unwrap()), "00030007");
    assert_eq!(hex(encode_base2(&bits(4, &[0, 1, 2, 3])).unwrap()), "0004000f");
    assert_eq!(hex(encode_base3(&bits(5, &[0, 1]), &bits(5, &[2, 3, 4])).unwrap()), "010500ee");
    assert_eq!(hex(encode_base3(&bits(3, &[0, 1]), &bits(3, &[2])).unwrap()), "01030016");
    assert_eq!(hex(encode_base3(&bits(5, &[3, 4]), &bits(5, &[0, 1])).unwrap()), "01050074");
    assert_eq!(votor_thu::giai_ma_bitmap(&[1, 5, 0, 0xee], 5), (3, vec![0, 1], vec![2, 3, 4]));
}

#[test]
fn bang_rank_va_chung_chi_notarize_abc() {
    let cum = Cum::chuong();
    let goc = Arc::new(cum.bank_goc());
    let bang = Cum::bang_rank(&goc, 8);
    assert_eq!((bang.len(), bang.total_stake().get().get()), (5, 100_000_000_000));
    for i in 0..5 {
        assert_eq!(cum.rank(&goc, i), i as u16);
    }
    let b = khoi_b();
    let w = bang.total_stake();
    let mut acc = AggregateAccumulator::new(5);
    for i in 0..3 {
        assert!(acc.try_build_base2_cert(CertificateType::Notarize(b), w).unwrap().is_none());
        acc.add_own_vote_message(&cum.ky(&goc, i, notar(false))).unwrap();
    }
    assert_eq!(acc.stake().0, 75_000_000_000);
    assert!(acc.try_build_base2_cert(CertificateType::FinalizeFast(b), w).unwrap().is_none());
    let cc = acc.try_build_base2_cert(CertificateType::Notarize(b), w).unwrap().unwrap();
    assert_eq!(hex(&cc.bitmap), "00030007");
    assert!(tro::kiem(&goc, tro::chua_kiem(&cc, 0)).is_ok());
    // 75 % không qua ngưỡng 80 %.
    let nhanh = Certificate { cert_type: CertificateType::FinalizeFast(b), ..cc.clone() };
    assert!(tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&nhanh, 0))).contains("NotEnoughStake"));
    // Sửa bitmap, chữ ký, shred_version: kiểm thất bại.
    let mut sai = cc.clone();
    sai.bitmap = encode_base2(&bits(4, &[0, 1, 2, 3])).unwrap();
    assert!(tro::kiem(&goc, tro::chua_kiem(&sai, 0)).is_err());
    let mut sai = cc.clone();
    sai.signature.0[BLS_SIGNATURE_AFFINE_SIZE - 1] ^= 1;
    assert!(tro::kiem(&goc, tro::chua_kiem(&sai, 0)).is_err());
    assert!(tro::kiem(&goc, tro::chua_kiem(&cc, 1)).is_err());
    // Đúng 60 % và đúng 80 % đều qua (so sánh >=).
    assert!(tro::kiem(&goc, tro::cc_base2(&cum, &goc, CertificateType::Notarize(b), &[0, 2, 4])).is_ok());
    assert!(tro::kiem(&goc, tro::cc_base2(&cum, &goc, CertificateType::FinalizeFast(b), &[0, 1, 3, 4])).is_ok());
    assert!(tro::kiem(&goc, tro::cc_base2(&cum, &goc, CertificateType::Notarize(b), &[0, 1])).is_err());
    assert!(tro::kiem(&goc, tro::cc_base3(&cum, &goc, CertificateType::Skip(8), &[3, 4], &[0, 1, 2])).is_ok());
}

#[test]
fn pool_kich_ban_1_chot_nhanh_va_cham() {
    let mut q = QuanSat::moi(0);
    q.im_lang = true;
    for i in 0..4 {
        q.phieu(i, notar(false));
    }
    assert_eq!(q.su_kien, ["BlockNotarized(b)", "Finalized(b, nhanh=true)"]);
    assert_eq!(q.chung_chi, ["Notarize(b) [base2: A,B,C] bitmap=00030007", "FinalizeFast(b) [base2: A,B,C,D] bitmap=0004000f"]);
    assert_eq!(q.pool.slot_chot_cao_nhat().unwrap(), "Fast(8)");
    let mut q = QuanSat::moi(0);
    q.im_lang = true;
    for i in 0..3 {
        q.phieu(i, notar(false));
    }
    assert!(q.pool.slot_chot_cao_nhat().is_none());
    for i in 0..3 {
        q.phieu(i, Vote::new_finalization_vote(8));
    }
    assert_eq!(q.su_kien, ["BlockNotarized(b)", "Finalized(b, nhanh=false)"]);
    assert_eq!(q.pool.slot_chot_cao_nhat().unwrap(), "Slow(8)");
    // Bốn phiếu trong một lô: chỉ có FinalizeFast.
    let mut q = QuanSat::moi(4);
    let lo: Vec<_> = (0..4).map(|i| q.cum.ky(&q.pool.goc, i, notar(false))).collect();
    let kq = q.pool.phieu_ngoai_lo(&lo, 0);
    assert_eq!(kq.chung_chi.len(), 1);
    assert!(kq.chung_chi[0].cert_type.is_fast_finalization());
}

#[test]
fn pool_kich_ban_3_safe_to_notar_va_safe_to_skip() {
    // Sự kiện ở Pool của từng nút sau năm phiếu vòng một.
    let mong_doi = [vec!["SafeToSkip(8)"], vec!["SafeToSkip(8)"], vec!["SafeToNotar(b)", "SafeToSkip(8)"], vec!["SafeToNotar(b)"], vec!["SafeToNotar(b)"]];
    for qs in 0..5 {
        let mut q = QuanSat::moi(qs);
        q.im_lang = true;
        q.phieu(0, notar(false));
        q.phieu(1, notar(false));
        q.phieu(2, notar(true));
        q.phieu(3, Vote::new_skip_vote(8));
        q.phieu(4, Vote::new_skip_vote(8));
        assert_eq!(q.su_kien, mong_doi[qs], "Pool cua nut {qs}");
        assert!(q.chung_chi.is_empty());
    }
    // Năm Pool, thứ tự của pool.py: chứng chỉ NotarizeFallback(b) 75 và Skip(8) 80, không có chốt.
    let mut c = CumPool::moi(&[]);
    for (i, v) in [(0, notar(false)), (1, notar(false)), (2, notar(true)), (3, Vote::new_skip_vote(8)), (4, Vote::new_skip_vote(8))] {
        c.phat(&[i], v);
    }
    for i in [2, 3, 4] {
        c.phat(&[i], Vote::new_notarization_fallback_vote(khoi_b()));
    }
    for i in [0, 1, 2] {
        c.phat(&[i], Vote::new_skip_fallback_vote(8));
    }
    let cc: Vec<String> = c.chung_chi.iter().map(votor_thu::kich_ban::ten_cc_py).collect();
    assert_eq!(
        cc,
        [
            "NotarizeFallback(b): co phan 75 >= 60, nguoi ky AB + du phong C, base3, bitmap [01 03 00 16]",
            "Skip(8): co phan 80 >= 60, nguoi ky DE + du phong AB, base3, bitmap [01 05 00 74]"
        ]
    );
    assert_eq!(c.chot_cao_nhat(), "khong co");
}

#[test]
fn pool_safe_to_notar_dieu_kien_hai_va_bien() {
    let chay = |qs: usize, ds: &[(usize, Vote)]| {
        let mut q = QuanSat::moi(qs);
        q.im_lang = true;
        for (i, v) in ds {
            q.phieu(*i, *v);
        }
        q.su_kien
    };
    let skip = Vote::new_skip_vote(8);
    // notar(b) = 25 (>= 20, < 40), skip = 40: 65 >= 60.
    assert_eq!(chay(0, &[(1, notar(false)), (0, skip), (4, skip)]), ["SafeToNotar(b)"]);
    // notar(b) = 20, skip = 40: đúng 60.
    assert_eq!(chay(0, &[(2, notar(false)), (0, skip), (4, skip)]), ["SafeToNotar(b)"]);
    // notar(b) = 15 < 20.
    assert!(chay(0, &[(3, notar(false)), (0, skip), (1, skip)]).is_empty());
    // notar(b) đúng 40 %.
    assert_eq!(chay(1, &[(0, notar(false)), (4, notar(false)), (1, notar(true))]), ["SafeToNotar(b)"]);
    // SafeToSkip đúng 40 %: 15 + 55 - 30.
    assert_eq!(chay(0, &[(0, notar(false)), (1, notar(true)), (3, skip)]), ["SafeToSkip(8)"]);
    // Pool không tự lọc phiếu lặp của nút khác: hai lần Notarize(b) của A thành 60 %.
    assert_eq!(chay(4, &[(0, notar(false)), (0, notar(false))]), ["BlockNotarized(b)"]);
}

#[test]
fn parent_ready_hai_ung_vien_cha() {
    use CertificateType::{Notarize, NotarizeFallback, Skip};
    let mut t = Thu::moi();
    t.im_lang = true;
    assert_eq!(t.cc(Notarize(khoi_p())), ["BlockNotarized(p)", "ParentReady{slot 8, cha p}"]);
    assert_eq!(t.cha(8), "Parent(p)");
    assert_eq!(t.cc(NotarizeFallback(khoi_b())), ["BlockNotarFallback(b)"]);
    for s in [9, 10] {
        assert!(t.cc(Skip(s)).is_empty());
    }
    assert_eq!(t.cc(Skip(11)), ["ParentReady{slot 12, cha b}"]);
    assert_eq!(t.cha(12), "Parent(b)");
    assert_eq!(t.cc(Skip(8)), ["ParentReady{slot 12, cha p}"]);
    assert_eq!(t.cha(12), "Parent(p)");
    // Thứ tự ngược: skip trước, chứng chỉ của p sau.
    let mut t = Thu::moi();
    t.im_lang = true;
    for s in [11, 10, 9, 8] {
        assert!(t.cc(Skip(s)).is_empty());
    }
    assert_eq!(t.cha(12), "ParentNotReady");
    assert_eq!(t.cc(Notarize(khoi_p())), ["BlockNotarized(p)", "ParentReady{slot 8, cha p}", "ParentReady{slot 12, cha p}"]);
}

#[test]
fn mang_kich_ban_1_va_2() {
    let m = kich_ban_1(true);
    for i in 0..4 {
        assert_eq!(phieu(&m, i), "Notarize(b), Finalize(8)");
        assert_eq!(m.nut[i].lenh_dat_goc(), [khoi_b()]);
        assert_eq!(m.nut[i].pool.slot_chot_cao_nhat().unwrap(), "Fast(8)");
    }
    assert_eq!(phieu(&m, 4), "");
    assert!(m.nut[4].lenh_dat_goc().is_empty());
    let m = kich_ban_1(false);
    for i in 0..3 {
        assert_eq!(phieu(&m, i), "Notarize(b), Finalize(8)");
        assert_eq!(m.nut[i].lenh_dat_goc(), [khoi_b()]);
    }
    for i in 0..5 {
        assert_eq!(m.nut[i].pool.slot_chot_cao_nhat().unwrap(), "Slow(8)");
    }
    assert!(!m.vet.iter().any(|d| d.contains("FinalizeFast")));
    let goc = m.cum.bank_goc();
    for (_, cc) in &m.chung_chi_tu_dung {
        assert!(tro::kiem(&goc, tro::chua_kiem(cc, m.cum.shred_version)).is_ok());
    }
    assert_eq!(m.chung_chi_tu_dung.len(), 10);
    let m = kich_ban_2();
    for i in 0..3 {
        assert_eq!(phieu(&m, i), "Notarize(b), Finalize(8)");
    }
    assert_eq!(phieu(&m, 3), "Skip(8), NotarizeFallback(b), Skip(9), Skip(10), Skip(11)");
    assert_eq!(m.nut[3].pool.slot_chot_cao_nhat().unwrap(), "Slow(8)");
    assert!(m.vet.iter().any(|d| d.contains("D: su kien SafeToNotar(b) -> phieu [NotarizeFallback(b)]")));
    assert!(m.vet.iter().any(|d| d.contains("D: su kien Block(b) -> phieu []")));
}

#[test]
fn mang_kich_ban_3_hai_khoi() {
    let m = kich_ban_3();
    assert_eq!(phieu(&m, 0), "Notarize(b), SkipFallback(8), Skip(9), Skip(10), Skip(11)");
    assert_eq!(phieu(&m, 1), "Notarize(b), SkipFallback(8), Skip(9), Skip(10), Skip(11)");
    assert_eq!(phieu(&m, 2), "Notarize(b'), NotarizeFallback(b), SkipFallback(8), Skip(9), Skip(10), Skip(11)");
    assert_eq!(phieu(&m, 3), "Skip(8), NotarizeFallback(b), Skip(9), Skip(10), Skip(11)");
    assert_eq!(phieu(&m, 4), "Skip(8), NotarizeFallback(b), Skip(9), Skip(10), Skip(11)");
    for n in &m.nut {
        assert!(n.pool.slot_chot_cao_nhat().is_none());
        assert!(n.lenh_dat_goc().is_empty());
        assert_eq!(n.pool.cha_de_dan_khoi(12), "Parent(p)");
        assert_eq!(n.moc_cha().0, 12);
    }
    assert!(!m.vet.iter().any(|d| d.contains("Finalize") || d.contains("chung chi moi: Notarize(b")));
    // Mọi chứng chỉ do các Pool tự dựng (chữ ký do EventHandler thật ký) qua được verify_certificate.
    let goc = m.cum.bank_goc();
    for (_, cc) in &m.chung_chi_tu_dung {
        assert!(tro::kiem(&goc, tro::chua_kiem(cc, m.cum.shred_version)).is_ok(), "{}", votor_thu::ten_chung_chi(cc));
    }
    // 3 NotarizeFallback(b) (C, D, E) + 15 Skip(9..11) (năm nút) + 5 Skip(8).
    assert_eq!(m.chung_chi_tu_dung.len(), 23);
    // Ở mọi nút, ParentReady{12, b} tới trước ParentReady{12, p}: lúc đó block_production_parent(12) = b.
    assert_eq!(m.cha_luc_parent_ready.iter().filter(|x| x.1 == 12).count(), 5);
    assert!(m.cha_luc_parent_ready.iter().filter(|x| x.1 == 12).all(|x| x.2 == "Parent(b)"));
}

#[test]
fn mang_lanh_dao_hong_va_bo_hen_gio_that() {
    let (m, do_duoc) = lanh_dao_hong();
    for i in 0..5 {
        assert_eq!(phieu(&m, i), "Skip(8), Skip(9), Skip(10), Skip(11)");
        assert_eq!(m.nut[i].pool.cha_de_dan_khoi(12), "Parent(p)");
    }
    let ten: Vec<&str> = do_duoc.iter().map(|x| x.0.as_str()).collect();
    assert_eq!(ten, ["TimeoutCrashedLeader(8)", "Timeout(8)", "Timeout(9)", "Timeout(10)", "Timeout(11)"]);
    // DELTA_TIMEOUT 400 ms + (i + 1) x 200 ms; đồng hồ thật, cho phép trễ tới 150 ms.
    for ((_, ms), du_kien) in do_duoc.iter().zip([600u64, 600, 800, 1000, 1200]) {
        for &x in ms {
            assert!(x + 2 >= du_kien && x < du_kien + 150, "do {x} ms, du kien {du_kien} ms");
        }
    }
    // Có shred đầu: TimeoutCrashedLeader(8) không sinh phiếu, Timeout(8) sinh Skip(8..11).
    let m = shred_dau_roi_ngung();
    assert!(m.vet.iter().any(|d| d.contains("A: su kien TimeoutCrashedLeader(8) -> phieu []")));
    assert!(m.vet.iter().any(|d| d.contains("A: su kien Timeout(8) -> phieu [Skip(8), Skip(9), Skip(10), Skip(11)]")));
}

#[test]
fn bo_hen_gio_dung_yen_20_cua_so() {
    let cum = Cum::chuong();
    let nut = Nut::moi(&cum, 0);
    let t0 = Instant::now();
    assert!(nut.dat_hen_gio(88, Some(8), Duration::from_millis(200), Duration::from_millis(200)));
    assert!(!nut.dat_hen_gio(88, Some(8), Duration::from_millis(200), Duration::from_millis(200)));
    let e = nut.hen_gio.recv_timeout(Duration::from_secs(10)).unwrap();
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    assert!(matches!(e, VotorEvent::TimeoutCrashedLeader(88)));
    // 400 ms x 1,05^20 = 1061,3 ms; cộng delta_first_fec_set 200 ms.
    let du_kien = 400.0 * 1.05_f64.powi(20) + 200.0;
    assert!((du_kien - 1261.319).abs() < 0.001);
    assert!(ms + 2.0 >= du_kien && ms < du_kien + 150.0, "do {ms} ms");
    // Số cửa sổ nhỏ nhất để chạm trần 3.600 s.
    assert_eq!((0..).find(|&w| 0.4 * 1.05_f64.powi(w) >= 3600.0).unwrap(), 187);
}

#[test]
fn mang_chia_doi_va_khoi_cho() {
    let m = chia_doi();
    for i in 0..5 {
        assert_eq!(phieu(&m, i), "Notarize(b), Skip(9), Skip(10), Skip(11)");
    }
    assert!(!m.vet.iter().any(|d| d.contains("chung chi moi: Notarize(b)") || d.contains("chung chi moi: Skip(")));
    assert!(m.vet.iter().any(|d| d.contains("A: su kien Standstill(0) -> phieu [], lam moi (sap theo slot) [Notarize(b), Skip(9), Skip(10), Skip(11)]")));
    let m = khoi_cho();
    assert!(m.vet.iter().any(|d| d.contains("A: su kien Block(c) -> phieu []")));
    assert!(m.vet.iter().any(|d| d.contains("A: su kien Block(b) -> phieu [Notarize(b), Notarize(c)]")));
    assert_eq!(phieu(&m, 0), "Notarize(b), Notarize(c), Skip(10), Skip(11)");
}

#[test]
fn phieu_mau_thuan_bls_sigverify() {
    let (b, bp) = (khoi_b(), khoi_b_phay());
    let o = |co: Vote, den: Vote| {
        let mut l = BoLoc::default();
        assert_eq!(l.them(co, 0, 5), KetQua::Nhan);
        l.them(den, 0, 5)
    };
    assert_eq!(o(notar(false), notar(false)), KetQua::TrungLap);
    assert_eq!(o(notar(false), notar(true)), KetQua::MauThuan);
    assert_eq!(o(notar(false), Vote::new_skip_vote(8)), KetQua::MauThuan);
    assert_eq!(o(Vote::new_skip_vote(8), notar(false)), KetQua::MauThuan);
    assert_eq!(o(notar(false), Vote::new_notarization_fallback_vote(b)), KetQua::MauThuan);
    assert_eq!(o(Vote::new_notarization_fallback_vote(b), notar(false)), KetQua::MauThuan);
    assert_eq!(o(notar(false), Vote::new_notarization_fallback_vote(bp)), KetQua::Nhan);
    assert_eq!(o(notar(false), Vote::new_skip_fallback_vote(8)), KetQua::Nhan);
    assert_eq!(o(Vote::new_skip_vote(8), Vote::new_skip_fallback_vote(8)), KetQua::MauThuan);
    assert_eq!(o(Vote::new_skip_vote(8), Vote::new_finalization_vote(8)), KetQua::MauThuan);
    assert_eq!(o(Vote::new_notarization_fallback_vote(b), Vote::new_finalization_vote(8)), KetQua::MauThuan);
    assert_eq!(o(notar(false), Vote::new_finalization_vote(8)), KetQua::Nhan);
    let mut l = BoLoc::default();
    let kq: Vec<KetQua> = (0..4)
        .map(|k| l.them(Vote::new_notarization_fallback_vote(votor_thu::kich_ban::khoi(100 + k)), 0, 5))
        .collect();
    // Bốn khối khác slot nhau: mỗi slot một phiếu, đều được nhận.
    assert!(kq.iter().all(|k| *k == KetQua::Nhan));
    let mut l = BoLoc::default();
    let kq: Vec<KetQua> = (0..4)
        .map(|k| {
            let khoi = agave_votor_messages::consensus_message::Block { slot: 8, block_id: votor_thu::ma_khoi(&format!("thu {k}")) };
            l.them(Vote::new_notarization_fallback_vote(khoi), 0, 5)
        })
        .collect();
    assert_eq!(kq, [KetQua::Nhan, KetQua::Nhan, KetQua::Nhan, KetQua::MauThuan]);
}

#[test]
fn lich_su_phieu_bat_bien() {
    let pk = solana_pubkey::Pubkey::new_from_array([1; 32]);
    let b = khoi_b();
    let mut h = VoteHistory::new(pk, 0);
    assert!(h.add_parent_ready(8, khoi_p()));
    assert!(!h.add_parent_ready(8, khoi_p()));
    h.add_vote(notar(false));
    assert!(h.voted(8) && h.voted_notar(8) == Some(b.block_id) && !h.bad_window(8) && !h.its_over(8));
    h.add_block_notarized(b);
    h.add_vote(Vote::new_finalization_vote(8));
    assert!(h.its_over(8) && h.is_block_notarized(&b));
    let thu = |truoc: Vec<Vote>, sau: Vote| {
        let mut h = VoteHistory::new(pk, 0);
        for v in truoc {
            h.add_vote(v);
        }
        std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| h.add_vote(sau))).is_ok()
    };
    assert!(!thu(vec![notar(false)], notar(true)));
    assert!(!thu(vec![Vote::new_skip_vote(8)], notar(false)));
    assert!(!thu(vec![Vote::new_skip_vote(8)], Vote::new_finalization_vote(8)));
    assert!(!thu(vec![], Vote::new_notarization_fallback_vote(b)));
    assert!(thu(vec![notar(false)], Vote::new_skip_vote(8)));
    assert!(thu(vec![Vote::new_skip_vote(8)], Vote::new_notarization_fallback_vote(b)));
}
