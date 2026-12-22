//! Chương 7: chương trình nhỏ cho vet_shred.sh (gdb).
//!   vet_cat cat        cắt 30.817 byte thành 2 nhóm FEC
//!   vet_cat khoi_phuc  bỏ 5 shred dữ liệu của nhóm mẫu và khôi phục
use {
    shred_thu::*,
    solana_ledger::shred::filter::{ShredRecoveryContext, new_dummy_retransmit_sender},
};

fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("cat") => {
            let ds = cat(&du_lieu(30_817), true, goc_dau(), 0, 0);
            println!("GT so shred = {}, so nhom = {}", ds.len(), ds.len() / 64);
        }
        Some("khoi_phuc") => {
            let goc = nhom_mau();
            let mut ngu_canh = ShredRecoveryContext::new(
                new_dummy_retransmit_sender(),
                ngan_hang_goc(&[agave_feature_set::stricter_shred_validation::id()]),
                PHIEN_BAN,
            );
            let con: Vec<_> = goc.iter().enumerate().filter(|(i, _)| !(3..8).contains(i)).map(|(_, s)| s.clone()).collect();
            let (mut ds, mut dl) = (vec![], vec![]);
            println!("GT bat dau khoi phuc");
            let kq = ngu_canh.recover(con, &mut ds, &mut dl);
            println!("GT ket qua = {kq:?}, dung lai {} shred", ds.len());
        }
        _ => eprintln!("dung: vet_cat cat | khoi_phuc"),
    }
}
