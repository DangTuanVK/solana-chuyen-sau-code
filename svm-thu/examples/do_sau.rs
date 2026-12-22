//! Độ sâu ngăn xếp lệnh và quy tắc gọi lại (reentrancy), đo bằng chương trình `de-quy`
//! (SBPF v3) triển khai ở hai địa chỉ P và Q. Dữ liệu lệnh [con_lai, che_do]: chương trình
//! gọi chéo tiếp khi con_lai > 0; che_do 0 gọi chính mình, che_do 1 gọi chương trình kia.
//! Dùng: cargo run --example do_sau -- <đường dẫn tới de_quy.so>
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_program_runtime::execution_budget::{
        MAX_INSTRUCTION_STACK_DEPTH, MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268,
        SVMTransactionExecutionCost,
    },
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{KetQua, MoiTruong, in_ket_qua},
};

/// Các cặp (đã dùng, còn lại lúc vào) của dòng "consumed X of Y"; tầng sâu nhất in trước.
fn cu_theo_nhat_ky(kq: &KetQua) -> Vec<(u64, u64)> {
    kq.nhat_ky
        .iter()
        .filter_map(|d| {
            let (_, sau) = d.split_once(" consumed ")?;
            let mut tu = sau.split(' ');
            let dung = tu.next()?.parse().ok()?;
            let con = tu.nth(1)?.parse().ok()?;
            Some((dung, con))
        })
        .collect()
}

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn de_quy.so");
    let elf = std::fs::read(&duong_dan).unwrap();
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let p = Pubkey::new_from_array([0x52; 32]);
    let q = Pubkey::new_from_array([0x53; 32]);
    mt.trien_khai(p, &elf);
    mt.trien_khai(q, &elf);
    let gia = SVMTransactionExecutionCost::default();
    let cong_0268 = mt.cong.snapshot().raise_cpi_nesting_limit_to_8;
    println!("de_quy.so: {} byte; P = {p}; Q = {q}", elf.len());
    println!(
        "gioi han do sau ngan xep lenh: {MAX_INSTRUCTION_STACK_DEPTH} (SIMD-0268: {MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268}, cong raise_cpi_nesting_limit_to_8 dang bat: {cong_0268}); invoke_units={}",
        gia.invoke_units
    );

    let chay = |ct: Pubkey, tai_khoan: &[Pubkey], con_lai: u8, che_do: u8, gioi_han: Option<u32>| {
        let mut ds = vec![];
        if let Some(g) = gioi_han {
            ds.push(ComputeBudgetInstruction::set_compute_unit_limit(g));
        }
        ds.push(Instruction::new_with_bytes(
            ct,
            &[con_lai, che_do],
            tai_khoan.iter().map(|k| AccountMeta::new_readonly(*k, false)).collect(),
        ));
        let gd = Transaction::new_signed_with_payer(&ds, Some(&a.pubkey()), &[&a], mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };

    // 1. P tự gọi mình: con_lai = k cho k lời gọi chéo, tức độ sâu k + 1.
    println!("== 1. P tu goi minh (che_do 0), lenh kem tai khoan [P]");
    let mut bang = vec![format!("{:>7} | {:>7} | {:<34} | {:>6} | CU tung tang (tang 1 truoc)", "con_lai", "do sau", "ket qua", "CU")];
    let mut cu_cuoi = 0;
    for con_lai in 0..=5u8 {
        let kq = chay(p, &[p], con_lai, 0, None);
        if con_lai >= 4 {
            print!("{}", in_ket_qua(&format!("tu_goi con_lai={con_lai}"), &kq));
        }
        // CU riêng của một tầng = số đã dùng của tầng đó − số đã dùng của tầng dưới − phí CPI.
        let mut cu = cu_theo_nhat_ky(&kq);
        cu.reverse(); // tầng 1 trước
        let rieng: Vec<String> = (0..cu.len())
            .map(|i| match cu.get(i + 1) {
                Some(duoi) => format!("{}", cu[i].0 - duoi.0 - gia.invoke_units),
                None if kq.trang_thai.is_ok() => format!("{}", cu[i].0),
                // Tầng sâu nhất của giao dịch lỗi: đã trả phí CPI cho lời gọi bị từ chối.
                None => format!("{}+{}", cu[i].0 - gia.invoke_units, gia.invoke_units),
            })
            .collect();
        let ket_qua = match &kq.trang_thai {
            Ok(()) => "Ok".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!(
            "{con_lai:>7} | {:>7} | {ket_qua:<34} | {:>6} | {}",
            con_lai as usize + 1,
            kq.don_vi_tinh_toan,
            rieng.join(" ")
        ));
        if con_lai == 4 {
            cu_cuoi = kq.don_vi_tinh_toan;
        }
    }
    for d in &bang {
        println!("{d}");
    }
    let kq0 = chay(p, &[p], 0, 0, None).don_vi_tinh_toan;
    println!(
        "do sau 5: {cu_cuoi} = 4 x {} (phi CPI) + 4 x {} (tang co goi cheo) + {kq0} (tang cuoi)",
        gia.invoke_units,
        (cu_cuoi - 4 * gia.invoke_units - kq0) / 4
    );

    // 2. Gọi lại: P -> Q -> P bị từ chối; P -> P -> Q -> Q hợp lệ; P -> P -> Q -> P bị từ chối.
    println!("== 2. goi lai (che_do 1), lenh kem tai khoan [P, Q]");
    let kq = chay(p, &[p, q], 1, 1, None);
    print!("{}", in_ket_qua("P -> Q", &kq));
    let kq = chay(p, &[p, q], 2, 1, None);
    print!("{}", in_ket_qua("P -> Q -> P", &kq));
    // 3. Thiếu tài khoản chương trình đích trong lệnh của bên gọi.
    println!("== 3. P tu goi minh nhung lenh khong kem tai khoan P");
    let kq = chay(p, &[], 1, 0, None);
    print!("{}", in_ket_qua("tu_goi, thieu tai khoan chuong trinh", &kq));
    // 4. Giới hạn CU của giao dịch dùng chung cho mọi tầng: đặt vừa đủ và thiếu 1 CU
    //    (150 CU là của lệnh ComputeBudget đứng trước).
    println!("== 4. gioi han CU");
    let du = chay(p, &[p], 4, 0, Some(cu_cuoi as u32 + 150));
    let thieu = chay(p, &[p], 4, 0, Some(cu_cuoi as u32 + 149));
    for (ten, kq) in [("vua du", &du), ("thieu 1", &thieu)] {
        println!(
            "  gioi han {} ({ten}): {:?}, CU = {}",
            if ten == "vua du" { cu_cuoi + 150 } else { cu_cuoi + 149 },
            kq.trang_thai,
            kq.don_vi_tinh_toan
        );
    }
    print!("{}", in_ket_qua("thieu 1 CU", &thieu));
}
