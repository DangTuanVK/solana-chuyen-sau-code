//! Kiểm các con số của chương 6 (mã hóa và chạy `tong_n`, kiểm tra tĩnh, lỗi bộ nhớ và lời
//! gọi nội bộ, CU của syscall, phí heap, nạp và triển khai ELF). Số đầy đủ ở ../ch6/ket-qua/.
//! Không kiểm số đo thời gian của so_sanh_jit. Cần SOLANA_TOOLS (env.sh) và toi_thieu.so do
//! chay.sh biên dịch.
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_instruction_error::InstructionError,
    solana_keypair::Keypair,
    solana_program_runtime::deploy::morph_into_deployment_environment,
    solana_pubkey::Pubkey,
    solana_sbpf::{
        elf::{ElfError, Executable},
        error::EbpfError,
        program::SBPFVersion,
        verifier::{RequisiteVerifier, VerifierError},
    },
    solana_signer::Signer,
    solana_transaction::Transaction,
    solana_transaction_error::TransactionError,
    std::sync::Arc,
    svm_thu::{
        KetQua, MoiTruong, cong_mainnet,
        may_ao::{
            CheDo, KetQuaChay, cau_hinh_agave, cau_hinh_phien_ban, chay, dung_elf_v3, hex_lenh,
            hop_dich, hop_dich_thanh_elf, moi_truong_agave, nap_elf, trien_khai_bang_giao_dich,
        },
    },
};

fn sbf(ten: &str) -> Vec<u8> {
    let goc = std::env::var("SOLANA_TOOLS").expect("hãy source env.sh của solana-tools trước");
    let duong_dan = format!("{goc}/target-sbf/sbpfv3-solana-solana/release/{ten}.so");
    std::fs::read(&duong_dan).unwrap_or_else(|_| panic!("thiếu {duong_dan}: chạy ./chay.sh"))
}

fn tong_n(n: u64) -> String {
    format!("mov64 r0, 0\nmov64 r1, {n}\nadd64 r0, r1\nadd64 r1, -1\njne r1, 0, -3\nexit")
}

/// Chạy trên ELF v3 dựng tay (rodata 16 byte) ở cả hai chế độ; hai chế độ phải khớp nhau.
fn hai_che_do(nguon: &str, ngan_sach: u64) -> KetQuaChay {
    let elf = hop_dich_thanh_elf(nguon, &[0x11; 16], cau_hinh_agave()).unwrap();
    let ct = nap_elf(&elf, cau_hinh_agave()).unwrap();
    let td = chay(&ct, CheDo::ThongDich, ngan_sach, &[0x33; 64]);
    let jit = chay(&ct, CheDo::Jit, ngan_sach, &[0x33; 64]);
    assert_eq!(td.mo_ta(), jit.mo_ta(), "{nguon}");
    assert_eq!((td.cu, td.pc, td.do_sau), (jit.cu, jit.pc, jit.do_sau), "{nguon}");
    td
}

fn loi(kq: &KetQuaChay) -> &str {
    &kq.ket_qua.as_ref().unwrap_err().0
}

fn loi_kiem_tra(nguon: &str) -> VerifierError {
    let ct = hop_dich(nguon, cau_hinh_agave()).unwrap();
    match ct.verify::<RequisiteVerifier>() {
        Err(EbpfError::VerifierError(l)) => l,
        khac => panic!("{nguon}: {khac:?}"),
    }
}

#[test]
fn tong_n_ma_hoa_va_cu() {
    let cau_hinh = cau_hinh_agave();
    assert_eq!(cau_hinh.enabled_sbpf_versions, SBPFVersion::V0..=SBPFVersion::V3);
    assert!(!cau_hinh.enable_stack_frame_gaps && !cau_hinh.aligned_memory_mapping);
    assert_eq!((cau_hinh.max_call_depth, cau_hinh.stack_frame_size), (64, 4096));
    assert_eq!(cau_hinh.instruction_meter_checkpoint_distance, 10_000);

    let ct = hop_dich(&tong_n(4), cau_hinh).unwrap();
    assert_eq!(ct.get_sbpf_version(), SBPFVersion::V3);
    assert_eq!(
        hex_lenh(ct.get_text_bytes().1),
        [
            "b7 00 00 00 00 00 00 00",
            "b7 01 00 00 04 00 00 00",
            "0f 10 00 00 00 00 00 00",
            "07 01 00 00 ff ff ff ff",
            "55 01 fd ff 00 00 00 00",
            "95 00 00 00 00 00 00 00",
        ]
    );
    ct.verify::<RequisiteVerifier>().unwrap();
    for che_do in [CheDo::ThongDich, CheDo::Jit] {
        let du = chay(&ct, che_do, 15, &[]);
        assert_eq!((du.ket_qua.clone().unwrap(), du.cu, du.pc), (10, 15, 5));
        let thieu = chay(&ct, che_do, 14, &[]);
        assert_eq!((loi(&thieu), thieu.cu, thieu.pc), ("ExceededMaxInstructions", 14, 5));
    }
    for n in [1u64, 10, 100] {
        let ct = hop_dich(&tong_n(n), cau_hinh_agave()).unwrap();
        for che_do in [CheDo::ThongDich, CheDo::Jit] {
            let kq = chay(&ct, che_do, 1_000_000, &[]);
            assert_eq!((kq.ket_qua.unwrap(), kq.cu), (n * (n + 1) / 2, 3 * n + 3));
        }
    }
    // Hết ngân sách giữa một đoạn lệnh thẳng: hai chế độ cho cùng CU, cùng pc, cùng bộ nhớ
    // (mã JIT kiểm đồng hồ ở mọi lệnh đọc ghi bộ nhớ và trước khi báo một lỗi khác).
    for (nguon, ngan_sach, pc, byte_dau) in [
        ("mov64 r2, 1\nstxb [r1+0], r2\nstxb [r1+1], r2\nstxb [r1+2], r2\nstxb [r1+3], r2\nmov64 r0, 0\nexit", 3, 3, [1u8, 1, 0, 0]),
        ("mov64 r0, 0\nadd64 r0, 1\nadd64 r0, 1\nja -3", 10, 1, [0, 0, 0, 0]),
        ("mov64 r2, 0\nadd64 r2, 1\nstxdw [r1+0], r2\nja -3", 10, 1, [3, 0, 0, 0]),
        ("mov64 r2, 0\nmov64 r0, 7\nadd64 r0, 1\nadd64 r0, 1\ndiv64 r0, r2\nexit", 3, 3, [0, 0, 0, 0]),
    ] {
        let ct = hop_dich(nguon, cau_hinh_agave()).unwrap();
        for che_do in [CheDo::ThongDich, CheDo::Jit] {
            let kq = chay(&ct, che_do, ngan_sach, &[0; 8]);
            assert_eq!((loi(&kq), kq.cu, kq.pc, &kq.vao[..4]), ("ExceededMaxInstructions", ngan_sach, pc, &byte_dau[..]), "{nguon}");
        }
    }
    // Cùng 48 byte khi hợp dịch ở V0.
    let v0 = hop_dich(&tong_n(4), cau_hinh_phien_ban(SBPFVersion::V0)).unwrap();
    assert_eq!(v0.get_text_bytes().1, ct.get_text_bytes().1);
    // Biến thể dùng call nội bộ: 5n + 3.
    for n in [1u64, 4, 100] {
        let kq = hai_che_do(&format!("mov64 r0, 0\nmov64 r1, {n}\ncall function_than\nadd64 r1, -1\njne r1, 0, -3\nexit\nfunction_than:\nadd64 r0, r1\nexit"), 1_000_000);
        assert_eq!((kq.ket_qua.unwrap(), kq.cu), (n * (n + 1) / 2, 5 * n + 3));
    }
}

#[test]
fn kiem_tra_tinh() {
    let dau = "mov64 r0, 0\nmov64 r1, 4\nadd64 r0, r1\nadd64 r1, -1\n";
    assert_eq!(loi_kiem_tra(&format!("{dau}jne r1, 0, +5\nexit")), VerifierError::JumpOutOfCode(10, 4));
    assert_eq!(loi_kiem_tra("mov64 r0, 7\ndiv64 r0, 0\nexit"), VerifierError::DivisionByZero(1));
    assert_eq!(loi_kiem_tra("mov64 r0, 7\nmod32 r0, 0\nexit"), VerifierError::DivisionByZero(1));
    assert_eq!(loi_kiem_tra("mov64 r0, 7\nlsh64 r0, 64\nexit"), VerifierError::ShiftWithOverflow(64, 64, 1));
    assert_eq!(loi_kiem_tra("mov64 r0, 7\nlsh32 r0, 32\nexit"), VerifierError::ShiftWithOverflow(32, 32, 1));
    assert_eq!(loi_kiem_tra("mov64 r10, 1\nexit"), VerifierError::CannotWriteR10(0));
    assert_eq!(loi_kiem_tra("mov64 r11, 1\nexit"), VerifierError::InvalidDestinationRegister(0));
    assert_eq!(loi_kiem_tra("ja +1\nlddw r0, 0x1122334455667788\nexit"), VerifierError::JumpToMiddleOfLDDW(2, 0));
    // Bài tập 1.
    let kq = hai_che_do("mov64 r0, 7\nlsh64 r0, 3\nexit", 100);
    assert_eq!((kq.ket_qua.unwrap(), kq.cu), (56, 3));
    // Kiểm tra tĩnh không kiểm lệnh cuối, đích của call, syscall chưa đăng ký.
    for (nguon, ten, cu) in [
        ("mov64 r0, 1\nmov64 r0, 2", "ExecutionOverrun", 3),
        ("call 100\nexit", "UnsupportedInstruction", 1),
        ("mov64 r0, 1\nsyscall sol_khong_co\nexit", "UnsupportedInstruction", 2),
    ] {
        let kq = hai_che_do(nguon, 100);
        assert_eq!((loi(&kq), kq.cu), (ten, cu), "{nguon}");
    }
    // Ở V3, lớp 6 là lệnh nhảy 32 bit; ở V0 opcode 0x56 không tồn tại.
    hop_dich("mov64 r0, 0\njne32 r0, 0, +0\nexit", cau_hinh_agave()).unwrap().verify::<RequisiteVerifier>().unwrap();
    let v0 = hop_dich("mov64 r0, 0\njne32 r0, 0, +0\nexit", cau_hinh_phien_ban(SBPFVersion::V0)).unwrap();
    assert!(matches!(v0.verify::<RequisiteVerifier>(), Err(EbpfError::VerifierError(VerifierError::UnknownOpCode(0x56, 1)))));
}

#[test]
fn vi_pham_bo_nho() {
    let doc = |d: u64| format!("lddw r1, {d:#x}\nldxdw r0, [r1+0]\nexit");
    let ghi = |d: u64| format!("lddw r1, {d:#x}\nstxdw [r1+0], r1\nmov64 r0, 0\nexit");
    for (nguon, mong_doi) in [
        (doc(0x5_0000_0000), r#"AccessViolation(Load, 21474836480, 8, "unallocated")"#),
        (ghi(0x0), r#"AccessViolation(Store, 0, 8, "allocated")"#),
        (doc(0x10), r#"AccessViolation(Load, 16, 8, "unallocated")"#),
        // Vùng bytecode của chương trình V3 không được ánh xạ: không đọc được.
        (doc(0x1_0000_0000), r#"AccessViolation(Load, 4294967296, 8, "unallocated")"#),
        (ghi(0x2_0003_fff9), "StackAccessViolation(Store, 8590196729, 8, 63)"),
        (ghi(0x2_0004_0000), "StackAccessViolation(Store, 8590196736, 8, 64)"),
        (ghi(0x3_0000_7ffc), r#"AccessViolation(Store, 12884934652, 8, "heap")"#),
        (doc(0x4_0000_003c), r#"AccessViolation(Load, 17179869244, 8, "input")"#),
        ("mov64 r1, 4\nstxdw [r10-4104], r1\nmov64 r0, 0\nexit".to_string(), "StackAccessViolation(Store, 8589934584, 8, 0)"),
    ] {
        let kq = hai_che_do(&nguon, 100);
        assert_eq!(loi(&kq), mong_doi, "{nguon}");
    }
    assert_eq!(hai_che_do(&doc(0x0), 100).ket_qua.unwrap(), 0x1111_1111_1111_1111);
    assert_eq!(hai_che_do(&doc(0x4_0000_0038), 100).ket_qua.unwrap(), 0x3333_3333_3333_3333);
    // Bài tập 4: 8 byte cuối của vùng ngăn xếp 64 x 4096 byte.
    assert_eq!(hai_che_do(&ghi(0x2_0000_0000 + 262_144 - 8), 100).ket_qua.unwrap(), 0);
    // Không có khoảng trống giữa các frame: ghi được vào frame kế tiếp.
    assert_eq!(hai_che_do("mov64 r1, 4\nstxdw [r10+0], r1\nldxdw r0, [r10+0]\nexit", 100).ket_qua.unwrap(), 4);
    // `assemble` ở V0 đặt các byte lệnh thành vùng chỉ đọc ở 1 << 32: đọc được.
    let v0 = hop_dich(&doc(0x1_0000_0000), cau_hinh_phien_ban(SBPFVersion::V0)).unwrap();
    assert_eq!(chay(&v0, CheDo::ThongDich, 100, &[]).ket_qua.unwrap(), 0x118);
}

#[test]
fn loi_goi_noi_bo_va_chia() {
    let kq = hai_che_do("call function_f\nexit\nfunction_f:\ncall function_f\nexit", 1_000_000);
    assert_eq!((loi(&kq), kq.cu, kq.do_sau), ("CallDepthExceeded", 64, 64));
    let de_quy = |d: u64| format!("mov64 r1, {d}\ncall function_f\nmov64 r0, 0\nexit\nfunction_f:\nadd64 r1, -1\njeq r1, 0, +1\ncall function_f\nexit");
    let kq = hai_che_do(&de_quy(63), 1_000_000);
    assert_eq!((kq.ket_qua.unwrap(), kq.cu), (0, 255));
    assert_eq!(loi(&hai_che_do(&de_quy(64), 1_000_000)), "CallDepthExceeded");
    // Bài tập 2: r10 trong hàm được gọi, và r6 được khôi phục.
    assert_eq!(hai_che_do("mov64 r0, r10\nexit", 100).ket_qua.unwrap(), 0x2_0000_1000);
    assert_eq!(hai_che_do("call function_f\nexit\nfunction_f:\nmov64 r0, r10\nexit", 100).ket_qua.unwrap(), 0x2_0000_2000);
    assert_eq!(hai_che_do("mov64 r6, 5\ncall function_f\nmov64 r0, r6\nexit\nfunction_f:\nmov64 r6, 9\nexit", 100).ket_qua.unwrap(), 5);
    for lenh in ["div64", "div32", "mod64", "mod32"] {
        let kq = hai_che_do(&format!("mov64 r0, 7\nmov64 r1, 0\n{lenh} r0, r1\nexit"), 100);
        assert_eq!((loi(&kq), kq.cu, kq.pc), ("DivideByZero", 3, 2));
    }
    assert_eq!(loi(&hai_che_do("lddw r1, 0x100000400\ncallx r1\nexit", 100)), "CallOutsideTextSegment");
    assert_eq!(loi(&hai_che_do("lddw r1, 0x100000008\ncallx r1\nexit", 100)), "UnsupportedInstruction");
    assert_eq!(hai_che_do("lddw r1, 0x100000024\ncallx r1\nexit\nmov64 r0, 9\nmov64 r0, 5\nexit", 100).ket_qua.unwrap(), 5);
}

fn a() -> Keypair {
    Keypair::new_from_array([1; 32])
}

fn moi() -> MoiTruong {
    let mt = MoiTruong::mainnet();
    mt.nap(a().pubkey(), 100_000_000_000);
    mt
}

fn goi(mt: &MoiTruong, ct: Pubkey, dau: Option<Instruction>) -> KetQua {
    let a = a();
    let mut ds: Vec<Instruction> = dau.into_iter().collect();
    ds.push(Instruction::new_with_bytes(ct, &[], vec![]));
    let gd = Transaction::new_signed_with_payer(&ds, Some(&a.pubkey()), &[&a], mt.blockhash);
    mt.thuc_thi(vec![gd]).remove(0)
}

/// CU của giao dịch gọi một chương trình hợp ngữ không rẽ nhánh, trừ số lệnh đã chạy.
fn cu_syscall(mt: &MoiTruong, so: u8, nguon: &str) -> u64 {
    let mut rodata = vec![b'a'; 504];
    rodata.extend_from_slice(b"vault\0\0\0");
    rodata.extend_from_slice(&[254, 0, 0, 0, 0, 0, 0, 0]);
    let elf = hop_dich_thanh_elf(nguon, &rodata, cau_hinh_agave()).unwrap();
    let ct = Pubkey::new_from_array([so; 32]);
    mt.trien_khai(ct, &elf);
    let kq = goi(mt, ct, None);
    assert_eq!(kq.trang_thai, Ok(()), "{nguon}: {:?}", kq.nhat_ky);
    kq.don_vi_tinh_toan - nguon.trim().lines().count() as u64
}

#[test]
fn cu_cua_syscall() {
    let mt = moi();
    let log = |len: u64| format!("mov64 r1, 0\nmov64 r2, {len}\nsyscall sol_log_\nexit");
    let sha = |len: u64, doan: u64| format!("lddw r1, 0x300000000\nstxdw [r10-16], r1\nmov64 r1, {len}\nstxdw [r10-8], r1\nmov64 r1, r10\nadd64 r1, -16\nmov64 r2, {doan}\nmov64 r3, r10\nadd64 r3, -48\nsyscall sol_sha256\nexit");
    let memcpy = |n: u64| format!("lddw r1, 0x300004000\nlddw r2, 0x300000000\nmov64 r3, {n}\nsyscall sol_memcpy_\nmov64 r0, 0\nexit");
    let pda = "mov64 r1, 504\nstxdw [r10-32], r1\nmov64 r1, 5\nstxdw [r10-24], r1\nmov64 r1, 512\nstxdw [r10-16], r1\nmov64 r1, 1\nstxdw [r10-8], r1\nmov64 r1, r10\nadd64 r1, -32\nmov64 r2, 2\nlddw r3, 0x300000000\nlddw r4, 0x300000040\nsyscall sol_create_program_address\nexit";
    let ds = [
        ("mov64 r0, 0\nexit".to_string(), 0),
        (log(5), 100),
        (log(101), 101),
        (log(500), 500),
        (sha(0, 0), 85),
        (sha(0, 1), 95),
        (sha(32, 1), 101),
        (sha(1000, 1), 585),
        (memcpy(8), 10),
        (memcpy(2750), 11),
        (memcpy(10_000), 40),
        (pda.to_string(), 1500),
        ("lddw r1, 0x300000000\nsyscall sol_get_clock_sysvar\nexit".to_string(), 140),
    ];
    for (i, (nguon, mong_doi)) in ds.iter().enumerate() {
        assert_eq!(cu_syscall(&mt, 100 + i as u8, nguon), *mong_doi, "{nguon}");
    }
    assert_eq!(moi_truong_agave(false).get_function_registry().iter().count(), 39);
}

#[test]
fn phi_heap() {
    let mt = moi();
    let ct = Pubkey::new_from_array([9; 32]);
    mt.trien_khai(ct, &sbf("toi_thieu"));
    assert_eq!(goi(&mt, ct, None).don_vi_tinh_toan, 3);
    for (kib, cu) in [(32u32, 153u64), (33, 161), (64, 161), (128, 177), (256, 209)] {
        let kq = goi(&mt, ct, Some(ComputeBudgetInstruction::request_heap_frame(kib * 1024)));
        assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Ok(()), cu), "{kib} KiB");
    }
    for heap in [31 * 1024, 32 * 1024 + 1, 257 * 1024] {
        let kq = goi(&mt, ct, Some(ComputeBudgetInstruction::request_heap_frame(heap)));
        assert_eq!(kq.trang_thai, Err(TransactionError::InstructionError(0, InstructionError::InvalidInstructionData)));
        assert_eq!(kq.loai, "bi-loai");
    }
    // tong_n trong ELF dựng tay trên đường thật của Agave: 15 CU, r0 = 10 thành lỗi tùy biến.
    let tong = Pubkey::new_from_array([10; 32]);
    mt.trien_khai(tong, &hop_dich_thanh_elf(&tong_n(4), &[], cau_hinh_agave()).unwrap());
    let kq = goi(&mt, tong, None);
    assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Err(TransactionError::InstructionError(0, InstructionError::Custom(10))), 15));
    let kq = goi(&mt, tong, Some(ComputeBudgetInstruction::set_compute_unit_limit(164)));
    assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Err(TransactionError::InstructionError(1, InstructionError::ProgramFailedToComplete)), 164));
}

#[test]
fn nap_va_trien_khai_elf() {
    let goc = sbf("toi_thieu");
    let thuc_thi = moi_truong_agave(false);
    let trien_khai = Arc::new(
        morph_into_deployment_environment(thuc_thi.clone(), cong_mainnet().runtime_features().disable_sbpf_v0_v1_v2_deployment).unwrap(),
    );
    assert_eq!(trien_khai.get_config().enabled_sbpf_versions, SBPFVersion::V3..=SBPFVersion::V3);
    let nap = |elf: &[u8], tk: bool| {
        Executable::load(elf, if tk { trien_khai.clone() } else { Arc::clone(&*thuc_thi) }).map(|ct| {
            (ct.get_sbpf_version(), ct.get_entrypoint_instruction_offset(), ct.get_text_bytes().1.len() / 8)
        })
    };
    assert_eq!(nap(&goc, false), Ok((SBPFVersion::V3, 0, 3)));
    let sua = |vi_tri: usize, byte: &[u8]| {
        let mut elf = goc.clone();
        elf[vi_tri..vi_tri + byte.len()].copy_from_slice(byte);
        elf
    };
    // e_flags (vị trí 48) = 0: môi trường thực thi dùng bộ phân tích lỏng, môi trường triển khai từ chối phiên bản.
    assert_eq!(nap(&sua(48, &[0]), false), Err(ElfError::ValueOutOfBounds));
    assert_eq!(nap(&sua(48, &[0]), true), Err(ElfError::UnsupportedSBPFVersion));
    assert_eq!(nap(&sua(48, &[4]), false), Err(ElfError::UnsupportedSBPFVersion));
    // e_entry (24) lệch 4 byte; e_phnum (56) = 2; p_vaddr của đoạn mã (64 + 56 + 16).
    assert_eq!(nap(&sua(24, &[4]), false), Err(ElfError::FailedToParse("invalid file header".into())));
    assert_eq!(nap(&sua(56, &[2]), false), Err(ElfError::InvalidProgramHeader));
    assert_eq!(nap(&sua(64 + 56 + 16, &[8]), false), Err(ElfError::InvalidProgramHeader));
    // e_entry + 8: vào ở lệnh thứ hai; cắt hết bảng section: vẫn nạp được.
    assert_eq!(nap(&sua(24, &[8]), false), Ok((SBPFVersion::V3, 1, 3)));
    assert_eq!(nap(&goc[..264], true), Ok((SBPFVersion::V3, 0, 3)));
    assert_eq!(nap(&goc[..263], true), Err(ElfError::InvalidProgramHeader));
    // ELF dựng tay: 64 + 112 + rodata + mã.
    let tay = dung_elf_v3(&[0; 8], &goc[240..264], 0);
    assert_eq!((tay.len(), nap(&tay, true)), (208, Ok((SBPFVersion::V3, 0, 3))));

    let mt = moi();
    let kq = trien_khai_bang_giao_dich(&mt, &a(), &Keypair::new_from_array([50; 32]), &goc);
    assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Ok(()), 2670));
    // SIMD-0500: ELF v0 chạy được nhưng không triển khai được.
    let v0 = std::fs::read(concat!(env!("CARGO_MANIFEST_DIR"), "/../../code-solana/agave/program-binaries/src/programs/spl_memo-4.0.0.so")).unwrap();
    assert_eq!(nap(&v0, false).map(|x| x.0), Ok(SBPFVersion::V0));
    assert_eq!(nap(&v0, true), Err(ElfError::UnsupportedSBPFVersion));
    let kq = trien_khai_bang_giao_dich(&mt, &a(), &Keypair::new_from_array([51; 32]), &v0);
    assert_eq!(kq.trang_thai, Err(TransactionError::InstructionError(1, InstructionError::InvalidAccountData)));
    assert!(kq.nhat_ky.iter().any(|d| d.contains("Detected sbpf_version required by the executable which are not enabled")));
    // Syscall chưa đăng ký (sol_blake3): triển khai được, lúc chạy mới lỗi và mất hết CU.
    let elf = hop_dich_thanh_elf("syscall sol_blake3\nmov64 r0, 0\nexit", &[], cau_hinh_agave()).unwrap();
    let kq = trien_khai_bang_giao_dich(&mt, &a(), &Keypair::new_from_array([52; 32]), &elf);
    assert_eq!(kq.trang_thai, Ok(()));
    let ct = Pubkey::new_from_array([53; 32]);
    mt.trien_khai(ct, &elf);
    let kq = goi(&mt, ct, None);
    assert_eq!((kq.trang_thai, kq.don_vi_tinh_toan), (Err(TransactionError::InstructionError(0, InstructionError::ProgramFailedToComplete)), 200_000));
}
