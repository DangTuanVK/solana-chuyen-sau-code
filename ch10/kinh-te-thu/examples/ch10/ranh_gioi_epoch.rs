//! Một Bank kiểm thử với A–E đi qua các ranh giới epoch thật (`Bank::new_from_parent` sang slot
//! đầu epoch sau → `process_new_epoch`, agave:runtime/src/bank.rs:1902): ảnh chụp cổ phần, bảng
//! rank, lịch lãnh đạo, VAT, ngân sách lạm phát, hoa hồng, sysvar EpochRewards, khối chia thưởng.
use {
    kinh_te_thu::{
        bank::Bank,
        leader_schedule_utils,
        sach::{
            CO_PHAN, Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, bank_con, doc_stake, lenh_uy_quyen, loi_vao, so, so_dau, sol,
            tao_stake_tu_mint,
            thuong::{credit_epoch, dia_chi_ngan_sach, epoch_credits, ngan_sach, tra_thuong_slot},
        },
    },
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    std::sync::Arc,
};

/// Epoch K của ví dụ (thời điểm bắt đầu cách slot 0 khoảng 5,9 năm).
pub const K: u64 = 2154;
const NS: i64 = 1_800_000_000_000_000_000;
const DON_VI: u64 = 4_000_000 * LAMPORT_MOI_SOL;

/// Địa chỉ tài khoản stake thứ hai của A (20 triệu SOL) và tài khoản stake mới ủy quyền cho E.
pub fn khoa_a2() -> Keypair {
    Keypair::new_from_array([0x61; 32])
}
pub fn khoa_moi() -> Keypair {
    Keypair::new_from_array([0x62; 32])
}

/// Cụm của ví dụ: A–E với cổ phần 30/25/20/15/10 × 4 triệu SOL; cổ phần của A nằm ở hai tài
/// khoản stake (100 triệu và 20 triệu SOL); tổng cung 600 triệu SOL; hoa hồng 750 bps; phí
/// 5.000 lamport mỗi chữ ký.
pub fn cum_vd() -> Cum {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(DON_VI);
    tc.co_phan[0] = 100_000_000 * s;
    tc.phi_moi_chu_ky = 5_000;
    let mut cum = Cum::moi(&tc);
    let a2 = cum.stake_khoi_nguyen(0, 20_000_000 * s);
    cum.genesis.accounts.insert(khoa_a2().pubkey(), a2);
    let da_co: u64 = cum.genesis.accounts.values().map(|a| a.lamports).sum();
    cum.genesis.accounts.get_mut(&cum.mint.pubkey()).unwrap().lamports += 600_000_000 * s - da_co;
    cum
}

fn ten(cum: &Cum, dc: &Pubkey) -> String {
    if *dc == khoa_a2().pubkey() {
        "stake A2".into()
    } else if *dc == khoa_moi().pubkey() {
        "stake moi (-> E)".into()
    } else {
        cum.ten(dc)
    }
}

fn in_epoch_stakes(cum: &Cum, bank: &Bank, epoch: u64) {
    match bank.epoch_stakes(epoch) {
        None => println!("  epoch_stakes[{epoch}]: khong co"),
        Some(es) => {
            let cp: Vec<String> = (0..5).map(|i| format!("{} {}", TEN[i], so(es.vote_account_stake(&cum.vote(i)) / LAMPORT_MOI_SOL))).collect();
            println!("  epoch_stakes[{epoch}]: {} tai khoan vote; co phan (SOL): {}; tong W = {} lamport", es.stakes().vote_accounts().len(), cp.join(", "), so(es.total_stake()));
        }
    }
}

fn in_thuong(cum: &Cum, bank: &Bank) {
    let mut ds: Vec<(String, String, i64, u64, Option<u16>)> = bank
        .rewards
        .read()
        .unwrap()
        .iter()
        .map(|(pk, r)| (format!("{:?}", r.reward_type), ten(cum, pk), r.lamports, r.post_balance, r.commission_bps))
        .collect();
    ds.sort();
    if ds.is_empty() {
        println!("  (khong co muc thuong nao)");
    }
    for (loai, t, l, sau, hh) in ds {
        println!("  {loai} | {t} | lamports = {} | post_balance = {} | commission_bps = {:?}", so_dau(l), so(sau), hh);
    }
}

fn in_sysvar(bank: &Bank) {
    let er = loi_vao::doc_epoch_rewards(bank).unwrap();
    println!(
        "  EpochRewards (slot {}): active = {}, distribution_starting_block_height = {}, num_partitions = {}, total_points = {}, total_rewards = {}, distributed_rewards = {}, parent_blockhash = {}",
        so(bank.slot()), er.active, so(er.distribution_starting_block_height), er.num_partitions, er.total_points, so(er.total_rewards), so(er.distributed_rewards), er.parent_blockhash
    );
}

fn uy_quyen(cum: &Cum, bank: &Bank, stake: &Pubkey, vote: &Pubkey) -> Result<(), String> {
    let tx = Transaction::new_signed_with_payer(
        &[lenh_uy_quyen(stake, vote, &cum.mint.pubkey())],
        Some(&cum.mint.pubkey()),
        &[&cum.mint],
        bank.last_blockhash(),
    );
    bank.process_transaction(&tx).map_err(|e| format!("{e:?}"))
}

pub fn chay() {
    println!("# ranh_gioi_epoch: cum A-E, epoch 432.000 slot, cong tinh nang nhu mang chinh ngay 22/12/2026");
    let s = LAMPORT_MOI_SOL;
    let n = SLOT_MOI_EPOCH;
    let cum = cum_vd();
    let (goc, _bf) = cum.bank_goc(0);
    println!("## 0. Genesis (slot 0, epoch 0)");
    println!("capitalization = {} lamport; block_height = {}", so(goc.capitalization()), goc.block_height());
    let mut cac: Vec<u64> = goc.epoch_stakes_map().keys().copied().collect();
    cac.sort();
    println!("epoch_stakes co cac epoch: {cac:?}");
    in_epoch_stakes(&cum, &goc, 0);
    in_epoch_stakes(&cum, &goc, 1);
    println!("tai khoan stake: A = {} SOL, A2 = {} SOL (cung uy quyen cho vote A); hoa hong moi tai khoan vote = 750 bps", so(doc_stake(&goc, &cum.stake(0)).delegation().unwrap().stake / s), so(doc_stake(&goc, &khoa_a2().pubkey()).delegation().unwrap().stake / s));
    println!("cong alpenglow: {}; block_revenue_sharing: {}; remove_runtime_float_ops: {}", goc.feature_set.snapshot().alpenglow, goc.feature_set.snapshot().block_revenue_sharing, goc.feature_set.snapshot().remove_runtime_float_ops);

    println!("\n## 1. Nhay toi epoch {} (slot {}) va vuot ranh gioi vao epoch K = {K} (slot {})", K - 1, so((K - 1) * n), so(K * n));
    let truoc = bank_con(&goc, cum.lanh_dao(0), (K - 1) * n);
    let dau_k = bank_con(&truoc, cum.lanh_dao(0), K * n);
    println!("block_height: slot {} -> {}, slot {} -> {}", so(truoc.slot()), truoc.block_height(), so(dau_k.slot()), dau_k.block_height());
    let mut cac: Vec<u64> = dau_k.epoch_stakes_map().keys().copied().collect();
    cac.sort();
    println!("Bank o dau epoch K: epoch_stakes co cac epoch: {cac:?}");
    in_epoch_stakes(&cum, &dau_k, K);
    in_epoch_stakes(&cum, &dau_k, K + 1);
    println!("slot_in_year_for_inflation = {} nam; ti le = {} %", format!("{:.6}", dau_k.slot_in_year_for_inflation()).replace('.', ","), format!("{:.6}", dau_k.inflation().validator(dau_k.slot_in_year_for_inflation()) * 100.0).replace('.', ","));
    let i_k = ngan_sach(&dau_k, K).unwrap();
    println!("ngan sach I cua epoch K (tai khoan {}): {} lamport = {} SOL", dia_chi_ngan_sach(), so(i_k), sol(i_k));
    println!("  = calculate_epoch_inflation_rewards(capitalization cua khoi cha + thuong da tra o ranh gioi = {} + 0, K) = {}", so(truoc.capitalization()), so(loi_vao::ngan_sach_epoch(&dau_k, truoc.capitalization(), K)));
    println!("muc thuong cua khoi dau epoch K (epoch {} khong co credit nao):", K - 1);
    in_thuong(&cum, &dau_k);
    println!("sysvar EpochRewards cua khoi dau epoch K (total_rewards la ngan sach cua epoch {}):", K - 1);
    in_sysvar(&dau_k);

    println!("\n## 2. Trong epoch K");
    // Slot K*n + 1: một tài khoản stake mới 2 triệu SOL ủy quyền cho E bằng lệnh DelegateStake thật.
    let b1 = bank_con(&dau_k, cum.lanh_dao(0), K * n + 1);
    in_sysvar(&b1);
    tao_stake_tu_mint(&cum, &b1, &khoa_moi().pubkey(), 2_000_000 * s);
    let kq = uy_quyen(&cum, &b1, &khoa_moi().pubkey(), &cum.vote(4));
    let d = doc_stake(&b1, &khoa_moi().pubkey()).delegation().unwrap();
    println!("slot {}: DelegateStake 2.000.000 SOL -> vote E: {kq:?}; activation_epoch = {}, delegation.stake = {} lamport", so(b1.slot()), d.activation_epoch, so(d.stake));
    // Bốn slot trả thưởng bỏ phiếu (lãnh đạo A).
    let kich_ban: [(&[usize], &[usize], &str); 4] = [
        (&[0, 1, 2, 3, 4], &[], "ca nam nut Notarize"),
        (&[0, 1, 2], &[3, 4], "A, B, C Notarize; D, E Skip"),
        (&[0, 1, 2], &[], "A, B, C Notarize; D, E vang"),
        (&[0, 1, 2, 3], &[], "A, B, C, D Notarize; E vang"),
    ];
    let mut bank: Arc<Bank> = b1.clone();
    for (k, (notar, skip, mo_ta)) in kich_ban.iter().enumerate() {
        bank = bank_con(&bank, cum.lanh_dao(0), K * n + 8 + k as u64);
        let so_tk = tra_thuong_slot(&cum, &bank, notar, skip, NS + k as i64 * 200_000_000).unwrap();
        println!("slot {}: chung chi thuong cua slot {} ({mo_ta}); ghi {so_tk} tai khoan vote", so(bank.slot()), so(bank.slot() - 8));
    }
    let credit: Vec<u64> = (0..5).map(|i| credit_epoch(&bank, &cum.vote(i), K)).collect();
    println!("credit (lamport) cua epoch K sau bon slot: {}", (0..5).map(|i| format!("{} {}", TEN[i], so(credit[i]))).collect::<Vec<_>>().join(", "));
    println!("tong credit = {} lamport; I / n_E x 4 slot = {} lamport", so(credit.iter().sum::<u64>()), so(i_k / n * 4));
    println!("epoch_credits cua vote A: {:?}", epoch_credits(&bank, &cum.vote(0)));

    println!("\n## 3. Ranh gioi K -> K + 1 (slot {})", so((K + 1) * n));
    let cuoi_k = bank.clone();
    let so_du_vote_truoc: Vec<u64> = (0..5).map(|i| cuoi_k.get_balance(&cum.vote(i))).collect();
    let dau = bank_con(&cuoi_k, cum.lanh_dao(1), (K + 1) * n);
    println!("capitalization: khoi cha (slot {}) = {} lamport (chua dong bang: {})", so(cuoi_k.slot()), so(cuoi_k.capitalization()), !cuoi_k.is_frozen());
    println!("capitalization: khoi dau epoch K + 1, truoc freeze = {} lamport", so(dau.capitalization()));
    let ls = loi_vao::doc_stake_history(&dau).unwrap();
    for ep in [K - 1, K] {
        match ls.get(ep) {
            Some(m) => println!("StakeHistory[{ep}]: effective = {} SOL, activating = {} SOL, deactivating = {} SOL", so(m.effective / s), so(m.activating / s), so(m.deactivating / s)),
            None => println!("StakeHistory[{ep}]: khong co muc"),
        }
    }
    let mut cac: Vec<u64> = dau.epoch_stakes_map().keys().copied().collect();
    cac.sort();
    println!("epoch_stakes co cac epoch: {cac:?} (MAX_LEADER_SCHEDULE_STAKES = 5)");
    for ep in [K, K + 1, K + 2] {
        in_epoch_stakes(&cum, &dau, ep);
    }
    println!("bang rank cua epoch K + 2 (BLSPubkeyToRankMap): rank | tai khoan vote | co phan (lamport)");
    for (r, e) in dau.epoch_stakes(K + 2).unwrap().bls_pubkey_to_rank_map().iter() {
        println!("  {r} | {} | {}", cum.ten(&e.vote_account_pubkey), so(e.stake.get().get()));
    }
    for ep in [K + 1, K + 2] {
        let lich = leader_schedule_utils::leader_schedule(ep, &dau).unwrap();
        let ten16: Vec<&str> = lich.get_slot_leaders().take(16).map(|sl| TEN[(0..5).find(|&i| cum.vote(i) == sl.vote_address).unwrap()]).collect();
        let mut dem = [0u64; 5];
        for sl in lich.get_slot_leaders() {
            dem[(0..5).find(|&i| cum.vote(i) == sl.vote_address).unwrap()] += 1;
        }
        println!("lich lanh dao epoch {ep}: 16 slot dau: {}; so slot cua A..E: {}", ten16.join(" "), dem.iter().map(|d| so(*d)).collect::<Vec<_>>().join(", "));
    }
    println!("leader_schedule(K + 3): {}", if leader_schedule_utils::leader_schedule(K + 3, &dau).is_none() { "None (chua co epoch_stakes[K + 3])" } else { "co" });

    println!("muc thuong cua khoi dau epoch K + 1 (Bank::rewards):");
    in_thuong(&cum, &dau);
    let hoa_hong: Vec<i64> = (0..5).map(|i| dau.rewards.read().unwrap().iter().filter(|(pk, r)| *pk == cum.vote(i) && format!("{:?}", r.reward_type) == "Voting").map(|(_, r)| r.lamports).sum()).collect();
    println!("nut | so du vote truoc | + hoa hong | - VAT | so du vote sau");
    for i in 0..5 {
        let sau = dau.get_balance(&cum.vote(i));
        println!("  {} | {} | {} | {} | {}", TEN[i], so(so_du_vote_truoc[i]), so(hoa_hong[i] as u64), so(so_du_vote_truoc[i] + hoa_hong[i] as u64 - sau), so(sau));
    }
    let (ep_uq, bang_uq) = loi_vao::doc_co_phan_epoch_thuong(&dau).unwrap();
    println!(
        "tai khoan [\"reward_epoch_delegated_stakes\"]: epoch = {ep_uq} (epoch duoc thuong); tong co phan uy quyen cua tung tai khoan vote (SOL): {}",
        (0..5).map(|i| format!("{} {}", TEN[i], so(bang_uq[&cum.vote(i)] / s))).collect::<Vec<_>>().join(", ")
    );
    let i_k1 = ngan_sach(&dau, K + 1).unwrap();
    println!("ngan sach: I(K) = {} lamport (con luu o muc prev), I(K + 1) = {} lamport", so(ngan_sach(&dau, K).unwrap()), so(i_k1));
    in_sysvar(&dau);

    // Dự đoán thưởng của từng tài khoản stake: floor(credit × cổ phần / tổng cổ phần của vote) rồi chia hoa hồng.
    println!("du doan thuong tai khoan stake (cong thuc cua calculate_alpenglow_points va commission_split_preserve_lamports):");
    println!("tai khoan stake | vote | credit cua vote (lamport) | co phan / tong cua vote (SOL) | thuong = floor(credit x co phan / tong) | nguoi uy quyen | tai khoan vote");
    let es_k = cuoi_k.epoch_stakes(K).unwrap();
    let ds_stake: Vec<(Pubkey, usize)> = vec![(cum.stake(0), 0), (khoa_a2().pubkey(), 0), (cum.stake(1), 1), (cum.stake(2), 2), (cum.stake(3), 3), (cum.stake(4), 4), (khoa_moi().pubkey(), 4)];
    let mut du_doan = vec![];
    let mut tong_hh = [0u64; 5];
    for (dc, v) in &ds_stake {
        let d = doc_stake(&cuoi_k, dc).delegation().unwrap();
        let hieu_luc = d.stake_v2(K, &ls, Some(0));
        let tong_v = es_k.vote_account_stake(&cum.vote(*v));
        let thuong = (credit[*v] as u128 * hieu_luc as u128 / tong_v as u128) as u64;
        let (hh, uq, _) = loi_vao::chia_hoa_hong_giu_lamport(750, thuong);
        tong_hh[*v] += hh;
        du_doan.push((*dc, uq));
        println!("  {} | {} | {} | {} / {} | {} | {} | {}", ten(&cum, dc), TEN[*v], so(credit[*v]), so(hieu_luc / s), so(tong_v / s), so(thuong), so(uq), so(hh));
    }
    println!("tong hoa hong du doan theo tai khoan vote: {}; Bank ghi: {}", tong_hh.iter().map(|x| so(*x)).collect::<Vec<_>>().join(", "), hoa_hong.iter().map(|x| so(*x as u64)).collect::<Vec<_>>().join(", "));
    assert_eq!(tong_hh.to_vec(), hoa_hong.iter().map(|x| *x as u64).collect::<Vec<_>>());

    // Lệnh stake trong lúc đang chia thưởng.
    let moi2 = Keypair::new_from_array([0x63; 32]);
    tao_stake_tu_mint(&cum, &dau, &moi2.pubkey(), 10 * s);
    println!("DelegateStake trong khoi dau epoch K + 1 (EpochRewards.active = true): {:?}", uy_quyen(&cum, &dau, &moi2.pubkey(), &cum.vote(4)));
    println!("  (Custom(16) = StakeError::EpochRewardsActive)");
    let cap_truoc = dau.capitalization();
    dau.freeze();
    println!("capitalization: khoi dau epoch K + 1 sau freeze = {} lamport (thay doi khi freeze: {})", so(dau.capitalization()), so_dau(dau.capitalization() as i64 - cap_truoc as i64));

    println!("\n## 4. Khoi chia thuong (slot {} tro di)", so((K + 1) * n + 1));
    let c1 = bank_con(&dau, cum.lanh_dao(1), (K + 1) * n + 1);
    println!("slot {}: block_height = {}", so(c1.slot()), c1.block_height());
    println!("muc thuong cua khoi (Bank::rewards):");
    in_thuong(&cum, &c1);
    println!("doi chieu voi du doan: tai khoan stake | du doan | Bank tra | delegation.stake truoc -> sau | credits_observed truoc -> sau");
    for (dc, uq) in &du_doan {
        let tra: i64 = c1.rewards.read().unwrap().iter().filter(|(pk, _)| pk == dc).map(|(_, r)| r.lamports).sum();
        let (t, sa) = (doc_stake(&dau, dc), doc_stake(&c1, dc));
        println!(
            "  {} | {} | {} | {} -> {} | {} -> {}",
            ten(&cum, dc), so(*uq), so(tra as u64),
            so(t.delegation().unwrap().stake), so(sa.delegation().unwrap().stake),
            so(t.stake().unwrap().credits_observed), so(sa.stake().unwrap().credits_observed)
        );
        assert_eq!(*uq, tra as u64);
    }
    in_sysvar(&c1);
    let moi3 = Keypair::new_from_array([0x64; 32]);
    tao_stake_tu_mint(&cum, &c1, &moi3.pubkey(), 10 * s);
    println!("DelegateStake trong khoi chia thuong cuoi cung (sysvar da het active): {:?}", uy_quyen(&cum, &c1, &moi3.pubkey(), &cum.vote(4)));
    c1.freeze();
    let c2 = bank_con(&c1, cum.lanh_dao(1), (K + 1) * n + 2);
    in_sysvar(&c2);
    println!("muc thuong cua slot {}:", so(c2.slot()));
    in_thuong(&cum, &c2);

    println!("\n## 5. Can doi cung tien qua ranh gioi K -> K + 1");
    let tong_hoa_hong: u64 = hoa_hong.iter().map(|x| *x as u64).sum();
    let tong_uq: u64 = du_doan.iter().map(|(_, u)| *u).sum();
    let vat = 5 * loi_vao::vat_moi_epoch(&dau);
    println!("capitalization cuoi epoch K (khoi cha)        = {}", so(cuoi_k.capitalization()));
    println!("+ hoa hong tra cho tai khoan vote             = {}", so(tong_hoa_hong));
    println!("+ thuong tra cho tai khoan stake              = {}", so(tong_uq));
    println!("- VAT dot (5 x {})                   = {}", so(loi_vao::vat_moi_epoch(&dau)), so(vat));
    let phi_da_dot = cuoi_k.capitalization() as i64 + tong_hoa_hong as i64 + tong_uq as i64 - vat as i64 - c1.capitalization() as i64;
    println!("capitalization sau khoi chia thuong (slot {}) = {}", so(c1.slot()), so(c1.capitalization()));
    println!("chenh lech con lai = {} lamport = phi co ban bi dot cua 2 giao dich DelegateStake (moi giao dich 5.000 lamport, dot 50%)", so_dau(phi_da_dot));
    println!("luong duc trong ca epoch K: {} lamport tren ngan sach I(K) = {} lamport ({} slot co thuong tren 432.000)", so(tong_hoa_hong + tong_uq), so(i_k), 4);
    println!("phan ngan sach khong ai kiem duoc, khong duoc duc: {} lamport", so(i_k - tong_hoa_hong - tong_uq));

    println!("\n## 6. Ranh gioi K + 1 -> K + 2: thuong da cong vao co phan");
    let dau2 = bank_con(&c2, cum.lanh_dao(2), (K + 2) * n);
    for ep in [K + 2, K + 3] {
        in_epoch_stakes(&cum, &dau2, ep);
    }
    let es3 = dau2.epoch_stakes(K + 3).unwrap();
    println!("co phan trong epoch_stakes[K + 3] (lamport): {}", (0..5).map(|i| format!("{} {}", TEN[i], so(es3.vote_account_stake(&cum.vote(i))))).collect::<Vec<_>>().join(", "));
    println!("ti le tren 100: {}", (0..5).map(|i| format!("{} {}", TEN[i], format!("{:.4}", es3.vote_account_stake(&cum.vote(i)) as f64 * 100.0 / es3.total_stake() as f64).replace('.', ","))).collect::<Vec<_>>().join(", "));
    println!("muc thuong cua khoi dau epoch K + 2 (epoch K + 1 khong co chung chi thuong nao):");
    in_thuong(&cum, &dau2);
    let _ = CO_PHAN;
}
