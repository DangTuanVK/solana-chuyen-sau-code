//! Đối chiếu kết quả của phần Python (code/ch10/*.py, tệp trong ket-qua/) với giá trị do mã thật
//! của Agave và các crate SDK tính lại ngay trong chương trình này. Mỗi dòng: tên, giá trị trong
//! tệp Python, giá trị của mã thật, kết luận.
use {
    super::{lich_lanh_dao, phan_vung, thuong_slot, vat},
    kinh_te_thu::{
        bank::MAX_ALPENGLOW_VOTE_ACCOUNTS,
        sach::{CO_PHAN, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, bank_con, loi_vao},
    },
    regex::Regex,
    solana_epoch_rewards_hasher::EpochRewardsHasher,
    solana_hash::Hash,
    solana_inflation::Inflation,
    solana_pubkey::Pubkey,
    solana_stake_history::{StakeHistory, StakeHistoryEntry},
    solana_stake_interface::{
        state::{Delegation, Stake},
        warmup_cooldown_allowance::calculate_activation_allowance,
    },
    solana_vote::vote_account::VoteAccounts,
    std::{fmt::Display, path::Path, str::FromStr},
};

#[derive(Default)]
struct Dem {
    dat: usize,
    tong: usize,
    thieu: Vec<String>,
}

impl Dem {
    fn so(&mut self, ten: &str, python: impl Display, agave: impl Display) {
        let (p, a) = (python.to_string(), agave.to_string());
        self.tong += 1;
        if p == a {
            self.dat += 1;
            println!("  trung | {ten} | {p}");
        } else {
            println!("  LECH  | {ten} | python = {p} | ma that = {a}");
        }
    }
    /// So một nhóm nhiều giá trị, chỉ in một dòng tóm tắt (và từng dòng lệch).
    fn nhom(&mut self, ten: &str, cap: Vec<(String, String, String)>) {
        let n = cap.len();
        let mut dat = 0;
        for (t, p, a) in cap {
            self.tong += 1;
            if p == a {
                self.dat += 1;
                dat += 1;
            } else {
                println!("  LECH  | {ten} / {t} | python = {p} | ma that = {a}");
            }
        }
        println!("  {dat}/{n} trung | {ten}");
    }
}

fn doc(thu_muc: &str, ten: &str, dem: &mut Dem) -> Option<String> {
    let d = Path::new(thu_muc).join(ten);
    match std::fs::read_to_string(&d) {
        Ok(s) => {
            println!("\n## {ten}");
            Some(s)
        }
        Err(_) => {
            println!("\n## {ten}: THIEU TEP, khong doi chieu");
            dem.thieu.push(ten.to_string());
            None
        }
    }
}

/// Số viết có dấu chấm ngăn nhóm → u64.
fn n(s: &str) -> u64 {
    s.replace('.', "").parse().unwrap_or_else(|_| panic!("khong phai so: {s}"))
}

fn tim<'a>(s: &'a str, mau: &str) -> Vec<regex::Captures<'a>> {
    Regex::new(mau).unwrap().captures_iter(s).collect()
}

fn mot(s: &str, mau: &str) -> String {
    tim(s, mau).first().map(|c| c[1].to_string()).unwrap_or_else(|| "(khong thay trong tep)".into())
}

fn muc(e: u64, a: u64, d: u64) -> StakeHistoryEntry {
    StakeHistoryEntry { effective: e, activating: a, deactivating: d }
}

pub fn chay(thu_muc: &str) {
    println!("# doi_chieu: tep ket qua cua phan Python so voi ma that (Agave v4.5.0 va cac crate SDK Agave ghim)");
    let mut dem = Dem::default();
    let moc = Some(0);
    let voter = Pubkey::new_from_array([0x30; 32]);

    if let Some(t) = doc(thu_muc, "kich_hoat.txt", &mut dem) {
        dem.so("han muc a = 1000, c = 5000, e = 10000", mot(&t, r"\(5000 x 10000\)\) = (\d+)"), calculate_activation_allowance(1, 1_000, &muc(10_000, 5_000, 0), moc));
        dem.so("toc do cu 2500 bps", mot(&t, r"toc do cu 2500 bps: (\d+)"), calculate_activation_allowance(1, 1_000, &muc(10_000, 5_000, 0), None));
        dem.so("a = 1, c = 1.000.000, e = 1000", mot(&t, r"e = 1000: han muc = (\d+)"), calculate_activation_allowance(1, 1, &muc(1_000, 1_000_000, 0), moc));
        dem.so("nhan bao hoa a = e = 2^64 - 1, c = 1", n(&mot(&t, r"2\^128 - 1, han muc = ([\d.]+)")), calculate_activation_allowance(1, u64::MAX, &muc(u64::MAX, 1, 0), moc));
        // Mục 2: lịch sử của dàn ý.
        let mut ls = StakeHistory::default();
        for (ep, (e, a)) in [(1_000u64, 200u64), (1_090, 110), (1_188, 12), (1_200, 0), (1_200, 0)].iter().enumerate() {
            ls.add(ep as u64, muc(*e, *a, 0));
        }
        let uq = Delegation::new(&voter, 50, 0);
        let m2 = t.split("## 2.").nth(1).unwrap_or("").split("## 3.").next().unwrap_or("");
        let cap = tim(m2, r"(?m)^\s+(\d)\s+(\d+)\s+(\d+)\s+[-(]")
            .iter()
            .map(|c| {
                let tt = uq.stake_activating_and_deactivating_v2(c[1].parse().unwrap(), &ls, moc);
                (format!("epoch {}", &c[1]), format!("{} {}", &c[2], &c[3]), format!("{} {}", tt.effective, tt.activating))
            })
            .collect();
        dem.nhom("muc 2: (effective, activating) cua tai khoan 50 don vi o epoch 0..4", cap);
        let nhan: Vec<String> = (1..4).map(|ep| (uq.stake_v2(ep, &ls, moc) - uq.stake_v2(ep - 1, &ls, moc)).to_string()).collect();
        dem.so("day so nhan moi epoch", mot(&t, r"day so nhan moi epoch: ([\d, ]+)"), nhan.join(", "));
        // Mục 3: lịch sử phần Python tự dựng; X = 50, Y = 150 tính bằng hàm thật trên chính lịch sử đó.
        let m3 = t.split("## 3.").nth(1).unwrap_or("").split("## 4.").next().unwrap_or("");
        let hang = tim(m3, r"(?m)^\s+(\d)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+\d+\s+\d+\s*$");
        let mut ls3 = StakeHistory::default();
        for c in &hang {
            ls3.add(c[1].parse().unwrap(), muc(c[2].parse().unwrap(), c[3].parse().unwrap(), 0));
        }
        let (x, y) = (Delegation::new(&voter, 50, 0), Delegation::new(&voter, 150, 0));
        let cap = hang
            .iter()
            .map(|c| {
                let ep: u64 = c[1].parse().unwrap();
                let (xe, ye) = (x.stake_v2(ep, &ls3, moc), y.stake_v2(ep, &ls3, moc));
                (format!("epoch {ep}"), format!("{} {} {}", &c[2], &c[4], &c[5]), format!("{} {xe} {ye}", 1_000 + xe + ye))
            })
            .collect();
        dem.nhom("muc 3: (effective cua mang, X hieu dung, Y hieu dung) voi lich su tu dung", cap);
        // Mục 4: bài tập 1.
        let s = LAMPORT_MOI_SOL;
        let mut ls4 = StakeHistory::default();
        for ep in 0..8 {
            ls4.add(ep, muc(400_000_000 * s, 0, 50_000_000 * s));
        }
        let mut uq4 = Delegation::new(&voter, 1_000 * s, u64::MAX);
        uq4.deactivation_epoch = 0;
        let cap = tim(&t, r"sau (\d) epoch: ngung them [\d.]+ lamport, con hieu luc ([\d.]+) lamport")
            .iter()
            .map(|c| (format!("sau {} epoch", &c[1]), n(&c[2]).to_string(), uq4.stake_v2(c[1].parse().unwrap(), &ls4, moc).to_string()))
            .collect();
        dem.nhom("muc 4 (bai tap 1): lamport con hieu luc", cap);
    }

    if let Some(t) = doc(thu_muc, "lam_phat.txt", &mut dem) {
        let lp = Inflation::full();
        let m1 = t.split("## 2.").next().unwrap_or("");
        let cap = tim(m1, r"(?m)^\s+t =\s+([\d.]+): ([\d.]+)%")
            .iter()
            .map(|c| (format!("t = {}", &c[1]), c[2].to_string(), format!("{:.4}", lp.total(c[1].parse().unwrap()) * 100.0)))
            .collect();
        dem.nhom("muc 1: rate(t) % (Inflation::full().total)", cap);
        dem.so("t cham 1,5%", mot(&t, r"ln\(0,85\) = ([\d.]+) nam"), format!("{:.4}", (0.015f64 / 0.08).ln() / 0.85f64.ln()));
        let ts = loi_vao::tham_so_slot();
        let cap = tim(&t, r"slot (\d+) ms: slots_per_year = ([\d.]+);")
            .iter()
            .map(|c| {
                let ms: u128 = c[1].parse().unwrap();
                let that = ts.iter().find(|p| p.0 == ms * 1_000_000).map(|p| format!("{}", p.1)).unwrap_or_default();
                (format!("{ms} ms"), c[2].to_string(), that)
            })
            .collect();
        dem.nhom("muc 2: slots_per_year theo do dai slot (slot_params.rs)", cap);
        let d = SLOT_MOI_EPOCH as f64 / ts[4].1;
        dem.so("d (200 ms)", mot(&t, r"d \(200 ms\) = ([\d.]+);"), d);
        dem.so("rate(5,9)", mot(&t, r"rate\(5,9\) = ([\d.]+) ="), lp.validator(5.9));
        dem.so("I minh hoa (lamport)", n(&mot(&t, r"(?m)^\s+I = floor\([^)]*\) = ([\d.]+) lamport")), (lp.validator(5.9) * 6e17 * d) as u64);
        dem.so("taper 0,30 cham 1,5% (cach a)", mot(&t, r"ln\(0,70\) = ([\d.]+) nam"), format!("{:.4}", (0.015f64 / 0.08).ln() / 0.70f64.ln()));
    }
    if let Some(t) = doc(thu_muc, "lam_phat.csv", &mut dem) {
        let lp = Inflation::full();
        let cap = t
            .lines()
            .skip(1)
            .filter_map(|d| {
                let c: Vec<&str> = d.split(',').collect();
                Some((format!("t = {}", c.first()?), c.get(1)?.to_string(), format!("{:.5}", lp.total(c[0].parse().ok()?) * 100.0)))
            })
            .collect();
        dem.nhom("cot rate (%) cua moi dong", cap);
    }

    if let Some(t) = doc(thu_muc, "lich_16_slot.txt", &mut dem) {
        let khoi: Vec<&str> = t.split("\nepoch ").skip(1).collect();
        for k in khoi {
            let epoch: u64 = k.split(':').next().unwrap().trim().parse().unwrap();
            let (u, chi_so) = lich_lanh_dao::mau(epoch, 4);
            let hang = tim(k, r"(?m)^\s+(\d)\s+(\d+)\s+(\d+)\s+True\s+([A-K])");
            let cap = hang
                .iter()
                .enumerate()
                .map(|(i, c)| {
                    let x = ((u[i] as u128 * 100) >> 64) as u64;
                    (format!("lan {}", &c[1]), format!("{} {} {}", &c[2], &c[3], &c[4]), format!("{} {x} {}", u[i], TEN[chi_so[i]]))
                })
                .collect();
            dem.nhom(&format!("epoch {epoch}: (u, x, lanh dao) cua 4 lan lay mau"), cap);
            let lich: String = chi_so.iter().map(|&i| TEN[i].repeat(4)).collect::<Vec<_>>().join(" ");
            dem.so(&format!("epoch {epoch}: lich 16 slot"), mot(k, r"lich 16 slot: ([A-K ]+)"), lich);
        }
        let (_, cs) = lich_lanh_dao::mau(1121, 108_000);
        let mut slot = [0u64; 5];
        for i in cs {
            slot[i] += 4;
        }
        let cap = tim(&t, r"(?m)^\s+([A-E]): ([\d.]+) slot")
            .iter()
            .map(|c| (format!("nut {}", &c[1]), n(&c[2]).to_string(), slot[TEN.iter().position(|x| *x == &c[1]).unwrap()].to_string()))
            .collect();
        dem.nhom("muc 2: so slot cua tung nut trong epoch 1121 (432.000 slot)", cap);
        let _ = CO_PHAN;
    }

    if let Some(t) = doc(thu_muc, "phan_vung.txt", &mut dem) {
        let ct = |nn: u64, moi_khoi: u64| nn.div_ceil(moi_khoi).clamp(1, SLOT_MOI_EPOCH / 10);
        let m1 = t.split("## 2.").next().unwrap_or("");
        let cap = tim(m1, r"(?m)^\s+N =\s+([\d.]+):\s+([\d.]+) khoi").iter().map(|c| (format!("N = {}", &c[1]), n(&c[2]).to_string(), ct(n(&c[1]), 2_048).to_string())).collect();
        dem.nhom("muc 1: so khoi chia (cong thuc cua get_reward_distribution_num_blocks, da kiem voi Bank that o N = 5, 2.048, 2.049, 4.097)", cap);
        let ts = loi_vao::tham_so_slot();
        let cap = tim(m1, r"slot (\d+) ms \(([\d.]+) tai khoan moi khoi\): N = 1.000.000 -> (\d+) khoi")
            .iter()
            .map(|c| {
                let ms: u128 = c[1].parse().unwrap();
                let moi_khoi = ts.iter().find(|p| p.0 == ms * 1_000_000).map(|p| p.2).unwrap_or(1);
                (format!("{ms} ms"), format!("{} {}", n(&c[2]), &c[3]), format!("{moi_khoi} {}", ct(1_000_000, moi_khoi)))
            })
            .collect();
        dem.nhom("muc 1: (tai khoan moi khoi, so khoi voi N = 1.000.000) theo do dai slot", cap);
        // Hai Bank thật với N = 2.049 và N = 8.193 (epoch 32 slot) để buộc công thức vào mã.
        let kq = phan_vung::chay_mot(2_049, SLOT_MOI_EPOCH);
        dem.so("N = 2.049 tren Bank that (num_partitions cua sysvar)", n(&mot(m1, r"N =\s+2\.049:\s+([\d.]+) khoi")), kq.so_phan_vung);
        // Mục 3: địa chỉ thật của mạng chính.
        let m3 = t.split("## 3.").nth(1).unwrap_or("");
        let bh = mot(m3, r"parent_blockhash = (\w+),");
        let p: usize = mot(m3, r"num_partitions = (\d+)").parse().unwrap_or(1);
        if let Ok(hat) = Hash::from_str(&bh) {
            let cap = tim(m3, r"(?m)^\s+(\w{32,44}): h = (\d+), phan vung (\d+)")
                .iter()
                .map(|c| {
                    let dc = Pubkey::from_str(&c[1]).unwrap();
                    let pv = EpochRewardsHasher::new(p, &hat).hash_address_to_partition(&dc);
                    (c[1].to_string(), format!("{} {}", &c[2], &c[3]), format!("{} {pv}", phan_vung::bam(&hat, &dc)))
                })
                .collect();
            dem.nhom(&format!("muc 3: (h, phan vung) cua dia chi mang chinh, p = {p}"), cap);
        }
    }

    if let Some(t) = doc(thu_muc, "thuong_slot.txt", &mut dem) {
        let (x, y) = thuong_slot::minh_hoa_mot_phan_tram();
        // Y là lãnh đạo: credit của Y = phần bỏ phiếu của Y + phần lãnh đạo ứng với Y + phần lãnh đạo ứng với X.
        let (vy, ly) = thuong_slot::cong_thuc(50_376_959_280_913, SLOT_MOI_EPOCH, 396_000_000 * LAMPORT_MOI_SOL, 400_000_000 * LAMPORT_MOI_SOL);
        let lx = y - vy - ly;
        dem.so("nut 1%: phan nguoi bo phieu (credit cua X trong Bank)", n(&mot(&t, r"floor\(reward / 2\) = ([\d.]+);")), x);
        dem.so("nut 1%: phan lanh dao (credit cua Y tru phan cua Y)", n(&mot(&t, r"reward - floor\(reward / 2\) = ([\d.]+)")), lx);
        dem.so("nut 1%: reward moi slot", n(&mot(&t, r"= ([\d.]+) lamport moi slot")), x + lx);
        dem.so("nut 1%: bo phieu du ca epoch (lamport)", n(&mot(&t, r"x 432\.000 = ([\d.]+) lamport")), x * SLOT_MOI_EPOCH);
        let do_duoc = thuong_slot::minh_hoa_a_e();
        let cap = tim(&t, r"(?m)^\s+([A-E])\s+[\d,]+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$")
            .iter()
            .map(|c| {
                let j = TEN.iter().position(|x| *x == &c[1]).unwrap();
                (format!("nut {}", &c[1]), format!("{} {} {}", n(&c[2]), n(&c[3]), n(&c[4])), format!("{} {} {}", do_duoc[j].0 + do_duoc[j].1, do_duoc[j].0, do_duoc[j].1))
            })
            .collect();
        dem.nhom("muc 2: (reward, nguoi bo phieu, phan lanh dao) cua A-E, do tu credit trong Bank that voi I minh hoa", cap);
        let (v, u, _) = loi_vao::chia_hoa_hong_giu_lamport(750, 1_000_003);
        let (v0, u0, _) = loi_vao::chia_hoa_hong_tower(750, 1_000_003);
        dem.so("hoa hong 750 bps tren 1.000.003, ban giu lamport", mot(&t, r"ban giu lamport \(voter, staker\) = \(([\d.; ]+)\)"), format!("{}; {}", kinh_te_thu::sach::so(v), kinh_te_thu::sach::so(u)));
        dem.so("hoa hong 750 bps tren 1.000.003, ban TowerBFT", mot(&t, r"ban TowerBFT = \(([\d.; ]+)\)"), format!("{}; {}", kinh_te_thu::sach::so(v0), kinh_te_thu::sach::so(u0)));
        // Mục 4: tài khoản stake 1000 SOL ủy quyền cho E (40 triệu SOL), earned của E theo tệp Python.
        let earned = n(&mot(&t, r"floor\(earned x stake / total\) = floor\(([\d.]+) x"));
        let s = LAMPORT_MOI_SOL;
        let stake = Stake { delegation: Delegation::new(&voter, 1_000 * s, u64::MAX), credits_observed: 0 };
        let kq = loi_vao::doi_thuong_alpenglow(stake, 750, vec![(7, earned, 0)], 7, 40_000_000 * s, &StakeHistory::default(), 1_000 * s + 844_600, 844_600);
        let (uq, vt, _, _) = kq.ket_qua.unwrap_or((0, 0, 0, 0));
        dem.so("muc 4: thuong tai khoan stake 1000 SOL (redeem_rewards)", n(&mot(&t, r"40\.000\.000\.000\.000\.000\) = ([\d.]+) lamport")), uq + vt);
        dem.so("muc 4: phan nguoi uy quyen", n(&mot(&t, r"staker = floor\([^)]*\) = ([\d.]+);")), uq);
        dem.so("muc 4: phan tai khoan vote", n(&mot(&t, r"voter = ([\d.]+);")), vt);
        println!("  khong doi chieu | muc 5 (epoch_credits qua epoch chuyen doi): increment_credits la ham rieng cua vote_reward.rs, vi du nay khong dung Bank o epoch chuyen doi");
    }

    if let Some(t) = doc(thu_muc, "vat.txt", &mut dem) {
        let cum = vat::cum_chin_nut();
        let (goc, _bf) = cum.bank_goc(0);
        let b1 = bank_con(&goc, cum.lanh_dao(0), SLOT_MOI_EPOCH);
        dem.so("so du toi thieu cua tai khoan vote (Bank o epoch 1)", n(&mot(&t, r"800\.000\.000 = ([\d.]+) lamport")), b1.minimum_vote_account_balance_for_vat());
        let that = goc.vote_accounts();
        let toi_thieu = b1.minimum_vote_account_balance_for_vat();
        let loc = |cp: &[(usize, u64)], toi_da: usize| -> Vec<usize> {
            let va: VoteAccounts = cp.iter().map(|&(i, st)| (cum.vote(i), (st, that.get(&cum.vote(i)).unwrap().1.clone()))).collect();
            let kq = va.clone_and_filter_for_vat(toi_da, toi_thieu, false);
            let mut ds: Vec<usize> = kq.iter().map(|(pk, _)| (0..9).find(|&i| cum.vote(i) == *pk).unwrap()).collect();
            ds.sort();
            ds
        };
        let ten = |ds: &[usize]| ds.iter().map(|&i| TEN[i]).collect::<Vec<_>>().join(", ");
        let day_du = [(0usize, 30u64), (1, 25), (2, 20), (3, 15), (4, 10), (5, 20), (6, 12), (7, 8), (8, 0)];
        let kq = loc(&day_du, 3);
        dem.so("vi du thu nho: A-E, F, G, H, K, giu toi da 3", mot(&t, r"-> con (\d) tai khoan \(it hon 3\)"), kq.len());
        dem.so("vi du thu nho: tai khoan con lai", mot(&t, r"co phan > 20: ([A-K=\d, ]+) ->").replace("=30", "").replace("=25", ""), ten(&kq));
        dem.so("khong co hoa: giu toi da 3 trong A-E", mot(&t, r"giu toi da 3 trong A-E -> ([A-K, ]+)"), ten(&loc(&day_du[..5], 3)));
        dem.so("khong cat: giu toi da 6 trong A-F", mot(&t, r"giu toi da 6 trong A-F -> ([A-K, ]+)"), ten(&loc(&day_du[..6], 6)));
        let lon = |co_phan: &dyn Fn(u64) -> u64, so: u64| -> usize {
            let va: VoteAccounts = (1..=so)
                .map(|k| {
                    let mut b = [0u8; 32];
                    b[..8].copy_from_slice(&k.to_le_bytes());
                    (Pubkey::new_from_array(b), (co_phan(k), that.get(&cum.vote(0)).unwrap().1.clone()))
                })
                .collect();
            va.clone_and_filter_for_vat(MAX_ALPENGLOW_VOTE_ACCOUNTS, toi_thieu, false).len()
        };
        dem.so("bai tap 3: hoa o vi tri 1999..2003", mot(&t, r"> 500: con (\d+) tai khoan"), lon(&|k| if k >= 1_999 { 500 } else { 10_000 - k }, 2_003));
        dem.so("doi chung: hoa o vi tri 2001..2003", mot(&t, r"floor_stake = 500, con (\d+) tai khoan"), lon(&|k| if k >= 2_001 { 500 } else { 10_000 - k }, 2_003));
        dem.so("2001 tai khoan cung co phan", mot(&t, r"2001 tai khoan cung co phan -> con (\d+) tai khoan"), lon(&|_| 500, 2_001));
        let ts = loi_vao::tham_so_slot();
        let cap = tim(&t, r"slot (\d+) ms: VAT = ([\d.]+) SOL")
            .iter()
            .map(|c| {
                let ms: u128 = c[1].parse().unwrap();
                let v = ts.iter().find(|p| p.0 == ms * 1_000_000).map(|p| p.3).unwrap_or(0);
                (format!("{ms} ms"), c[2].to_string(), format!("{:.1}", v as f64 / 1e9))
            })
            .collect();
        dem.nhom("muc 3: VAT (SOL moi epoch) theo do dai slot", cap);
    }

    println!("\ntong: {}/{} gia tri trung", dem.dat, dem.tong);
    if dem.thieu.is_empty() {
        println!("tep thieu: khong");
    } else {
        println!("tep thieu: {}", dem.thieu.join(", "));
    }
    println!("khong doi chieu: hang_so.txt, bai_tap.txt, giai_ma_stake.txt, kinh_te_rpc.txt, thuong_epoch_rpc.txt (so lieu mang chinh va hang so doc tu ma, khong co gia tri tuong ung trong cac vi du Rust)");
}
