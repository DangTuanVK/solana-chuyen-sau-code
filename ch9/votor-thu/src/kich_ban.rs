//! Các kịch bản của chương dựng trên `Mang`, `Pool`: dùng chung cho ví dụ (examples/ch9) và kiểm
//! thử (tests/ch9.rs).
use {
    crate::{
        CO_PHAN, TEN,
        cum::Cum,
        event::VotorEvent,
        giai_ma_bitmap, khoi_c, khoi_c_phay, khoi_p, ma_khoi,
        mau_thuan::{BoLoc, KetQua},
        mang::Mang,
        nut::{KetQuaPool, Pool},
        ten_chung_chi, ten_khoi, ten_loai_chung_chi, ten_phieu, ten_su_kien, tro,
        vote_history::VoteHistory,
    },
    agave_votor_messages::{
        certificate::{Certificate, CertificateType},
        consensus_message::Block,
        vote::Vote,
    },
    std::{
        sync::Arc,
        time::{Duration, Instant},
    },
};

/// Phiếu đã bỏ theo slot (thứ tự trong một slot là thứ tự bỏ phiếu).
pub fn phieu_da_bo(h: &VoteHistory) -> String {
    let mut ds: Vec<Vote> = h.votes_cast_since(0);
    // votes_cast_since duyệt HashMap theo slot: sắp ổn định theo slot để kết quả tất định.
    ds.sort_by_key(|v| v.slot());
    ds.iter().map(ten_phieu).collect::<Vec<_>>().join(", ")
}

/// In tóm tắt cuối kịch bản cho từng nút.
pub fn tom_tat(m: &Mang) -> Vec<String> {
    let mut ds = vec![];
    for n in &m.nut {
        let phieu = n.lich_su().map(|h| phieu_da_bo(&h)).unwrap_or_default();
        let goc: Vec<String> = n.lenh_dat_goc().iter().map(ten_khoi).collect();
        let (s, k) = n.moc_cha();
        let d = format!(
            "  {}{}: phieu [{}] | lenh dat goc [{}] | highest_parent_ready ({s}, {}) | Pool: chot cao nhat {:?}, cha cho slot 12 = {}",
            n.ten,
            if m.ngung[n.i] { " (ngung)" } else { "" },
            phieu,
            goc.join(", "),
            ten_khoi(&k),
            n.pool.slot_chot_cao_nhat(),
            n.pool.cha_de_dan_khoi(12)
        );
        println!("{d}");
        ds.push(d);
    }
    ds
}

fn mo_dau(m: &mut Mang) {
    m.ghi("-- mo dau: moi nut co khoi p (slot 7) va nhan chung chi Notarize(p) [A,B,C]".into());
    m.mo_dau();
    m.chay();
}

/// Kịch bản 1: `nhanh` = true: A, B, C, D nhận b; false: chỉ A, B, C.
pub fn kich_ban_1(nhanh: bool) -> Mang {
    let mut m = Mang::moi();
    mo_dau(&mut m);
    let so = if nhanh { 4 } else { 3 };
    m.ghi(format!("-- khoi b toi {} nut dau", so));
    for i in 0..so {
        m.khoi_toi(i, false);
    }
    m.chay();
    m
}

pub fn kich_ban_2() -> Mang {
    let mut m = Mang::moi();
    m.ngung[4] = true;
    mo_dau(&mut m);
    m.ghi("-- D het gio truoc khi nhan khoi; A, B, C nhan khoi b".into());
    m.su_kien(3, VotorEvent::Timeout(8));
    for i in 0..3 {
        m.khoi_toi(i, false);
    }
    m.chay();
    m.ghi("-- D nhan khoi b sau cung".into());
    m.khoi_toi(3, false);
    m.chay();
    m
}

pub fn kich_ban_3() -> Mang {
    let mut m = Mang::moi();
    mo_dau(&mut m);
    m.ghi("-- lanh dao gui b cho A, B va b' cho C; D, E khong nhan khoi nao va het gio".into());
    m.khoi_toi(0, false);
    m.khoi_toi(1, false);
    m.khoi_toi(2, true);
    m.su_kien(3, VotorEvent::Timeout(8));
    m.su_kien(4, VotorEvent::Timeout(8));
    m.chay();
    m
}

/// Lãnh đạo hỏng: không nút nào nhận shred; sự kiện hết giờ lấy từ `TimerManager` thật của từng
/// nút (đặt bởi `handle_parent_ready_event`), chuyển vào vòng sự kiện theo thứ tự nút.
pub fn lanh_dao_hong() -> (Mang, Vec<(String, Vec<u64>)>) {
    let mut m = Mang::moi();
    mo_dau(&mut m);
    m.ghi("-- khong co shred nao cua slot 8..11; cho su kien cua TimerManager that".into());
    // Mỗi nút phát 5 sự kiện: TimeoutCrashedLeader(8), Timeout(8..=11).
    let mut tat_ca: Vec<Vec<(VotorEvent, Instant)>> = vec![vec![]; m.nut.len()];
    let han = Instant::now() + Duration::from_secs(20);
    while tat_ca.iter().any(|ds| ds.len() < 5) {
        assert!(Instant::now() < han, "bo hen gio khong phat du su kien");
        for (i, n) in m.nut.iter().enumerate() {
            while let Ok(e) = n.hen_gio.try_recv() {
                tat_ca[i].push((e, Instant::now()));
            }
        }
        std::thread::sleep(Duration::from_micros(200));
    }
    let mut do_duoc = vec![];
    for k in 0..5 {
        let ten = ten_su_kien(&tat_ca[0][k].0);
        let ms: Vec<u64> = (0..m.nut.len())
            .map(|i| tat_ca[i][k].1.duration_since(m.nut[i].moc_parent_ready.unwrap()).as_millis() as u64)
            .collect();
        do_duoc.push((ten, ms));
        for i in 0..m.nut.len() {
            assert_eq!(ten_su_kien(&tat_ca[i][k].0), do_duoc[k].0);
        }
    }
    for k in 0..5 {
        for i in 0..m.nut.len() {
            let ev = match &tat_ca[i][k].0 {
                VotorEvent::TimeoutCrashedLeader(s) => VotorEvent::TimeoutCrashedLeader(*s),
                VotorEvent::Timeout(s) => VotorEvent::Timeout(*s),
                _ => unreachable!(),
            };
            m.su_kien(i, ev);
        }
        m.chay();
    }
    (m, do_duoc)
}

/// Lãnh đạo gửi shred đầu của slot 8 nhưng không hoàn thành khối (bài toán 2 của chương).
pub fn shred_dau_roi_ngung() -> Mang {
    let mut m = Mang::moi();
    mo_dau(&mut m);
    m.ghi("-- moi nut nhan shred dau cua slot 8 (FirstShred), sau do khong co gi them; su kien het gio do vi du dua vao".into());
    for i in 0..5 {
        m.su_kien(i, VotorEvent::FirstShred(8));
    }
    m.chay();
    for ev in [VotorEvent::TimeoutCrashedLeader(8), VotorEvent::Timeout(8)] {
        for i in 0..5 {
            m.su_kien(
                i,
                match &ev {
                    VotorEvent::TimeoutCrashedLeader(s) => VotorEvent::TimeoutCrashedLeader(*s),
                    VotorEvent::Timeout(s) => VotorEvent::Timeout(*s),
                    _ => unreachable!(),
                },
            );
        }
        m.chay();
    }
    m
}

pub fn chia_doi() -> Mang {
    let mut m = Mang::moi();
    mo_dau(&mut m);
    m.ghi("-- mang chia doi {A,B} = 55 % va {C,D,E} = 45 %; moi nut deu nhan khoi b".into());
    m.chia(&[0, 1]);
    for i in 0..5 {
        m.khoi_toi(i, false);
    }
    m.chay();
    m.ghi("-- het gio slot 8, 9 (khong co khoi cua slot 9..11)".into());
    for s in [8, 9] {
        for i in 0..5 {
            m.su_kien(i, VotorEvent::Timeout(s));
        }
        m.chay();
    }
    m.ghi("-- 10 giay khong co chot moi: ConsensusPoolService phat Standstill(slot chot cao nhat = 0)".into());
    for i in 0..5 {
        m.su_kien(i, VotorEvent::Standstill(0));
    }
    m.chay();
    m
}

/// Khối chờ: nút A nhận sự kiện của khối c (slot 9) trước khối b (slot 8).
pub fn khoi_cho() -> Mang {
    let mut m = Mang::moi();
    for i in 1..5 {
        m.ngung[i] = true;
    }
    mo_dau(&mut m);
    m.ghi("-- A: su kien Block(c) (slot 9, cha b) toi truoc Block(b)".into());
    let bank_b = crate::cum::them_b(&m.nut[0].bank_forks, false);
    m.khoi_bat_ky(0, 8, khoi_c());
    m.chay();
    m.su_kien(0, VotorEvent::Block(crate::event::CompletedBlock { slot: 8, bank: bank_b }));
    m.chay();
    m.ghi("-- A: khoi c' o slot 11 co cha la c (bo qua slot 10): khong ke tiep".into());
    m.khoi_bat_ky(0, 9, Block { slot: 11, block_id: khoi_c_phay().block_id });
    m.chay();
    m.ghi("-- A: het gio slot 10".into());
    m.su_kien(0, VotorEvent::Timeout(10));
    m.chay();
    m
}

/// Pool của nút quan sát `qs` và sổ ghi chú cổ phần (do ví dụ cộng, chỉ để in).
pub struct QuanSat {
    pub cum: Cum,
    pub pool: Pool,
    pub qs: usize,
    pub dem: Vec<(String, u64)>,
    pub im_lang: bool,
    /// Mọi sự kiện và chứng chỉ theo thứ tự sinh ra.
    pub su_kien: Vec<String>,
    pub chung_chi: Vec<String>,
}

impl QuanSat {
    pub fn moi(qs: usize) -> Self {
        let cum = Cum::chuong();
        let goc = Arc::new(cum.bank_goc());
        let pool = Pool::moi(&cum, qs, goc);
        Self { cum, pool, qs, dem: vec![], im_lang: false, su_kien: vec![], chung_chi: vec![] }
    }

    /// Nạp phiếu `v` của nút `i`: phiếu của chính nút quan sát đi đường `PoolVote::Own`.
    pub fn phieu(&mut self, i: usize, v: Vote) -> KetQuaPool {
        let msg = self.cum.ky(&self.pool.goc, i, v);
        let kq = if i == self.qs { self.pool.phieu_cua_minh(msg) } else { self.pool.phieu_ngoai(msg) };
        let ten = ten_phieu(&v);
        match self.dem.iter_mut().find(|d| d.0 == ten) {
            Some(d) => d.1 += CO_PHAN[i],
            None => self.dem.push((ten.clone(), CO_PHAN[i])),
        }
        let sk: Vec<String> = kq.su_kien.iter().map(ten_su_kien).collect();
        let cc: Vec<String> = kq.chung_chi.iter().map(|c| ten_chung_chi(c)).collect();
        self.su_kien.extend(sk.iter().cloned());
        self.chung_chi.extend(cc.iter().cloned());
        if !self.im_lang {
            let dem: Vec<String> = self.dem.iter().map(|(t, s)| format!("{t}={s}")).collect();
            println!(
                "  + {ten} cua {}{} | cong don: {} | su kien: [{}] | chung chi moi: [{}]{}",
                TEN[i],
                if i == self.qs { " (chinh nut quan sat)" } else { "" },
                dem.join(" "),
                sk.join(", "),
                cc.join("; "),
                kq.chot_moi.map(|s| format!(" | slot chot cao nhat moi: {s}")).unwrap_or_default()
            );
        }
        kq
    }
}

pub struct Thu {
    pub cum: Cum,
    pub pool: Pool,
    pub im_lang: bool,
    pub su_kien: Vec<String>,
}

impl Thu {
    pub fn moi() -> Self {
        let cum = Cum::chuong();
        let goc = Arc::new(cum.bank_goc());
        let pool = Pool::moi(&cum, 0, goc);
        Self { cum, pool, im_lang: false, su_kien: vec![] }
    }

    /// Nạp một chứng chỉ do A, B, C ký (75 %): Skip và Finalize ký phiếu chính.
    pub fn cc(&mut self, loai: CertificateType) -> Vec<String> {
        let c = match loai {
            CertificateType::Skip(_) | CertificateType::NotarizeFallback(_) => {
                tro::cc_base3(&self.cum, &self.pool.goc, loai, &[0, 1, 2], &[])
            }
            _ => tro::cc_base2(&self.cum, &self.pool.goc, loai, &[0, 1, 2]),
        };
        let c = tro::kiem(&self.pool.goc, c).expect("chung chi hop le");
        let kq = self.pool.chung_chi(vec![c]);
        let sk: Vec<String> = kq.su_kien.iter().map(ten_su_kien).collect();
        if !self.im_lang {
            println!("  + chung chi {:<22} -> su kien [{}]", ten_loai_chung_chi(&loai), sk.join(", "));
        }
        self.su_kien.extend(sk.iter().cloned());
        sk
    }

    /// Như `cc` nhưng trả về sự kiện gốc (không in).
    pub fn cc_tra_su_kien(&mut self, loai: CertificateType) -> Vec<VotorEvent> {
        let c = match loai {
            CertificateType::Skip(_) | CertificateType::NotarizeFallback(_) => {
                tro::cc_base3(&self.cum, &self.pool.goc, loai, &[0, 1, 2], &[])
            }
            _ => tro::cc_base2(&self.cum, &self.pool.goc, loai, &[0, 1, 2]),
        };
        let c = tro::kiem(&self.pool.goc, c).expect("chung chi hop le");
        self.pool.chung_chi(vec![c]).su_kien
    }

    pub fn cha(&self, slot: u64) -> String {
        self.pool.cha_de_dan_khoi(slot)
    }
}

/// Khối tất định ở `slot` cho các ca theo kiểm thử của Agave.
pub fn khoi(slot: u64) -> Block {
    Block { slot, block_id: ma_khoi(&format!("ch9 khoi thu {slot}")) }
}


/// Năm Pool thật, một Pool cho mỗi nút đang chạy; mỗi phiếu tới mọi Pool cùng lúc theo đúng thứ
/// tự phát (không có độ trễ mạng), phiếu của nút khác đi qua bộ lọc thật của bls-sigverify trước.
/// Đây là mô hình phát của `code/ch9/pool.py` (lớp `Cum`), dùng để đối chiếu từng bước.
pub struct CumPool {
    pub cum: Cum,
    pub pool: Vec<Option<Pool>>,
    pub loc: Vec<BoLoc>,
    /// Chứng chỉ theo thứ tự xuất hiện (bản của Pool đầu tiên dựng được).
    pub chung_chi: Vec<Certificate>,
}

/// Kết quả một bước phát.
#[derive(Default)]
pub struct KetQuaPhat {
    /// (nút nhận, nút bỏ, kết quả lọc) cho phiếu bị bộ lọc từ chối.
    pub bi_loc: Vec<(usize, usize, KetQua)>,
    /// (nút nhận, sự kiện SafeToNotar/SafeToSkip theo cách viết của pool.py).
    pub rieng: Vec<(usize, Vec<String>)>,
    /// (chứng chỉ của Pool đầu tiên dựng được, các Pool cùng dựng, sự kiện khác ở Pool đầu tiên).
    pub moi: Vec<(Certificate, Vec<usize>, Vec<String>)>,
}

/// Tên sự kiện theo cách viết của pool.py và parent_ready.py.
pub fn ten_sk_py(e: &VotorEvent) -> String {
    match e {
        VotorEvent::ParentReady { slot, parent_block } => format!("ParentReady{{{slot}, {}}}", ten_khoi(parent_block)),
        VotorEvent::Finalized(b, nhanh) => format!("Finalized({}, {})", ten_khoi(b), if *nhanh { "nhanh" } else { "cham" }),
        e => ten_su_kien(e),
    }
}

/// Dòng mô tả chứng chỉ theo cách viết của pool.py (`viet_cert`).
pub fn ten_cc_py(c: &Certificate) -> String {
    let (kieu, chinh, du_phong) = giai_ma_bitmap(&c.bitmap, 65535);
    let co_phan: u64 = chinh.iter().chain(du_phong.iter()).map(|&r| CO_PHAN[r]).sum();
    let mut nguoi: String = chinh.iter().map(|&r| TEN[r]).collect();
    if !du_phong.is_empty() {
        nguoi += &format!(" + du phong {}", du_phong.iter().map(|&r| TEN[r]).collect::<String>());
    }
    format!(
        "{}: co phan {co_phan} >= {}, nguoi ky {nguoi}, base{kieu}, bitmap [{}]",
        ten_loai_chung_chi(&c.cert_type),
        (c.cert_type.threshold().approx_f64() * 100.0).round() as u64,
        c.bitmap.iter().map(|x| format!("{x:02x}")).collect::<Vec<_>>().join(" ")
    )
}

impl CumPool {
    /// `ngung`: các nút ngừng chạy (không có Pool). Mỗi Pool nhận trước chứng chỉ Notarize(p) do
    /// A, B, C ký để có `ParentReady{8, p}` như giả định của chương.
    pub fn moi(ngung: &[usize]) -> Self {
        let cum = Cum::chuong();
        let mut pool = vec![];
        for i in 0..cum.so_nut() {
            if ngung.contains(&i) {
                pool.push(None);
                continue;
            }
            let goc = Arc::new(cum.bank_goc());
            let mut p = Pool::moi(&cum, i, goc.clone());
            let cc = tro::kiem(&goc, tro::cc_base2(&cum, &goc, CertificateType::Notarize(khoi_p()), &[0, 1, 2])).unwrap();
            p.chung_chi(vec![cc]);
            pool.push(Some(p));
        }
        let loc = (0..cum.so_nut()).map(|_| BoLoc::default()).collect();
        Self { cum, pool, loc, chung_chi: vec![] }
    }

    /// Các nút `nguoi` cùng bỏ phiếu `vote` (một lô nếu nhiều hơn một nút).
    pub fn phat(&mut self, nguoi: &[usize], vote: Vote) -> KetQuaPhat {
        let mut kq = KetQuaPhat::default();
        let so = self.cum.so_nut();
        for nhan in 0..so {
            let Some(pool) = self.pool[nhan].as_mut() else { continue };
            let mut giu = vec![];
            for &t in nguoi.iter().filter(|&&t| t != nhan) {
                match self.loc[nhan].them(vote, t as u16, so) {
                    KetQua::Nhan => giu.push(t),
                    k => kq.bi_loc.push((nhan, t, k)),
                }
            }
            let mut sk = vec![];
            let mut cc = vec![];
            if nguoi.contains(&nhan) {
                let msg = self.cum.ky(&pool.goc, nhan, vote);
                let r = pool.phieu_cua_minh(msg);
                sk.extend(r.su_kien);
                cc.extend(r.chung_chi);
            }
            if !giu.is_empty() {
                let lo: Vec<_> = giu.iter().map(|&t| self.cum.ky(&pool.goc, t, vote)).collect();
                let r = if lo.len() == 1 { pool.phieu_ngoai(lo[0].clone()) } else { pool.phieu_ngoai_lo(&lo, self.cum.shred_version) };
                sk.extend(r.su_kien);
                cc.extend(r.chung_chi);
            }
            let la_rieng = |e: &VotorEvent| matches!(e, VotorEvent::SafeToNotar(_) | VotorEvent::SafeToSkip(_));
            let rieng: Vec<String> = sk.iter().filter(|e| la_rieng(e)).map(ten_sk_py).collect();
            if !rieng.is_empty() {
                kq.rieng.push((nhan, rieng));
            }
            let khac: Vec<String> = sk.iter().filter(|e| !la_rieng(e)).map(ten_sk_py).collect();
            for c in cc {
                match kq.moi.iter_mut().find(|m| m.0.cert_type == c.cert_type) {
                    Some(m) => m.1.push(nhan),
                    None => kq.moi.push(((*c).clone(), vec![nhan], khac.clone())),
                }
            }
        }
        for m in &kq.moi {
            self.chung_chi.push(m.0.clone());
        }
        kq
    }

    /// Slot chốt cao nhất của Pool đầu tiên đang chạy, viết như pool.py: "8 (nhanh)", "8 (cham)", "khong co".
    pub fn chot_cao_nhat(&self) -> String {
        let p = self.pool.iter().flatten().next().unwrap();
        match p.slot_chot_cao_nhat() {
            None => "khong co".to_string(),
            Some(s) => {
                let so: String = s.chars().filter(|c| c.is_ascii_digit()).collect();
                format!("{so} ({})", if s.starts_with("Fast") { "nhanh" } else { "cham" })
            }
        }
    }
}
