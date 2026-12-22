//! Các ví dụ chương 9 gộp trong một tệp chạy (mỗi tệp chạy liên kết solana-runtime, solana-ledger,
//! solana-rpc: vài trăm MB ở bản debug). Tham số đầu là tên ví dụ:
//!   phieu_chung_chi | pool_kich_ban | lich_su_phieu | parent_ready | bo_hen_gio | mau_thuan
//!   | doi_chieu <thư mục kết quả> | vet_votor
mod bo_hen_gio;
mod doi_chieu;
mod lich_su_phieu;
mod mau_thuan;
mod parent_ready;
mod phieu_chung_chi;
mod pool_kich_ban;

fn main() {
    // Nhật ký của Agave (info!/warn!) chỉ hiện khi đặt RUST_LOG; kết quả của ví dụ in ra stdout.
    if std::env::var("RUST_LOG").is_ok() {
        agave_logger::setup();
    }
    let ts: Vec<String> = std::env::args().collect();
    match ts.get(1).map(String::as_str) {
        Some("phieu_chung_chi") => phieu_chung_chi::chay(),
        Some("pool_kich_ban") => pool_kich_ban::chay(),
        Some("lich_su_phieu") => lich_su_phieu::chay(),
        Some("parent_ready") => parent_ready::chay(),
        Some("bo_hen_gio") => bo_hen_gio::chay(),
        Some("mau_thuan") => mau_thuan::chay(),
        Some("doi_chieu") => doi_chieu::chay(ts.get(2).expect("tham so thu hai: thu muc ket qua")),
        // Kịch bản ngắn cho vet_votor.sh (gdb): kịch bản 1 nhánh chốt chậm.
        Some("vet_votor") => {
            votor_thu::kich_ban::tom_tat(&votor_thu::kich_ban::kich_ban_1(false));
        }
        _ => {
            eprintln!(
                "dung: ch9 <phieu_chung_chi|pool_kich_ban|lich_su_phieu|parent_ready|bo_hen_gio|mau_thuan|doi_chieu THU_MUC|vet_votor>"
            );
            std::process::exit(2);
        }
    }
}
