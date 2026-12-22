//! Đo CU của các syscall dẫn xuất địa chỉ và băm bằng chương trình `pda-bam` (SBPF v3).
//! Dùng: cargo run --example pda_cu -- <đường dẫn tới pda_bam.so> [lệnh]
//! Có tham số [lệnh] (0–3) thì chỉ chạy giao dịch đó, không in gì thêm (dùng cho gdb).
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_program_runtime::execution_budget::SVMTransactionExecutionCost,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

/// Giá trị do solders tính (code/ch2/pda.py): seed "vault", program_id = System Program.
const PDA_MONG_DOI: &str = "58CDQ9Qgw1ZPedjaTtwrR2MSG4EmmguHSPE2bFtyfinD";
const BUMP_MONG_DOI: u8 = 254;

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn tệp .so");
    let chi_lenh: Option<u8> = std::env::args().nth(2).map(|s| s.parse().unwrap());
    let elf = std::fs::read(&duong_dan).unwrap();

    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let ct = Pubkey::new_from_array([9; 32]);
    mt.trien_khai(ct, &elf);

    let chay = |lenh: u8, gioi_han: Option<u32>| {
        let mut ds = vec![];
        if let Some(g) = gioi_han {
            ds.push(ComputeBudgetInstruction::set_compute_unit_limit(g));
        }
        ds.push(Instruction::new_with_bytes(ct, &[lenh], vec![]));
        let gd = Transaction::new_signed_with_payer(&ds, Some(&a.pubkey()), &[&a], mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };
    if let Some(lenh) = chi_lenh {
        chay(lenh, None);
        return;
    }

    println!("elf: {} byte", elf.len());
    let nen = chay(255, None);
    print!("{}", in_ket_qua("255_khong_syscall", &nen));

    let tim = chay(0, None);
    print!("{}", in_ket_qua("0_tim_pda_vault", &tim));
    let (_, dl) = tim.du_lieu_tra_ve.clone().expect("lệnh 0 phải có dữ liệu trả về");
    let pda = Pubkey::try_from(&dl[..32]).unwrap();
    println!("  pda={pda} bump={}", dl[32]);
    assert_eq!(pda.to_string(), PDA_MONG_DOI);
    assert_eq!(dl[32], BUMP_MONG_DOI);
    println!("  khop voi solders: {PDA_MONG_DOI}, bump {BUMP_MONG_DOI}");
    println!("  so lan thu = 255 - bump + 1 = {}", 255 - dl[32] as u64 + 1);

    let tao = chay(1, None);
    print!("{}", in_ket_qua("1_tao_pda_vault_254", &tao));
    let (_, dl) = tao.du_lieu_tra_ve.clone().unwrap();
    assert_eq!(Pubkey::try_from(&dl[..]).unwrap(), pda);
    println!("  cung dia chi voi lenh 0: {}", Pubkey::try_from(&dl[..]).unwrap());

    let bam = chay(2, None);
    print!("{}", in_ket_qua("2_sha256_32_byte_0", &bam));

    // 16 seed: mỗi vòng thêm bump thành 17 seed nên không vòng nào thành công.
    let muoi_sau = chay(3, None);
    print!("{}", in_ket_qua("3_tim_pda_16_seed_gioi_han_mac_dinh", &muoi_sau));
    let muoi_sau = chay(3, Some(400_000));
    print!("{}", in_ket_qua("3_tim_pda_16_seed_gioi_han_400000", &muoi_sau));
    // Trừ 150 CU của lệnh ComputeBudget đứng trước trong cùng giao dịch.
    let cu_16 = muoi_sau.don_vi_tinh_toan - 150;

    // Tách CU của giao dịch thành phần syscall (theo bảng giá mặc định của Agave) và phần còn
    // lại, là số lệnh máy ảo đã chạy (mỗi lệnh 1 CU).
    let gia = SVMTransactionExecutionCost::default();
    let pda = gia.create_program_address_units;
    let tra_ve = gia.syscall_base_cost; // sol_set_return_data với dữ liệu ngắn hơn 250 byte
    let sha = gia.sha256_base_cost + gia.mem_op_base_cost.max(gia.sha256_byte_cost * 32 / 2);
    println!("bang gia: create_program_address_units={pda} syscall_base_cost={tra_ve} sha256_base_cost={} sha256_byte_cost={} mem_op_base_cost={}",
        gia.sha256_base_cost, gia.sha256_byte_cost, gia.mem_op_base_cost);
    println!("tach CU = syscall chinh + sol_set_return_data + lenh may ao:");
    for (ten, tong, chinh, co_tra_ve) in [
        ("khong_syscall", nen.don_vi_tinh_toan, 0, false),
        ("tim_pda (2 lan thu)", tim.don_vi_tinh_toan, 2 * pda, true),
        ("tao_pda", tao.don_vi_tinh_toan, pda, true),
        ("sha256 32 byte", bam.don_vi_tinh_toan, sha, true),
        ("tim_pda 16 seed (1 + 255 lan tru)", cu_16, 256 * pda, false),
    ] {
        let tv = if co_tra_ve { tra_ve } else { 0 };
        println!("  {ten}: {tong} = {chinh} + {tv} + {}", tong - chinh - tv);
    }
}
