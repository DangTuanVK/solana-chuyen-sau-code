//! Chương 7: chèn shred vào Blockstore (RocksDB) của Agave v4.5.0, đọc lại entry, lấy block id
//! (gốc Merkle kép) và khôi phục nhóm FEC thiếu shred qua đường chèn của Blockstore.
//! Thư mục sổ cái tạm tạo dưới $SHRED_THU_TMP (mặc định: thư mục tạm của hệ thống) và được xóa
//! khi chương trình kết thúc.
use {
    agave_votor_messages::migration::MigrationStatus,
    shred_thu::*,
    solana_entry::block_component::BlockComponent,
    solana_hash::Hash,
    solana_ledger::{
        blockstore::Blockstore,
        blockstore_meta::BlockLocation,
        blockstore_metrics::BlockstoreInsertionMetrics,
        shred::{
            Shred,
            filter::{ShredRecoveryContext, new_dummy_retransmit_sender},
        },
    },
    std::{borrow::Cow, collections::BTreeMap},
};

fn main() {
    let goc_tam = std::env::var("SHRED_THU_TMP").map(std::path::PathBuf::from).unwrap_or_else(|_| std::env::temp_dir());
    std::fs::create_dir_all(&goc_tam).unwrap();
    let tam = tempfile::Builder::new().prefix("shred-thu-so-cai-").tempdir_in(&goc_tam).unwrap();
    let bs = match Blockstore::open(tam.path()) {
        Ok(bs) => bs,
        Err(e) => {
            println!("Blockstore::open that bai: {e:?}");
            return;
        }
    };
    println!("Blockstore::open thanh cong (RocksDB, thu muc tam); may khong co io_uring");
    let sau = MigrationStatus::post_migration_status();
    let truoc = MigrationStatus::default();
    println!("MigrationStatus::post_migration_status(): should_use_double_merkle_block_id({SLOT}) = {}; mac dinh (truoc chuyen doi) = {}",
        sau.should_use_double_merkle_block_id(SLOT), truoc.should_use_double_merkle_block_id(SLOT));

    let id_cha_x = Hash::new_from_array([0x33; 32]);
    let (x, id_x, la_x, la_cha_x) = khoi(SLOT, SLOT_CHA, id_cha_x, 10);
    let (y, id_y, la_y, la_cha_y) = khoi(SLOT + 1, SLOT, id_x, 700);

    for (ten, slot, cha, id_cha, ds, id, la, la_cha) in [
        ("X", SLOT, SLOT_CHA, id_cha_x, &x, id_x, &la_x, la_cha_x),
        ("Y", SLOT + 1, SLOT, id_x, &y, id_y, &la_y, la_cha_y),
    ] {
        println!();
        println!("== khoi {ten}: slot {slot}, cha = slot {cha}, block id cha = {}...", hex(&id_cha.as_ref()[..8]));
        let dl: Vec<&Shred> = ds.iter().filter(|s| s.is_data()).collect();
        let kich: BTreeMap<u32, usize> = dl.iter().fold(BTreeMap::new(), |mut m, s| {
            *m.entry(s.fec_set_index()).or_default() += s.data().unwrap().len();
            m
        });
        println!("so nhom FEC = {}, so shred = {} ({} du lieu); byte du lieu moi nhom: {kich:?}", ds.len() / 64, ds.len(), dl.len());
        println!("co cua shred du lieu cuoi moi nhom: {:?}", dl.iter().filter(|s| s.index() % 32 == 31).map(|s| format!("{:#04x}", s.payload()[85])).collect::<Vec<_>>());
        println!("32 byte dau cua than shred du lieu 0 (block header): {}", hex(&dl[0].data().unwrap()[..32.min(dl[0].data().unwrap().len())]));
        println!("phia lanh dao (MerkleTree::try_new_with_len tren cac goc nhom + la cha):");
        for (i, l) in la.iter().enumerate() {
            println!("   la {i}: {}{}", hex(l.as_ref()), if i + 1 == la.len() { "  = SHA-256(parent_slot || parent_block_id || fec_set_count)" } else { "  (goc nhom FEC, dung nguyen)" });
        }
        assert_eq!(*la.last().unwrap(), la_cha);
        println!("   so la = {}, goc Merkle kep = {}", la.len(), hex(id.as_ref()));

        // Chen vao Blockstore: truoc het thieu 5 shred du lieu va shred ma cuoi cua nhom cuoi, khong co
        // ngu canh khoi phuc (duong insert_shreds cua kiem thu).
        let n = ds.len();
        let thieu: Vec<usize> = (n - 64 + 3..n - 64 + 8).collect();
        let phan_dau: Vec<Shred> = ds.iter().enumerate().filter(|(i, _)| !thieu.contains(i) && *i != n - 1).map(|(_, s)| s.clone()).collect();
        let so_dau = phan_dau.len();
        let kq = bs.insert_shreds(phan_dau, false).unwrap();
        let meta = bs.meta(slot).unwrap().unwrap();
        println!("chen {so_dau} shred (thieu shred du lieu {}..{} va shred ma {}), khong co ngu canh khoi phuc:", ds[thieu[0]].index(), ds[thieu[4]].index(), ds[n - 1].index());
        println!("   SlotMeta: consumed = {}, received = {}, last_index = {:?}, parent_slot = {:?}, is_full = {}; so dai hoan chinh tra ve = {}",
            meta.consumed, meta.received, meta.last_index, meta.parent_slot, meta.is_full(), kq.len());
        println!("   get_block_id (sau chuyen doi) = {:?}", bs.get_block_id(slot, &sau).unwrap().map(|h| hex(&h.as_ref()[..8])));
        // Chen shred ma con thieu qua duong cua WindowService (co ShredRecoveryContext): nhom cuoi co
        // 27 du lieu + 32 ma, Blockstore dung lai 5 shred du lieu thieu.
        let mut ngu_canh = ShredRecoveryContext::new(new_dummy_retransmit_sender(), ngan_hang_goc(&[agave_feature_set::stricter_shred_validation::id()]), PHIEN_BAN);
        let mut so_lieu = BlockstoreInsertionMetrics::default();
        let them = [(Cow::Borrowed(&ds[n - 1]), false)];
        bs.insert_shreds_handle_duplicate(them, false, &mut ngu_canh, &|_| {}, &mut so_lieu).unwrap();
        println!("chen shred ma {} qua insert_shreds_handle_duplicate (co ShredRecoveryContext): num_inserted = {}, num_recovered_inserted = {}, num_recovered_data_shreds = {}, num_recovered_coding_shreds = {}",
            ds[n - 1].index(), so_lieu.num_inserted, so_lieu.num_recovered_inserted, so_lieu.num_recovered_data_shreds, so_lieu.num_recovered_coding_shreds);
        assert!(bs.is_full(slot));
        let meta = bs.meta(slot).unwrap().unwrap();
        println!("   SlotMeta: consumed = {}, received = {}, last_index = {:?}, is_full = {}, parent_block_id = {}...",
            meta.consumed, meta.received, meta.last_index, meta.is_full(), hex(&meta.parent_block_id.as_ref()[..8]));
        let trung = thieu.iter().all(|&i| bs.get_data_shred(slot, u64::from(ds[i].index())).unwrap().as_deref() == Some(ds[i].payload().as_ref()));
        println!("   5 shred dung lai trong Blockstore trung tung byte voi ban goc: {trung}");
        let id_bs = bs.get_block_id(slot, &sau).unwrap();
        let id_truoc = bs.get_block_id(slot, &truoc).unwrap();
        println!("   get_block_id (sau chuyen doi, Merkle kep)      = {}  (bang phia lanh dao: {})", id_bs.map(|h| hex(h.as_ref())).unwrap_or_default(), id_bs == Some(id));
        println!("   get_block_id (truoc chuyen doi, goc nhom cuoi) = {}  (bang goc nhom cuoi: {})", id_truoc.map(|h| hex(h.as_ref())).unwrap_or_default(), id_truoc == Some(la[la.len() - 2]));
        println!("   get_double_merkle_root(Original) = {:?}", bs.get_double_merkle_root(slot, BlockLocation::Original).unwrap().map(|h| hex(&h.as_ref()[..8])));
        let (tp, dai, day) = bs.get_slot_components_with_shred_info(slot, 0, false).unwrap();
        let mo_ta: Vec<String> = tp.iter().map(|c| match c {
            BlockComponent::EntryBatch(e) => format!("EntryBatch({} entry)", e.len()),
            BlockComponent::BlockMarker(_) => "BlockMarker".to_string(),
        }).collect();
        println!("   get_slot_components_with_shred_info: {mo_ta:?}, dai shred = {dai:?}, day = {day}");
        match bs.get_slot_entries(slot, 0) {
            Ok(e) => println!("   get_slot_entries: {} entry; entry dau hash = {}..., entry cuoi num_hashes = {}", e.len(), e.first().map(|x| hex(&x.hash.as_ref()[..8])).unwrap_or_default(), e.last().map(|x| x.num_hashes).unwrap_or_default()),
            Err(e) => println!("   get_slot_entries: Err({e:?})"),
        }
    }

    println!();
    println!("== thieu 33 shred cua mot nhom (khoi Z, slot {}): Blockstore khong dung lai duoc", SLOT + 2);
    let (z, _, _, _) = khoi(SLOT + 2, SLOT + 1, id_y, 10);
    let n = z.len();
    // Nhom cuoi: giu 31 shred (15 du lieu dau + 16 ma dau).
    let giu: Vec<(Cow<Shred>, bool)> = z.iter().enumerate().filter(|(i, _)| *i < n - 64 || (*i < n - 64 + 15) || (n - 32..n - 16).contains(i)).map(|(_, s)| (Cow::Borrowed(s), false)).collect();
    let mut ngu_canh = ShredRecoveryContext::new(new_dummy_retransmit_sender(), ngan_hang_goc(&[agave_feature_set::stricter_shred_validation::id()]), PHIEN_BAN);
    let mut so_lieu = BlockstoreInsertionMetrics::default();
    let so = giu.len();
    bs.insert_shreds_handle_duplicate(giu, false, &mut ngu_canh, &|_| {}, &mut so_lieu).unwrap();
    let meta = bs.meta(SLOT + 2).unwrap().unwrap();
    println!("chen {so} shred (nhom cuoi con 15 du lieu + 16 ma = 31): num_recovered_inserted = {}, consumed = {}, received = {}, is_full = {}, block id = {:?}",
        so_lieu.num_recovered_inserted, meta.consumed, meta.received, meta.is_full(), bs.get_block_id(SLOT + 2, &sau).unwrap());
    let mut so_lieu = BlockstoreInsertionMetrics::default();
    bs.insert_shreds_handle_duplicate([(Cow::Borrowed(&z[n - 1]), false)], false, &mut ngu_canh, &|_| {}, &mut so_lieu).unwrap();
    let meta = bs.meta(SLOT + 2).unwrap().unwrap();
    println!("chen them 1 shred ma (du 32): num_recovered_inserted = {}, num_recovered_data_shreds = {}, num_recovered_coding_shreds = {}, consumed = {}, is_full = {}, co block id = {}",
        so_lieu.num_recovered_inserted, so_lieu.num_recovered_data_shreds, so_lieu.num_recovered_coding_shreds, meta.consumed, meta.is_full(), bs.get_block_id(SLOT + 2, &sau).unwrap().is_some());
    drop(bs);
}
