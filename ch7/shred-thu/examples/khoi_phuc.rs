//! Chương 7: khôi phục một nhóm FEC bằng `ShredRecoveryContext::recover` của Agave v4.5.0
//! (-> `merkle::rebuild_erasure_batch_with_buffer`), và phản ứng khi một byte bị sửa.
use {
    shred_thu::*,
    solana_ledger::shred::{
        Payload, Shred, layout,
        filter::{ShredRecoveryContext, new_dummy_retransmit_sender},
    },
    solana_signer::Signer,
};

fn ngu_canh() -> ShredRecoveryContext {
    ShredRecoveryContext::new(new_dummy_retransmit_sender(), ngan_hang_goc(&[agave_feature_set::stricter_shred_validation::id()]), PHIEN_BAN)
}

/// Bỏ các shred có vị trí trong `mat` (0..31 dữ liệu, 32..63 mã), khôi phục và so với bản gốc.
fn thu(ten: &str, goc: &[Shred], mat: &[usize]) {
    let con: Vec<Shred> = goc.iter().enumerate().filter(|(i, _)| !mat.contains(i)).map(|(_, s)| s.clone()).collect();
    let (mut ds, mut dl) = (Vec::<Payload>::new(), Vec::<Shred>::new());
    let kq = ngu_canh().recover(con, &mut ds, &mut dl);
    let mat_dl = mat.iter().filter(|&&i| i < 32).count();
    // Moi payload dung lai phai trung tung byte voi shred goc cung loai, cung chi so.
    let trung = ds.iter().filter(|p| goc.iter().any(|s| s.payload().as_ref() == p.as_ref())).count();
    println!("mat {:>2} shred ({ten}; {mat_dl} du lieu + {} ma): ket qua = {kq:?}; dung lai {} shred ({} du lieu), trung tung byte voi ban goc: {trung}/{}",
        mat.len(), mat.len() - mat_dl, ds.len(), dl.len(), ds.len());
}

fn main() {
    let goc = nhom_mau();
    let pk = khoa_lanh_dao().pubkey();
    println!("nhom FEC mau: D = 30.816 byte, {} shred, goc Merkle = {}", goc.len(), hex(goc[0].merkle_root().unwrap().as_ref()));
    println!("vi tri 0..31 la shred du lieu, 32..63 la shred ma; ngu canh: ngan hang goc slot 0, cong stricter_shred_validation tat");
    println!();
    println!("== bo k shred va goi ShredRecoveryContext::recover");
    thu("shred du lieu 5", &goc, &[5]);
    thu("shred ma 40", &goc, &[40]);
    thu("du lieu 0..15", &goc, &(0..16).collect::<Vec<_>>());
    thu("moi shred du lieu", &goc, &(0..32).collect::<Vec<_>>());
    thu("moi shred ma", &goc, &(32..64).collect::<Vec<_>>());
    thu("vi tri chan", &goc, &(0..64).step_by(2).collect::<Vec<_>>());
    thu("(7 i + 3) mod 64 < 32", &goc, &(0..64).filter(|i| (7 * i + 3) % 64 < 32).collect::<Vec<_>>());
    thu("du lieu 0..31 va ma 32", &goc, &(0..33).collect::<Vec<_>>());
    thu("vi tri chan va vi tri 1", &goc, &(0..64).filter(|i| i % 2 == 0 || *i == 1).collect::<Vec<_>>());
    thu("khong mat shred nao", &goc, &[]);

    println!();
    println!("== sua mot byte cua shred du lieu 3 (XOR 0x01), sau do kiem tung buoc");
    println!("   buoc 1 = Shred::new_from_serialized_shred (phan tich va sanitize); buoc 2 = goc Merkle tinh lai tu proof so voi goc that;");
    println!("   buoc 3 = Shred::verify (chu ky lanh dao tren goc tinh lai); buoc 4 = recover voi 31 shred du lieu dung + shred sua + shred ma 32..63 bi bo");
    for (ten, vt) in [
        ("than, byte 500", 500usize),
        ("header: index, byte 73", 73),
        ("header: flags, byte 85", 85),
        ("chained merkle root, byte 1060", 1060),
        ("merkle proof, byte 1090", 1090),
        ("chu ky, byte 10", 10),
    ] {
        let mut b = goc[3].payload().to_vec();
        b[vt] ^= 1;
        let s = Shred::new_from_serialized_shred(b.clone());
        let b1 = match &s {
            Ok(_) => "Ok".to_string(),
            Err(e) => format!("Err({e:?})"),
        };
        let goc_lai = layout::get_merkle_root(&b);
        let b2 = goc_lai == Some(goc[0].merkle_root().unwrap());
        let b3 = s.as_ref().map(|s| s.verify(&pk)).unwrap_or(false);
        let b4 = match s {
            Ok(s) => {
                // 32 shred: 31 shred du lieu dung, shred da sua; khong co shred ma nao.
                let mut con: Vec<Shred> = goc[..32].to_vec();
                con[3] = s;
                let (mut ds, mut dl) = (vec![], vec![]);
                let kq = ngu_canh().recover(con, &mut ds, &mut dl);
                format!("{kq:?}, dung lai {}", ds.len())
            }
            Err(_) => "-".to_string(),
        };
        println!("sua {ten:<32}: buoc 1 = {b1}; buoc 2 goc khop = {b2}; buoc 3 chu ky = {b3}; buoc 4 = {b4}");
    }

    println!();
    println!("== sua mot byte than cua shred du lieu 3, bo shred du lieu 4: 31 du lieu (1 sai) + 32 ma");
    let mut b = goc[3].payload().to_vec();
    b[500] ^= 1;
    match Shred::new_from_serialized_shred(b) {
        Ok(s) => {
            let mut con: Vec<Shred> = goc.to_vec();
            con[3] = s;
            con.remove(4);
            let (mut ds, mut dl) = (vec![], vec![]);
            let kq = ngu_canh().recover(con, &mut ds, &mut dl);
            println!("ket qua = {kq:?}, dung lai {} shred", ds.len());
        }
        Err(e) => println!("khong phan tich duoc: {e:?}"),
    }
    println!();
    println!("== tron shred cua hai nhom khac nhau (31 shred cua nhom mau + 1 shred cua nhom khac cung slot, cung fec_set_index, khac du lieu)");
    let khac = cat(&du_lieu(30_000), true, goc_dau(), 0, 0);
    let mut con: Vec<Shred> = goc[..31].to_vec();
    con.push(khac[40].clone());
    let (mut ds, mut dl) = (vec![], vec![]);
    println!("ket qua = {:?}", ngu_canh().recover(con, &mut ds, &mut dl));
}
