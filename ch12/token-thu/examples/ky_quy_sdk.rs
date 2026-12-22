//! Chương trình ký quỹ bản SDK (`entrypoint!` + `AccountInfo`, ../../chuong-trinh/ky-quy-sdk) đặt
//! cạnh bản no_std (../../chuong-trinh/ky-quy): cùng hai kịch bản khoi_tao -> nhan và
//! khoi_tao -> huy, cùng giao dịch, cùng p-token của mạng chính. In kích thước ELF, CU từng lệnh,
//! hiệu và tỉ lệ, và so số dư cuối. Dùng: cargo run --example ky_quy_sdk
use token_thu::{kich_ban::Van, *};

/// CU chương trình ký quỹ tự báo trong nhật ký (dòng "consumed" cuối cùng là của lệnh mức giao dịch).
fn cu_chuong_trinh(kq: &svm_thu::KetQua) -> u64 {
    kq.nhat_ky.iter().rev().find_map(|d| {
        d.find("consumed ").map(|i| d[i + 9..].chars().take_while(|c| c.is_ascii_digit()).collect::<String>().parse().unwrap())
    }).unwrap()
}

struct Do { khoi_tao_gd: u64, khoi_tao: u64, nhan: u64, huy: u64, so_du_nhan: Vec<u64>, so_du_huy: Vec<u64>, lamport: Vec<u64> }

fn do_ban(elf: &[u8], token: &[u8]) -> Do {
    let so_du = |v: &Van| vec![v.so_du(&v.seller_x), v.so_du(&v.buyer_x), v.so_du(&v.seller_y), v.so_du(&v.buyer_y), v.so_du(&v.vault.pubkey())];
    let v = Van::dung(elf, token);
    let kq = v.chay(&v.lenh_khoi_tao(), &[&v.state, &v.vault, &v.seller]);
    assert!(kq.trang_thai.is_ok(), "khoi_tao: {:?}", kq.trang_thai);
    let (khoi_tao_gd, khoi_tao) = (kq.don_vi_tinh_toan, cu_chuong_trinh(&kq));
    let kq = v.chay(&[v.lenh_nhan()], &[&v.buyer]);
    assert!(kq.trang_thai.is_ok(), "nhan: {:?}", kq.trang_thai);
    let nhan = kq.don_vi_tinh_toan;
    let so_du_nhan = so_du(&v);
    let lamport = vec![v.mt.so_du(&v.seller.pubkey()), v.mt.so_du(&v.buyer.pubkey()), v.mt.so_du(&v.state.pubkey()), v.mt.so_du(&v.vault.pubkey())];
    let v = Van::moi(elf, token);
    let kq = v.chay(&[v.lenh_huy()], &[&v.seller]);
    assert!(kq.trang_thai.is_ok(), "huy: {:?}", kq.trang_thai);
    Do { khoi_tao_gd, khoi_tao, nhan, huy: kq.don_vi_tinh_toan, so_du_nhan, so_du_huy: so_du(&v), lamport }
}

fn main() {
    let token = elf::p_token();
    let (elf_a, elf_b) = (elf::cua_sach("ky_quy.so"), elf::cua_sach("ky_quy_sdk.so"));
    let (a, b) = (do_ban(&elf_a, &token), do_ban(&elf_b, &token));
    println!("# Chuong trinh ky quy: ban no_std (tu doc vung dau vao, sol_invoke_signed_c) va ban SDK");
    println!("# (entrypoint! + AccountInfo + solana_cpi::invoke_signed), SBPF v3, tren SVM cua Agave v4.5.0");
    println!("# voi p-token cua mang chinh. Cung giao dich, cung tai khoan, cung phep kiem va ma loi.");
    println!("kich thuoc ELF: no_std {} byte ; SDK {} byte ; hieu {:+} byte", elf_a.len(), elf_b.len(), elf_b.len() as i64 - elf_a.len() as i64);
    println!("{:<44} | {:>7} | {:>7} | {:>7} | {:>6}", "lenh (CU)", "no_std", "SDK", "hieu", "ti le");
    for (ten, x, y) in [
        ("khoi_tao, ca giao dich 4 lenh", a.khoi_tao_gd, b.khoi_tao_gd),
        ("khoi_tao, rieng chuong trinh ky quy", a.khoi_tao, b.khoi_tao),
        ("nhan (3 CPI)", a.nhan, b.nhan),
        ("huy (2 CPI)", a.huy, b.huy),
    ] {
        println!("{ten:<44} | {x:>7} | {y:>7} | {:>+7} | {:>6.2}", y as i64 - x as i64, y as f64 / x as f64);
    }
    println!("so du token sau nhan [seller_x, buyer_x, seller_y, buyer_y, kho]: no_std {:?} ; SDK {:?} ; giong nhau: {}", a.so_du_nhan, b.so_du_nhan, a.so_du_nhan == b.so_du_nhan);
    println!("so du token sau huy  [seller_x, buyer_x, seller_y, buyer_y, kho]: no_std {:?} ; SDK {:?} ; giong nhau: {}", a.so_du_huy, b.so_du_huy, a.so_du_huy == b.so_du_huy);
    println!("lamport sau nhan [nguoi ban, nguoi mua, trang thai, kho]: no_std {:?} ; SDK {:?} ; giong nhau: {}", a.lamport, b.lamport, a.lamport == b.lamport);
    println!("ghi chu: phan CPI (946 CU moi lan goi + CU cua p-token: Transfer 76, CloseAccount 118) nhu nhau o hai ban;");
    println!("  hieu CU den tu viec giai tuan tu vung dau vao thanh AccountInfo, cap phat (Vec cua Instruction, Rc<RefCell>)");
    println!("  va kiem muon (borrow) luc chay. Ban SDK dung heap (bump allocator cua entrypoint!); ban no_std khong dung.");
    println!("  Dung luong heap da dung khong do duoc tu ngoai may ao.");
}
