//! Thưởng bỏ phiếu mỗi slot (`calc_vote_rewards_update_vote_states` và `calculate_reward`,
//! agave:runtime/src/block_component_processor/vote_reward.rs:428, 484), chia hoa hồng
//! (`commission_split_preserve_lamports`, inflation_rewards/mod.rs:399) và `calc_earned_credits`
//! (inflation_rewards/points.rs:146).
use {
    kinh_te_thu::sach::{
        CO_PHAN, Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, bank_con, loi_vao, so, sol,
        thuong::{self, credit_epoch, dat_ngan_sach, epoch_credits, ngan_sach, tra_thuong_slot},
    },
    solana_pubkey::Pubkey,
    solana_stake_history::StakeHistory,
    solana_stake_interface::state::{Delegation, Stake},
};

/// Epoch của các ví dụ trên Bank: thời điểm bắt đầu cách slot 0 khoảng 5,9 năm.
pub const EPOCH_VD: u64 = 2154;
const NS: i64 = 1_800_000_000_000_000_000;

/// Công thức của `calculate_reward`: (phần người bỏ phiếu, phần lãnh đạo).
pub fn cong_thuc(i: u64, n_e: u64, co_phan: u64, tong: u64) -> (u64, u64) {
    let r = (i as u128 * co_phan as u128 / (n_e as u128 * tong as u128)) as u64;
    (r / 2, r - r / 2)
}

/// Cụm A–E (cổ phần 30/25/20/15/10 × 4 triệu SOL, tổng cung 600 triệu SOL) và Bank ở slot đầu
/// của epoch `EPOCH_VD`, sau hai ranh giới epoch liên tiếp (2153 và 2154).
pub fn cum_o_epoch_vd() -> (Cum, std::sync::Arc<kinh_te_thu::bank::Bank>, std::sync::Arc<std::sync::RwLock<kinh_te_thu::bank_forks::BankForks>>) {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(4_000_000 * s);
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, bf) = cum.bank_goc(0);
    let truoc = bank_con(&goc, cum.lanh_dao(0), (EPOCH_VD - 1) * SLOT_MOI_EPOCH);
    let dau = bank_con(&truoc, cum.lanh_dao(0), EPOCH_VD * SLOT_MOI_EPOCH);
    (cum, dau, bf)
}

pub fn chay() {
    println!("# thuong_slot");
    so_minh_hoa();
    cum_a_e();
    hoa_hong();
    credit_kiem_duoc();
}

fn so_minh_hoa() {
    println!("## 1. So minh hoa cua chuong: I = 50.376.959.280.913 lamport, nut X giu 1% trong 400 trieu SOL co phan");
    let s = LAMPORT_MOI_SOL;
    let i_mh = 50_376_959_280_913u64;
    let mut tc = TuyChon::chuong(s);
    tc.co_phan = vec![4_000_000 * s, 396_000_000 * s];
    tc.so_du_vote = vec![100 * s; 2];
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(1);
    let dau = bank_con(&goc, cum.lanh_dao(1), SLOT_MOI_EPOCH);
    let bank = bank_con(&dau, cum.lanh_dao(1), SLOT_MOI_EPOCH + 8);
    println!("Bank o slot {} (epoch {}), lanh dao la nut Y; ngan sach Bank tu tinh cho epoch 1: {} lamport", so(bank.slot()), bank.epoch(), so(ngan_sach(&bank, 1).unwrap()));
    dat_ngan_sach(&bank, i_mh);
    println!("ghi de ngan sach trong tai khoan [\"vote_reward_account\"] ({}) thanh I = {}", thuong::dia_chi_ngan_sach(), so(ngan_sach(&bank, 1).unwrap()));
    let tong = bank.epoch_stakes(1).unwrap().total_stake();
    println!("tong co phan W cua epoch 1 = {} lamport; co phan cua X = {} lamport", so(tong), so(tc.co_phan[0]));
    let n = tra_thuong_slot(&cum, &bank, &[0, 1], &[], NS).unwrap();
    let (x, y) = (credit_epoch(&bank, &cum.vote(0), 1), credit_epoch(&bank, &cum.vote(1), 1));
    let (vx, lx) = cong_thuc(i_mh, SLOT_MOI_EPOCH, tc.co_phan[0], tong);
    let (vy, ly) = cong_thuc(i_mh, SLOT_MOI_EPOCH, tc.co_phan[1], tong);
    println!("chung chi thuong cua slot {} do X va Y ky Notarize; so tai khoan vote duoc ghi: {n}", so(bank.slot() - 8));
    println!("X (1%): credit tang {} lamport; cong thuc: floor(I x co phan / (432.000 x W)) = {} -> nguoi bo phieu {}, lanh dao {}", so(x), so(vx + lx), so(vx), so(lx));
    println!("Y (99%, lanh dao): credit tang {} lamport = phan bo phieu cua Y {} + phan lanh dao tu X {} + phan lanh dao tu Y {}", so(y), so(vy), so(lx), so(ly));
    assert_eq!((x, y), (vx, vy + lx + ly));
    println!("X bo phieu du 432.000 slot: {} x 432.000 = {} lamport = {} SOL", so(vx), so(vx * SLOT_MOI_EPOCH), sol(vx * SLOT_MOI_EPOCH));
    println!("tong hai phan cua X trong mot epoch: {} lamport; I x 1% = {} lamport", so((vx + lx) * SLOT_MOI_EPOCH), so(i_mh / 100));
}

fn cum_a_e() {
    println!("\n## 2. Cum A-E (30/25/20/15/10 x 4 trieu SOL), epoch {EPOCH_VD}");
    let (cum, dau, _bf) = cum_o_epoch_vd();
    let e = dau.epoch();
    let i = ngan_sach(&dau, e).unwrap();
    let tong = dau.epoch_stakes(e).unwrap().total_stake();
    println!("slot dau epoch = {}; I cua epoch (tai khoan vote_reward_account) = {} lamport = {} SOL", so(dau.slot()), so(i), sol(i));
    println!("capitalization cua khoi cha (cuoi epoch {}) = {} lamport", e - 1, so(dau.parent().unwrap().capitalization()));
    println!("W = {} lamport; n_E = {}", so(tong), so(SLOT_MOI_EPOCH));
    println!("thuong moi slot theo calculate_reward (cong thuc): nut | co phan (lamport) | floor(I x co phan / (n_E x W)) | nguoi bo phieu | lanh dao");
    let cp: Vec<u64> = CO_PHAN.iter().map(|c| c * 4_000_000 * LAMPORT_MOI_SOL).collect();
    let ct: Vec<(u64, u64)> = cp.iter().map(|c| cong_thuc(i, SLOT_MOI_EPOCH, *c, tong)).collect();
    for k in 0..5 {
        println!("{} | {} | {} | {} | {}", TEN[k], so(cp[k]), so(ct[k].0 + ct[k].1), so(ct[k].0), so(ct[k].1));
    }
    println!("tong ca nam nut moi slot = {} lamport; I / n_E = {} lamport", so(ct.iter().map(|c| c.0 + c.1).sum::<u64>()), so(i / SLOT_MOI_EPOCH));

    // Bốn slot của một cửa sổ lãnh đạo, mỗi slot trả thưởng cho slot trước đó 8 slot.
    let kich_ban: [(usize, &[usize], &[usize], &str); 4] = [
        (0, &[0, 1, 2, 3, 4], &[], "ca nam nut ky Notarize"),
        (0, &[0, 1, 2], &[3, 4], "A, B, C ky Notarize; D, E ky Skip"),
        (0, &[0, 1, 2], &[], "A, B, C ky Notarize; D, E vang"),
        (4, &[1, 2, 3], &[], "lanh dao E khong co trong chung chi; B, C, D ky Notarize"),
    ];
    let mut bank = dau.clone();
    println!("\nslot cua khoi | slot duoc thuong | lanh dao | nguoi ky | credit tang cua A, B, C, D, E (lamport)");
    for (k, (ld, notar, skip, mo_ta)) in kich_ban.iter().enumerate() {
        let slot = dau.slot() + 8 + k as u64;
        bank = bank_con(&bank, cum.lanh_dao(*ld), slot);
        let truoc: Vec<u64> = (0..5).map(|j| credit_epoch(&bank, &cum.vote(j), e)).collect();
        let n = tra_thuong_slot(&cum, &bank, notar, skip, NS + k as i64 * 200_000_000).unwrap();
        let sau: Vec<u64> = (0..5).map(|j| credit_epoch(&bank, &cum.vote(j), e)).collect();
        let tang: Vec<u64> = sau.iter().zip(&truoc).map(|(a, b)| a - b).collect();
        // Đối chiếu với công thức: người có mặt nhận phần bỏ phiếu; lãnh đạo nhận tổng phần lãnh đạo.
        let co_mat: Vec<usize> = notar.iter().chain(skip.iter()).copied().collect();
        let mut du_kien = [0u64; 5];
        for j in &co_mat {
            du_kien[*j] += ct[*j].0;
            du_kien[*ld] += ct[*j].1;
        }
        assert_eq!(tang, du_kien.to_vec());
        println!(
            "{} | {} | {} | {mo_ta} | {} (ghi {n} tai khoan)",
            so(slot),
            so(slot - 8),
            TEN[*ld],
            tang.iter().map(|t| so(*t)).collect::<Vec<_>>().join("; ")
        );
    }
    println!("epoch_credits cua tai khoan vote A sau bon slot: {:?}", epoch_credits(&bank, &cum.vote(0)));
    println!("epoch_credits cua tai khoan vote E sau bon slot: {:?}", epoch_credits(&bank, &cum.vote(4)));
    println!("so du tai khoan vote A khong doi trong epoch (thuong chi la credit): {} lamport", so(bank.get_balance(&cum.vote(0))));

    // Cùng cụm, ghi đè ngân sách bằng số minh họa của chương để đối chiếu với phần tính tay.
    let i_mh = 50_376_959_280_913u64;
    let b_mh = bank_con(&bank, cum.lanh_dao(0), bank.slot() + 1);
    let truoc: Vec<u64> = (0..5).map(|j| credit_epoch(&b_mh, &cum.vote(j), e)).collect();
    dat_ngan_sach(&b_mh, i_mh);
    tra_thuong_slot(&cum, &b_mh, &[0, 1, 2, 3, 4], &[], NS + 800_000_000).unwrap();
    let tang: Vec<u64> = (0..5).map(|j| credit_epoch(&b_mh, &cum.vote(j), e) - truoc[j]).collect();
    println!("\ncung cum, ghi de I = {} (so minh hoa cua chuong), ca nam nut ky, lanh dao A:", so(i_mh));
    println!("nut | floor(I x co phan / (n_E x W)) | nguoi bo phieu | lanh dao | credit tang trong Bank");
    let ct_mh: Vec<(u64, u64)> = cp.iter().map(|c| cong_thuc(i_mh, SLOT_MOI_EPOCH, *c, tong)).collect();
    let tong_ld: u64 = ct_mh.iter().map(|c| c.1).sum();
    for k in 0..5 {
        println!("{} | {} | {} | {} | {}", TEN[k], so(ct_mh[k].0 + ct_mh[k].1), so(ct_mh[k].0), so(ct_mh[k].1), so(tang[k]));
        assert_eq!(tang[k], ct_mh[k].0 + if k == 0 { tong_ld } else { 0 });
    }
    println!("tong phan nguoi bo phieu = {}; tong phan lanh dao = {}; tong = {}; I / n_E = {}", so(ct_mh.iter().map(|c| c.0).sum::<u64>()), so(tong_ld), so(ct_mh.iter().map(|c| c.0 + c.1).sum::<u64>()), so(i_mh / SLOT_MOI_EPOCH));
    let bank = b_mh;

    println!("\ncac truong hop bi tu choi (ValidatedRewardCert::try_new):");
    let slot = bank.slot() + 1;
    let b2 = bank_con(&bank, cum.lanh_dao(0), slot);
    // Chứng chỉ cho slot không phải slot - 8.
    let (sk, nt) = thuong::chung_chi_thuong(&cum, &b2, slot - 7, &[0, 1, 2], &[]);
    let kq = kinh_te_thu::validated_reward_certificate::ValidatedRewardCert::try_new(&b2, thuong::SHRED_VERSION, &sk, &nt);
    println!("chung chi cua slot (slot khoi - 7): {}", kq.err().map(|e| e.to_string()).unwrap_or("Ok".into()));
    // Bitmap thêm một nút không ký.
    let (_, nt) = thuong::chung_chi_thuong(&cum, &b2, slot - 8, &[0, 1, 2], &[]);
    let (_, nt4) = thuong::chung_chi_thuong(&cum, &b2, slot - 8, &[0, 1, 2, 3], &[]);
    let (s8, id, ck, _) = nt.as_ref().unwrap().as_parts();
    let gia = agave_votor_messages::reward_certificate::NotarRewardCertificate::try_new(s8, *id, *ck, nt4.unwrap().into_bitmap()).unwrap();
    let kq = kinh_te_thu::validated_reward_certificate::ValidatedRewardCert::try_new(&b2, thuong::SHRED_VERSION, &None, &Some(gia));
    println!("bitmap ghi them D (khong ky): {}", kq.err().map(|e| e.to_string()).unwrap_or("Ok".into()));
    let kq = kinh_te_thu::validated_reward_certificate::ValidatedRewardCert::try_new(&b2, thuong::SHRED_VERSION + 1, &None, &nt);
    println!("shred_version khac: {}", kq.err().map(|e| e.to_string()).unwrap_or("Ok".into()));
    let kq = kinh_te_thu::validated_reward_certificate::ValidatedRewardCert::try_new(&b2, thuong::SHRED_VERSION, &None, &None);
    println!("khong co chung chi nao: {}", if matches!(kq, Ok(None)) { "Ok(None), khong ai duoc thuong" } else { "khac" });
}

fn hoa_hong() {
    println!("\n## 3. Chia hoa hong: (phan tai khoan vote; phan nguoi uy quyen)");
    println!("thuong (lamport) | bps | commission_split_preserve_lamports | commission_split (TowerBFT) | lamport mat o ban cu");
    for (thuong, bps) in [(1_000_003u64, 750u16), (1_000_003, 0), (1_000_003, 1), (1_000_003, 5_000), (1_000_003, 9_999), (1_000_003, 10_000), (1, 750), (13, 750), (583_066, 750)] {
        let (v, u, _) = loi_vao::chia_hoa_hong_giu_lamport(bps, thuong);
        let (v0, u0, _) = loi_vao::chia_hoa_hong_tower(bps, thuong);
        assert_eq!(v + u, thuong);
        println!("{} | {} | ({}; {}) | ({}; {}) | {}", so(thuong), so(bps), so(v), so(u), so(v0), so(u0), thuong - v0 - u0);
    }
}

fn credit_kiem_duoc() {
    println!("\n## 4. calc_earned_credits qua redeem_rewards (epoch Alpenglow): tai khoan stake 1.000 SOL trong 4.000 SOL uy quyen cho mot tai khoan vote");
    let s = LAMPORT_MOI_SOL;
    let vote = Pubkey::new_from_array([0x30; 32]);
    let ls = StakeHistory::default();
    let ep = 7u64;
    println!("muc epoch_credits cua tai khoan vote: (epoch {ep}, cuoi = 9.000.012, dau = 5.000.000); hoa hong 750 bps");
    println!("credits_observed | truong hop | credit kiem duoc | diem = credit x 1.000 / 4.000 | (nguoi uy quyen; tai khoan vote) | credits_observed moi | delegation.stake moi");
    for (co, nhan) in [(0u64, "< dau"), (5_000_000, "= dau"), (7_000_000, "giua dau va cuoi"), (9_000_012, "= cuoi"), (9_500_000, "> cuoi")] {
        let stake = Stake { delegation: Delegation::new(&vote, 1_000 * s, u64::MAX), credits_observed: co };
        let kq = loi_vao::doi_thuong_alpenglow(stake, 750, vec![(ep, 9_000_012, 5_000_000)], ep, 4_000 * s, &ls, 1_000 * s + 844_600, 844_600);
        let diem = kq.su_kien.iter().find(|x| x.starts_with("CalculatedPoints")).cloned().unwrap_or_default();
        // CalculatedPoints(epoch, cổ phần, credit kiếm được, điểm)
        let so_trong: Vec<u128> = diem.trim_start_matches("CalculatedPoints(").trim_end_matches(')').split(", ").filter_map(|x| x.parse().ok()).collect();
        let cot = |k: usize| so_trong.get(k).map(|x| so(*x)).unwrap_or("-".into());
        match kq.ket_qua {
            Ok((uq, v, co_moi, stake_moi)) => {
                println!("{} | {nhan} | {} | {} | ({}; {}) | {} | {}", so(co), cot(2), cot(3), so(uq), so(v), so(co_moi), so(stake_moi))
            }
            Err(loi) => println!("{} | {nhan} | {} | {} | {loi} | - | -", so(co), cot(2), cot(3)),
        }
        if co >= 9_000_012 {
            println!("    su kien: {:?}", kq.su_kien);
        }
    }
    println!("muc cuoi cua epoch_credits thuoc epoch khac epoch duoc thuong (tai khoan vote khong co credit trong epoch):");
    let stake = Stake { delegation: Delegation::new(&vote, 1_000 * s, u64::MAX), credits_observed: 0 };
    let kq = loi_vao::doi_thuong_alpenglow(stake, 750, vec![(ep - 1, 9_000_012, 5_000_000)], ep, 4_000 * s, &ls, 1_000 * s + 844_600, 844_600);
    println!("  ket qua: {:?}; su kien: {:?}", kq.ket_qua, kq.su_kien);
    println!("su kien cua truong hop credits_observed = 0:");
    let stake = Stake { delegation: Delegation::new(&vote, 1_000 * s, u64::MAX), credits_observed: 0 };
    let kq = loi_vao::doi_thuong_alpenglow(stake, 750, vec![(ep, 9_000_012, 5_000_000)], ep, 4_000 * s, &ls, 1_000 * s + 844_600, 844_600);
    for sk in &kq.su_kien {
        println!("  {}", sk.replace("\n", " "));
    }
}

/// Cho `doi_chieu` và kiểm thử: chạy mã thật với I minh họa trên cụm hai nút (X 1%, Y 99%), trả
/// credit tăng của X và của Y (lãnh đạo) sau một slot cả hai cùng ký.
pub fn minh_hoa_mot_phan_tram() -> (u64, u64) {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(s);
    tc.co_phan = vec![4_000_000 * s, 396_000_000 * s];
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(1);
    let dau = bank_con(&goc, cum.lanh_dao(1), SLOT_MOI_EPOCH);
    let bank = bank_con(&dau, cum.lanh_dao(1), SLOT_MOI_EPOCH + 8);
    dat_ngan_sach(&bank, 50_376_959_280_913);
    tra_thuong_slot(&cum, &bank, &[0, 1], &[], NS).unwrap();
    (credit_epoch(&bank, &cum.vote(0), 1), credit_epoch(&bank, &cum.vote(1), 1))
}

/// Cho `doi_chieu` và kiểm thử: cụm A–E với I minh họa; với mỗi nút j, một khối do nút khác dẫn
/// chỉ có j ký. Trả (phần người bỏ phiếu của j, phần lãnh đạo ứng với j) đo từ credit trong Bank.
pub fn minh_hoa_a_e() -> Vec<(u64, u64)> {
    let (cum, dau, _bf) = cum_o_epoch_vd();
    let e = dau.epoch();
    let mut bank = dau.clone();
    let mut kq = vec![];
    for j in 0..5usize {
        let ld = (j + 1) % 5;
        bank = bank_con(&bank, cum.lanh_dao(ld), dau.slot() + 8 + j as u64);
        dat_ngan_sach(&bank, 50_376_959_280_913);
        let truoc = (credit_epoch(&bank, &cum.vote(j), e), credit_epoch(&bank, &cum.vote(ld), e));
        tra_thuong_slot(&cum, &bank, &[j], &[], NS + j as i64 * 200_000_000).unwrap();
        kq.push((credit_epoch(&bank, &cum.vote(j), e) - truoc.0, credit_epoch(&bank, &cum.vote(ld), e) - truoc.1));
    }
    kq
}
