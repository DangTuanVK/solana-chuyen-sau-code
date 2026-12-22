//! Phần dùng chung của các ví dụ chương 7: khóa, dữ liệu và tham số tất định, hàm cắt shred
//! bằng `Shredder` của Agave v4.5.0, ngân hàng gốc cho bộ lọc shred.
use {
    agave_votor_messages::consensus_message::BlockId,
    solana_entry::{block_component::BlockComponent, entry::Entry},
    solana_hash::Hash,
    solana_keypair::Keypair,
    solana_ledger::shred::{ProcessShredsStats, Shred, Shredder, merkle_tree::MerkleTree},
    solana_runtime::{bank::Bank, genesis_utils::create_genesis_config},
    solana_sha256_hasher::hashv,
    std::sync::Arc,
};

pub mod turbine;

/// Slot của các shred trong ví dụ (thuộc epoch 5 của lịch epoch kiểm thử, sau slot đầu của
/// epoch 1 nên các cổng shred bật ở khối nguyên thủy đã có hiệu lực).
pub const SLOT: u64 = 1_000;
/// Slot cha.
pub const SLOT_CHA: u64 = 999;
/// Phiên bản shred của cụm giả định.
pub const PHIEN_BAN: u16 = 0x1234;
/// reference_tick ghi vào 6 bit thấp của cờ.
pub const TICK_THAM_CHIEU: u8 = 1;

/// Khóa Ed25519 tất định: hạt giống gồm 32 byte bằng `n`.
pub fn khoa(n: u8) -> Keypair {
    Keypair::new_from_array([n; 32])
}

/// Khóa của lãnh đạo trong mọi ví dụ.
pub fn khoa_lanh_dao() -> Keypair {
    khoa(7)
}

/// Dãy byte tất định: byte thứ i bằng (31 i + 7) mod 251.
pub fn du_lieu(n: usize) -> Vec<u8> {
    (0..n).map(|i| ((i * 31 + 7) % 251) as u8).collect()
}

/// Chained merkle root khởi đầu cố định (32 byte 0x11), đóng vai gốc của nhóm FEC cuối ở
/// khối cha.
pub fn goc_dau() -> Hash {
    Hash::new_from_array([0x11; 32])
}

/// Cắt `data` thành shred Merkle bằng `Shredder::make_shreds_from_data_slice`, hàm mà
/// `make_merkle_shreds_from_component` (đường của BroadcastStage) gọi sau khi tuần tự hóa.
pub fn cat(data: &[u8], la_cuoi_slot: bool, goc_truoc: Hash, chi_so_du_lieu: u32, chi_so_ma: u32) -> Vec<Shred> {
    Shredder::new(SLOT, SLOT_CHA, TICK_THAM_CHIEU, PHIEN_BAN)
        .unwrap()
        .make_shreds_from_data_slice(
            &khoa_lanh_dao(),
            data,
            la_cuoi_slot,
            goc_truoc,
            chi_so_du_lieu,
            chi_so_ma,
            &mut ProcessShredsStats::default(),
        )
        .unwrap()
}

/// Một nhóm FEC chuẩn dùng lại ở nhiều ví dụ: 30.816 byte, là nhóm cuối slot.
pub fn nhom_mau() -> Vec<Shred> {
    cat(&du_lieu(30_816), true, goc_dau(), 0, 0)
}

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Ngân hàng gốc (slot 0) cho `ShredFilterContext`. Khối nguyên thủy của kiểm thử bật mọi
/// cổng tính năng; `tat` là các cổng cần tắt để giống mạng chính.
pub fn ngan_hang_goc(tat: &[solana_pubkey::Pubkey]) -> Arc<Bank> {
    let genesis = create_genesis_config(1).genesis_config;
    let mut bank = Bank::new_for_tests(&genesis);
    for id in tat {
        bank.deactivate_feature(id);
    }
    bank.wrap_with_bank_forks_for_tests().0
}

/// Bộ đếm của `ShredFetchStats` đọc qua `Debug` (các trường là `pub(super)`): trả các cặp
/// (tên, giá trị) khác 0.
pub fn bo_dem(stats: &solana_ledger::shred::ShredFetchStats) -> Vec<(String, u64)> {
    let s = format!("{stats:?}");
    let than = s.trim_start_matches("ShredFetchStats {").trim_end_matches('}');
    than.split(", ")
        .filter_map(|c| {
            let (ten, gt) = c.trim().split_once(": ")?;
            let gt: u64 = gt.trim().parse().ok()?;
            (gt != 0).then(|| (ten.to_string(), gt))
        })
        .collect()
}

/// Cắt một khối Alpenglow tối giản như `StandardBroadcastRun`: block header thành một nhóm
/// FEC riêng, sau đó một entry batch gồm `so_tick` entry rỗng; trả shred và block id phía
/// lãnh đạo (gốc Merkle kép dựng như standard_broadcast_run.rs:505-518).
pub fn khoi(slot: u64, cha: u64, id_cha: Hash, so_tick: u64) -> (Vec<Shred>, Hash, Vec<Hash>, Hash) {
    let may_cat = Shredder::new(slot, cha, TICK_THAM_CHIEU, PHIEN_BAN).unwrap();
    let khoa = khoa_lanh_dao();
    let entry: Vec<Entry> = (0..so_tick)
        .map(|i| Entry { num_hashes: 1, hash: hashv(&[&slot.to_le_bytes(), &i.to_le_bytes()]), transactions: vec![] })
        .collect();
    let tp = [BlockComponent::new_block_header(cha, BlockId::from(id_cha)), BlockComponent::new_entry_batch(entry).unwrap()];
    let (mut ds, mut goc_truoc, mut cs) = (vec![], goc_dau(), 0u32);
    for (i, c) in tp.iter().enumerate() {
        let moi = may_cat.make_merkle_shreds_from_component(&khoa, c, i == tp.len() - 1, goc_truoc, cs, cs, &mut ProcessShredsStats::default());
        goc_truoc = moi.last().unwrap().merkle_root().unwrap();
        cs += (moi.len() / 2) as u32;
        ds.extend(moi);
    }
    let mut la: Vec<Hash> = ds.chunks(64).map(|n| n[0].merkle_root().unwrap()).collect();
    let so_nhom = la.len() as u32;
    let la_cha = hashv(&[&cha.to_le_bytes(), id_cha.as_ref(), &so_nhom.to_le_bytes()]);
    la.push(la_cha);
    let cay = MerkleTree::try_new_with_len(la.iter().copied().map(Ok), la.len()).unwrap();
    (ds, *cay.root(), la, la_cha)
}

