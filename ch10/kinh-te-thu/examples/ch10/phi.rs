//! Phí giao dịch: `Bank::calculate_reward_and_burn_fee_details` và
//! `Bank::distribute_transaction_fee_details` (agave:runtime/src/bank/fee_distribution.rs:118, 90;
//! hàm sau chạy trong `Bank::freeze`).
use {
    kinh_te_thu::sach::{Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, bank_con, loi_vao, so, so_dau},
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    std::str::FromStr,
};

/// Lệnh `Transfer` của System Program (thẻ u32 = 2, sau đó số lamport u64 LE).
fn chuyen(tu: &Pubkey, toi: &Pubkey, lamport: u64) -> Instruction {
    let mut data = 2u32.to_le_bytes().to_vec();
    data.extend_from_slice(&lamport.to_le_bytes());
    Instruction { program_id: solana_sdk_ids::system_program::id(), accounts: vec![AccountMeta::new(*tu, true), AccountMeta::new(*toi, false)], data }
}

/// Lệnh của chương trình ComputeBudget: thẻ 2 = SetComputeUnitLimit(u32), thẻ 3 = SetComputeUnitPrice(u64, micro-lamport mỗi CU).
fn ngan_sach_tinh(the: u8, gia_tri: &[u8]) -> Instruction {
    let mut data = vec![the];
    data.extend_from_slice(gia_tri);
    Instruction { program_id: Pubkey::from_str("ComputeBudget111111111111111111111111111111").unwrap(), accounts: vec![], data }
}

pub fn chay() {
    println!("# phi");
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(4_000_000 * s);
    tc.phi_moi_chu_ky = 5_000;
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(0);
    let dau = bank_con(&goc, cum.lanh_dao(0), SLOT_MOI_EPOCH);
    dau.freeze();
    let bank = bank_con(&dau, cum.lanh_dao(1), SLOT_MOI_EPOCH + 1);
    println!("## 1. calculate_reward_and_burn_fee_details(tong phi co ban, tong phi uu tien) -> (gui cho nguoi nhan; dot)");
    println!("phi co ban | phi uu tien | gui | dot");
    for (cb, ut) in [(5_000u64, 0u64), (5_000, 2_000), (10_000, 123_456), (5_001, 0), (1, 0), (0, 777), (15_000, 2_000)] {
        let (gui, dot) = loi_vao::chia_phi(&bank, cb, ut);
        println!("{} | {} | {} | {}", so(cb), so(ut), so(gui), so(dot));
    }
    println!("DEFAULT_BURN_PERCENT = {}", solana_fee_calculator::DEFAULT_BURN_PERCENT);

    println!("\n## 2. Ba giao dich that trong mot khoi (slot {}, lanh dao B, phi 5.000 lamport moi chu ky)", so(bank.slot()));
    let nhan = Pubkey::new_from_array([0x91; 32]);
    let phu = Keypair::new_from_array([0x92; 32]);
    let mint = cum.mint.pubkey();
    let bh = bank.last_blockhash();
    let gd: Vec<(&str, Transaction)> = vec![
        ("chuyen 1 SOL, 1 chu ky", Transaction::new_signed_with_payer(&[chuyen(&mint, &nhan, s)], Some(&mint), &[&cum.mint], bh)),
        (
            "chuyen 1 SOL, 1 chu ky, gioi han 1.000 CU, gia 2.000.000 micro-lamport moi CU",
            Transaction::new_signed_with_payer(
                &[ngan_sach_tinh(2, &1_000u32.to_le_bytes()), ngan_sach_tinh(3, &2_000_000u64.to_le_bytes()), chuyen(&mint, &nhan, s)],
                Some(&mint),
                &[&cum.mint],
                bh,
            ),
        ),
        (
            "chuyen 1 SOL roi chuyen 0,5 SOL tiep, 2 chu ky",
            Transaction::new_signed_with_payer(&[chuyen(&mint, &phu.pubkey(), s), chuyen(&phu.pubkey(), &nhan, s / 2)], Some(&mint), &[&cum.mint, &phu], bh),
        ),
    ];
    let mut tong_phi = 0;
    for (mo_ta, tx) in &gd {
        let truoc = bank.get_balance(&mint) + bank.get_balance(&nhan) + bank.get_balance(&phu.pubkey());
        let kq = bank.process_transaction(tx);
        let sau = bank.get_balance(&mint) + bank.get_balance(&nhan) + bank.get_balance(&phu.pubkey());
        tong_phi += truoc - sau;
        println!("{mo_ta}: {kq:?}; phi da tru = {} lamport", so(truoc - sau));
    }
    let ld = cum.nut(1);
    let (truoc_nut, truoc_vote, cap_truoc) = (bank.get_balance(&ld), bank.get_balance(&cum.vote(1)), bank.capitalization());
    println!("tong phi cua khoi = {} lamport; truoc freeze: so du nut B = {}, capitalization = {}", so(tong_phi), so(truoc_nut), so(cap_truoc));
    bank.freeze();
    println!("sau freeze: so du nut B = {} ({}), so du vote B thay doi {}, capitalization = {} ({})", so(bank.get_balance(&ld)), so_dau(bank.get_balance(&ld) as i64 - truoc_nut as i64), so_dau(bank.get_balance(&cum.vote(1)) as i64 - truoc_vote as i64), so(bank.capitalization()), so_dau(bank.capitalization() as i64 - cap_truoc as i64));
    for (pk, r) in bank.rewards.read().unwrap().iter() {
        println!("muc thuong: {:?} | {} | lamports = {} | post_balance = {}", r.reward_type, cum.ten(pk), so_dau(r.lamports), so(r.post_balance));
    }
    let (gui, dot) = loi_vao::chia_phi(&bank, 20_000, 2_000);
    println!("doi chieu: phi co ban 4 chu ky x 5.000 = 20.000, phi uu tien 1.000 CU x 2 lamport = 2.000 -> gui {}, dot {}", so(gui), so(dot));
    println!("nguoi nhan la block_revenue_collector cua tai khoan vote cua lanh dao (o day la dia chi nut {}); cong custom_commission_collector: {}, block_revenue_sharing: {}", TEN[1], bank.feature_set.snapshot().custom_commission_collector, bank.feature_set.snapshot().block_revenue_sharing);
}
