//! Kiểm thử của chương 10: khẳng định lại các con số chính của các ví dụ, trên mã thật của Agave
//! v4.5.0 và các crate SDK mà Agave ghim. Các module ví dụ được dùng lại qua `#[path]`.
#![allow(dead_code)]
#[path = "../examples/ch10/lich_lanh_dao.rs"]
mod lich_lanh_dao;
#[path = "../examples/ch10/phan_vung.rs"]
mod phan_vung;
#[path = "../examples/ch10/ranh_gioi_epoch.rs"]
mod ranh_gioi_epoch;
#[path = "../examples/ch10/thuong_slot.rs"]
mod thuong_slot;
#[path = "../examples/ch10/vat.rs"]
mod vat;

use {
    kinh_te_thu::{
        bank::MAX_ALPENGLOW_VOTE_ACCOUNTS,
        sach::{
            CO_PHAN, Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TuyChon, bank_con, doc_stake, lenh_uy_quyen, loi_vao, tao_stake_tu_mint,
            thuong::{credit_epoch, ngan_sach, tra_thuong_slot},
        },
    },
    solana_account::{AccountSharedData, ReadableAccount, state_traits::StateMutWincode as _},
    solana_inflation::Inflation,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_stake_history::{StakeHistory, StakeHistoryEntry},
    solana_stake_interface::{
        stake_flags::StakeFlags,
        state::{Delegation, Meta, Stake, StakeStateV2},
        warmup_cooldown_allowance::{calculate_activation_allowance, calculate_deactivation_allowance},
    },
    solana_transaction::Transaction,
    solana_vote::vote_account::VoteAccounts,
};

const S: u64 = LAMPORT_MOI_SOL;
const MOC: Option<u64> = Some(0);

fn muc(e: u64, a: u64, d: u64) -> StakeHistoryEntry {
    StakeHistoryEntry { effective: e, activating: a, deactivating: d }
}

fn voter() -> Pubkey {
    Pubkey::new_from_array([0x30; 32])
}

#[test]
fn t01_han_muc_180_va_cham_tran() {
    assert_eq!(calculate_activation_allowance(1, 1_000, &muc(10_000, 5_000, 0), MOC), 180);
    assert_eq!(calculate_activation_allowance(1, 1_000, &muc(10_000, 5_000, 0), None), 500);
    assert_eq!(calculate_activation_allowance(1, 100 * S, &muc(400_000_000 * S, 20_000_000 * S, 0), MOC), 100 * S);
    assert_eq!(calculate_deactivation_allowance(1, 1_000, &muc(10_000, 0, 5_000), MOC), 180);
    assert_eq!(calculate_activation_allowance(1, 1, &muc(1_000, 1_000_000, 0), MOC), 0);
}

#[test]
fn t02_kich_hoat_50_don_vi_nhan_22_24_4() {
    let mut ls = StakeHistory::default();
    for (ep, (e, a)) in [(1_000u64, 200u64), (1_090, 110), (1_188, 12), (1_200, 0)].iter().enumerate() {
        ls.add(ep as u64, muc(*e, *a, 0));
    }
    let uq = Delegation::new(&voter(), 50, 0);
    let hd: Vec<u64> = (0..5).map(|ep| uq.stake_v2(ep, &ls, MOC)).collect();
    assert_eq!(hd, vec![0, 22, 46, 50, 50]);
    // Mạng thu nhỏ tự kích hoạt đúng hạn mức: 90 và 98.
    assert_eq!(calculate_activation_allowance(1, 200, &muc(1_000, 200, 0), MOC), 90);
    assert_eq!(calculate_activation_allowance(2, 110, &muc(1_090, 110, 0), MOC), 98);
}

#[test]
fn t03_ngung_dan_bai_tap_1() {
    let mut ls = StakeHistory::default();
    for ep in 0..5 {
        ls.add(ep, muc(400_000_000 * S, 0, 50_000_000 * S));
    }
    let mut uq = Delegation::new(&voter(), 1_000 * S, u64::MAX);
    uq.deactivation_epoch = 0;
    let con: Vec<u64> = (0..4).map(|ep| uq.stake_v2(ep, &ls, MOC)).collect();
    assert_eq!(con, vec![1_000 * S, 280 * S, 78_400_000_000, 21_952_000_000]);
    // Tài khoản 50 đơn vị của ví dụ, ngừng ở epoch 10 với mạng (1.000, 200) → (910, 110) → (829, 29).
    let mut ls = StakeHistory::default();
    for (ep, (e, d)) in [(1_000u64, 200u64), (910, 110), (829, 29), (800, 0)].iter().enumerate() {
        ls.add(10 + ep as u64, muc(*e, 0, *d));
    }
    let mut uq = Delegation::new(&voter(), 50, u64::MAX);
    uq.deactivation_epoch = 10;
    let con: Vec<u64> = (10..14).map(|ep| uq.stake_v2(ep, &ls, MOC)).collect();
    assert_eq!(con, vec![50, 28, 8, 0]);
}

#[test]
fn t04_bo_cuc_tai_khoan_stake_200_byte() {
    assert_eq!(StakeStateV2::size_of(), 200);
    let mut d = Delegation::new(&Pubkey::new_from_array([0xa4; 32]), 0x4444_4444_4444_4444, 5);
    d.deactivation_epoch = 6;
    let tt = StakeStateV2::Stake(Meta::default(), Stake { delegation: d, credits_observed: 0x8888_8888_8888_8888 }, StakeFlags::empty());
    let tk = AccountSharedData::new_data_with_space(1, &tt, 200, &solana_sdk_ids::stake::id()).unwrap();
    let dl = tk.data();
    assert_eq!(dl.len(), 200);
    assert_eq!(&dl[..4], &[2, 0, 0, 0]);
    assert_eq!(&dl[124..156], &[0xa4; 32]);
    assert_eq!(&dl[156..164], &[0x44; 8]);
    assert_eq!(u64::from_le_bytes(dl[164..172].try_into().unwrap()), 5);
    assert_eq!(u64::from_le_bytes(dl[172..180].try_into().unwrap()), 6);
    assert_eq!(&dl[188..196], &[0x88; 8]);
    assert!(dl[196..].iter().all(|b| *b == 0));
}

#[test]
fn t05_lich_16_slot_cua_a_e() {
    let cum = Cum::moi(&TuyChon::chuong(4_000_000 * S));
    let (bank, _bf) = cum.bank_goc(0);
    let goc = bank.epoch_stakes(0).unwrap().stakes().vote_accounts().as_ref().clone();
    let chuoi = |ep: u64| lich_lanh_dao::lich(&cum, &goc, &CO_PHAN, ep, 16).iter().map(|i| ["A", "B", "C", "D", "E"][*i]).collect::<String>();
    assert_eq!(chuoi(0), "CCCCAAAAAAAADDDD");
    assert_eq!(chuoi(1), "CCCCBBBBBBBBCCCC");
    assert_eq!(chuoi(2), "AAAAEEEECCCCBBBB");
    assert_eq!(chuoi(1121), "DDDDAAAAAAAABBBB");
    // Dãy số thô của epoch 0 và cách ánh xạ.
    let (u, cs) = lich_lanh_dao::mau(0, 4);
    assert_eq!(u, vec![10393729187455219830, 2935650227004792128, 1940362735889535677, 14343251830567286440]);
    assert_eq!(cs, vec![2, 0, 0, 3]);
    assert_eq!(u.iter().map(|x| ((*x as u128 * 100) >> 64) as u64).collect::<Vec<_>>(), vec![56, 15, 10, 77]);
}

#[test]
fn t06_tan_suat_lanh_dao_epoch_1121() {
    let (u, cs) = lich_lanh_dao::mau(1121, 108_000);
    assert_eq!(u.len(), 108_000, "khong so nao bi loai");
    let mut slot = [0u64; 5];
    for i in cs {
        slot[i] += 4;
    }
    assert_eq!(slot, [129_220, 107_216, 86_764, 65_156, 43_644]);
}

#[test]
fn t07_lich_lam_phat_va_so_minh_hoa() {
    let lp = Inflation::full();
    assert_eq!(lp.foundation(1.0), 0.0);
    assert_eq!(lp.total(0.0), 0.08);
    assert!((lp.total(1.0) - 0.068).abs() < 1e-15);
    assert_eq!(format!("{:.4}", lp.total(5.0) * 100.0), "3.5496");
    assert_eq!(lp.total(11.0), 0.015);
    assert!(lp.total(10.3) > 0.015 && lp.total(10.31) == 0.015);
    let d = 432_000.0f64 / 157_784_629.968;
    assert_eq!((lp.validator(5.9) * 6e17 * d) as u64, 50_376_959_280_913);
}

#[test]
fn t08_ngan_sach_epoch_cua_bank() {
    let mut tc = TuyChon::chuong(4_000_000 * S);
    tc.tong_cung = 600_000_000 * S;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(0);
    assert_eq!(goc.inflation(), Inflation::full());
    assert_eq!((goc.ns_per_slot_at_slot(0), goc.ns_per_slot_at_slot(SLOT_MOI_EPOCH)), (400_000_000, 200_000_000));
    assert_eq!(goc.epoch_duration_in_years(1), 432_000.0 / 157_784_629.968);
    assert_eq!(goc.epoch_duration_in_years(0), 2.0 * goc.epoch_duration_in_years(1));
    let bank = bank_con(&goc, cum.lanh_dao(0), 2154 * SLOT_MOI_EPOCH);
    let t = bank.slot_in_year_for_inflation();
    assert!((t - 5.9).abs() < 0.001);
    let i = loi_vao::ngan_sach_epoch(&bank, 600_000_000 * S, 2154);
    assert_eq!(i, (Inflation::full().validator(t) * 6e17 * bank.epoch_duration_in_years(2154)) as u64);
    assert_eq!(i, 50_375_367_201_095);
}

#[test]
fn t09_loc_vat_khong_phan_xu_hoa() {
    let cum = vat::cum_chin_nut();
    let (goc, _bf) = cum.bank_goc(0);
    let that = goc.vote_accounts();
    let tk = |i: usize| that.get(&cum.vote(i)).unwrap().1.clone();
    let loc = |cp: &[(usize, u64)], toi_da: usize| {
        cp.iter().map(|&(i, st)| (cum.vote(i), (st, tk(i)))).collect::<VoteAccounts>().clone_and_filter_for_vat(toi_da, 810_016_750, false).len()
    };
    let aef = [(0usize, 30u64), (1, 25), (2, 20), (3, 15), (4, 10), (5, 20)];
    assert_eq!(loc(&aef[..5], 3), 3);
    assert_eq!(loc(&aef, 3), 2);
    assert_eq!(loc(&aef, 4), 4);
    assert_eq!(loc(&aef, 6), 6);
    // G không có khóa BLS, H thiếu số dư, K cổ phần 0.
    assert_eq!(loc(&[(0, 30), (6, 12), (7, 8), (8, 0)], 2_000), 1);
    let lon = |co_phan: &dyn Fn(u64) -> u64| {
        (1..=2_003u64)
            .map(|k| {
                let mut b = [0u8; 32];
                b[..8].copy_from_slice(&k.to_le_bytes());
                (Pubkey::new_from_array(b), (co_phan(k), tk(0)))
            })
            .collect::<VoteAccounts>()
            .clone_and_filter_for_vat(MAX_ALPENGLOW_VOTE_ACCOUNTS, 810_016_750, false)
            .len()
    };
    assert_eq!(lon(&|k| 10_000 - k), 2_000);
    assert_eq!(lon(&|k| if k >= 1_999 { 5 } else { 10_000 - k }), 1_998);
    assert_eq!(lon(&|k| if k >= 2_001 { 5 } else { 10_000 - k }), 2_000);
}

#[test]
fn t10_vat_bi_dot_o_ranh_gioi_epoch() {
    let cum = vat::cum_chin_nut();
    let (goc, _bf) = cum.bank_goc(0);
    assert_eq!(loi_vao::vat_moi_epoch(&goc), 1_600_000_000);
    let b1 = bank_con(&goc, cum.lanh_dao(0), SLOT_MOI_EPOCH);
    assert_eq!(loi_vao::vat_moi_epoch(&b1), 800_000_000);
    assert_eq!(b1.minimum_vote_account_balance_for_vat(), 810_016_750);
    let vat: Vec<i64> = b1.rewards.read().unwrap().iter().filter(|(_, r)| format!("{:?}", r.reward_type) == "VATDebit").map(|(_, r)| r.lamports).collect();
    assert_eq!(vat, vec![-800_000_000; 7]);
    for i in 0..9 {
        let giam = goc.get_balance(&cum.vote(i)) - b1.get_balance(&cum.vote(i));
        assert_eq!(giam, if i == 6 || i == 7 { 0 } else { 800_000_000 }, "nut {i}");
    }
    let es = b1.epoch_stakes(2).unwrap();
    assert_eq!(es.stakes().vote_accounts().len(), 7);
    assert_eq!(es.total_stake(), 121 * 4_000_000 * S);
    assert!(es.bls_pubkey_to_rank_map().get_rank_for_vote_pubkey(&cum.vote(7)).is_none());
    let truoc = b1.capitalization();
    b1.freeze();
    assert_eq!(truoc - b1.capitalization(), 5_600_000_000);
    assert_eq!(b1.get_balance(&solana_sdk_ids::incinerator::id()), 0);
}

#[test]
fn t11_thuong_moi_slot_cua_nut_mot_phan_tram() {
    let (x, y) = thuong_slot::minh_hoa_mot_phan_tram();
    assert_eq!(x, 583_066);
    assert_eq!(thuong_slot::cong_thuc(50_376_959_280_913, 432_000, 4_000_000 * S, 400_000_000 * S), (583_066, 583_067));
    let (vy, ly) = thuong_slot::cong_thuc(50_376_959_280_913, 432_000, 396_000_000 * S, 400_000_000 * S);
    assert_eq!(y, vy + ly + 583_067);
    assert_eq!(x * 432_000, 251_884_512_000);
}

#[test]
fn t12_thuong_moi_slot_cua_a_e() {
    let do_duoc = thuong_slot::minh_hoa_a_e();
    assert_eq!(do_duoc, vec![(17_491_999, 17_492_000), (14_576_666, 14_576_666), (11_661_333, 11_661_333), (8_745_999, 8_746_000), (5_830_666, 5_830_667)]);
}

#[test]
fn t13_chia_hoa_hong_750_bps() {
    assert_eq!(loi_vao::chia_hoa_hong_giu_lamport(750, 1_000_003), (75_001, 925_002, true));
    assert_eq!(loi_vao::chia_hoa_hong_tower(750, 1_000_003), (75_000, 925_002, true));
    assert_eq!(loi_vao::chia_hoa_hong_giu_lamport(0, 1_000_003), (0, 1_000_003, false));
    assert_eq!(loi_vao::chia_hoa_hong_giu_lamport(10_000, 1_000_003), (1_000_003, 0, false));
    assert_eq!(loi_vao::chia_hoa_hong_giu_lamport(750, 1), (1, 0, true));
}

#[test]
fn t14_credit_kiem_duoc_cua_tai_khoan_stake() {
    let chay = |co: u64| {
        let stake = Stake { delegation: Delegation::new(&voter(), 1_000 * S, u64::MAX), credits_observed: co };
        loi_vao::doi_thuong_alpenglow(stake, 750, vec![(7, 9_000_012, 5_000_000)], 7, 4_000 * S, &StakeHistory::default(), 1_000 * S + 844_600, 844_600).ket_qua
    };
    // (người ủy quyền, tài khoản vote, credits_observed mới, delegation.stake mới)
    assert_eq!(chay(0), Ok((925_002, 75_001, 9_000_012, 1_000 * S + 925_002)));
    assert_eq!(chay(7_000_000), Ok((462_502, 37_501, 9_000_012, 1_000 * S + 462_502)));
    assert!(chay(9_000_012).is_err());
    assert_eq!(chay(9_500_000), Ok((0, 0, 9_000_012, 1_000 * S)));
}

#[test]
fn t15_so_khoi_chia_thuong_va_phan_vung() {
    let kq = phan_vung::chay_mot(2_049, SLOT_MOI_EPOCH);
    assert_eq!(kq.so_phan_vung, 2);
    assert_eq!(kq.so_thuong_moi_khoi, vec![kq.du_doan_moi_khoi[0], kq.du_doan_moi_khoi[1], 0]);
    assert_eq!(kq.du_doan_moi_khoi.iter().sum::<usize>(), 2_049);
    assert!(!kq.con_hoat_dong);
    assert_eq!(phan_vung::chay_mot(2_048, SLOT_MOI_EPOCH).so_phan_vung, 1);
    // Trần 10% số slot của epoch: epoch 32 slot, 8.193 tài khoản → 3 khối thay vì 5.
    assert_eq!(phan_vung::chay_mot(8_193, 32).so_phan_vung, 3);
    assert_eq!(1_000_000u64.div_ceil(2_048), 489);
}

#[test]
fn t16_ranh_gioi_epoch_tra_thuong_tai_khoan_stake() {
    let cum = ranh_gioi_epoch::cum_vd();
    let k = ranh_gioi_epoch::K;
    let (goc, _bf) = cum.bank_goc(0);
    let truoc = bank_con(&goc, cum.lanh_dao(0), (k - 1) * SLOT_MOI_EPOCH);
    let dau_k = bank_con(&truoc, cum.lanh_dao(0), k * SLOT_MOI_EPOCH);
    let i_k = ngan_sach(&dau_k, k).unwrap();
    assert_eq!(i_k, loi_vao::ngan_sach_epoch(&dau_k, truoc.capitalization(), k));
    let b = bank_con(&dau_k, cum.lanh_dao(0), k * SLOT_MOI_EPOCH + 8);
    tra_thuong_slot(&cum, &b, &[0, 1, 2, 3, 4], &[], 1_800_000_000_000_000_000).unwrap();
    let credit: Vec<u64> = (0..5).map(|i| credit_epoch(&b, &cum.vote(i), k)).collect();
    let dau = bank_con(&b, cum.lanh_dao(1), (k + 1) * SLOT_MOI_EPOCH);
    let er = loi_vao::doc_epoch_rewards(&dau).unwrap();
    assert!(er.active);
    assert_eq!((er.num_partitions, er.total_points, er.total_rewards), (1, 0, i_k));
    // Lệnh stake bị chặn khi đang chia thưởng.
    let moi = Keypair::new_from_array([0x63; 32]);
    tao_stake_tu_mint(&cum, &dau, &moi.pubkey(), 10 * S);
    let tx = Transaction::new_signed_with_payer(&[lenh_uy_quyen(&moi.pubkey(), &cum.vote(4), &cum.mint.pubkey())], Some(&cum.mint.pubkey()), &[&cum.mint], dau.last_blockhash());
    assert_eq!(format!("{:?}", dau.process_transaction(&tx)), "Err(InstructionError(0, Custom(16)))");
    let c1 = bank_con(&dau, cum.lanh_dao(1), (k + 1) * SLOT_MOI_EPOCH + 1);
    assert!(!loi_vao::doc_epoch_rewards(&c1).unwrap().active);
    // Tài khoản stake của B (toàn bộ cổ phần của vote B): thưởng = credit, chia 750 bps.
    let (hh, uq, _) = loi_vao::chia_hoa_hong_giu_lamport(750, credit[1]);
    assert_eq!(doc_stake(&c1, &cum.stake(1)).delegation().unwrap().stake, 100_000_000 * S + uq);
    assert_eq!(doc_stake(&c1, &cum.stake(1)).stake().unwrap().credits_observed, credit[1]);
    let hoa_hong_b: i64 = dau.rewards.read().unwrap().iter().filter(|(pk, r)| *pk == cum.vote(1) && format!("{:?}", r.reward_type) == "Voting").map(|(_, r)| r.lamports).sum();
    assert_eq!(hoa_hong_b as u64, hh);
    // Hai tài khoản stake của A chia theo tỉ lệ 5 : 1.
    let a1 = (credit[0] as u128 * 100 / 120) as u64;
    assert_eq!(doc_stake(&c1, &cum.stake(0)).delegation().unwrap().stake, 100_000_000 * S + loi_vao::chia_hoa_hong_giu_lamport(750, a1).1);
}

#[test]
fn t17_phi_giao_dich_dot_50_phan_tram() {
    let cum = Cum::moi(&TuyChon::chuong(4_000_000 * S));
    let (goc, _bf) = cum.bank_goc(0);
    assert_eq!(loi_vao::chia_phi(&goc, 5_000, 0), (2_500, 2_500));
    assert_eq!(loi_vao::chia_phi(&goc, 15_000, 2_000), (9_500, 7_500));
    assert_eq!(loi_vao::chia_phi(&goc, 5_001, 0), (2_501, 2_500));
    assert_eq!(loi_vao::chia_phi(&goc, 0, 777), (777, 0));
}
