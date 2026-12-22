//! Tệp chạy của các ví dụ chương 11. Dùng: `cargo run --example ch11 -- <tên>`; tên là một trong
//! `kho_thu::sach::DANH_SACH`, hoặc `doi_chieu <thư mục ket-qua>`.
use kho_thu::sach;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let ten = args.get(1).map(String::as_str).unwrap_or("");
    if ten == "doi_chieu" {
        let mut o = String::new();
        sach::doi_chieu::chay(&mut o, args.get(2).map(String::as_str).unwrap_or("../ket-qua"));
        print!("{o}");
        return;
    }
    if ten == "vet_kho" {
        // Kịch bản cho vet_kho.sh (gdb).
        print!("{}", sach::bam_bank::vet());
        return;
    }
    match sach::chay(ten) {
        Some(o) => print!("{o}"),
        None => {
            eprintln!("dung: ch11 <{}|doi_chieu THU_MUC>", sach::DANH_SACH.join("|"));
            std::process::exit(2);
        }
    }
}
