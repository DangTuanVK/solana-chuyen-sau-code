//! Chương 6: CU của từng lời gọi hệ thống, đo trên đường thực thi thật của Agave (svm-thu,
//! mã máy do JIT sinh). Mỗi trường hợp là một chương trình hợp ngữ không rẽ nhánh, gói vào
//! ELF SBPF v3 dựng tay và triển khai lên svm-thu; vì không có nhánh, số lệnh đã chạy bằng số
//! dòng hợp ngữ (lddw tính một lệnh), và CU của syscall = CU của giao dịch - số lệnh.
//! Dùng: cargo run --example syscall_cu
use {
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_program_runtime::{deploy::morph_into_deployment_environment, execution_budget::SVMTransactionExecutionCost},
    solana_pubkey::Pubkey,
    solana_sbpf::{ebpf::hash_symbol_name, elf::Executable, verifier::RequisiteVerifier},
    solana_signer::Signer,
    solana_transaction::Transaction,
    std::sync::Arc,
    svm_thu::{
        KetQua, MoiTruong,
        may_ao::{cau_hinh_agave, hop_dich_thanh_elf, moi_truong_agave, trien_khai_bang_giao_dich},
    },
};

/// rodata: 504 byte chữ 'a' (chuỗi cho sol_log_), sau đó "vault" (đệm tới 8 byte), byte bump
/// 254 (đệm tới 8 byte), và 32 byte địa chỉ sysvar Clock.
const VI_TRI_VAULT: u64 = 504;
const VI_TRI_BUMP: u64 = 512;
const VI_TRI_CLOCK: u64 = 520;

fn rodata() -> Vec<u8> {
    let mut r = vec![b'a'; 504];
    r.extend_from_slice(b"vault\0\0\0");
    r.extend_from_slice(&[254, 0, 0, 0, 0, 0, 0, 0]);
    r.extend_from_slice(&solana_sdk_ids::sysvar::clock::id().to_bytes());
    r
}

struct May {
    mt: MoiTruong,
    a: Keypair,
    so: u8,
}

impl May {
    /// Triển khai chương trình và gọi một lần, không tài khoản, không dữ liệu.
    fn chay(&mut self, nguon: &str) -> (KetQua, u64) {
        let elf = hop_dich_thanh_elf(nguon, &rodata(), cau_hinh_agave()).unwrap();
        self.so += 1;
        let ct = Pubkey::new_from_array([self.so; 32]);
        self.mt.trien_khai(ct, &elf);
        let lenh = Instruction::new_with_bytes(ct, &[], vec![]);
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&self.a.pubkey()), &[&self.a], self.mt.blockhash);
        let so_lenh = nguon.trim().lines().count() as u64;
        (self.mt.thuc_thi(vec![gd]).remove(0), so_lenh)
    }

    fn do_cu(&mut self, ten: &str, nguon: &str, cong_thuc: &str, du_tinh: u64) -> KetQua {
        let (kq, so_lenh) = self.chay(nguon);
        let syscall = kq.don_vi_tinh_toan - so_lenh;
        println!("  {ten}: {:?} cu={} = {so_lenh} lenh + {syscall} | cong thuc: {cong_thuc} = {du_tinh} | {}",
            kq.trang_thai, kq.don_vi_tinh_toan, if syscall == du_tinh { "khop" } else { "LECH" });
        kq
    }
}

fn log(len: u64) -> String {
    format!("mov64 r1, 0\nmov64 r2, {len}\nsyscall sol_log_\nexit")
}

/// Băm `so_doan` đoạn, mỗi đoạn `len` byte 0 lấy từ đầu heap; kết quả ghi ở [r10-48].
fn sha(len: u64, so_doan: u64) -> String {
    format!("lddw r1, 0x300000000\nstxdw [r10-16], r1\nmov64 r1, {len}\nstxdw [r10-8], r1\nmov64 r1, r10\nadd64 r1, -16\nmov64 r2, {so_doan}\nmov64 r3, r10\nadd64 r3, -48\nsyscall sol_sha256\nexit")
}

fn memcpy(n: u64) -> String {
    format!("lddw r1, 0x300004000\nlddw r2, 0x300000000\nmov64 r3, {n}\nsyscall sol_memcpy_\nmov64 r0, 0\nexit")
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn main() {
    let gia = SVMTransactionExecutionCost::default();
    let mut may = May { mt: MoiTruong::mainnet(), a: Keypair::new_from_array([1; 32]), so: 100 };
    may.mt.nap(may.a.pubkey(), 100_000_000_000);
    println!("bang gia (SVMTransactionExecutionCost::default): syscall_base_cost={} sha256_base_cost={} sha256_byte_cost={} mem_op_base_cost={} cpi_bytes_per_unit={} create_program_address_units={} sysvar_base_cost={}",
        gia.syscall_base_cost, gia.sha256_base_cost, gia.sha256_byte_cost, gia.mem_op_base_cost, gia.cpi_bytes_per_unit, gia.create_program_address_units, gia.sysvar_base_cost);

    println!("== nen: chuong trinh khong goi syscall");
    may.do_cu("khong_syscall", "mov64 r0, 0\nexit", "0", 0);

    println!("== sol_log_: max(syscall_base_cost, len)");
    for len in [5u64, 100, 101, 500] {
        let kq = may.do_cu(&format!("sol_log_ {len} byte"), &log(len), &format!("max(100, {len})"), 100.max(len));
        if len == 5 {
            println!("    nhat ky: {:?}", kq.nhat_ky);
        }
    }

    println!("== sol_sha256: sha256_base_cost + moi doan max(mem_op_base_cost, sha256_byte_cost * len / 2)");
    may.do_cu("sol_sha256 khong doan nao", &sha(0, 0), "85", 85);
    for len in [0u64, 32, 64, 1000] {
        may.do_cu(&format!("sol_sha256 1 doan {len} byte"), &sha(len, 1), &format!("85 + max(10, {len}/2)"), 85 + 10.max(len / 2));
    }
    let tra = format!("{}\nmov64 r1, r10\nadd64 r1, -48\nmov64 r2, 32\nsyscall sol_set_return_data\nmov64 r0, 0\nexit", sha(32, 1).trim_end_matches("\nexit"));
    let kq = may.do_cu("sol_sha256 32 byte + sol_set_return_data", &tra, "85 + 16 + (100 + 32/250)", 85 + 16 + 100);
    println!("    SHA-256 cua 32 byte 0 = {}", hex(&kq.du_lieu_tra_ve.unwrap().1));

    println!("== sol_memcpy_: max(mem_op_base_cost, n / cpi_bytes_per_unit)");
    for n in [8u64, 1000, 2750, 10_000] {
        may.do_cu(&format!("sol_memcpy_ {n} byte"), &memcpy(n), &format!("max(10, {n}/250)"), 10.max(n / 250));
    }

    println!("== sol_create_program_address: create_program_address_units");
    let tao = format!("mov64 r1, {VI_TRI_VAULT}\nstxdw [r10-32], r1\nmov64 r1, 5\nstxdw [r10-24], r1\nmov64 r1, {VI_TRI_BUMP}\nstxdw [r10-16], r1\nmov64 r1, 1\nstxdw [r10-8], r1\nmov64 r1, r10\nadd64 r1, -32\nmov64 r2, 2\nlddw r3, 0x300000000\nlddw r4, 0x300000040\nsyscall sol_create_program_address");
    may.do_cu("sol_create_program_address (\"vault\", 254)", &format!("{tao}\nexit"), "1500", 1500);
    let kq = may.do_cu("sol_create_program_address + sol_set_return_data", &format!("{tao}\nlddw r1, 0x300000040\nmov64 r2, 32\nsyscall sol_set_return_data\nmov64 r0, 0\nexit"), "1500 + 100", 1600);
    println!("    dia chi = {} (chuong 2: 58CDQ9Qgw1ZPedjaTtwrR2MSG4EmmguHSPE2bFtyfinD)", Pubkey::try_from(&kq.du_lieu_tra_ve.unwrap().1[..]).unwrap());

    println!("== sysvar");
    may.do_cu("sol_get_clock_sysvar", "lddw r1, 0x300000000\nsyscall sol_get_clock_sysvar\nexit", "sysvar_base_cost + size_of::<Clock>() = 100 + 40", 140);
    let lay = |len: u64| format!("mov64 r1, {VI_TRI_CLOCK}\nlddw r2, 0x300000000\nmov64 r3, 0\nmov64 r4, {len}\nsyscall sol_get_sysvar\nexit");
    may.do_cu("sol_get_sysvar Clock 40 byte", &lay(40), "100 + 32/250 + max(40/250, 10)", 110);
    may.do_cu("sol_get_sysvar Clock 8 byte", &lay(8), "100 + 32/250 + max(8/250, 10)", 110);

    println!("== syscall dang ky tren mang chinh (moi truong thuc thi)");
    let thuc_thi = moi_truong_agave(false);
    let mut ten: Vec<(String, u32)> = thuc_thi.get_function_registry().iter()
        .map(|(khoa, (ten, _))| (String::from_utf8_lossy(ten).to_string(), khoa)).collect();
    ten.sort();
    println!("  so syscall: {}", ten.len());
    for (t, khoa) in &ten {
        println!("  {khoa:#010x} {t}");
    }
    let cong = svm_thu::cong_mainnet().runtime_features();
    let trien_khai = Arc::new(morph_into_deployment_environment(thuc_thi.clone(), cong.disable_sbpf_v0_v1_v2_deployment).unwrap());
    println!("  moi truong trien khai (morph_into_deployment_environment): {} syscall, enabled_sbpf_versions={:?}, reject_broken_elfs={}, reject_unregistered_static_syscalls={}",
        trien_khai.get_function_registry().iter().count(), trien_khai.get_config().enabled_sbpf_versions,
        trien_khai.get_config().reject_broken_elfs, trien_khai.get_config().reject_unregistered_static_syscalls);
    let thieu: Vec<&String> = ten.iter().map(|(t, _)| t)
        .filter(|t| trien_khai.get_function_registry().lookup_by_key(hash_symbol_name(t.as_bytes())).is_none()).collect();
    println!("  co o moi truong thuc thi, khong co o moi truong trien khai: {thieu:?}");

    println!("== syscall chua dang ky tren mang chinh");
    for (i, t) in ["sol_remaining_compute_units", "sol_blake3", "sol_big_mod_exp", "sol_invoke_signed_v2", "sol_alloc_free_"].iter().enumerate() {
        let khoa = hash_symbol_name(t.as_bytes());
        let co = thuc_thi.get_function_registry().lookup_by_key(khoa).is_some();
        println!("  {t} (khoa {khoa:#010x}): dang ky o moi truong thuc thi = {co}");
        let nguon = format!("mov64 r1, 0\nmov64 r2, 0\nsyscall {t}\nmov64 r0, 0\nexit");
        let elf = hop_dich_thanh_elf(&nguon, &rodata(), cau_hinh_agave()).unwrap();
        for (ten_mt, mt) in [("thuc_thi", Arc::clone(&*thuc_thi)), ("trien_khai", trien_khai.clone())] {
            let nap = Executable::load(&elf, mt);
            let kq = match &nap {
                Err(l) => format!("nap: Err({l:?})"),
                Ok(ct) => format!("nap: Ok, kiem tra tinh: {:?}", ct.verify::<RequisiteVerifier>()),
            };
            println!("    moi truong {ten_mt}: {kq}");
        }
        let (kq, _) = may.chay(&nguon);
        println!("    goi tren svm-thu (dat thang vao kho): {:?} cu={} | {:?}", kq.trang_thai, kq.don_vi_tinh_toan, kq.nhat_ky);
        let ct = Keypair::new_from_array([200 + i as u8; 32]);
        let kq = trien_khai_bang_giao_dich(&may.mt, &may.a, &ct, &elf);
        println!("    trien khai bang giao dich (DeployWithMaxDataLen): {:?} cu={} | {:?}", kq.trang_thai, kq.don_vi_tinh_toan, kq.nhat_ky);
    }
}
