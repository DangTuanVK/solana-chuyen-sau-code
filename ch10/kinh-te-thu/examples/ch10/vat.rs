//! Vé vào cửa (VAT): `VoteAccounts::clone_and_filter_for_vat` (agave:vote/src/vote_account.rs:212)
//! và `Bank::maybe_burn_vat_from_staked_accounts` (agave:runtime/src/bank.rs:2797) khi một Bank
//! vượt ranh giới epoch.
use {
    kinh_te_thu::{
        bank::MAX_ALPENGLOW_VOTE_ACCOUNTS,
        sach::{Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, bank_con, loi_vao, so, so_dau, sol},
    },
    solana_pubkey::Pubkey,
    solana_vote::vote_account::{VoteAccount, VoteAccounts},
    solana_vote_interface::state::VoteStateV4,
};

/// Cụm chín nút: A–E (30/25/20/15/10), F cùng cổ phần với C, G không có khóa BLS, H thiếu số dư (0,5 SOL),
/// K đủ điều kiện với cổ phần nhỏ. Đơn vị cổ phần: 4 triệu SOL.
pub fn cum_chin_nut() -> Cum {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(4_000_000 * s);
    tc.co_phan = [30u64, 25, 20, 15, 10, 20, 12, 8, 1].iter().map(|c| c * 4_000_000 * s).collect();
    tc.so_du_vote = vec![100 * s; 9];
    tc.so_du_vote[7] = s / 2; // H: 0,5 SOL, dưới mức tối thiểu
    tc.khong_bls = vec![6]; // G
    tc.tong_cung = 800_000_000 * s;
    Cum::moi(&tc)
}

fn ten_cac(cum: &Cum, va: &VoteAccounts) -> String {
    let mut ds: Vec<(usize, u64)> = va
        .delegated_stakes()
        .map(|(pk, st)| ((0..cum.so_nut()).find(|&i| cum.vote(i) == *pk).unwrap(), st))
        .collect();
    ds.sort();
    if ds.is_empty() { "(rong)".into() } else { ds.iter().map(|(i, st)| format!("{}:{}", TEN[*i], so(*st))).collect::<Vec<_>>().join(" ") }
}

pub fn chay() {
    println!("# vat");
    println!("MAX_ALPENGLOW_VOTE_ACCOUNTS = {}", so(MAX_ALPENGLOW_VOTE_ACCOUNTS as u64));
    let cum = cum_chin_nut();
    let (goc, _bf) = cum.bank_goc(0);
    let that = goc.vote_accounts();
    let tk = |i: usize| -> VoteAccount { that.get(&cum.vote(i)).unwrap().1.clone() };
    let toi_thieu = goc.get_minimum_balance_for_rent_exemption(VoteStateV4::size_of()) + 800_000_000;

    println!("\n## 1. Vi du thu nho: clone_and_filter_for_vat(so toi da, so du toi thieu = {} lamport, false)", so(toi_thieu));
    println!("tai khoan vote: A, B, C, D, E, F, K co khoa BLS va 100 SOL; G khong co khoa BLS; H co 0,5 SOL");
    let thu = |nhan: &str, cp: &[(usize, u64)], toi_da: usize| {
        let va: VoteAccounts = cp.iter().map(|&(i, st)| (cum.vote(i), (st, tk(i)))).collect();
        let loc = va.clone_and_filter_for_vat(toi_da, toi_thieu, false);
        println!("{nhan}; giu toi da {toi_da} -> con {}: {}", loc.len(), ten_cac(&cum, &loc));
        loc.len()
    };
    let ae = [(0usize, 30u64), (1, 25), (2, 20), (3, 15), (4, 10)];
    let aef = [(0usize, 30u64), (1, 25), (2, 20), (3, 15), (4, 10), (5, 20)];
    thu("A-E", &ae, 5);
    thu("A-E", &ae, 3);
    thu("A-E + F (F = C = 20)", &aef, 6);
    thu("A-E + F (F = C = 20)", &aef, 5);
    thu("A-E + F (F = C = 20)", &aef, 4);
    thu("A-E + F (F = C = 20)", &aef, 3);
    thu("A-E + F (F = C = 20)", &aef, 2);
    thu("A-E + F (F = C = 20)", &aef, 1);
    thu("A-E + G (khong BLS, 12) + H (0,5 SOL, 8) + K (co phan 0)", &[(0, 30), (1, 25), (2, 20), (3, 15), (4, 10), (6, 12), (7, 8), (8, 0)], 2000);
    thu("moi tai khoan cung co phan 10", &[(0, 10), (1, 10), (2, 10), (3, 10), (4, 10)], 3);

    println!("\n## 2. Bai tap 3: 2.003 tai khoan vote du dieu kien, vi tri 1.999 den 2.003 (sap giam dan) cung co phan");
    for (nhan, co_phan) in [
        ("co phan giam dan, khong hoa", Box::new(|k: u64| 10_000 - k) as Box<dyn Fn(u64) -> u64>),
        ("vi tri 1.999-2.003 cung co phan", Box::new(|k: u64| if k >= 1_999 { 5 } else { 10_000 - k })),
        ("vi tri 2.000-2.001 cung co phan", Box::new(|k: u64| if k == 2_000 || k == 2_001 { 7_000 } else if k > 2_001 { 7_000 - k } else { 10_000 - k })),
        ("vi tri 2.001-2.003 cung co phan", Box::new(|k: u64| if k >= 2_001 { 5 } else { 10_000 - k })),
    ] {
        // 2.003 địa chỉ khác nhau dùng chung nội dung tài khoản vote của A (đủ số dư, có khóa BLS).
        let va: VoteAccounts = (1..=2_003u64)
            .map(|k| {
                let mut b = [0u8; 32];
                b[..8].copy_from_slice(&k.to_le_bytes());
                (Pubkey::new_from_array(b), (co_phan(k), tk(0)))
            })
            .collect();
        let loc = va.clone_and_filter_for_vat(MAX_ALPENGLOW_VOTE_ACCOUNTS, toi_thieu, false);
        let nho_nhat = loc.delegated_stakes().map(|(_, s)| s).min().unwrap();
        println!("{nhan}: vao {} -> con {} (co phan nho nhat con lai = {})", so(va.len() as u64), so(loc.len() as u64), so(nho_nhat));
    }

    println!("\n## 3. Bank vuot ranh gioi epoch (cong alpenglow bat), cum chin nut");
    println!("vat_to_burn_per_epoch: Bank o epoch 0 = {} lamport; ", so(loi_vao::vat_moi_epoch(&goc)));
    println!("minimum_vote_account_balance_for_vat o epoch 0 = {} lamport", so(goc.minimum_vote_account_balance_for_vat()));
    let b1 = bank_con(&goc, cum.lanh_dao(0), SLOT_MOI_EPOCH);
    println!("Bank o slot {} (epoch 1): vat_to_burn_per_epoch = {} lamport; so du toi thieu = {} lamport (mien rent {} + VAT)", so(b1.slot()), so(loi_vao::vat_moi_epoch(&b1)), so(b1.minimum_vote_account_balance_for_vat()), so(b1.get_minimum_balance_for_rent_exemption(VoteStateV4::size_of())));
    println!("VoteStateV4::size_of() = {}", so(VoteStateV4::size_of() as u64));
    println!("nut | co phan (x 4 trieu SOL) | so du vote truoc | sau | chenh lech | get_vat_health_for_next_epoch (Bank epoch 1) | trong epoch_stakes[2] | rank");
    let es2 = b1.epoch_stakes(2).unwrap();
    let cp = [30u64, 25, 20, 15, 10, 20, 12, 8, 1];
    for i in 0..9 {
        let (truoc, sau) = (goc.get_balance(&cum.vote(i)), b1.get_balance(&cum.vote(i)));
        let suc_khoe = match b1.get_vat_health_for_next_epoch(&cum.vote(i)) {
            Ok(()) => "Ok".to_string(),
            Err(e) => e.to_string(),
        };
        let co = es2.stakes().vote_accounts().get(&cum.vote(i)).is_some();
        let rank = es2.bls_pubkey_to_rank_map().get_rank_for_vote_pubkey(&cum.vote(i)).map(|r| r.to_string()).unwrap_or("-".into());
        println!("{} | {} | {} | {} | {} | {suc_khoe} | {co} | {rank}", TEN[i], cp[i], so(truoc), so(sau), so_dau(sau as i64 - truoc as i64));
    }
    println!("epoch_stakes[1] (lap o genesis voi cung bo loc; so du toi thieu luc do tinh theo VAT 1,6 SOL): {} tai khoan, tong co phan {} lamport", es(&b1, 1).0, so(es(&b1, 1).1));
    println!("epoch_stakes[2] (lap o dau epoch 1, sau khi loc): {} tai khoan, tong co phan {} lamport", es(&b1, 2).0, so(es(&b1, 2).1));
    let tong_uy_quyen: u64 = cp.iter().map(|c| c * 4_000_000 * LAMPORT_MOI_SOL).sum();
    println!("tong co phan uy quyen cua chin nut = {} lamport; phan bi loai khoi W = {} lamport", so(tong_uy_quyen), so(tong_uy_quyen - es(&b1, 2).1));
    println!("muc thuong cua khoi dau epoch (Bank::rewards), loai VATDebit:");
    let mut tong_vat = 0i64;
    let mut ds: Vec<(String, i64, u64)> = b1
        .rewards
        .read()
        .unwrap()
        .iter()
        .filter(|(_, r)| format!("{:?}", r.reward_type) == "VATDebit")
        .map(|(pk, r)| (cum.ten(pk), r.lamports, r.post_balance))
        .collect();
    ds.sort();
    for (ten, l, sau) in &ds {
        tong_vat += l;
        println!("  {ten}: lamports = {}, post_balance = {}", so_dau(*l), so(*sau));
    }
    println!("so muc VATDebit = {}; tong = {} lamport", ds.len(), so_dau(tong_vat));
    let inc = solana_sdk_ids::incinerator::id();
    println!("incinerator ({inc}): so du truoc khi dong bang = {} lamport", so(b1.get_balance(&inc)));
    let (cap_cha, cap_truoc) = (goc.capitalization(), b1.capitalization());
    b1.freeze();
    println!("capitalization: khoi cha {} | khoi dau epoch truoc freeze {} | sau freeze {}", so(cap_cha), so(cap_truoc), so(b1.capitalization()));
    let dc_uq = Pubkey::find_program_address(&[b"reward_epoch_delegated_stakes"], &agave_feature_set::alpenglow::id()).0;
    println!("  tai khoan [\"reward_epoch_delegated_stakes\"] ({dc_uq}) duoc tao o ranh gioi dau tien: {} lamport (mien rent cho kich thuoc toi da 2.000 muc), cong vao capitalization", so(b1.get_balance(&dc_uq)));
    println!("  chenh lech truoc freeze so voi khoi cha = {} lamport; sau freeze so voi truoc = {} lamport", so_dau(cap_truoc as i64 - cap_cha as i64), so_dau(b1.capitalization() as i64 - cap_truoc as i64));
    println!("incinerator sau freeze = {} lamport", so(b1.get_balance(&inc)));
    println!("2.000 trinh xac thuc x {} lamport = {} SOL moi epoch", so(loi_vao::vat_moi_epoch(&b1)), sol(2_000 * loi_vao::vat_moi_epoch(&b1)));

    println!("\n## 4. Lich lanh dao cua epoch 2 chi gom tai khoan da qua loc");
    let lich = kinh_te_thu::leader_schedule_utils::leader_schedule(2, &b1).unwrap();
    let mut dem = [0u64; 9];
    for sl in lich.get_slot_leaders() {
        dem[(0..9).find(|&i| cum.vote(i) == sl.vote_address).unwrap()] += 1;
    }
    println!("so slot lanh dao trong epoch 2 cua A..K: {}", dem.iter().map(|d| so(*d)).collect::<Vec<_>>().join("; "));
}

fn es(bank: &kinh_te_thu::bank::Bank, epoch: u64) -> (usize, u64) {
    let e = bank.epoch_stakes(epoch).unwrap();
    (e.stakes().vote_accounts().len(), e.total_stake())
}
