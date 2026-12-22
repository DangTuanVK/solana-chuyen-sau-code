//! Kích hoạt và ngừng dần một ủy quyền: gọi thẳng crate solana-stake-interface 5.1.1 (bản Agave
//! v4.5.0 ghim) và chương trình stake BPF v5.1.0 nạp sẵn trong Bank kiểm thử.
use {
    kinh_te_thu::{
        sach::{Cum, LAMPORT_MOI_SOL, TuyChon, bank_con, lenh_stake, lenh_uy_quyen, loi_vao, so, sol, tai_khoan_stake_khoi_tao},
        stake_utils,
    },
    solana_account::{AccountSharedData, ReadableAccount, state_traits::StateMutWincode as _},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_signer::Signer,
    solana_stake_history::{StakeHistory, StakeHistoryEntry},
    solana_stake_interface::{
        stake_flags::StakeFlags,
        state::{Authorized, Delegation, Lockup, Meta, Stake, StakeStateV2},
        warmup_cooldown_allowance::{
            BASIS_POINTS_PER_UNIT, ORIGINAL_WARMUP_COOLDOWN_RATE_BPS, TOWER_WARMUP_COOLDOWN_RATE_BPS,
            calculate_activation_allowance, calculate_deactivation_allowance,
        },
    },
    solana_transaction::Transaction,
};

/// Mốc đổi tốc độ mà chương trình stake BPF truyền vào (9% từ epoch 0,
/// stake:program/src/lib.rs:19).
const MOC: Option<u64> = Some(0);

fn muc(effective: u64, activating: u64, deactivating: u64) -> StakeHistoryEntry {
    StakeHistoryEntry { effective, activating, deactivating }
}

/// Lịch sử của mạng thu nhỏ khi cả mạng đang kích hoạt `c0` trên nền `e0`: mỗi epoch mạng kích
/// hoạt đúng hạn mức của toàn bộ phần đang chờ (hàm thật, với a = c).
fn lich_su_kich_hoat(e0: u64, c0: u64, so_epoch: u64) -> StakeHistory {
    let mut ls = StakeHistory::default();
    let (mut e, mut c) = (e0, c0);
    for epoch in 0..so_epoch {
        ls.add(epoch, muc(e, c, 0));
        let d = calculate_activation_allowance(epoch + 1, c, &muc(e, c, 0), MOC);
        e += d;
        c -= d;
    }
    ls
}

pub fn chay() {
    println!("# kich_hoat: solana-stake-interface 5.1.1 (registry cua cargo, ban Agave v4.5.0 ghim)");
    println!("## 1. Hang so");
    println!("BASIS_POINTS_PER_UNIT = {}", so(BASIS_POINTS_PER_UNIT));
    println!("ORIGINAL_WARMUP_COOLDOWN_RATE_BPS = {}", so(ORIGINAL_WARMUP_COOLDOWN_RATE_BPS));
    println!("TOWER_WARMUP_COOLDOWN_RATE_BPS = {}", TOWER_WARMUP_COOLDOWN_RATE_BPS);
    println!("StakeStateV2::size_of() = {}", StakeStateV2::size_of());
    println!("solana_stake_history::MAX_ENTRIES = {}", solana_stake_history::MAX_ENTRIES);
    println!("Rent::default().minimum_balance(200) = {}", so(Rent::default().minimum_balance(200)));
    println!("stake_utils::get_minimum_delegation() [Agave] = {} lamport", so(stake_utils::get_minimum_delegation()));

    println!("\n## 2. Han muc: calculate_activation_allowance(epoch, a, {{effective e, activating c}}, moc)");
    let hm = |a: u64, c: u64, e: u64, moc: Option<u64>| calculate_activation_allowance(1, a, &muc(e, c, 0), moc);
    println!("a = 1.000, c = 5.000, e = 10.000, moc Some(0) (900 bps): {}", hm(1_000, 5_000, 10_000, MOC));
    println!("a = 1.000, c = 5.000, e = 10.000, moc None (2.500 bps): {}", hm(1_000, 5_000, 10_000, None));
    println!("a = 1.000, c = 5.000, e = 10.000, moc Some(2) o epoch 1 (chua toi moc, 2.500 bps): {}", hm(1_000, 5_000, 10_000, Some(2)));
    let s = LAMPORT_MOI_SOL;
    let tran = hm(100 * s, 20_000_000 * s, 400_000_000 * s, MOC);
    println!(
        "cham tran: a = 100 SOL, c = 20 trieu SOL, e = 400 trieu SOL: cong thuc cho {} SOL, ham tra {} SOL",
        (100u128 * 400_000_000 * 900) / (20_000_000 * 10_000),
        tran / s
    );
    println!("a = 0: {}; c = 0: {}; e = 0: {}", hm(0, 5_000, 10_000, MOC), hm(1_000, 0, 10_000, MOC), hm(1_000, 5_000, 0, MOC));
    println!("a = 1, c = 1.000.000, e = 1.000 (han muc tinh ra 0): {}", hm(1, 1_000_000, 1_000, MOC));
    println!(
        "nhan bao hoa: a = c = e = u64::MAX: ham tra {} (tu so bao hoa o 2^128 - 1; gia tri thuc cua cong thuc la {})",
        so(hm(u64::MAX, u64::MAX, u64::MAX, MOC)),
        so(u64::MAX as u128 * 900 / 10_000)
    );

    println!("\n## 3. Vi du xuyen suot: mang thu nho effective = 1.000, activating = 200; tai khoan 50 don vi kich hoat o epoch 0");
    let ls = lich_su_kich_hoat(1_000, 200, 5);
    println!("lich su cua mang (StakeHistory dung tay; moi epoch mang kich hoat dung han muc cua phan dang cho):");
    println!("epoch | effective | activating | deactivating");
    for ep in 0..5 {
        let m = ls.get(ep).unwrap();
        println!("{ep:>5} | {:>9} | {:>10} | {:>12}", so(m.effective), so(m.activating), so(m.deactivating));
    }
    let voter = Pubkey::new_from_array([0x30; 32]);
    let uq = Delegation::new(&voter, 50, 0);
    println!("Delegation::stake_activating_and_deactivating_v2(epoch, lich su, Some(0)):");
    println!("epoch | effective | activating | deactivating | nhan trong epoch");
    let mut truoc = 0;
    for ep in 0..5 {
        let tt = uq.stake_activating_and_deactivating_v2(ep, &ls, MOC);
        println!("{ep:>5} | {:>9} | {:>10} | {:>12} | {:>3}", tt.effective, tt.activating, tt.deactivating, tt.effective - truoc);
        truoc = tt.effective;
    }
    #[allow(deprecated)]
    {
        let cu: Vec<u64> = (0..5).map(|ep| uq.stake_activating_and_deactivating(ep, &ls, MOC).effective).collect();
        println!("ban f64 cu (stake_activating_and_deactivating, da ghi deprecated) cho effective: {cu:?}");
    }
    let uq25: Vec<u64> = (0..5).map(|ep| uq.stake_activating_and_deactivating_v2(ep, &ls, None).effective).collect();
    println!("cung lich su, moc None (2.500 bps moi epoch) cho effective: {uq25:?}");
    let uq_boot = Delegation::new(&voter, 50, u64::MAX);
    println!("activation_epoch = u64::MAX (khoi nguyen): effective o epoch 0 = {}", uq_boot.stake_v2(0, &ls, MOC));
    let mut uq_huy = Delegation::new(&voter, 50, 3);
    uq_huy.deactivation_epoch = 3;
    println!("activation_epoch = deactivation_epoch = 3: effective o epoch 4 = {}", uq_huy.stake_v2(4, &ls, MOC));
    println!("moi epoch tien it nhat 1 don vi: tai khoan 1 don vi, mang activating = 1.000.000:");
    let mut ls1 = StakeHistory::default();
    for ep in 0..3 {
        ls1.add(ep, muc(1_000, 1_000_000, 0));
    }
    let uq1 = Delegation::new(&voter, 1, 0);
    println!("  effective o epoch 0, 1: {}, {}", uq1.stake_v2(0, &ls1, MOC), uq1.stake_v2(1, &ls1, MOC));

    println!("\n## 4. Ngung dan (doi xung): cung tai khoan 50 don vi, ngung o epoch 10; mang effective = 1.000, deactivating = 200");
    let mut ls = lich_su_kich_hoat(1_000, 200, 5);
    let (mut e, mut c) = (1_000u64, 200u64);
    for ep in 10..15 {
        ls.add(ep, muc(e, 0, c));
        let d = calculate_deactivation_allowance(ep + 1, c, &muc(e, 0, c), MOC);
        e -= d;
        c -= d;
    }
    println!("epoch | effective | activating | deactivating (mang)");
    for ep in 10..15 {
        let m = ls.get(ep).unwrap();
        println!("{ep:>5} | {:>9} | {:>10} | {:>12}", so(m.effective), so(m.activating), so(m.deactivating));
    }
    let mut uq = Delegation::new(&voter, 50, 0);
    uq.deactivation_epoch = 10;
    println!("epoch | effective | activating | deactivating | roi trong epoch (tai khoan)");
    let mut truoc = 50;
    for ep in 9..15 {
        let tt = uq.stake_activating_and_deactivating_v2(ep, &ls, MOC);
        println!("{ep:>5} | {:>9} | {:>10} | {:>12} | {:>3}", tt.effective, tt.activating, tt.deactivating, truoc - tt.effective);
        truoc = tt.effective;
    }

    println!("\n## 5. Bai tap 1: 1.000 SOL ngung khi mang effective = 400 trieu SOL, deactivating = 50 trieu SOL (khong doi)");
    let mut ls = StakeHistory::default();
    for ep in 0..8 {
        ls.add(ep, muc(400_000_000 * s, 0, 50_000_000 * s));
    }
    let mut uq = Delegation::new(&voter, 1_000 * s, u64::MAX);
    uq.deactivation_epoch = 0;
    println!("so epoch sau khi ngung | con hieu luc (lamport) | SOL");
    for ep in 0..8 {
        let tt = uq.stake_activating_and_deactivating_v2(ep, &ls, MOC);
        println!("{ep:>22} | {:>22} | {}", so(tt.effective), sol(tt.effective));
    }

    println!("\n## 6. Bo cuc 200 byte cua StakeStateV2::Stake (tai khoan dung tay, tuan tu hoa bang wincode nhu Agave)");
    bo_cuc();

    println!("\n## 7. Chuong trinh stake BPF v5.1.0 trong Bank kiem thu: muc toi thieu uy quyen");
    chuong_trinh_stake();
}

/// Dựng một `StakeStateV2::Stake` với mỗi trường một giá trị riêng và dò vị trí từng trường
/// trong 200 byte dữ liệu của tài khoản.
fn bo_cuc() {
    let staker = Pubkey::new_from_array([0xa1; 32]);
    let withdrawer = Pubkey::new_from_array([0xa2; 32]);
    let custodian = Pubkey::new_from_array([0xa3; 32]);
    let voter = Pubkey::new_from_array([0xa4; 32]);
    #[allow(deprecated)]
    let meta = Meta {
        rent_exempt_reserve: 0x1111_1111_1111_1111,
        authorized: Authorized { staker, withdrawer },
        lockup: Lockup { unix_timestamp: 0x2222_2222_2222_2222, epoch: 0x3333_3333_3333_3333, custodian },
    };
    let mut delegation = Delegation::new(&voter, 0x4444_4444_4444_4444, 0x5555_5555_5555_5555);
    delegation.deactivation_epoch = 0x6666_6666_6666_6666;
    delegation._reserved = [0x77; 8];
    let stake = Stake { delegation, credits_observed: 0x8888_8888_8888_8888 };
    #[allow(deprecated)]
    let co = StakeFlags::MUST_FULLY_ACTIVATE_BEFORE_DEACTIVATION_IS_PERMITTED;
    let tk = AccountSharedData::new_data_with_space(
        1,
        &StakeStateV2::Stake(meta, stake, co),
        StakeStateV2::size_of(),
        &solana_sdk_ids::stake::id(),
    )
    .unwrap();
    let dl = tk.data();
    println!("do dai du lieu: {} byte; the bien the (u32 LE) = {:?}", dl.len(), &dl[..4]);
    let tim = |mau: &[u8]| dl.windows(mau.len()).position(|w| w == mau).expect("thay truong");
    println!("truong | offset | kich thuoc");
    println!("the bien the (0 Uninitialized, 1 Initialized, 2 Stake, 3 RewardsPool) | 0 | 4");
    let truong: Vec<(&str, Vec<u8>)> = vec![
        ("meta.rent_exempt_reserve", vec![0x11; 8]),
        ("meta.authorized.staker", vec![0xa1; 32]),
        ("meta.authorized.withdrawer", vec![0xa2; 32]),
        ("meta.lockup.unix_timestamp", vec![0x22; 8]),
        ("meta.lockup.epoch", vec![0x33; 8]),
        ("meta.lockup.custodian", vec![0xa3; 32]),
        ("stake.delegation.voter_pubkey", vec![0xa4; 32]),
        ("stake.delegation.stake", vec![0x44; 8]),
        ("stake.delegation.activation_epoch", vec![0x55; 8]),
        ("stake.delegation.deactivation_epoch", vec![0x66; 8]),
        ("stake.delegation._reserved (truoc la warmup_cooldown_rate f64)", vec![0x77; 8]),
        ("stake.credits_observed", vec![0x88; 8]),
    ];
    let mut cuoi = 4;
    for (ten, mau) in &truong {
        let o = tim(mau);
        assert_eq!(o, cuoi, "cac truong lien nhau");
        cuoi = o + mau.len();
        println!("{ten} | {o} | {}", mau.len());
    }
    println!("stake_flags | {cuoi} | 1 (gia tri {:#04x})", dl[cuoi]);
    println!("dem (byte 0) | {} | {}", cuoi + 1, dl.len() - cuoi - 1);
    assert!(dl[cuoi + 1..].iter().all(|b| *b == 0));
    // Biến thể Initialized: chỉ có Meta.
    #[allow(deprecated)]
    let tk1 = AccountSharedData::new_data_with_space(
        1,
        &StakeStateV2::Initialized(Meta { rent_exempt_reserve: 2_282_880, authorized: Authorized::auto(&staker), lockup: Lockup::default() }),
        StakeStateV2::size_of(),
        &solana_sdk_ids::stake::id(),
    )
    .unwrap();
    println!("bien the Initialized: the = {:?}, byte 124..200 deu bang 0: {}", &tk1.data()[..4], tk1.data()[124..].iter().all(|b| *b == 0));
}

fn chuong_trinh_stake() {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(1_000_000 * s);
    tc.tong_cung = 600_000_000 * s;
    let cum = Cum::moi(&tc);
    let (goc, _bf) = cum.bank_goc(0);
    let bank = bank_con(&goc, cum.lanh_dao(0), 1);
    let chuong_trinh = bank.get_account(&solana_sdk_ids::stake::id()).unwrap();
    println!("tai khoan chuong trinh stake: chu so huu = {}, executable = {}", chuong_trinh.owner(), chuong_trinh.executable());
    // GetMinimumDelegation (thẻ 13): giá trị trả về nằm trong return data.
    let tx = Transaction::new_signed_with_payer(
        &[lenh_stake(13, &[], vec![])],
        Some(&cum.mint.pubkey()),
        &[&cum.mint],
        bank.last_blockhash(),
    );
    let kq = bank.simulate_transaction_unchecked(&solana_runtime_transaction_tu(&tx), false);
    let tra = kq.return_data.as_ref().map(|r| u64::from_le_bytes(r.data[..8].try_into().unwrap()));
    println!("GetMinimumDelegation (mo phong giao dich): ket qua = {:?}, return data = {:?} lamport, CU = {}", kq.result, tra.map(so), kq.units_consumed);

    let du_tru = bank.get_minimum_balance_for_rent_exemption(StakeStateV2::size_of());
    println!("Bank: so du mien rent cho 200 byte = {} lamport", so(du_tru));
    // Hai tài khoản stake ở trạng thái Initialized, dựng thẳng vào Bank: 0,5 SOL và 1 SOL trên dự trữ.
    for (nhan, phan, hat) in [("0,999999999 SOL", s - 1, 0x71u8), ("1 SOL", s, 0x72u8)] {
        let khoa_stake = Keypair::new_from_array([hat; 32]);
        let tk = tai_khoan_stake_khoi_tao(du_tru + phan, du_tru, &cum.mint.pubkey());
        loi_vao::luu_tai_khoan(&bank, &khoa_stake.pubkey(), &tk);
        let tx = Transaction::new_signed_with_payer(
            &[lenh_uy_quyen(&khoa_stake.pubkey(), &cum.vote(4), &cum.mint.pubkey())],
            Some(&cum.mint.pubkey()),
            &[&cum.mint],
            bank.last_blockhash(),
        );
        let kq = bank.process_transaction(&tx);
        let sau = bank.get_account(&khoa_stake.pubkey()).unwrap();
        let tt: StakeStateV2 = wincode::deserialize(sau.data()).unwrap();
        match (&kq, tt.delegation()) {
            (Ok(()), Some(d)) => println!(
                "DelegateStake voi {nhan} tren du tru: Ok; delegation.stake = {}, activation_epoch = {}, deactivation_epoch = u64::MAX: {}",
                so(d.stake), d.activation_epoch, d.deactivation_epoch == u64::MAX
            ),
            _ => println!("DelegateStake voi {nhan} tren du tru: {kq:?}; the trang thai = {:?}", &sau.data()[..4]),
        }
    }
    println!("(ma loi Custom(12) = StakeError::InsufficientDelegation)");
}

/// Chuyển `Transaction` sang kiểu mà `Bank::simulate_transaction_unchecked` nhận.
fn solana_runtime_transaction_tu(tx: &Transaction) -> solana_runtime_transaction::runtime_transaction::RuntimeTransaction<solana_transaction::sanitized::SanitizedTransaction> {
    solana_runtime_transaction::runtime_transaction::RuntimeTransaction::from_transaction_for_tests(tx.clone())
}
