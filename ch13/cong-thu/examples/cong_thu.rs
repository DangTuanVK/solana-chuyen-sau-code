//! Hiệu ứng đo được của hai cổng tính năng chưa bật trên mạng chính (22/12/2026), bằng cách
//! chạy cùng giao dịch trên SVM của Agave v4.5.0 với hai tập cổng:
//!   1. `raise_cpi_nesting_limit_to_8` (SIMD-0268): độ sâu ngăn xếp lệnh tối đa 5 -> 9;
//!   2. `remaining_compute_units_syscall_enabled`: đăng ký syscall sol_remaining_compute_units.
//! Dùng: cargo run --example cong_thu
use {
    agave_feature_set::{raise_cpi_nesting_limit_to_8, remaining_compute_units_syscall_enabled},
    cong_thu::*,
    solana_program_runtime::execution_budget::{
        DEFAULT_INVOCATION_COST, MAX_INSTRUCTION_STACK_DEPTH, MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268,
    },
    solana_signer::Signer,
};

fn main() {
    println!("# Cong tinh nang chua bat: cung giao dich, hai tap cong, SVM cua Agave v4.5.0 (svm-thu)");
    println!("# tap A = 262 cong da bat tren mang chinh (slot 484.308.550, 22/12/2026); tap B = A + mot cong.");
    let de_quy = elf("de_quy.so");
    println!("\n## 1. raise_cpi_nesting_limit_to_8 = {} (SIMD-0268)", raise_cpi_nesting_limit_to_8::id());
    println!("hang so: MAX_INSTRUCTION_STACK_DEPTH = {MAX_INSTRUCTION_STACK_DEPTH}, MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268 = {MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268}, phi CPI co so = {DEFAULT_INVOCATION_COST} CU");
    println!("chuong trinh de_quy ({} byte, SBPF v3) tu goi cheo; do sau d = lenh muc giao dich + (d - 1) loi goi cheo", de_quy.len());
    println!("{:>6} | {:<40} {:>7} | {:<40} {:>7}", "do sau", "tap A (mang chinh)", "CU", "tap B (A + cong)", "CU");
    let (mut sau_a, mut sau_b) = (0, 0);
    let (a, b) = (moi_truong(&[]), moi_truong(&[raise_cpi_nesting_limit_to_8::id()]));
    for mt in [&a, &b] {
        mt.nap(nguoi_tra_phi().pubkey(), 1_000_000_000);
        mt.trien_khai(P, &de_quy);
    }
    println!("  (cong dang bat trong tap A: {} ; trong tap B: {})", a.cong.snapshot().raise_cpi_nesting_limit_to_8, b.cong.snapshot().raise_cpi_nesting_limit_to_8);
    for d in 1..=10u8 {
        let (ka, kb) = (goi_sau(&a, d), goi_sau(&b, d));
        if ka.trang_thai.is_ok() { sau_a = d; }
        if kb.trang_thai.is_ok() { sau_b = d; }
        println!("{d:>6} | {:<40} {:>7} | {:<40} {:>7}", ket_cuc(&ka), ka.don_vi_tinh_toan, ket_cuc(&kb), kb.don_vi_tinh_toan);
    }
    println!("do sau lon nhat thanh cong: tap A = {sau_a} ; tap B = {sau_b}");
    let (k1, k5, k9) = (goi_sau(&b, 1).don_vi_tinh_toan, goi_sau(&b, 5).don_vi_tinh_toan, goi_sau(&b, 9).don_vi_tinh_toan);
    println!("CU moi tang them (tap B): ({k9} - {k5}) / 4 = {} = {DEFAULT_INVOCATION_COST} (phi CPI) + {} (lenh may ao cua mot tang) ; tang cuoi = {k1}",
        (k9 - k5) / 4, (k9 - k5) / 4 - DEFAULT_INVOCATION_COST);
    let nhat_ky = goi_sau(&a, 6).nhat_ky;
    println!("nhat ky cua lan goi that bai o tap A (do sau 6), 3 dong cuoi:");
    for dong in nhat_ky.iter().rev().take(3).rev() {
        println!("  | {dong}");
    }

    let cu = elf("cu_con_lai.so");
    println!("\n## 2. remaining_compute_units_syscall_enabled = {}", remaining_compute_units_syscall_enabled::id());
    println!("chuong trinh cu_con_lai ({} byte, SBPF v3) goi syscall sol_remaining_compute_units va tra ket qua qua return data", cu.len());
    for (ten, them) in [("tap A (mang chinh)", vec![]), ("tap B (A + cong)", vec![remaining_compute_units_syscall_enabled::id()])] {
        let mt = moi_truong(&them);
        mt.nap(nguoi_tra_phi().pubkey(), 1_000_000_000);
        mt.trien_khai(R, &cu);
        let kq = chay(&mt, R, &[], &[]);
        let tra_ve = kq.du_lieu_tra_ve.as_ref().map(|(_, d)| u64::from_le_bytes(d[..8].try_into().unwrap()));
        println!("  {ten}: {} ; CU = {} ; gia tri syscall tra ve = {:?}", ket_cuc(&kq), kq.don_vi_tinh_toan, tra_ve);
        for dong in &kq.nhat_ky {
            println!("    | {dong}");
        }
    }
}
