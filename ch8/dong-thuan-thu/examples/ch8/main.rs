//! Các ví dụ chương 8 gộp trong một tệp chạy (mỗi tệp chạy liên kết toàn bộ solana-core, khoảng
//! 450 MB ở bản debug). Tham số đầu là tên ví dụ:
//!   poh_agave | thap_agave | nguong_agave | genesis_agave | tick_alpenglow | doi_chieu <thư mục kết quả>
mod doi_chieu;
mod genesis_agave;
mod nguong_agave;
mod poh_agave;
mod thap_agave;
mod tick_alpenglow;

fn main() {
    let ts: Vec<String> = std::env::args().collect();
    match ts.get(1).map(String::as_str) {
        Some("poh_agave") => poh_agave::chay(),
        Some("thap_agave") => thap_agave::chay(),
        Some("nguong_agave") => nguong_agave::chay(),
        Some("genesis_agave") => genesis_agave::chay(),
        Some("tick_alpenglow") => tick_alpenglow::chay(),
        Some("doi_chieu") => doi_chieu::chay(ts.get(2).expect("tham so thu hai: thu muc ket qua")),
        // Hai kịch bản ngắn cho vet_poh.sh (gdb).
        Some("vet_poh") => {
            let h0 = dong_thuan_thu::hat_giong();
            let s = dong_thuan_thu::slot_mot_lan_ghi();
            println!("bat dau kiem");
            let es = dong_thuan_thu::slot_entry_that();
            use solana_entry::entry::Entry;
            let mut prev = h0;
            let kq: Vec<bool> = es.iter().map(|e: &Entry| { let ok = e.verify(&prev); prev = e.hash; ok }).collect();
            println!("slot {} entry; Entry::verify: {kq:?}", s.muc.len());
        }
        Some("vet_thap") => {
            let mut t = solana_core::consensus::Tower::default();
            let kq = dong_thuan_thu::bo_phieu(&mut t, &[1, 2, 3, 4, 9]);
            println!("thap cuoi: {}", dong_thuan_thu::in_thap(&kq[4].1));
        }
        _ => {
            eprintln!("dung: ch8 <poh_agave|thap_agave|nguong_agave|genesis_agave|tick_alpenglow|doi_chieu THU_MUC>");
            std::process::exit(2);
        }
    }
}
