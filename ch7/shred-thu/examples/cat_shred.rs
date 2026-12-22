//! Chương 7: cắt dữ liệu thành shred Merkle bằng `Shredder` của Agave v4.5.0
//! (`make_shreds_from_data_slice` -> `merkle::make_shreds_from_data` -> `finish_erasure_batch`).
use {
    agave_shred_wire_format::constants::*,
    shred_thu::*,
    solana_hash::Hash,
    solana_ledger::shred::{self, Shred, Shredder, layout, merkle_tree},
    solana_sha256_hasher::hashv,
    solana_signer::Signer,
};

fn le(b: &[u8]) -> u64 {
    b.iter().rev().fold(0, |a, &x| (a << 8) | u64::from(x))
}

fn in_truong(p: &[u8], ten: &str, dau: usize, dai: usize, so: bool) {
    let b = &p[dau..dau + dai];
    if so {
        println!("   {ten:<22} offset {dau:>4}  {dai:>3} byte  {:<16} = {}", hex(b), le(b));
    } else {
        println!("   {ten:<22} offset {dau:>4}  {dai:>3} byte  {}...", hex(&b[..8.min(dai)]));
    }
}

fn main() {
    let khoa = khoa_lanh_dao();
    println!("khoa lanh dao (hat giong 32 byte 0x07): {}", khoa.pubkey());
    println!("slot = {SLOT}, slot cha = {SLOT_CHA}, shred version = {PHIEN_BAN:#06x}, reference tick = {TICK_THAM_CHIEU}");
    println!("chained merkle root khoi dau: {}", hex(goc_dau().as_ref()));
    println!("du lieu: byte i = (31 i + 7) mod 251");

    println!();
    println!("== so nhom FEC va so shred theo kich thuoc du lieu D (is_last_in_slot = true)");
    println!("{:>9} {:>5} {:>8} {:>6} {:>10} {:>9} {:>10} {:>8} {:>7} {:>9}", "D", "nhom", "du lieu", "ma", "byte day", "dem", "ti le dem", "co cuoi", "size", "shred>0");
    for d in [0usize, 1, 963, 964, 30_815, 30_816, 30_817, 61_632, 61_633, 1_000_000] {
        let ds = cat(&du_lieu(d), true, goc_dau(), 0, 0);
        let dl: Vec<&Shred> = ds.iter().filter(|s| s.is_data()).collect();
        let ma = ds.len() - dl.len();
        let nhom = ds.iter().map(Shred::fec_set_index).collect::<std::collections::BTreeSet<_>>().len();
        let day: usize = ds.iter().map(|s| s.payload().len()).sum();
        let dem = nhom * 30_816 - d;
        let cuoi = dl.last().unwrap();
        let co = cuoi.payload()[OFFSET_OF_FLAGS];
        let size = le(&cuoi.payload()[OFFSET_OF_DATA_SIZE..OFFSET_OF_DATA_SIZE + 2]);
        let co_du_lieu = dl.iter().filter(|s| !s.data().unwrap().is_empty()).count();
        println!("{d:>9} {nhom:>5} {:>8} {ma:>6} {day:>10} {dem:>9} {:>9.4}% {co:>#8x} {size:>7} {co_du_lieu:>9}", dl.len(), 100.0 * dem as f64 / (nhom * 30_816) as f64);
        // Ghep lai du lieu tu cac shred du lieu.
        let lai = Shredder::deshred(dl.iter().map(|s| s.payload().as_ref())).unwrap();
        if d > 0 {
            assert_eq!(lai, du_lieu(d));
        }
    }
    println!("cot: byte day = tong payload cua moi shred; dem = nhom x 30816 - D; co cuoi = byte flags cua shred du lieu cuoi;");
    println!("     size = truong size cua shred du lieu cuoi; shred>0 = so shred du lieu co than khac rong.");
    println!("     Shredder::deshred ghep lai dung D byte o moi hang (hang D = 0 tra 963 byte 0, xem shredder.rs:242-249).");

    println!();
    println!("== D = 30.817 byte, is_last_in_slot = false roi true: co cua shred cuoi");
    for cuoi_slot in [false, true] {
        let ds = cat(&du_lieu(30_817), cuoi_slot, goc_dau(), 0, 0);
        let dl: Vec<&Shred> = ds.iter().filter(|s| s.is_data()).collect();
        let co: Vec<u8> = dl.iter().map(|s| s.payload()[OFFSET_OF_FLAGS]).collect();
        println!("is_last_in_slot = {cuoi_slot}: flags shred 0 = {:#04x}, shred 31 = {:#04x}, shred 32 = {:#04x}, shred 62 = {:#04x}, shred 63 = {:#04x}; data_complete(63) = {}, last_in_slot(63) = {}",
            co[0], co[31], co[32], co[62], co[63], dl[63].data_complete(), dl[63].last_in_slot());
    }
    println!("flags = 6 bit thap la reference tick ({TICK_THAM_CHIEU}); 0x40 = DATA_COMPLETE_SHRED; 0xc0 = LAST_SHRED_IN_SLOT.");

    println!();
    println!("== khoi 3 nhom: D = 3 x 30.816 = 92.448 byte, cat mot lan");
    let ds = cat(&du_lieu(92_448), true, goc_dau(), 0, 0);
    let pk = khoa.pubkey();
    let mut goc_truoc = goc_dau();
    let mut cac_goc = vec![];
    for (t, nhom) in ds.chunk_by(|a, b| a.fec_set_index() == b.fec_set_index()).enumerate() {
        let dl = nhom.iter().filter(|s| s.is_data()).count();
        let goc = nhom[0].merkle_root().unwrap();
        let cung_goc = nhom.iter().all(|s| s.merkle_root().unwrap() == goc);
        let cung_chu_ky = nhom.iter().all(|s| s.signature() == nhom[0].signature());
        let chu_ky_dung = nhom.iter().all(|s| s.verify(&pk));
        let ky_goc = nhom[0].signature().verify(pk.as_ref(), goc.as_ref());
        let noi = nhom.iter().all(|s| s.chained_merkle_root().unwrap() == goc_truoc);
        println!("nhom {t}: fec_set_index = {:>2}, {} shred ({dl} du lieu + {} ma), chi so du lieu {}..{}, chi so ma {}..{}",
            nhom[0].fec_set_index(), nhom.len(), nhom.len() - dl, nhom[0].index(), nhom[dl - 1].index(), nhom[dl].index(), nhom[nhom.len() - 1].index());
        println!("   goc Merkle r_{t}        = {}", hex(goc.as_ref()));
        println!("   chained merkle root  = {}  (bang goc nhom truoc: {noi})", hex(nhom[0].chained_merkle_root().unwrap().as_ref()));
        println!("   chu ky               = {}...", hex(&nhom[0].signature().as_ref()[..16]));
        println!("   64 shred cung goc: {cung_goc}; cung chu ky: {cung_chu_ky}; Shred::verify dung ca 64: {chu_ky_dung}; chu ky la Ed25519 tren 32 byte goc: {ky_goc}");
        goc_truoc = goc;
        cac_goc.push(goc);
    }
    let khac = cat(&du_lieu(92_448), true, Hash::new_from_array([0x22; 32]), 0, 0);
    println!("doi chained root khoi dau thanh 32 byte 0x22: goc nhom 0 = {}...", hex(&khac[0].merkle_root().unwrap().as_ref()[..8]));
    println!("   than shred du lieu 0 giong nhau: {}; manh ma dau (vung RS cua shred ma 0) giong nhau: {}",
        khac[0].payload()[88..1051] == ds[0].payload()[88..1051], khac[32].payload()[89..1076] == ds[32].payload()[89..1076]);

    println!();
    println!("== cac truong cua shred du lieu 0 va shred ma 0 cua nhom 0 (so nguyen little-endian)");
    let (d0, c0) = (ds[0].payload(), ds[32].payload());
    println!("-- shred du lieu, {} byte, byte variant = {:#04x}", d0.len(), d0[OFFSET_OF_VARIANT]);
    in_truong(d0, "signature", 0, 64, false);
    in_truong(d0, "shred_variant", OFFSET_OF_VARIANT, 1, true);
    in_truong(d0, "slot", OFFSET_OF_SLOT, 8, true);
    in_truong(d0, "index", OFFSET_OF_INDEX, 4, true);
    in_truong(d0, "version", OFFSET_OF_VERSION, 2, true);
    in_truong(d0, "fec_set_index", OFFSET_OF_FEC_SET_INDEX, 4, true);
    in_truong(d0, "parent_offset", OFFSET_OF_PARENT_OFFSET, 2, true);
    in_truong(d0, "flags", OFFSET_OF_FLAGS, 1, true);
    in_truong(d0, "size", OFFSET_OF_DATA_SIZE, 2, true);
    in_truong(d0, "body (du lieu)", 88, 963, false);
    in_truong(d0, "chained_merkle_root", 1051, 32, false);
    in_truong(d0, "merkle_proof", 1083, 120, false);
    println!("-- shred ma, {} byte, byte variant = {:#04x}", c0.len(), c0[OFFSET_OF_VARIANT]);
    in_truong(c0, "signature", 0, 64, false);
    in_truong(c0, "shred_variant", OFFSET_OF_VARIANT, 1, true);
    in_truong(c0, "slot", OFFSET_OF_SLOT, 8, true);
    in_truong(c0, "index", OFFSET_OF_INDEX, 4, true);
    in_truong(c0, "version", OFFSET_OF_VERSION, 2, true);
    in_truong(c0, "fec_set_index", OFFSET_OF_FEC_SET_INDEX, 4, true);
    in_truong(c0, "num_data_shreds", OFFSET_OF_NUM_DATA_SHREDS, 2, true);
    in_truong(c0, "num_coding_shreds", OFFSET_OF_NUM_CODE_SHREDS, 2, true);
    in_truong(c0, "position", OFFSET_OF_POSITION, 2, true);
    in_truong(c0, "body (ma RS)", 89, 987, false);
    in_truong(c0, "chained_merkle_root", 1076, 32, false);
    in_truong(c0, "merkle_proof", 1108, 120, false);
    println!("shred du lieu 31: index = {}, flags = {:#04x}, size = {}", ds[31].index(), ds[31].payload()[OFFSET_OF_FLAGS], le(&ds[31].payload()[86..88]));
    println!("shred ma 31 (phan tu 63 cua nhom): index = {}, position = {}", ds[63].index(), le(&ds[63].payload()[87..89]));

    println!();
    println!("== cay Merkle cua nhom 0 dung lai tu payload (tien to la va nut cua merkle_tree.rs:20-21)");
    let la = |s: &Shred| -> Hash {
        let p = s.payload();
        let cuoi = p.len() - SIZE_OF_MERKLE_PROOF;
        hashv(&[b"\x00SOLANA_MERKLE_SHREDS_LEAF", &p[64..cuoi]])
    };
    let cay = merkle_tree::MerkleTree::try_new_with_len(ds[..64].iter().map(|s| Ok(la(s))), 64).unwrap();
    println!("so la = 64, so nut = {}", merkle_tree::get_merkle_tree_size(64));
    println!("goc dung lai = {}  (bang r_0: {})", hex(cay.root().as_ref()), *cay.root() == cac_goc[0]);
    for i in [0usize, 31, 32, 63] {
        let s = &ds[i];
        let p = s.payload();
        let proof = &p[p.len() - SIZE_OF_MERKLE_PROOF..];
        let la_i = la(s);
        let kq = merkle_tree::verify_merkle_proof(merkle_tree::hash_as_merkle_proof_entry(&la_i), i, proof, cac_goc[0]);
        let kq_sai = merkle_tree::verify_merkle_proof(merkle_tree::hash_as_merkle_proof_entry(&la_i), i ^ 1, proof, cac_goc[0]);
        println!("la {i:>2} ({}): 20 byte dau cua la = {}, muc proof dau = {}, verify_merkle_proof = {kq:?}; voi chi so {} = {kq_sai:?}",
            if s.is_data() { "du lieu" } else { "ma" }, hex(&la_i.as_ref()[..20]), hex(&proof[..20]), i ^ 1);
    }
    println!("layout::get_merkle_root(payload shred 0) = {}", hex(layout::get_merkle_root(ds[0].payload()).unwrap().as_ref()));
    println!("muc proof dau cua la 0 = 20 byte dau cua la 1: {}", ds[0].payload()[1083..1103] == la(&ds[1]).as_ref()[..20]);

    println!();
    println!("== cat noi tiep hai lan (nhu BroadcastStage: moi component mot lan goi, chi so va chained root noi tiep)");
    let a = cat(&du_lieu(100), false, goc_dau(), 0, 0);
    let goc_a = a.last().unwrap().merkle_root().unwrap();
    let b = cat(&du_lieu(30_817), true, goc_a, 32, 32);
    println!("lan 1: D = 100, {} shred, fec_set_index = {}, flags shred 31 = {:#04x}", a.len(), a[0].fec_set_index(), a[31].payload()[OFFSET_OF_FLAGS]);
    println!("lan 2: D = 30817, {} shred, fec_set_index = {:?}, chained root nhom dau = goc lan 1: {}",
        b.len(), b.iter().map(Shred::fec_set_index).collect::<std::collections::BTreeSet<_>>(), b[0].chained_merkle_root().unwrap() == goc_a);
    println!("   flags shred du lieu 95 (cuoi) = {:#04x}", b.iter().filter(|s| s.is_data()).last().unwrap().payload()[OFFSET_OF_FLAGS]);

    println!();
    println!("== bai toan 1: D = 1.000.000 byte entry");
    let ds = cat(&du_lieu(1_000_000), true, goc_dau(), 0, 0);
    let nhom = ds.len() / 64;
    let (dl, ma) = (ds.iter().filter(|s| s.is_data()).count(), ds.iter().filter(|s| s.is_code()).count());
    let day: usize = ds.iter().map(|s| s.payload().len()).sum();
    println!("ceil(1000000 / 30816) = {} nhom; {} shred = {dl} du lieu + {ma} ma", nhom, ds.len());
    println!("byte tren day = {dl} x 1203 + {ma} x 1228 = {day} ({:.3} lan D)", day as f64 / 1e6);
    println!("dem = {nhom} x 30816 - 1000000 = {} byte ({:.3}% suc chua)", nhom * 30_816 - 1_000_000, 100.0 * (nhom * 30_816 - 1_000_000) as f64 / (nhom * 30_816) as f64);
    let cuoi: Vec<&Shred> = ds[ds.len() - 64..].iter().filter(|s| s.is_data()).collect();
    let kich: Vec<usize> = cuoi.iter().map(|s| s.data().unwrap().len()).collect();
    println!("nhom cuoi: {} shred day 963 byte, 1 shred {} byte, {} shred rong (size = 88)",
        kich.iter().filter(|&&k| k == 963).count(), kich.iter().find(|&&k| k != 963 && k != 0).unwrap_or(&0), kich.iter().filter(|&&k| k == 0).count());
    println!("chi so shred du lieu lon nhat = {}; tran 16.384 shred du lieu moi slot 200 ms ung voi {} nhom = {} byte", dl - 1, 16_384 / 32, 16_384 / 32 * 30_816);
    let _ = shred::MAX_DATA_SHREDS_PER_SLOT;
}
