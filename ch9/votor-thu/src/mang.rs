//! Mạng mô phỏng tất định nối các `Nut`: hàng đợi FIFO chuyển phiếu và chứng chỉ giữa các nút,
//! đóng vai VotingService (gửi), bls-sigverify (nhận) và phần ghép nối của ConsensusPoolService
//! (agave:votor/src/consensus_pool_service.rs: `receive_own_votes`, `receive_consensus_msgs`,
//! `send_certs`). Mỗi thông điệp được xử lý trọn vẹn trước thông điệp kế tiếp, nên vết in ra
//! giống nhau ở mọi lần chạy. Thứ tự toàn cục là một trong các thứ tự hợp lệ của mạng thật
//! (mọi liên kết trễ như nhau, mỗi nút xử lý lần lượt); quyết định của từng nút do mã Agave đưa ra.
use {
    crate::{
        cum::{self, Cum},
        event::{CompletedBlock, VotorEvent},
        nut::{KetQuaPool, Nut},
        ten_chung_chi, ten_khoi, ten_phieu, ten_su_kien,
    },
    agave_votor_messages::{
        certificate::Certificate,
        consensus_message::{Block, VoteMessage},
    },
    std::{collections::VecDeque, sync::Arc},
};

/// Khi bật, `Mang::ghi` chỉ lưu vết vào `vet`, không in ra stdout.
static IM_LANG: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn dat_im_lang(b: bool) {
    IM_LANG.store(b, std::sync::atomic::Ordering::Relaxed);
}

enum Tin {
    /// Sự kiện cho vòng sự kiện của nút đích.
    SuKien(VotorEvent),
    /// Phiếu của nút `tu` tới Pool của nút đích.
    Phieu { tu: usize, phieu: VoteMessage },
    /// Chứng chỉ do nút `tu` phát.
    ChungChi { tu: usize, cc: Arc<Certificate> },
}

pub struct Mang {
    pub cum: Cum,
    pub nut: Vec<Nut>,
    /// Nút ngừng chạy: không nhận, không gửi.
    pub ngung: Vec<bool>,
    /// `noi[i][j]`: thông điệp của nút i tới được nút j (mặc định mọi cặp đều nối).
    pub noi: Vec<Vec<bool>>,
    hang_doi: VecDeque<(usize, Tin)>,
    pub vet: Vec<String>,
    buoc: usize,
    /// In cả các dòng "Pool nhận phiếu" (dài); mặc định chỉ in dòng có sự kiện hoặc chứng chỉ.
    pub in_moi_phieu: bool,
    /// (nút, slot đầu cửa sổ, khối cha theo `block_production_parent` lúc slot parent-ready cao nhất tăng).
    pub cha_luc_parent_ready: Vec<(usize, u64, String)>,
    /// (nút, chứng chỉ) cho mọi chứng chỉ mà Pool của nút tự dựng từ phiếu, theo thứ tự.
    pub chung_chi_tu_dung: Vec<(usize, Certificate)>,
}

impl Mang {
    pub fn moi() -> Self {
        let cum = Cum::chuong();
        let nut = (0..cum.so_nut()).map(|i| Nut::moi(&cum, i)).collect::<Vec<_>>();
        let n = nut.len();
        Self { cum, nut, ngung: vec![false; n], noi: vec![vec![true; n]; n], hang_doi: VecDeque::new(), vet: vec![], buoc: 0, in_moi_phieu: false, cha_luc_parent_ready: vec![], chung_chi_tu_dung: vec![] }
    }

    pub fn ghi(&mut self, s: String) {
        if !IM_LANG.load(std::sync::atomic::Ordering::Relaxed) {
            println!("{s}");
        }
        self.vet.push(s);
    }

    fn dong(&mut self, i: usize, s: String) {
        self.buoc += 1;
        let d = format!("{:>3} {}: {}", self.buoc, self.nut[i].ten, s);
        self.ghi(d);
    }

    /// Phần mở đầu chung: mọi nút đã có khối p (slot 7) và nhận chứng chỉ Notarize(p) do cả năm
    /// nút ký (dựng bằng một Pool phụ), từ đó Pool thật phát `ParentReady{8, p}`.
    pub fn mo_dau(&mut self) -> Certificate {
        let cc = self.chung_chi_notarize_p();
        for i in 0..self.nut.len() {
            cum::them_p(&self.nut[i].bank_forks);
        }
        for i in 0..self.nut.len() {
            if !self.ngung[i] {
                self.hang_doi.push_back((i, Tin::ChungChi { tu: usize::MAX, cc: Arc::new(cc.clone()) }));
            }
        }
        cc
    }

    /// Chứng chỉ Notarize(p) thật: năm phiếu ký BLS nạp vào một Pool phụ.
    pub fn chung_chi_notarize_p(&self) -> Certificate {
        let goc = Arc::new(self.cum.bank_goc());
        let mut phu = crate::nut::Pool::moi(&self.cum, 0, goc.clone());
        let v = agave_votor_messages::vote::Vote::new_notarization_vote(crate::khoi_p());
        let mut cc = None;
        for i in 0..self.cum.so_nut() {
            let kq = phu.phieu_ngoai(self.cum.ky(&goc, i, v));
            for c in kq.chung_chi {
                if c.cert_type.is_notarize() && cc.is_none() {
                    cc = Some((*c).clone());
                }
            }
        }
        // Chứng chỉ sinh ra ngay khi đủ 60 %; lấy bản đầu tiên (A, B, C ký).
        cc.expect("co chung chi Notarize(p)")
    }

    /// Xếp một sự kiện cục bộ cho nút `i` (khối phát lại xong, hết giờ...).
    pub fn su_kien(&mut self, i: usize, ev: VotorEvent) {
        self.hang_doi.push_back((i, Tin::SuKien(ev)));
    }

    /// Nút `i` phát lại xong khối b (hoặc b' nếu `phay`): thêm Bank và xếp sự kiện `Block`.
    pub fn khoi_toi(&mut self, i: usize, phay: bool) {
        let bank = cum::them_b(&self.nut[i].bank_forks, phay);
        self.su_kien(i, VotorEvent::Block(CompletedBlock { slot: bank.slot(), bank }));
    }

    /// Nút `i` phát lại xong một khối bất kỳ có cha ở `slot_cha`.
    pub fn khoi_bat_ky(&mut self, i: usize, slot_cha: u64, khoi: Block) {
        let bank = cum::them_khoi(&self.nut[i].bank_forks, slot_cha, khoi);
        self.su_kien(i, VotorEvent::Block(CompletedBlock { slot: bank.slot(), bank }));
    }

    /// Chia mạng thành hai nhóm không liên lạc được với nhau.
    pub fn chia(&mut self, nhom: &[usize]) {
        for i in 0..self.nut.len() {
            for j in 0..self.nut.len() {
                self.noi[i][j] = nhom.contains(&i) == nhom.contains(&j);
            }
        }
    }

    /// Xử lý hàng đợi tới khi rỗng.
    pub fn chay(&mut self) {
        while let Some((i, tin)) = self.hang_doi.pop_front() {
            if self.ngung[i] {
                continue;
            }
            match tin {
                Tin::SuKien(ev) => self.xu_ly_su_kien(i, ev),
                Tin::Phieu { tu, phieu } => {
                    let ten = format!("Pool nhan {} cua {}", ten_phieu(&phieu.vote), self.nut[tu].ten);
                    let kq = self.nut[i].pool.phieu_ngoai(phieu);
                    self.chung_chi_tu_dung.extend(kq.chung_chi.iter().map(|c| (i, (**c).clone())));
                    self.sau_pool(i, ten, kq);
                }
                Tin::ChungChi { tu, cc } => {
                    let nguon = if tu == usize::MAX { "mo dau".to_string() } else { self.nut[tu].ten.clone() };
                    let ten = format!("Pool nhan chung chi {} tu {}", crate::ten_loai_chung_chi(&cc.cert_type), nguon);
                    let kq = self.nut[i].pool.chung_chi(vec![(*cc).clone()]);
                    self.sau_pool(i, ten, kq);
                }
            }
        }
    }

    fn xu_ly_su_kien(&mut self, i: usize, ev: VotorEvent) {
        let ten = match &ev {
            VotorEvent::Block(b) => {
                let k = Block { slot: b.slot, block_id: b.bank.block_id().unwrap() };
                format!("Block({})", ten_khoi(&k))
            }
            e => ten_su_kien(e),
        };
        let kq = self.nut[i].su_kien(ev);
        let phieu: Vec<String> = kq.phieu.iter().map(|p| ten_phieu(&p.vote)).collect();
        // Phiếu làm mới lấy từ HashMap theo slot (`VoteHistory::votes_cast_since`): thứ tự thật
        // đổi giữa các lần chạy, nên sắp theo slot trước khi in.
        let mut lm: Vec<&VoteMessage> = kq.lam_moi.iter().collect();
        lm.sort_by_key(|p| p.vote.slot());
        let lam_moi: Vec<String> = lm.iter().map(|p| ten_phieu(&p.vote)).collect();
        let mut d = format!("su kien {ten} -> phieu [{}]", phieu.join(", "));
        if !lam_moi.is_empty() {
            d += &format!(", lam moi (sap theo slot) [{}]", lam_moi.join(", "));
        }
        self.dong(i, d);
        // Phiếu của chính nút vào Pool của nút trước (kênh own_votes được ưu tiên trong
        // `receive_msgs`, select_biased!), sau đó ra mạng.
        for p in kq.cua_minh {
            let ten = format!("Pool nhan {} cua chinh minh", ten_phieu(&p.vote));
            let r = self.nut[i].pool.phieu_cua_minh(p);
            self.chung_chi_tu_dung.extend(r.chung_chi.iter().map(|c| (i, (**c).clone())));
            self.sau_pool(i, ten, r);
        }
        for p in kq.phieu {
            for j in 0..self.nut.len() {
                if j != i && !self.ngung[j] && self.noi[i][j] {
                    self.hang_doi.push_back((j, Tin::Phieu { tu: i, phieu: p.clone() }));
                }
            }
        }
    }

    fn sau_pool(&mut self, i: usize, ten: String, kq: KetQuaPool) {
        let KetQuaPool { su_kien, chung_chi, chot_moi } = kq;
        if self.in_moi_phieu || !su_kien.is_empty() || !chung_chi.is_empty() {
            let sk: Vec<String> = su_kien.iter().map(ten_su_kien).collect();
            let cc: Vec<String> = chung_chi.iter().map(|c| ten_chung_chi(c)).collect();
            let mut d = ten;
            if !cc.is_empty() {
                d += &format!(" => chung chi moi: {}", cc.join("; "));
            }
            if !sk.is_empty() {
                d += &format!(" => su kien: {}", sk.join(", "));
            }
            if let Some(s) = chot_moi {
                d += &format!(" => slot chot cao nhat moi: {s}");
            }
            // Như `add_produce_block_event` (consensus_pool_service.rs:388–470): khi slot
            // parent-ready cao nhất tăng, lãnh đạo của cửa sổ đó lấy khối cha từ
            // `block_production_parent` tại đúng thời điểm này.
            let moi = su_kien.iter().filter_map(|e| match e { VotorEvent::ParentReady { slot, .. } => Some(*slot), _ => None }).max();
            if let Some(s) = moi
                && s > self.nut[i].pr_cao_nhat
            {
                self.nut[i].pr_cao_nhat = s;
                let cha = self.nut[i].pool.cha_de_dan_khoi(s);
                d += &format!(" [neu {} dan cua so {s}: ProduceWindow voi {cha}]", self.nut[i].ten);
                self.cha_luc_parent_ready.push((i, s, cha));
            }
            self.dong(i, d);
        }
        let cho = self.nut[i].pool.cho_safe_to_notar();
        if !cho.is_empty() {
            let t: Vec<String> = cho.iter().map(ten_khoi).collect();
            self.dong(i, format!("pending_safe_to_notar (cho khoi cha co chung chi): [{}]", t.join(", ")));
        }
        // Chứng chỉ mới (tự dựng hoặc vừa nhận) được phát cho các nút khác một lần.
        for c in chung_chi {
            for j in 0..self.nut.len() {
                if j != i && !self.ngung[j] && self.noi[i][j] {
                    self.hang_doi.push_back((j, Tin::ChungChi { tu: i, cc: c.clone() }));
                }
            }
        }
        for e in su_kien {
            self.hang_doi.push_back((i, Tin::SuKien(e)));
        }
    }
}
