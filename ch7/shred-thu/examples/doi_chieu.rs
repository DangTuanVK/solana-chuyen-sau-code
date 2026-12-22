//! Chương 7: đối chiếu các tệp kết quả của phần Python (mô phỏng của sách) với mã thật của
//! Agave v4.5.0 và crate reed-solomon-erasure 6.0.0. Giá trị mong đợi đọc từ thư mục kết quả.
//!   doi_chieu <thư mục ket-qua>
use {
    reed_solomon_erasure::galois_8::ReedSolomon,
    shred_thu::*,
    solana_hash::Hash,
    solana_ledger::shred::{ProcessShredsStats, Shredder, merkle_tree::{MerkleTree, hash_as_merkle_proof_entry, verify_merkle_proof}},
    solana_sha256_hasher::{hash, hashv},
    solana_signer::Signer,
};

/// Chuỗi hex (bỏ dấu cách) đứng sau dấu "= " cuối cùng, trước phần chú thích, của dòng đầu
/// tiên bắt đầu bằng `khoa`.
fn tim(van_ban: &Option<String>, khoa: &str) -> Option<String> {
    let dong = van_ban.as_ref()?.lines().find(|d| d.starts_with(khoa))?;
    let sau = &dong[khoa.len()..];
    let sau = sau.rsplit_once("= ").map(|x| x.1).unwrap_or(sau);
    let gt: String = sau.split("  ").next()?.chars().filter(|c| c.is_ascii_hexdigit()).collect();
    (!gt.is_empty()).then_some(gt)
}

fn so(ten: &str, python: Option<String>, agave: &str) -> bool {
    match python {
        Some(p) => {
            let khop = p == agave;
            println!("{ten}\n    python: {p}\n    rust  : {agave}\n    khop  : {khop}");
            khop
        }
        None => {
            println!("{ten}\n    python: (khong tim thay trong tep ket qua)\n    rust  : {agave}");
            false
        }
    }
}

fn tu_hex(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}

fn la(du_lieu: &[u8]) -> Hash {
    hashv(&[b"\x00SOLANA_MERKLE_SHREDS_LEAF", du_lieu])
}

fn main() {
    let thu_muc = std::env::args().nth(1).unwrap_or("../ket-qua".to_string());
    let doc = |ten: &str| std::fs::read_to_string(format!("{thu_muc}/{ten}")).ok();
    let (mut khop, mut tong) = (0, 0);
    let mut ghi = |k: bool| {
        tong += 1;
        khop += u32::from(k);
    };

    println!("== rs_4_2.txt: ma (4,2) voi du lieu cua phan Python");
    let t = doc("rs_4_2.txt");
    let d0 = tim(&t, "  d0 = ").map(|s| tu_hex(&s)).unwrap_or(vec![1, 2, 0x80, 0xff]);
    let d1 = tim(&t, "  d1 = ").map(|s| tu_hex(&s)).unwrap_or(vec![5, 6, 0x53, 0xca]);
    println!("du lieu: d0 = {}, d1 = {}", hex(&d0), hex(&d1));
    let rs = ReedSolomon::new(2, 2).unwrap();
    let mut m = vec![d0.clone(), d1.clone(), vec![0; d0.len()], vec![0; d0.len()]];
    rs.encode(&mut m).unwrap();
    ghi(so("manh ma c0", tim(&t, "  c0 = "), &hex(&m[2])));
    ghi(so("manh ma c1", tim(&t, "  c1 = "), &hex(&m[3])));

    println!();
    println!("== rs_64_32.txt: ma tran ma hoa (64,32) va manh ma cua du lieu manh i byte j = (131 i + 7 j + 1) mod 256");
    let t = doc("rs_64_32.txt");
    let rs = ReedSolomon::new(32, 32).unwrap();
    // Ma tran ma hoa: cot j = ket qua ma hoa vecto don vi e_j.
    let cot: Vec<Vec<u8>> = (0..32)
        .map(|j| {
            let mut e: Vec<Vec<u8>> = (0..64).map(|i| vec![u8::from(i == j)]).collect();
            rs.encode(&mut e).unwrap();
            e.iter().map(|x| x[0]).collect()
        })
        .collect();
    let hang = |i: usize| -> Vec<u8> { (0..32).map(|j| cot[j][i]).collect() };
    let hang32 = t.as_ref().and_then(|v| {
        let ds: Vec<&str> = v.lines().collect();
        let i = ds.iter().position(|d| d.contains("hang 32 (manh ma dau tien)"))?;
        Some(ds.get(i + 1)?.chars().filter(|c| c.is_ascii_hexdigit()).collect::<String>())
    });
    ghi(so("hang 32 cua ma tran ma hoa (he so cua manh ma dau)", hang32, &hex(&hang(32))));
    let tat_ca: Vec<u8> = (32..64).flat_map(hang).collect();
    ghi(so("sha256 cua 32 hang ma", tim(&t, "sha256 cua 32 hang ma"), &hex(hash(&tat_ca).as_ref())));
    let mut m: Vec<Vec<u8>> = (0..32usize).map(|i| (0..16usize).map(|j| ((131 * i + 7 * j + 1) % 256) as u8).collect()).collect();
    m.resize(64, vec![0; 16]);
    rs.encode(&mut m).unwrap();
    ghi(so("manh ma c0 (16 byte)", tim(&t, "  c0[0..16]  = "), &hex(&m[32])));
    ghi(so("sha256(c0 || ... || c31)", tim(&t, "  sha256(c0 || c1 || ... || c31) = "), &hex(hash(&m[32..].concat()).as_ref())));
    println!("tong moi hang ma tren GF(2^8) (XOR 32 he so), hang 32..35: {:02x?}  (bang 1: manh ma cua 32 manh du lieu giong nhau bang chinh manh do)",
        (32..36).map(|i| hang(i).iter().fold(0u8, |a, b| a ^ b)).collect::<Vec<_>>());

    println!();
    println!("== merkle_4_la.txt: cay 4 la, la = manh (4 byte) || chained root 32 byte 0, bang MerkleTree::try_new_with_len");
    let t = doc("merkle_4_la.txt");
    let rs = ReedSolomon::new(2, 2).unwrap();
    let mut m = vec![d0.clone(), d1.clone(), vec![0; d0.len()], vec![0; d0.len()]];
    rs.encode(&mut m).unwrap();
    let cac_la: Vec<Hash> = m.iter().map(|x| la(&[x.as_slice(), &[0u8; 32]].concat())).collect();
    let cay = MerkleTree::try_new_with_len(cac_la.iter().copied().map(Ok), 4).unwrap();
    ghi(so("goc r_0 cua cay 4 la", tim(&t, "nut[6] = "), &hex(cay.root().as_ref())));
    let proof: Vec<u8> = cay.make_merkle_proof(2, 4).flat_map(|e| e.unwrap().to_vec()).collect();
    ghi(so("proof cua la 2, muc 0", tim(&t, "  muc 0 = "), &hex(&proof[..20])));
    ghi(so("proof cua la 2, muc 1", tim(&t, "  muc 1 = "), &hex(&proof[20..])));
    println!("verify_merkle_proof(la 2, chi so 2) = {:?}; voi chi so 4 = {:?}",
        verify_merkle_proof(hash_as_merkle_proof_entry(&cac_la[2]), 2, &proof, *cay.root()),
        verify_merkle_proof(hash_as_merkle_proof_entry(&cac_la[2]), 4, &proof, *cay.root()));

    println!();
    println!("== merkle_64_la.txt: nhom FEC 32 + 32 dung dinh dang byte, bang Shredder cua Agave");
    println!("tham so: slot 1, slot cha 0, version 1, reference tick 0, 2.500 byte (byte j = (7 j + 1) mod 256), is_last_in_slot = false, chained root 32 byte 0");
    let t = doc("merkle_64_la.txt");
    let dl: Vec<u8> = (0..2500usize).map(|j| ((7 * j + 1) % 256) as u8).collect();
    let ds = Shredder::new(1, 0, 0, 1)
        .unwrap()
        .make_shreds_from_data_slice(&khoa_lanh_dao(), &dl, false, Hash::default(), 0, 0, &mut ProcessShredsStats::default())
        .unwrap();
    println!("khoa cong khai lanh dao = {}", khoa_lanh_dao().pubkey());
    ghi(so("goc Merkle cua nhom", tim(&t, "goc Merkle cua nhom r = "), &hex(ds[0].merkle_root().unwrap().as_ref())));
    ghi(so("chu ky tren goc", tim(&t, "chu ky tren goc"), &hex(ds[0].signature().as_ref())));
    ghi(so("sha256 payload shred du lieu 0", tim(&t, "shred du lieu 0: 1203 byte, sha256 = "), &hex(hash(ds[0].payload()).as_ref())));
    ghi(so("sha256 payload shred ma 0", tim(&t, "shred ma 0: 1228 byte, sha256 = "), &hex(hash(ds[32].payload()).as_ref())));
    let noi: Vec<u8> = ds.iter().flat_map(|s| s.payload().to_vec()).collect();
    ghi(so("sha256 cua 64 payload noi lien", tim(&t, "sha256 cua 64 payload noi lien = "), &hex(hash(&noi).as_ref())));

    println!();
    println!("== merkle_kep.txt: goc Merkle kep, bang MerkleTree::try_new_with_len nhu standard_broadcast_run.rs:505-518");
    let t = doc("merkle_kep.txt");
    let id_cha = hash(b"khoi cha cua vi du chuong 7");
    let goc: Vec<Hash> = (0..3)
        .map(|i| tim(&t, &format!("goc nhom r_{i} = ")).map(|s| Hash::new_from_array(tu_hex(&s).try_into().unwrap())).unwrap_or_default())
        .collect();
    for n in [3u32, 2] {
        let mut cac_la: Vec<Hash> = goc[..n as usize].to_vec();
        cac_la.push(hashv(&[&99u64.to_le_bytes(), id_cha.as_ref(), &n.to_le_bytes()]));
        let cay = MerkleTree::try_new_with_len(cac_la.iter().copied().map(Ok), cac_la.len()).unwrap();
        ghi(so(&format!("block id cua khoi {n} nhom ({} la)", n + 1), tim(&t, &format!("block id ({n} nhom) = ")), &hex(cay.root().as_ref())));
    }

    println!();
    println!("== tong ket: {khop}/{tong} gia tri cua phan Python trung voi ket qua cua ma Agave va crate reed-solomon-erasure");
}
