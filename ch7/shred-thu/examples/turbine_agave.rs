//! Chương 7: cây Turbine tính bằng mã thật của Agave v4.5.0. `ClusterNodes::get_retransmit_addrs`
//! (turbine/src/cluster_nodes.rs:222) gọi `get_retransmit_peers` (:460) và `get_root_distance`
//! (:609); hai hàm sau là hàm riêng của crate nên ví dụ đọc kết quả của chúng qua địa chỉ TVU
//! của các nút con. Dãy xáo trộn in ra được dựng bằng chính `WeightedShuffle` (gossip) và
//! `ShredId::seed` (ledger) theo cách `get_retransmit_addrs` dùng, sau đó được đối chiếu với
//! kết quả của `get_retransmit_addrs`.
use {
    shred_thu::{SLOT, hex, turbine::*},
    solana_ledger::shred::{ShredId, ShredType},
    solana_net_utils::SocketAddrSpace,
    solana_signer::Signer,
    std::collections::HashMap,
};

fn main() {
    let khong_gian = SocketAddrSpace::Unspecified;

    println!("== phan 1: 12 nut co phan bang nhau (nut 0 la lanh dao, bi loai khoi day), do rong 2");
    let cum = Cum::moi(&[100; 12]);
    let lanh_dao = cum.khoa[0].pubkey();
    let cay: Vec<_> = (0..12).map(|i| cum.cay_cua(i)).collect();
    for (ten, shred) in [("du lieu 0", ShredId::new(SLOT, 0, ShredType::Data)), ("du lieu 1", ShredId::new(SLOT, 1, ShredType::Data)), ("ma 0", ShredId::new(SLOT, 0, ShredType::Code))] {
        let day = cum.day(&shred);
        println!("-- shred {ten} cua slot {SLOT}: hat giong = SHA-256(slot || loai || index || khoa lanh dao) = {}", hex(&shred.seed(&lanh_dao)));
        println!("   day da xao tron (so hieu nut theo vi tri 0..10): {day:?}");
        let mut khop = true;
        for (vt, &nut) in day.iter().enumerate() {
            let (kc, con) = cay[nut].get_retransmit_addrs(&lanh_dao, &shred, 2, &khong_gian).unwrap();
            let con: Vec<usize> = con.iter().map(so_hieu).collect();
            let vt_con: Vec<usize> = con.iter().map(|c| day.iter().position(|x| x == c).unwrap()).collect();
            // Vi tri cha tinh nguoc tu ket qua cua cac nut khac.
            println!("   vi tri {vt:>2} (nut {nut:>2}): root_distance = {kc}, con o vi tri {vt_con:?} (nut {con:?})");
            let mong_doi: Vec<usize> = match vt { 0 => vec![1, 2], 1 => vec![3, 5], 2 => vec![4, 6], 3 => vec![7, 9], 4 => vec![8, 10], _ => vec![] };
            khop &= vt_con == mong_doi;
        }
        println!("   khop cay du kien 0->1,2; 1->3,5; 2->4,6; 3->7,9; 4->8,10: {khop}");
    }
    println!("   lanh dao goi get_retransmit_addrs: {:?}", cay[0].get_retransmit_addrs(&lanh_dao, &ShredId::new(SLOT, 0, ShredType::Data), 2, &khong_gian).map(|_| ()).map_err(|e| e.to_string().replace(&lanh_dao.to_string(), "<lanh dao>")));

    println!();
    println!("== phan 2: cay con theo do rong (15 nut trong cay, vi tri -> cac vi tri con), tu get_retransmit_addrs");
    let cum = Cum::moi(&[100; 16]);
    let lanh_dao = cum.khoa[0].pubkey();
    let cay: Vec<_> = (0..16).map(|i| cum.cay_cua(i)).collect();
    let shred = ShredId::new(SLOT, 0, ShredType::Data);
    let day = cum.day(&shred);
    for do_rong in [1usize, 2, 3, 4] {
        let mut dong = vec![];
        let mut kc_tat_ca = vec![];
        for (vt, &nut) in day.iter().enumerate() {
            let (kc, con) = cay[nut].get_retransmit_addrs(&lanh_dao, &shred, do_rong, &khong_gian).unwrap();
            let vt_con: Vec<usize> = con.iter().map(|c| day.iter().position(|x| *x == so_hieu(c)).unwrap()).collect();
            if !vt_con.is_empty() {
                dong.push(format!("{vt}->{vt_con:?}"));
            }
            kc_tat_ca.push(kc);
        }
        println!("do rong {do_rong}: {}", dong.join("; "));
        println!("           root_distance theo vi tri 0..14: {kc_tat_ca:?}");
    }

    println!();
    println!("== phan 3: 4 nut co phan 50/30/15/5 (nut 1..4) va lanh dao (nut 0, co phan 100): tan suat lam goc qua 10.000 shred");
    let cum = Cum::moi(&[100, 50, 30, 15, 5]);
    let lanh_dao = cum.khoa[0].pubkey();
    let cay: Vec<_> = (0..5).map(|i| cum.cay_cua(i)).collect();
    let mut dem = [[0u32; 4]; 5]; // dem[nut][vi tri]
    let mut khop = true;
    for index in 0..10_000u32 {
        let shred = ShredId::new(SLOT, index, ShredType::Data);
        let day = cum.day(&shred);
        for (vt, &nut) in day.iter().enumerate() {
            dem[nut][vt] += 1;
            let (kc, _) = cay[nut].get_retransmit_addrs(&lanh_dao, &shred, 200, &khong_gian).unwrap();
            khop &= (kc == 0) == (vt == 0);
        }
    }
    println!("root_distance = 0 tu get_retransmit_addrs trung voi vi tri 0 cua day o moi shred: {khop}");
    println!("{:>4} {:>8} {:>10} {:>10} {:>10} {:>10} {:>10}", "nut", "co phan", "vi tri 0", "ti le", "vi tri 1", "vi tri 2", "vi tri 3");
    for (nut, cp) in [(1usize, 50u64), (2, 30), (3, 15), (4, 5)] {
        println!("{nut:>4} {cp:>7}% {:>10} {:>9.2}% {:>10} {:>10} {:>10}", dem[nut][0], f64::from(dem[nut][0]) / 100.0, dem[nut][1], dem[nut][2], dem[nut][3]);
    }
    let dl32 = (0..32u32).filter(|&i| cum.day(&ShredId::new(SLOT, i, ShredType::Data))[0] == 4).count();
    let ma32 = (0..32u32).filter(|&i| cum.day(&ShredId::new(SLOT, i, ShredType::Code))[0] == 4).count();
    println!("nut 5% lam goc trong nhom FEC dau cua slot (32 shred du lieu + 32 shred ma): {} + {} = {} shred (ky vong 64 x 0,05 = 3,2)", dl32, ma32, dl32 + ma32);

    println!();
    println!("== phan 4: 40.202 nut co phan bang nhau (lanh dao + 1 + 200 + 40.000), do rong 200");
    let n = 40_202usize;
    let cum = Cum::moi(&vec![100; n]);
    let lanh_dao = cum.khoa[0].pubkey();
    let shred = ShredId::new(SLOT, 0, ShredType::Data);
    let day = cum.day(&shred);
    println!("so nut trong day (khong ke lanh dao) = {}", day.len());
    for vt in [0usize, 1, 137, 200, 201, 337, 40_200] {
        let nut = day[vt];
        let (kc, con) = cum.cay_cua(nut).get_retransmit_addrs(&lanh_dao, &shred, 200, &khong_gian).unwrap();
        let vt_cua: HashMap<usize, usize> = day.iter().enumerate().map(|(v, &x)| (x, v)).collect();
        let vt_con: Vec<usize> = con.iter().map(|c| vt_cua[&so_hieu(c)]).collect();
        let buoc: Vec<usize> = vt_con.windows(2).map(|w| w[1] - w[0]).collect();
        let deu = buoc.iter().all(|&b| Some(&b) == buoc.first());
        println!("vi tri {vt:>5}: root_distance = {kc}, so con = {:>3}, con dau = {:?}, con cuoi = {:?}, buoc = {:?} (deu: {deu})",
            vt_con.len(), vt_con.first(), vt_con.last(), buoc.first());
    }
    println!("vi tri 137: cha la vi tri 0 (137 <= 200 nen thuoc tang 1); con = 200 + 137, 400 + 137, ..., 40000 + 137.");
    println!("so nut theo root_distance trong cay day: 1 + 200 + 40000 = {}", 1 + 200 + 200 * 200);
}
