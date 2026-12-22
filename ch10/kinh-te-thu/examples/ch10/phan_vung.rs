//! Chia thưởng theo nhiều khối: số khối chia (`Bank::get_reward_distribution_num_blocks`,
//! agave:runtime/src/bank/partitioned_epoch_rewards/mod.rs:422, quan sát qua sysvar EpochRewards
//! của một Bank vượt ranh giới epoch) và phân vùng bằng `EpochRewardsHasher`
//! (solana-epoch-rewards-hasher 3.1.0, SipHash-1-3).
use {
    kinh_te_thu::{
        bank::Bank,
        sach::{Cum, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, TEN, TuyChon, bank_con, loi_vao, so, thuong::tra_thuong_slot},
    },
    siphasher::sip::SipHasher13,
    solana_account::AccountSharedData,
    solana_epoch_rewards_hasher::EpochRewardsHasher,
    solana_hash::Hash,
    solana_pubkey::Pubkey,
    std::{hash::Hasher, sync::Arc},
};

/// Địa chỉ tất định của tài khoản stake phụ thứ `k`.
fn dia_chi_phu(k: u64) -> Pubkey {
    let mut b = [0xeeu8; 32];
    b[..8].copy_from_slice(&k.to_le_bytes());
    Pubkey::new_from_array(b)
}

/// Kết quả của một lần vượt ranh giới epoch với `n` tài khoản stake nhận thưởng.
pub struct KetQua {
    pub so_phan_vung: u64,
    pub so_thuong_moi_khoi: Vec<usize>,
    pub du_doan_moi_khoi: Vec<usize>,
    pub tong_thuong: u64,
    pub da_chia: u64,
    pub con_hoat_dong: bool,
}

/// Cụm A–E cùng `n - 5` tài khoản stake phụ (400 SOL mỗi tài khoản, ủy quyền cho A từ genesis);
/// trả thưởng bỏ phiếu một slot ở epoch 1, vượt sang epoch 2 và đi tiếp tới khi chia xong.
pub fn chay_mot(n: u64, slot_moi_epoch: u64) -> KetQua {
    let s = LAMPORT_MOI_SOL;
    let mut tc = TuyChon::chuong(4_000_000 * s);
    tc.slot_moi_epoch = slot_moi_epoch;
    let mut cum = Cum::moi(&tc);
    // Tới vài nghìn tài khoản phụ nằm trong genesis. Với một triệu tài khoản, genesis vượt giới
    // hạn kích thước khi tuần tự hóa để băm, nên các tài khoản phụ được ghi vào Bank gốc (slot 0)
    // trước khi Bank này đóng băng; chúng có hiệu lực từ epoch 0 như cổ phần khởi nguyên.
    let trong_genesis = n <= 100_000;
    let tk_phu = cum.stake_khoi_nguyen(0, 400 * s);
    if trong_genesis {
        for k in 0..n - 5 {
            cum.genesis.accounts.insert(dia_chi_phu(k), tk_phu.clone());
        }
    }
    let (goc, _bf) = cum.bank_goc(0);
    let tk_phu_chung = AccountSharedData::from(tk_phu.clone());
    if !trong_genesis {
        for k in 0..n - 5 {
            loi_vao::luu_tai_khoan(&goc, &dia_chi_phu(k), &tk_phu_chung);
        }
    }
    let b1 = bank_con(&goc, cum.lanh_dao(0), slot_moi_epoch);
    let b = bank_con(&b1, cum.lanh_dao(0), slot_moi_epoch + 8);
    tra_thuong_slot(&cum, &b, &[0, 1, 2, 3, 4], &[], 1_800_000_000_000_000_000).unwrap();
    let dau = bank_con(&b, cum.lanh_dao(0), 2 * slot_moi_epoch);
    let er = loi_vao::doc_epoch_rewards(&dau).unwrap();
    // Dự đoán: băm địa chỉ của mọi tài khoản stake (5 của A–E và n - 5 tài khoản phụ).
    let mut du_doan = vec![0usize; er.num_partitions as usize];
    let bam = EpochRewardsHasher::new(er.num_partitions as usize, &er.parent_blockhash);
    for dc in (0..5).map(|i| cum.stake(i)).chain((0..n - 5).map(dia_chi_phu)) {
        du_doan[bam.clone().hash_address_to_partition(&dc)] += 1;
    }
    let mut so_thuong = vec![];
    let mut bank: Arc<Bank> = dau.clone();
    let mut cuoi = er.clone();
    for k in 1..=er.num_partitions + 1 {
        bank = bank_con(&bank, cum.lanh_dao(0), 2 * slot_moi_epoch + k);
        let dem = bank.rewards.read().unwrap().iter().filter(|(_, r)| format!("{:?}", r.reward_type) == "Staking").count();
        so_thuong.push(dem);
        cuoi = loi_vao::doc_epoch_rewards(&bank).unwrap();
    }
    KetQua {
        so_phan_vung: er.num_partitions,
        so_thuong_moi_khoi: so_thuong,
        du_doan_moi_khoi: du_doan,
        tong_thuong: er.total_rewards,
        da_chia: cuoi.distributed_rewards,
        con_hoat_dong: cuoi.active,
    }
}

/// SipHash-1-3 khóa 0 trên `hạt giống ‖ địa chỉ` (giá trị 64 bit mà `EpochRewardsHasher` tính).
pub fn bam(hat_giong: &Hash, dia_chi: &Pubkey) -> u64 {
    let mut h = SipHasher13::new();
    h.write(hat_giong.as_ref());
    h.write(dia_chi.as_ref());
    h.finish()
}

pub fn chay() {
    println!("# phan_vung");
    println!("## 1. So khoi chia thuong: cong thuc clamp(ceil(N / 2.048), 1, max(so slot cua epoch / 10, 1))");
    let ct = |n: u64, slot_epoch: u64| n.div_ceil(2_048).clamp(1, (slot_epoch / 10).max(1));
    println!("N | so khoi (epoch 432.000 slot) | thoi gian o 200 ms moi khoi (s)");
    for n in [1u64, 2_048, 2_049, 4_097, 1_000_000, 2_000_000, 88_473_600, 88_473_601, 200_000_000] {
        let k = ct(n, SLOT_MOI_EPOCH);
        println!("{} | {} | {}", so(n), so(k), format!("{:.1}", k as f64 * 0.2).replace('.', ","));
    }
    println!("(tran 43.200 khoi ung voi N > 43.200 x 2.048 = {})", so(43_200u64 * 2_048));

    println!("\n## 2. Bank that: N tai khoan stake nhan thuong, vuot ranh gioi epoch 1 -> 2");
    println!("so slot moi epoch | N | num_partitions cua sysvar EpochRewards | cong thuc | so muc thuong Staking o cac khoi sau khoi dau epoch | du doan bang EpochRewardsHasher | total_rewards | distributed_rewards cuoi | active cuoi");
    let mut ds: Vec<(u64, u64)> = vec![(SLOT_MOI_EPOCH, 5), (SLOT_MOI_EPOCH, 2_048), (SLOT_MOI_EPOCH, 2_049), (SLOT_MOI_EPOCH, 4_097), (32, 8_193)];
    if std::env::var("CH10_TRIEU").is_ok() {
        ds.push((SLOT_MOI_EPOCH, 1_000_000));
    }
    for (slot_epoch, n) in ds {
        let kq = chay_mot(n, slot_epoch);
        assert_eq!(kq.so_phan_vung, ct(n, slot_epoch));
        let rut = |v: &[usize]| if v.len() > 8 { format!("{:?}... ({} khoi)", &v[..6], v.len()) } else { format!("{v:?}") };
        println!(
            "{} | {} | {} | {} | {} | {} | {} | {} | {}",
            so(slot_epoch), so(n), so(kq.so_phan_vung), so(ct(n, slot_epoch)), rut(&kq.so_thuong_moi_khoi), rut(&kq.du_doan_moi_khoi),
            so(kq.tong_thuong), so(kq.da_chia), kq.con_hoat_dong
        );
        assert_eq!(&kq.so_thuong_moi_khoi[..kq.du_doan_moi_khoi.len()], &kq.du_doan_moi_khoi[..]);
    }
    println!("(moi dong: khoi thu k sau khoi dau epoch chia phan vung k - 1; khoi cuoi cung trong danh sach khong con phan vung nao)");

    println!("\n## 3. EpochRewardsHasher: SipHash-1-3 (khoa 0) tren parent_blockhash || dia chi; phan vung = floor(p x h / 2^64)");
    let hat: Hash = solana_sha256_hasher::hash(b"ch10 parent_blockhash");
    println!("parent_blockhash = SHA-256(\"ch10 parent_blockhash\") = {}", hex(hat.as_ref()));
    let cum = Cum::moi(&TuyChon::chuong(4_000_000 * LAMPORT_MOI_SOL));
    let mut dc: Vec<(String, Pubkey)> = (0..5).map(|i| (format!("stake {}", TEN[i]), cum.stake(i))).collect();
    dc.push(("32 byte 0x00".into(), Pubkey::new_from_array([0; 32])));
    dc.push(("32 byte 0x01".into(), Pubkey::new_from_array([1; 32])));
    dc.push(("32 byte 0xff".into(), Pubkey::new_from_array([0xff; 32])));
    println!("dia chi | hex | h (u64) | p = 2 | p = 489 | p = 43.200");
    for (ten, d) in &dc {
        let h = bam(&hat, d);
        let pv: Vec<usize> = [2usize, 489, 43_200].iter().map(|p| EpochRewardsHasher::new(*p, &hat).hash_address_to_partition(d)).collect();
        for (p, v) in [2u128, 489, 43_200].iter().zip(&pv) {
            assert_eq!((*p * h as u128 >> 64) as usize, *v);
        }
        println!("{ten} | {} | {h} | {} | {} | {}", hex(d.as_ref()), pv[0], pv[1], pv[2]);
    }
    println!("phan vung tinh bang floor(p x h / 2^64) trung voi EpochRewardsHasher::hash_address_to_partition o moi dong: dung");
    // Độ đều: 100.000 địa chỉ tất định vào 489 phân vùng.
    let p = 489usize;
    let mut dem = vec![0u32; p];
    let goc = EpochRewardsHasher::new(p, &hat);
    for k in 0..100_000u64 {
        dem[goc.clone().hash_address_to_partition(&dia_chi_phu(k))] += 1;
    }
    println!(
        "100.000 dia chi tat dinh vao 489 phan vung: nho nhat {}, lon nhat {}, trung binh {}",
        dem.iter().min().unwrap(),
        dem.iter().max().unwrap(),
        format!("{:.1}", 100_000.0 / p as f64).replace('.', ",")
    );
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
