//! Kiểm thử khẳng định các con số chính của chương 7 (cùng mã với các ví dụ).
use {
    agave_feature_set as fs,
    agave_shred_wire_format::{
        constants::*,
        kind::{Code, Data, ShredLayout},
    },
    agave_votor_messages::migration::MigrationStatus,
    reed_solomon_erasure::{Error as LoiRs, galois_8::ReedSolomon},
    shred_thu::{turbine::*, *},
    solana_hash::Hash,
    solana_ledger::{
        blockstore::Blockstore,
        blockstore_metrics::BlockstoreInsertionMetrics,
        shred::{
            self, Shred, ShredId, ShredType, Shredder,
            filter::{ShredFilterContext, ShredRecoveryContext, new_dummy_retransmit_sender},
        },
    },
    solana_signer::Signer,
    std::borrow::Cow,
};

#[test]
fn hang_so_kich_thuoc() {
    assert_eq!((SIZE_OF_DATA_PAYLOAD, SIZE_OF_CODE_PAYLOAD), (1203, 1228));
    assert_eq!((Data::SIZE_OF_HEADERS, Code::SIZE_OF_HEADERS), (88, 89));
    assert_eq!((Data::SIZE_OF_BODY, Code::SIZE_OF_BODY), (963, 987));
    assert_eq!((SIZE_OF_MERKLE_PROOF, MERKLE_PROOF_ENTRIES, SIZE_OF_MERKLE_PROOF_ENTRY), (120, 6, 20));
    assert_eq!(solana_packet::PACKET_DATA_SIZE, 1232);
    assert_eq!(shred::get_data_shred_bytes_per_batch_typical(), 30_816);
    let d = sections_with_proof_entries::<Data>(6, false).unwrap();
    assert_eq!((d.erasure_shard.start, d.erasure_shard.end, d.merkle_leaf.end), (64, 1051, 1083));
    let c = sections_with_proof_entries::<Code>(6, false).unwrap();
    assert_eq!((c.erasure_shard.start, c.erasure_shard.end, c.merkle_leaf.end), (89, 1076, 1108));
    assert_eq!(shred::merkle_tree::get_merkle_tree_size(64), 127);
}

#[test]
fn reed_solomon_4_2_va_64_32() {
    let rs = ReedSolomon::new(2, 2).unwrap();
    let mut m = vec![vec![0x01u8, 0x02, 0x80, 0xff], vec![0x05, 0x06, 0x53, 0xca], vec![0; 4], vec![0; 4]];
    rs.encode(&mut m).unwrap();
    assert_eq!(m[2], [0x09, 0x0a, 0x3b, 0x95]);
    assert_eq!(m[3], [0x0d, 0x0e, 0xe8, 0xa0]);
    // Ma tran ma hoa: hang 2 = (3, 2), hang 3 = (2, 3).
    let mut e: Vec<Vec<u8>> = vec![vec![1], vec![0], vec![0], vec![0]];
    rs.encode(&mut e).unwrap();
    assert_eq!((e[2][0], e[3][0]), (3, 2));
    let rs = ReedSolomon::new(32, 32).unwrap();
    let mut m: Vec<Vec<u8>> = du_lieu(32 * 987).chunks(987).map(<[u8]>::to_vec).collect();
    m.resize(64, vec![0; 987]);
    rs.encode(&mut m).unwrap();
    let mut con: Vec<Option<Vec<u8>>> = m.iter().cloned().map(Some).collect();
    (0..32).for_each(|i| con[i] = None);
    rs.reconstruct(&mut con).unwrap();
    assert!(con.iter().zip(&m).all(|(a, b)| a.as_ref() == Some(b)));
    (0..33).for_each(|i| con[i] = None);
    assert_eq!(rs.reconstruct(&mut con), Err(LoiRs::TooFewShardsPresent));
}

#[test]
fn cat_shred_so_nhom_va_co() {
    for (d, nhom) in [(0usize, 1usize), (1, 1), (30_816, 1), (30_817, 2), (61_633, 3), (1_000_000, 33)] {
        let ds = cat(&du_lieu(d), true, goc_dau(), 0, 0);
        assert_eq!(ds.len(), 64 * nhom, "D = {d}");
        let dl: Vec<&Shred> = ds.iter().filter(|s| s.is_data()).collect();
        assert_eq!(dl.len(), 32 * nhom);
        assert!(dl.iter().all(|s| s.payload().len() == 1203 && s.payload()[64] == 0x96));
        assert!(ds.iter().filter(|s| s.is_code()).all(|s| s.payload().len() == 1228 && s.payload()[64] == 0x66));
        assert_eq!(dl.last().unwrap().payload()[85], 0xc1);
        assert!(dl[..dl.len() - 1].iter().all(|s| s.payload()[85] == 0x01));
        if d > 0 {
            assert_eq!(Shredder::deshred(dl.iter().map(|s| s.payload().as_ref())).unwrap(), du_lieu(d));
        }
    }
    let ds = cat(&du_lieu(30_817), false, goc_dau(), 0, 0);
    assert_eq!(ds.iter().filter(|s| s.is_data()).last().unwrap().payload()[85], 0x41);
}

#[test]
fn chuoi_goc_va_chu_ky() {
    let ds = cat(&du_lieu(92_448), true, goc_dau(), 0, 0);
    let pk = khoa_lanh_dao().pubkey();
    let mut truoc = goc_dau();
    let mut goc = vec![];
    for nhom in ds.chunks(64) {
        let r = nhom[0].merkle_root().unwrap();
        assert!(nhom.iter().all(|s| s.merkle_root().unwrap() == r && s.signature() == nhom[0].signature() && s.verify(&pk)));
        assert!(nhom.iter().all(|s| s.chained_merkle_root().unwrap() == truoc));
        assert!(nhom[0].signature().verify(pk.as_ref(), r.as_ref()));
        truoc = r;
        goc.push(hex(r.as_ref()));
    }
    assert_eq!(goc[0], "185b5c1d6bc18aa7ef3623b343caa30d6ebb3d6cf9e0e120aa2d38de5ead8129");
    assert_eq!(goc[2], "ddf984e65cab6ff8e9cf4fb63911b915911a4903bf410282479a1b115e6dfe12");
    // Ma xoa khong bao chained root: doi goc dau, manh ma giu nguyen.
    let khac = cat(&du_lieu(92_448), true, Hash::new_from_array([0x22; 32]), 0, 0);
    assert_eq!(khac[32].payload()[89..1076], ds[32].payload()[89..1076]);
    assert_ne!(khac[0].merkle_root().unwrap(), ds[0].merkle_root().unwrap());
}

fn ngu_canh() -> ShredRecoveryContext {
    ShredRecoveryContext::new(new_dummy_retransmit_sender(), ngan_hang_goc(&[fs::stricter_shred_validation::id()]), PHIEN_BAN)
}

#[test]
fn khoi_phuc_32_duoc_33_khong() {
    let goc = nhom_mau();
    assert_eq!(hex(goc[0].merkle_root().unwrap().as_ref()), "577f77b83c84a37ccbd3980b20086e72f46ad285cd4431cecc7cbad7cc6ca487");
    let (mut ds, mut dl) = (vec![], vec![]);
    ngu_canh().recover(goc[32..].to_vec(), &mut ds, &mut dl).unwrap();
    assert_eq!((ds.len(), dl.len()), (32, 32));
    assert!(dl.iter().zip(&goc[..32]).all(|(a, b)| a.payload().as_ref() == b.payload().as_ref()));
    let (mut ds, mut dl) = (vec![], vec![]);
    let kq = ngu_canh().recover(goc[33..].to_vec(), &mut ds, &mut dl);
    assert_eq!(format!("{kq:?}"), "Err(Erasure(TooFewShardsPresent))");
    // Mot byte than bi sua: goc Merkle tinh lai khac, chu ky sai, khoi phuc bao InvalidMerkleRoot.
    let mut b = goc[3].payload().to_vec();
    b[500] ^= 1;
    let hong = Shred::new_from_serialized_shred(b).unwrap();
    assert!(!hong.verify(&khoa_lanh_dao().pubkey()));
    let mut con = goc[..32].to_vec();
    con[3] = hong;
    let kq = ngu_canh().recover(con, &mut ds, &mut dl);
    assert_eq!(format!("{kq:?}"), "Err(InvalidMerkleRoot)");
}

fn loc(b: &[u8], tat: &[solana_pubkey::Pubkey]) -> (bool, Vec<String>) {
    let mut l = ShredFilterContext::new(ngan_hang_goc(tat), PHIEN_BAN);
    let loai = l.should_discard_shred(b);
    (loai, bo_dem(&l.stats).into_iter().map(|(t, _)| t).collect())
}

#[test]
fn loc_shred_cac_nhanh() {
    let nhom = nhom_mau();
    let tat = [fs::stricter_shred_validation::id()];
    let dl = nhom[5].payload().to_vec();
    let ma = nhom[35].payload().to_vec();
    assert_eq!(loc(&dl, &tat), (false, vec!["num_shreds_merkle_data_chained".to_string()]));
    let sua = |goc: &Vec<u8>, vt: usize, gt: &[u8]| {
        let mut b = goc.clone();
        b[vt..vt + gt.len()].copy_from_slice(gt);
        b
    };
    for (b, dem) in [
        (sua(&dl, 64, &[0xa5]), "bad_shred_type"),
        (sua(&dl, 64, &[0xb6]), "invalid_data_size"),
        (sua(&dl, 64, &[0x95]), "invalid_proof_size"),
        (sua(&dl, 77, &[0x35, 0x12]), "shred_version_mismatch"),
        (sua(&dl, 65, &30_001u64.to_le_bytes()), "slot_out_of_range"),
        (sua(&dl, 79, &1u32.to_le_bytes()), "misaligned_fec_set"),
        (sua(&dl, 85, &[0x41]), "unexpected_data_complete_shred"),
        (sua(&dl, 85, &[0x81]), "invalid_shred_flags"),
        (sua(&ma, 83, &31u16.to_le_bytes()), "misaligned_erasure_config"),
    ] {
        assert_eq!(loc(&b, &tat), (true, vec![dem.to_string()]), "{dem}");
    }
    // Tran chi so: 16.383 nhan, 16.384 loai (slot 200 ms).
    let mut b = sua(&dl, 73, &16_383u32.to_le_bytes());
    b[79..83].copy_from_slice(&16_352u32.to_le_bytes());
    assert!(!loc(&b, &tat).0);
    let mut b = sua(&dl, 73, &16_384u32.to_le_bytes());
    b[79..83].copy_from_slice(&16_384u32.to_le_bytes());
    assert_eq!(loc(&b, &tat), (true, vec!["index_out_of_bounds".to_string()]));
    // position sai: chi dem khi stricter_shred_validation tat, loai khi bat.
    let b = sua(&ma, 87, &4u16.to_le_bytes());
    assert!(!loc(&b, &tat).0);
    assert_eq!(loc(&b, &[]), (true, vec!["misaligned_coding_position".to_string()]));
    // Shred resigned rong va shred bi sua than van qua bo loc header.
    let rong = cat(&du_lieu(100), true, goc_dau(), 0, 0)[7].payload().to_vec();
    assert!(!loc(&sua(&rong, 64, &[0xb6]), &tat).0);
    let mut b = dl.clone();
    b[500] ^= 1;
    assert!(!loc(&b, &tat).0);
}

#[test]
fn turbine_11_nut_do_rong_2() {
    let cum = Cum::moi(&[100; 12]);
    let cay: Vec<_> = (0..12).map(|i| cum.cay_cua(i)).collect();
    for shred in [ShredId::new(SLOT, 0, ShredType::Data), ShredId::new(SLOT, 7, ShredType::Code)] {
        let kq = cay_con(&cum, &cay, &shred, 2);
        let con: Vec<Vec<usize>> = kq.iter().map(|x| x.1.clone()).collect();
        assert_eq!(con[..5], [vec![1, 2], vec![3, 5], vec![4, 6], vec![7, 9], vec![8, 10]]);
        assert!(con[5..].iter().all(Vec::is_empty));
        assert_eq!(kq.iter().map(|x| x.0).collect::<Vec<_>>(), [0, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3]);
    }
    assert_eq!(cum.day(&ShredId::new(SLOT, 0, ShredType::Data)), [10, 3, 7, 5, 2, 6, 11, 9, 4, 1, 8]);
}

#[test]
fn turbine_tan_suat_goc_theo_co_phan() {
    let cum = Cum::moi(&[100, 50, 30, 15, 5]);
    let mut dem = [0u32; 5];
    for i in 0..10_000 {
        dem[cum.day(&ShredId::new(SLOT, i, ShredType::Data))[0]] += 1;
    }
    assert_eq!(dem, [0, 4969, 2967, 1553, 511]);
}

#[test]
fn turbine_vi_tri_137_do_rong_200() {
    let cum = Cum::moi(&vec![100; 40_202]);
    let shred = ShredId::new(SLOT, 0, ShredType::Data);
    let day = cum.day(&shred);
    assert_eq!(day.len(), 40_201);
    let (kc, con) = cum
        .cay_cua(day[137])
        .get_retransmit_addrs(&cum.khoa[0].pubkey(), &shred, 200, &solana_net_utils::SocketAddrSpace::Unspecified)
        .unwrap();
    let vt: Vec<usize> = con.iter().map(|c| day.iter().position(|x| *x == so_hieu(c)).unwrap()).collect();
    assert_eq!(kc, 1);
    assert_eq!(vt, (0..200).map(|k| 337 + 200 * k).collect::<Vec<_>>());
}

#[test]
fn blockstore_block_id_merkle_kep() {
    let goc_tam = std::env::var("SHRED_THU_TMP").map(std::path::PathBuf::from).unwrap_or_else(|_| std::env::temp_dir());
    let tam = tempfile::Builder::new().prefix("shred-thu-kiem-thu-").tempdir_in(goc_tam).unwrap();
    let bs = Blockstore::open(tam.path()).unwrap();
    let sau = MigrationStatus::post_migration_status();
    let (x, id_x, la_x, _) = khoi(SLOT, SLOT_CHA, Hash::new_from_array([0x33; 32]), 10);
    let (y, id_y, la_y, _) = khoi(SLOT + 1, SLOT, id_x, 700);
    assert_eq!((x.len() / 64, la_x.len(), y.len() / 64, la_y.len()), (2, 3, 3, 4));
    assert_eq!(hex(id_x.as_ref()), "c657a2d845ca9c8e57cd7bd08fb57d73e53bce1d8d5e8c6875abfbee3105830c");
    assert_eq!(hex(id_y.as_ref()), "6a0b5d0e2d8fb93d4cce6b4e7be44a6fd59ba0fcfcae61f94a466ac3b6c56db5");
    bs.insert_shreds(x, false).unwrap();
    assert_eq!(bs.get_block_id(SLOT, &sau).unwrap(), Some(id_x));
    assert_eq!(bs.get_block_id(SLOT, &MigrationStatus::default()).unwrap(), Some(la_x[1]));
    // Khoi Y: thieu 5 shred du lieu va 1 shred ma cua nhom cuoi; chen shred ma do kem ngu canh khoi phuc.
    let n = y.len();
    let dau: Vec<Shred> = y.iter().enumerate().filter(|(i, _)| !(n - 61..n - 56).contains(i) && *i != n - 1).map(|(_, s)| s.clone()).collect();
    bs.insert_shreds(dau, false).unwrap();
    assert_eq!(bs.get_block_id(SLOT + 1, &sau).unwrap(), None);
    let mut so_lieu = BlockstoreInsertionMetrics::default();
    bs.insert_shreds_handle_duplicate([(Cow::Borrowed(&y[n - 1]), false)], false, &mut ngu_canh(), &|_| {}, &mut so_lieu).unwrap();
    assert_eq!(so_lieu.num_recovered_inserted, 5);
    assert_eq!(bs.get_block_id(SLOT + 1, &sau).unwrap(), Some(id_y));
    assert_eq!(bs.get_slot_entries(SLOT + 1, 0).unwrap().len(), 700);
}
