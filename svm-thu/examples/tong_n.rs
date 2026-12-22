//! Chương 6: chương trình hợp ngữ `tong_n` (6 lệnh, tính 1 + 2 + ... + n) chạy thẳng trên
//! `solana-sbpf` 0.27.0: hợp dịch, kiểm tra tĩnh, thông dịch và JIT với ba mức ngân sách,
//! vết từng bước, các biến thể bị kiểm tra tĩnh từ chối, và cùng chương trình ở SBPF v0.
//! Dùng: cargo run --example tong_n [thong_dich|ghi_ngan_xep]
//! Có tham số thì chỉ chạy một lần ở chế độ thông dịch, không in gì (dùng cho vet_sbpf.sh):
//! `thong_dich` chạy tong_n với n = 4; `ghi_ngan_xep` chạy biến thể có lệnh stxdw.
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    solana_sbpf::{
        ebpf, interpreter::Interpreter, program::SBPFVersion, static_analysis::Analysis,
        verifier::RequisiteVerifier, vm::Config,
    },
    svm_thu::{
        MoiTruong,
        may_ao::{
            CheDo, ChuongTrinh, cau_hinh_agave, cau_hinh_phien_ban, chay, hex_lenh, hop_dich,
            hop_dich_thanh_elf, voi_may_ao,
        },
    },
};

fn nguon(n: u64) -> String {
    format!("mov64 r0, 0\nmov64 r1, {n}\nadd64 r0, r1\nadd64 r1, -1\njne r1, 0, -3\nexit")
}

/// Biến thể dùng cho vet_sbpf.sh: ghi r1 xuống ngăn xếp và đọc lại.
const GHI_NGAN_XEP: &str = "mov64 r1, 4\nstxdw [r10-8], r1\nldxdw r0, [r10-8]\nexit";

fn in_cau_hinh(c: &Config) {
    println!("  max_call_depth={} stack_frame_size={} enable_stack_frame_gaps={}", c.max_call_depth, c.stack_frame_size, c.enable_stack_frame_gaps);
    println!("  instruction_meter_checkpoint_distance={} noop_instruction_rate={} sanitize_user_provided_values={}", c.instruction_meter_checkpoint_distance, c.noop_instruction_rate, c.sanitize_user_provided_values);
    println!("  enabled_sbpf_versions={:?}..={:?} aligned_memory_mapping={} optimize_rodata={}", c.enabled_sbpf_versions.start(), c.enabled_sbpf_versions.end(), c.aligned_memory_mapping, c.optimize_rodata);
    println!("  reject_broken_elfs={} reject_unregistered_static_syscalls={} enable_symbol_and_section_labels={}", c.reject_broken_elfs, c.reject_unregistered_static_syscalls, c.enable_symbol_and_section_labels);
}

fn dich_nguoc(ct: &ChuongTrinh) -> Vec<String> {
    let pt = Analysis::from_executable(ct).unwrap();
    pt.instructions.iter().map(|l| pt.disassemble_instruction(l, l.ptr)).collect()
}

fn in_chay(ten: &str, ct: &ChuongTrinh, ngan_sach: u64) {
    for che_do in [CheDo::ThongDich, CheDo::Jit] {
        let kq = chay(ct, che_do, ngan_sach, &[]);
        println!("  {ten} ngan_sach={ngan_sach} {}: {} cu={} pc_dung={}", che_do.ten(), kq.mo_ta(), kq.cu, kq.pc);
    }
}

/// Hợp dịch, kiểm tra tĩnh, và nếu qua thì chạy; in lỗi thật của từng bước.
fn bien_the(ten: &str, nguon: &str, cau_hinh: Config) {
    match hop_dich(nguon, cau_hinh) {
        Err(loi) => println!("  {ten}: hop dich loi: {loi}"),
        Ok(ct) => {
            let ma = ct.get_text_bytes().1;
            println!("  {ten}: {} byte | {}", ma.len(), hex_lenh(ma).join(" | "));
            println!("    dich nguoc: {}", dich_nguoc(&ct).join(" / "));
            match ct.verify::<RequisiteVerifier>() {
                Err(loi) => println!("    kiem tra tinh: Err({loi:?}) \"{loi}\""),
                Ok(()) => {
                    println!("    kiem tra tinh: Ok");
                    for che_do in [CheDo::ThongDich, CheDo::Jit] {
                        let kq = chay(&ct, che_do, 1000, &[]);
                        println!("    {}: {} cu={} pc_dung={}", che_do.ten(), kq.mo_ta(), kq.cu, kq.pc);
                    }
                }
            }
        }
    }
}

fn main() {
    let cau_hinh = cau_hinh_agave();
    if let Some(viec) = std::env::args().nth(1) {
        let nguon = if viec == "ghi_ngan_xep" { GHI_NGAN_XEP.to_string() } else { nguon(4) };
        let ct = hop_dich(&nguon, cau_hinh).unwrap();
        ct.verify::<RequisiteVerifier>().unwrap();
        chay(&ct, CheDo::ThongDich, 1000, &[]);
        return;
    }

    println!("== cau hinh (Config do create_program_runtime_environment dung voi tap cong mang chinh)");
    in_cau_hinh(&cau_hinh);
    println!("  phien ban assemble dung = can tren = {:?}", cau_hinh.enabled_sbpf_versions.end());

    println!("== tong_n, n = 4: ma hoa");
    let ct = hop_dich(&nguon(4), cau_hinh.clone()).unwrap();
    let (dia_chi_ma, ma) = ct.get_text_bytes();
    println!("  phien_ban={:?} dia_chi_ma={dia_chi_ma:#x} do_dai={} byte pc_vao={}", ct.get_sbpf_version(), ma.len(), ct.get_entrypoint_instruction_offset());
    let asm = dich_nguoc(&ct);
    let nguon_4 = nguon(4);
    let dong: Vec<&str> = nguon_4.lines().collect();
    for (pc, (hex, lenh)) in hex_lenh(ma).iter().zip(&asm).enumerate() {
        println!("  pc={pc}  {hex}  {lenh}");
    }
    println!("  kiem tra tinh (RequisiteVerifier): {:?}", ct.verify::<RequisiteVerifier>());

    println!("== tong_n, n = 4: chay voi ba muc ngan sach");
    for ngan_sach in [15, 14, 1000] {
        in_chay("n=4", &ct, ngan_sach);
    }

    println!("== tong_n, n = 4: vet tung buoc cua trinh thong dich (trang thai TRUOC khi thuc hien lenh)");
    let (so_buoc, _) = voi_may_ao(&ct, 15, &[], |vm, khung| {
        vm.registers[11] = ct.get_entrypoint_instruction_offset() as u64;
        vm.previous_instruction_meter = 15;
        vm.due_insn_count = 0;
        let thanh_ghi = vm.registers;
        let mut td = Interpreter::new(vm, &ct, thanh_ghi, khung);
        let mut buoc = 0;
        loop {
            let (pc, r0, r1) = (td.reg[11], td.reg[0], td.reg[1]);
            let lenh = ebpf::get_insn_unchecked(ma, pc as usize);
            let tiep = td.step();
            buoc += 1;
            println!("  buoc={buoc:>2} pc={pc} {:<16} r0={r0:>2} r1={r1} -> r0={:>2} r1={} pc_sau={}",
                dong[lenh.ptr], td.reg[0], td.reg[1], td.reg[11]);
            if !tiep {
                break;
            }
        }
        buoc
    });
    println!("  so buoc = {so_buoc}");

    println!("== tong_n voi n khac: r0 = n(n+1)/2, CU = 3n + 3");
    for n in [1u64, 4, 10, 100] {
        let ct = hop_dich(&nguon(n), cau_hinh.clone()).unwrap();
        ct.verify::<RequisiteVerifier>().unwrap();
        let td = chay(&ct, CheDo::ThongDich, 1_000_000, &[]);
        let jit = chay(&ct, CheDo::Jit, 1_000_000, &[]);
        assert_eq!(td.cu, 3 * n + 3);
        assert_eq!(td.ket_qua.clone().unwrap(), n * (n + 1) / 2);
        println!("  n={n}: thong_dich r0={} cu={} | jit r0={} cu={} | 3n+3={}",
            td.ket_qua.unwrap(), td.cu, jit.ket_qua.unwrap(), jit.cu, 3 * n + 3);
    }

    // Trình thông dịch kiểm ngân sách trước từng lệnh. Mã JIT kiểm ở lệnh rẽ nhánh, lời gọi,
    // exit, mỗi 10.000 lệnh thẳng, và ở mọi lệnh đọc ghi bộ nhớ (chương trình con dịch địa chỉ,
    // sbpf/src/jit.rs:1617–1618); giữa hai điểm kiểm chỉ có lệnh số học trên thanh ghi. Khi hết
    // ngân sách, mã JIT ghi giá trị thanh ghi đồng hồ vào registers[11] (jit.rs:1446), và giá
    // trị đó bằng pc mà trình thông dịch dừng. Ba chương trình ghi vào vùng đầu vào
    // (r1 = 0x4_0000_0000) để so tác dụng phụ của hai chế độ.
    println!("== dong ho CU cua JIT: diem kiem va pc bao ve khi het ngan sach");
    for (ten, nguon, ngan_sach) in [
        ("thang_4_lenh_ghi", "mov64 r2, 1\nstxb [r1+0], r2\nstxb [r1+1], r2\nstxb [r1+2], r2\nstxb [r1+3], r2\nmov64 r0, 0\nexit", 3u64),
        ("vong_ja_khong_bo_nho (bai toan 1 cua dan y)", "mov64 r0, 0\nadd64 r0, 1\nadd64 r0, 1\nja -3", 10),
        ("vong_ja_co_ghi", "mov64 r2, 0\nadd64 r2, 1\nstxdw [r1+0], r2\nja -3", 10),
        ("thang_roi_chia_0", "mov64 r2, 0\nmov64 r0, 7\nadd64 r0, 1\nadd64 r0, 1\ndiv64 r0, r2\nexit", 3),
    ] {
        let ct = hop_dich(nguon, cau_hinh.clone()).unwrap();
        ct.verify::<RequisiteVerifier>().unwrap();
        println!("  {ten}, ngan sach {ngan_sach}: {}", nguon.replace('\n', " / "));
        for che_do in [CheDo::ThongDich, CheDo::Jit] {
            let kq = chay(&ct, che_do, ngan_sach, &[0; 8]);
            println!("    {}: {} cu={} pc_dung={} vung dau vao sau khi chay = {:?}", che_do.ten(), kq.mo_ta(), kq.cu, kq.pc, kq.vao);
        }
    }

    println!("== bien the bi kiem tra tinh tu choi (SBPF v3)");
    let v3 = || cau_hinh.clone();
    bien_the("nhay_ra_ngoai (jne r1, 0, +5)", "mov64 r0, 0\nmov64 r1, 4\nadd64 r0, r1\nadd64 r1, -1\njne r1, 0, +5\nexit", v3());
    bien_the("nhay_lui_ra_ngoai (jne r1, 0, -6)", "mov64 r0, 0\nmov64 r1, 4\nadd64 r0, r1\nadd64 r1, -1\njne r1, 0, -6\nexit", v3());
    for lenh in ["div64", "div32", "mod64", "mod32"] {
        bien_the(&format!("chia_hang_0 ({lenh} r0, 0)"), &format!("mov64 r0, 7\n{lenh} r0, 0\nexit"), v3());
    }
    println!("  (ten lenh cua lop PQR chi co nghia o V2; assemble van nhan o V3 va sinh opcode ma V3 hieu la lenh nhay 32 bit)");
    for lenh in ["udiv64", "sdiv64", "srem64"] {
        bien_the(&format!("pqr_o_v3 ({lenh} r0, 0)"), &format!("mov64 r0, 7\n{lenh} r0, 0\nexit"), v3());
    }
    bien_the("dich_3 (lsh64 r0, 3)", "mov64 r0, 7\nlsh64 r0, 3\nexit", v3());
    bien_the("dich_63 (lsh64 r0, 63)", "mov64 r0, 7\nlsh64 r0, 63\nexit", v3());
    bien_the("dich_64 (lsh64 r0, 64)", "mov64 r0, 7\nlsh64 r0, 64\nexit", v3());
    bien_the("dich_32_bit_32 (lsh32 r0, 32)", "mov64 r0, 7\nlsh32 r0, 32\nexit", v3());
    bien_the("ghi_r10 (mov64 r10, 1)", "mov64 r10, 1\nexit", v3());
    bien_the("cong_r10 (add64 r10, 8)", "add64 r10, 8\nmov64 r0, 0\nexit", v3());
    bien_the("doc_r10 (mov64 r0, r10)", "mov64 r0, r10\nexit", v3());
    bien_the("thanh_ghi_11 (mov64 r11, 1)", "mov64 r11, 1\nexit", v3());
    bien_the("lddw_hop_le", "lddw r0, 0x1122334455667788\nexit", v3());
    bien_the("nhay_vao_o_thu_hai_cua_lddw", "ja +1\nlddw r0, 0x1122334455667788\nexit", v3());
    bien_the("khong_co_exit", "mov64 r0, 1\nmov64 r0, 2", v3());
    bien_the("goi_ham_ngoai_chuong_trinh (call +100)", "call 100\nexit", v3());

    println!("== cung chuong trinh voi can tren V0");
    let v0 = cau_hinh_phien_ban(SBPFVersion::V0);
    let ct0 = hop_dich(&nguon(4), v0.clone()).unwrap();
    let ma0 = ct0.get_text_bytes().1;
    println!("  phien_ban={:?} dia_chi_ma={:#x} | {}", ct0.get_sbpf_version(), ct0.get_text_bytes().0, hex_lenh(ma0).join(" | "));
    println!("  48 byte giong ban V3: {}", ma0 == ma);
    println!("  kiem tra tinh: {:?}", ct0.verify::<RequisiteVerifier>());
    for ngan_sach in [15, 14] {
        in_chay("n=4 (V0)", &ct0, ngan_sach);
    }
    println!("  cac bien the khac nhau giua V0 va V3:");
    bien_the("V0 chia_hang_0 (div64 r0, 0)", "mov64 r0, 7\ndiv64 r0, 0\nexit", v0.clone());
    bien_the("V0 udiv64 (lenh cua lop PQR)", "mov64 r0, 7\nudiv64 r0, 2\nexit", v0.clone());
    bien_the("V0 lddw", "lddw r0, 0x1122334455667788\nexit", v0.clone());
    bien_the("V0 nhay_vao_o_thu_hai_cua_lddw", "ja +1\nlddw r0, 0x1122334455667788\nexit", v0.clone());
    bien_the("V0 jne32 (lop JMP32)", "mov64 r0, 0\njne32 r0, 0, +0\nexit", v0.clone());
    bien_the("V3 jne32 (lop JMP32)", "mov64 r0, 0\njne32 r0, 0, +0\nexit", v3());
    bien_the("V0 cong_r10 (add64 r10, 8)", "add64 r10, 8\nmov64 r0, 0\nexit", v0);

    // Cùng 48 byte, gói vào ELF v3 dựng tay và chạy trên đường thật của Agave (svm-thu, JIT).
    // r0 = 10 khác 0 nên lệnh kết thúc với lỗi tùy biến 10; số CU vẫn là 15.
    println!("== tong_n (n = 4) trong ELF v3 dung tay, chay qua svm-thu");
    let elf = hop_dich_thanh_elf(&nguon(4), &[], cau_hinh.clone()).unwrap();
    println!("  ELF {} byte = 64 (header) + 2 x 56 (program header) + 0 (rodata) + 48 (ma)", elf.len());
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);
    let dia_chi = Pubkey::new_from_array([9; 32]);
    mt.trien_khai(dia_chi, &elf);
    for gioi_han in [None, Some(150 + 15), Some(150 + 14)] {
        let mut ds = vec![];
        if let Some(g) = gioi_han {
            ds.push(ComputeBudgetInstruction::set_compute_unit_limit(g));
        }
        ds.push(Instruction::new_with_bytes(dia_chi, &[], vec![]));
        let gd = Transaction::new_signed_with_payer(&ds, Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = mt.thuc_thi(vec![gd]).remove(0);
        println!("  gioi han CU cua giao dich = {}: {:?} cu={} | {}",
            gioi_han.map(|g| format!("{g} (150 cho lenh ComputeBudget + {})", g - 150)).unwrap_or("mac dinh 200000".into()),
            kq.trang_thai, kq.don_vi_tinh_toan,
            kq.nhat_ky.iter().filter(|d| d.contains("consumed") || d.contains("failed")).map(|d| d.replace(&dia_chi.to_string(), "<ct>")).collect::<Vec<_>>().join(" | "));
    }
}
