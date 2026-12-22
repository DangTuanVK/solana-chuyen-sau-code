//! Chương 6: phí và kích thước của heap. Chương trình `toi-thieu` (3 lệnh) và một chương
//! trình hợp ngữ ghi 8 byte vào cuối heap, chạy kèm lệnh ComputeBudget RequestHeapFrame với
//! nhiều kích thước; đối chiếu `calculate_heap_cost` (agave/program-runtime/src/vm.rs:36–47).
//! Dùng: cargo run --example heap -- <đường dẫn tới toi_thieu.so>
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_program_runtime::{__private::calculate_heap_cost, execution_budget::SVMTransactionExecutionCost},
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{
        KetQua, MoiTruong,
        may_ao::{cau_hinh_agave, hop_dich_thanh_elf},
    },
};

const KIB: u32 = 1024;

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn tệp .so");
    let elf = std::fs::read(&duong_dan).unwrap();
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let toi_thieu = Pubkey::new_from_array([9; 32]);
    mt.trien_khai(toi_thieu, &elf);
    let gia = SVMTransactionExecutionCost::default().heap_cost;
    println!("heap_cost = {gia} CU moi trang 32 KiB sau trang dau; lenh ComputeBudget tinh 150 CU");

    let chay = |ct: Pubkey, heap: Option<u32>| -> KetQua {
        let mut ds = vec![];
        if let Some(h) = heap {
            ds.push(ComputeBudgetInstruction::request_heap_frame(h));
        }
        ds.push(Instruction::new_with_bytes(ct, &[], vec![]));
        let gd = Transaction::new_signed_with_payer(&ds, Some(&a.pubkey()), &[&a], mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };

    println!("== toi-thieu (3 lenh) kem RequestHeapFrame");
    let kq = chay(toi_thieu, None);
    println!("  khong co lenh RequestHeapFrame (heap 32 KiB): {:?} cu={} = 3 lenh", kq.trang_thai, kq.don_vi_tinh_toan);
    for heap in [32 * KIB, 33 * KIB, 64 * KIB, 65 * KIB, 128 * KIB, 256 * KIB] {
        let kq = chay(toi_thieu, Some(heap));
        let phi = calculate_heap_cost(heap, gia);
        println!("  heap {} KiB ({heap} byte): {:?} cu={} = 150 + {phi} + 3 | calculate_heap_cost = (ceil({heap}/32768) - 1) x {gia} = {phi} | {}",
            heap / KIB, kq.trang_thai, kq.don_vi_tinh_toan,
            if kq.don_vi_tinh_toan == 150 + phi + 3 { "khop" } else { "LECH" });
    }
    println!("== gia tri khong hop le (phai la boi cua 1024 trong [32 KiB, 256 KiB])");
    for heap in [31 * KIB, 32 * KIB + 1, 257 * KIB, 0] {
        let kq = chay(toi_thieu, Some(heap));
        println!("  heap {heap} byte: {:?} loai={} cu={} phi={}", kq.trang_thai, kq.loai, kq.don_vi_tinh_toan, kq.phi.total_fee());
    }

    println!("== vung heap thuc su duoc anh xa: ghi 8 byte tai 0x3_0000_0000 + vi_tri (chuong trinh 4 lenh)");
    let mut so = 50u8;
    for (heap, vi_tri) in [
        (None, 32 * KIB - 8),
        (None, 32 * KIB - 7),
        (Some(64 * KIB), 64 * KIB - 8),
        (Some(64 * KIB), 64 * KIB),
        (Some(256 * KIB), 256 * KIB - 8),
        (Some(256 * KIB), 256 * KIB),
    ] {
        let nguon = format!("lddw r1, {:#x}\nstxdw [r1+0], r1\nmov64 r0, 0\nexit", 0x3_0000_0000u64 + vi_tri as u64);
        let elf = hop_dich_thanh_elf(&nguon, &[], cau_hinh_agave()).unwrap();
        so += 1;
        let ct = Pubkey::new_from_array([so; 32]);
        mt.trien_khai(ct, &elf);
        let kq = chay(ct, heap);
        println!("  heap {} KiB, vi_tri {vi_tri}: {:?} cu={} | {}", heap.unwrap_or(32 * KIB) / KIB, kq.trang_thai, kq.don_vi_tinh_toan,
            kq.nhat_ky.last().map(|s| s.split_once(' ').map(|x| x.1).unwrap_or(s).split_once(' ').map(|x| x.1).unwrap_or(s).to_string()).unwrap_or_default());
    }
}
