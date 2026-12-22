//! Lịch lãnh đạo: `LeaderSchedule::new` (agave:leader-schedule/src/vote_keyed.rs:29), hàm này gọi
//! `stake_weighted_slot_leaders` (leader-schedule/src/lib.rs:44); bộ lấy mẫu
//! `WeightedU64Index` (agave:random/src/weighted.rs:19) trên ChaCha20 với hạt giống là số epoch.
use {
    agave_random::weighted::WeightedU64Index,
    kinh_te_thu::{
        leader_schedule_utils,
        sach::{CO_PHAN, Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, so},
    },
    rand::RngCore,
    rand_chacha::{ChaChaRng, rand_core::SeedableRng},
    solana_leader_schedule::{LeaderSchedule, NUM_CONSECUTIVE_LEADER_SLOTS},
    solana_vote::vote_account::VoteAccountsHashMap,
    std::num::NonZeroUsize,
};

/// Bộ sinh số bọc ChaCha20, ghi lại mọi số `u64` đã cấp.
struct Ghi {
    rng: ChaChaRng,
    da_cap: Vec<u64>,
}

impl RngCore for Ghi {
    fn next_u32(&mut self) -> u32 {
        panic!("bo lay mau chi goi next_u64")
    }
    fn next_u64(&mut self) -> u64 {
        let x = self.rng.next_u64();
        self.da_cap.push(x);
        x
    }
    fn fill_bytes(&mut self, _dst: &mut [u8]) {
        panic!("bo lay mau chi goi next_u64")
    }
}

fn hat_giong(epoch: u64) -> [u8; 32] {
    let mut seed = [0u8; 32];
    seed[0..8].copy_from_slice(&epoch.to_le_bytes());
    seed
}

/// Lịch của epoch `epoch` dài `len` slot với cổ phần `trong_so` gán cho A–E.
pub fn lich(cum: &Cum, goc: &VoteAccountsHashMap, trong_so: &[u64], epoch: u64, len: usize) -> Vec<usize> {
    let mut bang = goc.clone();
    for (i, &w) in trong_so.iter().enumerate() {
        bang.get_mut(&cum.vote(i)).unwrap().0 = w;
    }
    let l = LeaderSchedule::new(&bang, epoch, len, NUM_CONSECUTIVE_LEADER_SLOTS);
    l.get_slot_leaders()
        .map(|sl| {
            let i = (0..cum.so_nut()).find(|&i| cum.vote(i) == sl.vote_address).unwrap();
            assert_eq!(sl.id, cum.nut(i), "nguoi ky khoi la node_pubkey cua tai khoan vote");
            i
        })
        .collect()
}

/// `so_mau` lần lấy mẫu của epoch `epoch` với trọng số 30/25/20/15/10: (các số u64 đã cấp, chỉ số nút).
pub fn mau(epoch: u64, so_mau: usize) -> (Vec<u64>, Vec<usize>) {
    let mut ghi = Ghi { rng: ChaChaRng::from_seed(hat_giong(epoch)), da_cap: vec![] };
    let bo = WeightedU64Index::new(CO_PHAN.to_vec()).unwrap();
    let chi_so = (0..so_mau).map(|_| bo.sample(&mut ghi)).collect();
    (ghi.da_cap, chi_so)
}

fn chuoi(l: &[usize]) -> String {
    l.iter().map(|&i| TEN[i]).collect::<Vec<_>>().join(" ")
}

pub fn chay() {
    let cum = Cum::moi(&TuyChon::chuong(4_000_000 * LAMPORT_MOI_SOL));
    let (bank, _bf) = cum.bank_goc(0);
    let goc: VoteAccountsHashMap = bank.epoch_stakes(0).unwrap().stakes().vote_accounts().as_ref().clone();
    println!("# lich_lanh_dao: LeaderSchedule::new tren A-E, co phan 30/25/20/15/10");
    println!("NUM_CONSECUTIVE_LEADER_SLOTS = {}", NUM_CONSECUTIVE_LEADER_SLOTS);
    println!("\n## 1. Epoch thu nho 16 slot (4 cua so lanh dao), trong so 30/25/20/15/10");
    for epoch in [0u64, 1, 2, 1121] {
        let l = lich(&cum, &goc, &CO_PHAN, epoch, 16);
        println!("epoch {epoch:>4}: {}", chuoi(&l));
        assert_eq!(l, lich(&cum, &goc, &CO_PHAN, epoch, 16), "cung hat giong cho cung lich");
    }
    println!("goi lai voi cung epoch cho cung lich: dung (da kiem bang assert)");

    println!("\n## 2. Day so ngau nhien tho (ChaCha20, hat giong = epoch (u64 LE) + 24 byte 0) va cach anh xa");
    println!("thu tu sau sort_stakes: co phan giam dan (hoa thi dia chi vote giam dan) = A B C D E; tong tien to = 30, 55, 75, 90; tong W = 100");
    let zone = u64::MAX - (u64::MAX - 100 + 1) % 100;
    println!("UniformU64Sampler::new_like_instance_sample(100): zone = u64::MAX - ((2^64 - 100) mod 100) = {zone}");
    for epoch in [0u64, 1, 2] {
        let mut ghi = Ghi { rng: ChaChaRng::from_seed(hat_giong(epoch)), da_cap: vec![] };
        let bo = WeightedU64Index::new(CO_PHAN.to_vec()).unwrap();
        let chi_so: Vec<usize> = (0..4).map(|_| bo.sample(&mut ghi)).collect();
        println!("epoch {epoch}: so lan goi next_u64 = {}", ghi.da_cap.len());
        println!("  lan | x (u64)              | hi = floor(x*100/2^64) | lo = x*100 mod 2^64   | lo <= zone | nut");
        for (k, x) in ghi.da_cap.iter().enumerate() {
            let tich = (*x as u128) * 100;
            let (hi, lo) = ((tich >> 64) as u64, tich as u64);
            println!("  {k:>3} | {x:>20} | {hi:>22} | {lo:>20} | {:>10} | {}", lo <= zone, TEN[chi_so[k]]);
        }
        let l = lich(&cum, &goc, &CO_PHAN, epoch, 16);
        let tu_mau: Vec<usize> = chi_so.iter().flat_map(|&i| [i; 4]).collect();
        println!("  lich dung lai tu day so: {}; trung LeaderSchedule::new: {}", chuoi(&tu_mau), tu_mau == l);
        assert_eq!(tu_mau, l);
    }
    println!("32 byte dau cua dong khoa ChaCha20 voi hat giong epoch 0 (4 so u64 LE dau):");
    let mut r = ChaChaRng::from_seed(hat_giong(0));
    let dau: Vec<String> = (0..4).map(|_| format!("{:016x}", r.next_u64())).collect();
    println!("  {}", dau.join(" "));

    println!("\n## 3. Epoch 432.000 slot (108.000 lan lay mau), trong so 30/25/20/15/10");
    println!("epoch | so slot cua A, B, C, D, E | ti le (%)");
    for epoch in [0u64, 1, 2, 1121, 1122] {
        let l = lich(&cum, &goc, &CO_PHAN, epoch, SLOT_MOI_EPOCH as usize);
        let mut dem = [0u64; 5];
        for i in &l {
            dem[*i] += 1;
        }
        let tl: Vec<String> = dem.iter().map(|d| format!("{:.3}", *d as f64 * 100.0 / l.len() as f64).replace('.', ",")).collect();
        println!("{epoch:>5} | {} | {}", dem.iter().map(|d| so(*d)).collect::<Vec<_>>().join(", "), tl.join("; "));
        assert_eq!(&l[..16], &lich(&cum, &goc, &CO_PHAN, epoch, 16)[..], "16 slot dau trung voi lich 16 slot");
    }
    println!("16 slot dau cua lich 432.000 slot trung voi lich 16 slot cung epoch: dung");

    println!("\n## 4. Lich cua Bank that (co phan tinh bang lamport: 30/25/20/15/10 x 4 trieu SOL)");
    let l_bank = leader_schedule_utils::leader_schedule(0, &bank).unwrap();
    let ten_bank: Vec<usize> = l_bank
        .get_slot_leaders()
        .take(16)
        .map(|sl| (0..5).find(|&i| cum.vote(i) == sl.vote_address).unwrap())
        .collect();
    println!("leader_schedule_utils::leader_schedule(0, bank): {} slot; 16 slot dau: {}", so(l_bank.num_slots() as u64), chuoi(&ten_bank));
    let w: Vec<u64> = CO_PHAN.iter().map(|c| c * 4_000_000 * LAMPORT_MOI_SOL).collect();
    let l_w = lich(&cum, &goc, &w, 0, SLOT_MOI_EPOCH as usize);
    let l_100 = lich(&cum, &goc, &CO_PHAN, 0, SLOT_MOI_EPOCH as usize);
    let khac = l_w.iter().zip(&l_100).filter(|(a, b)| a != b).count();
    println!("so slot khac nhau giua trong so lamport va trong so 30/25/20/15/10 trong 432.000 slot cua epoch 0: {khac}");
    let mut ghi = Ghi { rng: ChaChaRng::from_seed(hat_giong(0)), da_cap: vec![] };
    let bo = WeightedU64Index::new(w.clone()).unwrap();
    let mut dau_lech = None;
    for k in 0..108_000usize {
        let truoc = ghi.da_cap.len();
        bo.sample(&mut ghi);
        if ghi.da_cap.len() - truoc > 1 && dau_lech.is_none() {
            dau_lech = Some(k);
        }
    }
    let w_tong: u64 = w.iter().sum();
    println!(
        "  ly do: voi W = {} lamport, moi so u64 bi loai voi xac suat (2^64 mod W) / 2^64 = {}; 108.000 lan lay mau da goi next_u64 {} lan; lan lay mau dau tien co so bi loai: {:?}; tu do hai day lech nhau mot so",
        so(w_tong),
        format!("{:.5}", ((1u128 << 64) % w_tong as u128) as f64 / 2f64.powi(64)).replace('.', ","),
        so(ghi.da_cap.len() as u64),
        dau_lech
    );
    println!("epoch_stakes(0): tong co phan = {} lamport", so(bank.epoch_stakes(0).unwrap().total_stake()));

    println!("\n## 5. Hoa co phan: C va D cung 20 (thu tu theo dia chi vote giam dan)");
    let hoa = [30u64, 25, 20, 20, 5];
    let thu_tu = if cum.vote(2) > cum.vote(3) { "C truoc D" } else { "D truoc C" };
    println!("dia chi vote C = {}, D = {}: {thu_tu}", cum.vote(2), cum.vote(3));
    println!("epoch 0, 16 slot: {}", chuoi(&lich(&cum, &goc, &hoa, 0, 16)));
    let nz1 = NonZeroUsize::new(1).unwrap();
    let mut bang = goc.clone();
    for (i, &w) in CO_PHAN.iter().enumerate() {
        bang.get_mut(&cum.vote(i)).unwrap().0 = w;
    }
    let l1 = LeaderSchedule::new(&bang, 0, 16, nz1);
    let ten1: Vec<usize> = l1.get_slot_leaders().map(|sl| (0..5).find(|&i| cum.vote(i) == sl.vote_address).unwrap()).collect();
    println!("\n## 6. repeat = 1 (moi slot mot lan lay mau), epoch 0, 16 slot: {}", chuoi(&ten1));
}
