//! Các ví dụ chương 10 gộp trong một tệp chạy (tệp chạy liên kết toàn bộ solana-runtime: vài trăm
//! MB ở bản debug). Tham số đầu là tên ví dụ:
//!   kich_hoat | lich_lanh_dao | lam_phat | vat | thuong_slot | phan_vung | ranh_gioi_epoch | phi
//!   | doi_chieu <thư mục kết quả> | vet_kinh_te
mod doi_chieu;
mod kich_hoat;
mod lam_phat;
mod lich_lanh_dao;
mod phan_vung;
mod phi;
mod ranh_gioi_epoch;
mod thuong_slot;
mod vat;

fn main() {
    // Nhật ký của Agave (info!/warn!) chỉ hiện khi đặt RUST_LOG; kết quả của ví dụ in ra stdout.
    if std::env::var("RUST_LOG").is_ok() {
        agave_logger::setup();
    }
    let ts: Vec<String> = std::env::args().collect();
    match ts.get(1).map(String::as_str) {
        Some("kich_hoat") => kich_hoat::chay(),
        Some("lich_lanh_dao") => lich_lanh_dao::chay(),
        Some("lam_phat") => lam_phat::chay(),
        Some("vat") => vat::chay(),
        Some("thuong_slot") => thuong_slot::chay(),
        Some("phan_vung") => phan_vung::chay(),
        Some("ranh_gioi_epoch") => ranh_gioi_epoch::chay(),
        Some("phi") => phi::chay(),
        Some("doi_chieu") => doi_chieu::chay(ts.get(2).expect("tham so thu hai: thu muc ket qua")),
        // Kịch bản cho vet_kinh_te.sh (gdb): cùng các ranh giới epoch với ranh_gioi_epoch.
        Some("vet_kinh_te") => ranh_gioi_epoch::chay(),
        _ => {
            eprintln!(
                "dung: ch10 <kich_hoat|lich_lanh_dao|lam_phat|vat|thuong_slot|phan_vung|ranh_gioi_epoch|phi|doi_chieu THU_MUC|vet_kinh_te>"
            );
            std::process::exit(2);
        }
    }
}
