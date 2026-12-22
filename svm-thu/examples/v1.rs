//! Giao dịch chuyển 0,01 SOL ở ba định dạng legacy, V0 và V1 (SIMD-0385): kích thước trên
//! dây, ngân sách mà runtime suy ra, kết cục và phí.
//!
//! Với V1, giới hạn CU, phí ưu tiên, giới hạn kích thước tài khoản nạp và heap nằm trong
//! cấu hình của message (`solana_message::v1::TransactionConfig`); trường vắng mặt nhận
//! giá trị 0 (heap: 32 KiB), xem agave/runtime-transaction/src/transaction_meta.rs:140–155.
//! Mỗi trường hợp bắt đầu với A có 1 SOL và B chưa tồn tại.
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_message::{
        VersionedMessage,
        v0,
        v1::{self, TransactionConfig},
    },
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    svm_thu::{MoiTruong, in_ket_qua},
};

fn main() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let ngan_sach = [
        ComputeBudgetInstruction::set_compute_unit_limit(1_000),
        ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
    ];
    let co_ngan_sach: Vec<Instruction> =
        ngan_sach.iter().cloned().chain([chuyen.clone()]).collect();

    let legacy = |lenh: &[Instruction]| {
        VersionedTransaction::from(Transaction::new_signed_with_payer(
            lenh,
            Some(&ak),
            &[&a],
            mt.blockhash,
        ))
    };
    let v0 = |lenh: &[Instruction]| {
        let m = v0::Message::try_compile(&ak, lenh, &[], mt.blockhash).unwrap();
        VersionedTransaction::try_new(VersionedMessage::V0(m), &[&a]).unwrap()
    };
    let v1 = |lenh: &[Instruction], cau_hinh: TransactionConfig| {
        let m = v1::Message::try_compile_with_config(&ak, lenh, mt.blockhash, cau_hinh).unwrap();
        VersionedTransaction::try_new(VersionedMessage::V1(m), &[&a]).unwrap()
    };
    let rong = TransactionConfig::empty;

    let truong_hop: Vec<(&str, VersionedTransaction)> = vec![
        ("legacy", legacy(&[chuyen.clone()])),
        ("legacy+2 lenh ngan sach", legacy(&co_ngan_sach)),
        ("v0", v0(&[chuyen.clone()])),
        ("v0+2 lenh ngan sach", v0(&co_ngan_sach)),
        (
            "v1 i: CU+phi (thieu gioi han nap)",
            v1(&[chuyen.clone()], rong().with_compute_unit_limit(1_000).with_priority_fee(2_000)),
        ),
        (
            "v1 i': CU+phi+nap 149",
            v1(
                &[chuyen.clone()],
                rong()
                    .with_compute_unit_limit(1_000)
                    .with_priority_fee(2_000)
                    .with_loaded_accounts_data_size_limit(149),
            ),
        ),
        (
            "v1 i'': CU+phi+nap 148",
            v1(
                &[chuyen.clone()],
                rong()
                    .with_compute_unit_limit(1_000)
                    .with_priority_fee(2_000)
                    .with_loaded_accounts_data_size_limit(148),
            ),
        ),
        (
            "v1 ii: khong dat CU",
            v1(
                &[chuyen.clone()],
                rong().with_priority_fee(2_000).with_loaded_accounts_data_size_limit(149),
            ),
        ),
        (
            "v1 ii': CU 149 (thieu 1)",
            v1(
                &[chuyen.clone()],
                rong().with_compute_unit_limit(149).with_loaded_accounts_data_size_limit(149),
            ),
        ),
        (
            "v1 ii'': CU 150, khong phi uu tien",
            v1(
                &[chuyen.clone()],
                rong().with_compute_unit_limit(150).with_loaded_accounts_data_size_limit(149),
            ),
        ),
        ("v1 iii: cau hinh rong", v1(&[chuyen.clone()], rong())),
        (
            "v1 iv: cau hinh + 2 lenh ngan sach",
            v1(
                &co_ngan_sach,
                rong()
                    .with_compute_unit_limit(600)
                    .with_priority_fee(7)
                    .with_loaded_accounts_data_size_limit(235),
            ),
        ),
        (
            "v1 v: heap 1000 (sai)",
            v1(
                &[chuyen.clone()],
                rong()
                    .with_compute_unit_limit(1_000)
                    .with_loaded_accounts_data_size_limit(149)
                    .with_heap_size(1_000),
            ),
        ),
    ];

    let mut bang = vec![format!(
        "{:<34} | {:>4} | {:>7} | {:>8} | {:<11} | {:>4} | {:>5} | {:>5} | {:>10} | loi",
        "truong hop", "byte", "gh CU", "gh nap", "ket cuc", "CU", "phi", "uu t.", "A sau"
    )];
    let chay = |ten: &str, byte: Vec<u8>, bang: &mut Vec<String>| {
        mt.nap(ak, 1_000_000_000);
        mt.kho.tai_khoan.write().unwrap().remove(&bk);
        // Ngân sách mà runtime suy ra từ giao dịch (trước khi vào SVM).
        let (gh_cu, gh_nap) = match mt.dung_giao_dich(byte.clone()).and_then(|g| mt.ngan_sach_va_phi(&g)) {
            Ok(ns) => (
                ns.budget.compute_unit_limit.to_string(),
                ns.loaded_accounts_data_size_limit.to_string(),
            ),
            Err(_) => ("-".to_string(), "-".to_string()),
        };
        let kich_thuoc = byte.len();
        let dau: Vec<String> = byte.iter().take(8).map(|x| format!("{x:02x}")).collect();
        let kq = &mt.thuc_thi_byte(vec![byte])[0];
        print!("{}", in_ket_qua(ten, kq));
        println!(
            "  kich_thuoc={kich_thuoc} byte, 8 byte dau={} gioi_han_cu={gh_cu} gioi_han_nap={gh_nap}",
            dau.join(" ")
        );
        println!("  so_du: a truoc=1000000000 sau={} b truoc=0 sau={}", mt.so_du(&ak), mt.so_du(&bk));
        let loi = match &kq.trang_thai {
            Ok(()) => "-".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!(
            "{ten:<34} | {kich_thuoc:>4} | {gh_cu:>7} | {gh_nap:>8} | {:<11} | {:>4} | {:>5} | {:>5} | {:>10} | {loi}",
            kq.loai,
            kq.don_vi_tinh_toan,
            kq.phi.transaction_fee(),
            kq.phi.prioritization_fee(),
            mt.so_du(&ak)
        ));
    };
    for (ten, gd) in &truong_hop {
        chay(ten, wincode::serialize(gd).unwrap(), &mut bang);
    }

    // Mặt nạ cấu hình có bit lạ: sửa thẳng byte trên dây. Mặt nạ là 4 byte little-endian
    // ở offset 4 (sau byte 0x81 và 3 byte header). Chữ ký không còn khớp, nhưng giao dịch
    // bị từ chối ở bước sanitize, trước khi kiểm chữ ký.
    let goc = wincode::serialize(&v1(
        &[chuyen.clone()],
        rong().with_compute_unit_limit(1_000).with_loaded_accounts_data_size_limit(149),
    ))
    .unwrap();
    println!("  mat na goc (offset 4..8) = {:02x?}", &goc[4..8]);
    let mut bit_la = goc.clone();
    bit_la[4] |= 0b10_0000; // bit 5: chưa định nghĩa
    chay("v1 vi: mat na co bit 5", bit_la, &mut bang);
    let mut nua_phi = goc.clone();
    nua_phi[4] |= 0b01; // chỉ một trong hai bit của phí ưu tiên
    chay("v1 vii: mat na chi co bit 0", nua_phi, &mut bang);
    // Sửa một byte của số lamport: sanitize qua, chữ ký sai.
    let mut sai_chu_ky = goc.clone();
    let n = sai_chu_ky.len();
    sai_chu_ky[n - 64 - 1] ^= 1;
    chay("v1 viii: sua 1 byte du lieu lenh", sai_chu_ky, &mut bang);

    println!("== bang tong hop (gh = gioi han runtime suy ra; phi = phi co ban; uu t. = phi uu tien)");
    for dong in &bang {
        println!("{dong}");
    }
}
