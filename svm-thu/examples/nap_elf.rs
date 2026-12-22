//! Chương 6: nạp ELF. In các thông tin `Executable::load` rút ra từ `toi_thieu.so` (SBPF v3)
//! kèm bản dịch ngược, sau đó sửa từng byte của tệp để thu lỗi thật của bộ phân tích chặt,
//! của kiểm tra tĩnh, của lời gọi trên SVM và của giao dịch triển khai (loader v3).
//! Dùng: cargo run --example nap_elf -- <toi_thieu.so> <một ELF SBPF v0>
use {
    agave_feature_set as feature_set,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_program_runtime::deploy::morph_into_deployment_environment,
    solana_pubkey::Pubkey,
    solana_sbpf::{elf::Executable, static_analysis::Analysis, verifier::RequisiteVerifier},
    solana_signer::Signer,
    solana_transaction::Transaction,
    std::sync::Arc,
    svm_thu::{
        EPOCH_MAINNET, KetQua, MoiTruong, SLOT_MAINNET, cong_mainnet,
        may_ao::{hex_lenh, moi_truong_agave, trien_khai_bang_giao_dich},
    },
};

fn u16_tai(b: &[u8], i: usize) -> u16 {
    u16::from_le_bytes(b[i..i + 2].try_into().unwrap())
}
fn u32_tai(b: &[u8], i: usize) -> u32 {
    u32::from_le_bytes(b[i..i + 4].try_into().unwrap())
}
fn u64_tai(b: &[u8], i: usize) -> u64 {
    u64::from_le_bytes(b[i..i + 8].try_into().unwrap())
}
fn dat_u16(b: &mut [u8], i: usize, v: u16) {
    b[i..i + 2].copy_from_slice(&v.to_le_bytes());
}
fn dat_u32(b: &mut [u8], i: usize, v: u32) {
    b[i..i + 4].copy_from_slice(&v.to_le_bytes());
}
fn dat_u64(b: &mut [u8], i: usize, v: u64) {
    b[i..i + 8].copy_from_slice(&v.to_le_bytes());
}

// Vị trí các trường của Elf64_Ehdr và Elf64_Phdr (program header thứ i ở 64 + 56 i).
const E_TYPE: usize = 16;
const E_MACHINE: usize = 18;
const E_ENTRY: usize = 24;
const E_PHOFF: usize = 32;
const E_SHOFF: usize = 40;
const E_FLAGS: usize = 48;
const E_EHSIZE: usize = 52;
const E_PHNUM: usize = 56;
const fn ph(i: usize) -> usize {
    64 + 56 * i
}
const P_TYPE: usize = 0;
const P_FLAGS: usize = 4;
const P_OFFSET: usize = 8;
const P_VADDR: usize = 16;
const P_PADDR: usize = 24;
const P_FILESZ: usize = 32;
const P_MEMSZ: usize = 40;

struct May {
    mt: MoiTruong,
    a: Keypair,
    so: u8,
}

impl May {
    fn moi(mt: MoiTruong) -> Self {
        let a = Keypair::new_from_array([1; 32]);
        mt.nap(a.pubkey(), 1_000_000_000_000);
        Self { mt, a, so: 100 }
    }
    /// Đặt thẳng ELF vào kho và gọi một lần.
    fn goi(&mut self, elf: &[u8]) -> KetQua {
        self.so += 1;
        let ct = Pubkey::new_from_array([self.so; 32]);
        self.mt.trien_khai(ct, elf);
        let lenh = Instruction::new_with_bytes(ct, &[], vec![]);
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&self.a.pubkey()), &[&self.a], self.mt.blockhash);
        self.mt.thuc_thi(vec![gd]).remove(0)
    }
    fn trien_khai(&mut self, elf: &[u8]) -> KetQua {
        self.so += 1;
        let ct = Keypair::new_from_array([self.so; 32]);
        trien_khai_bang_giao_dich(&self.mt, &self.a, &ct, elf)
    }
}

/// Dòng nhật ký do chương trình hoặc loader ghi, bỏ các dòng "Program ... invoke/success".
fn nhat_ky_loi(kq: &KetQua) -> String {
    kq.nhat_ky
        .iter()
        .filter(|d| !d.contains(" invoke [") && !d.ends_with(" success") && !d.contains(" consumed "))
        .map(|d| {
            // Bỏ địa chỉ chương trình (khác nhau giữa các trường hợp).
            let cac_tu: Vec<&str> = d.split(' ').collect();
            if cac_tu.len() > 2 && cac_tu[0] == "Program" && cac_tu[2] == "failed:" {
                format!("Program <ct> {}", cac_tu[2..].join(" "))
            } else {
                d.clone()
            }
        })
        .collect::<Vec<_>>()
        .join(" | ")
}

fn main() {
    let goc = std::fs::read(std::env::args().nth(1).expect("thiếu toi_thieu.so")).unwrap();
    let v0 = std::fs::read(std::env::args().nth(2).expect("thiếu ELF v0")).unwrap();
    let thuc_thi = moi_truong_agave(false);
    let cong = cong_mainnet().runtime_features();
    let trien_khai = Arc::new(morph_into_deployment_environment(thuc_thi.clone(), cong.disable_sbpf_v0_v1_v2_deployment).unwrap());
    let mut may = May::moi(MoiTruong::mainnet());

    println!("== toi_thieu.so nguyen ven");
    println!("  kich thuoc {} byte; e_type={} e_machine={} e_entry={:#x} e_phoff={} e_shoff={} e_flags={} e_ehsize={} e_phnum={}",
        goc.len(), u16_tai(&goc, E_TYPE), u16_tai(&goc, E_MACHINE), u64_tai(&goc, E_ENTRY), u64_tai(&goc, E_PHOFF),
        u64_tai(&goc, E_SHOFF), u32_tai(&goc, E_FLAGS), u16_tai(&goc, E_EHSIZE), u16_tai(&goc, E_PHNUM));
    for i in 0..u16_tai(&goc, E_PHNUM) as usize {
        let p = ph(i);
        println!("  program header {i}: p_type={:#x} p_flags={} p_offset={} p_vaddr={:#x} p_paddr={:#x} p_filesz={} p_memsz={}",
            u32_tai(&goc, p + P_TYPE), u32_tai(&goc, p + P_FLAGS), u64_tai(&goc, p + P_OFFSET), u64_tai(&goc, p + P_VADDR),
            u64_tai(&goc, p + P_PADDR), u64_tai(&goc, p + P_FILESZ), u64_tai(&goc, p + P_MEMSZ));
    }
    let ct = Executable::load(&goc, Arc::clone(&*thuc_thi)).unwrap();
    let (dia_chi_ma, ma) = ct.get_text_bytes();
    let ro = ct.get_ro_region();
    println!("  Executable::load: phien_ban={:?} pc_vao={} so_o_lenh={}", ct.get_sbpf_version(), ct.get_entrypoint_instruction_offset(), ma.len() / 8);
    println!("  vung rodata: dia chi ao {:#x}..{:#x} ({} byte) = {}", ro.vm_addr_range().start, ro.vm_addr_range().end, ct.get_ro_section().len(), hex_lenh(ct.get_ro_section()).join(" | "));
    println!("  doan ma: dia chi ao {dia_chi_ma:#x}, {} byte", ma.len());
    println!("  kiem tra tinh: {:?}", ct.verify::<RequisiteVerifier>());
    let pt = Analysis::from_executable(&ct).unwrap();
    for (lenh, hex) in pt.instructions.iter().zip(hex_lenh(ma)) {
        println!("  pc={}  {hex}  {}", lenh.ptr, pt.disassemble_instruction(lenh, lenh.ptr));
    }
    let mut ra = Vec::new();
    pt.disassemble(&mut ra).unwrap();
    println!("  Analysis::disassemble:");
    for dong in String::from_utf8(ra).unwrap().lines() {
        println!("    {dong}");
    }
    let kq = may.goi(&goc);
    println!("  goi tren SVM: {:?} cu={}", kq.trang_thai, kq.don_vi_tinh_toan);
    let kq = may.trien_khai(&goc);
    println!("  trien khai bang giao dich: {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));

    // Vị trí của rodata và mã trong tệp gốc.
    let (ro_off, ro_len) = (u64_tai(&goc, ph(0) + P_OFFSET) as usize, u64_tai(&goc, ph(0) + P_FILESZ) as usize);
    let (ma_off, ma_len) = (u64_tai(&goc, ph(1) + P_OFFSET) as usize, u64_tai(&goc, ph(1) + P_FILESZ) as usize);
    let entry = u64_tai(&goc, E_ENTRY);
    type Sua = Box<dyn Fn(&mut Vec<u8>)>;
    let mut ds: Vec<(String, Sua)> = Vec::new();
    let mut them = |ten: &str, sua: Sua| ds.push((ten.to_string(), sua));
    for f in [0u32, 1, 2, 4, 5] {
        them(&format!("e_flags = {f}"), Box::new(move |b| dat_u32(b, E_FLAGS, f)));
    }
    them("e_entry + 4 (khong chia het cho 8)", Box::new(move |b| dat_u64(b, E_ENTRY, entry + 4)));
    them("e_entry + 8 (lenh thu hai)", Box::new(move |b| dat_u64(b, E_ENTRY, entry + 8)));
    them("e_entry = 0 (ngoai doan ma)", Box::new(|b| dat_u64(b, E_ENTRY, 0)));
    them("e_entry = cuoi doan ma", Box::new(move |b| dat_u64(b, E_ENTRY, (1u64 << 32) + ma_len as u64)));
    them("e_machine = 62 (x86-64)", Box::new(|b| dat_u16(b, E_MACHINE, 62)));
    them("e_type = 2 (ET_EXEC; khong duoc kiem)", Box::new(|b| dat_u16(b, E_TYPE, 2)));
    them("e_shoff = 0xffffffff (khong duoc kiem)", Box::new(|b| dat_u64(b, E_SHOFF, 0xffff_ffff)));
    them("e_phoff = 72", Box::new(|b| dat_u64(b, E_PHOFF, 72)));
    them("e_ehsize = 60", Box::new(|b| dat_u16(b, E_EHSIZE, 60)));
    them("ei_class = 1 (32 bit)", Box::new(|b| b[4] = 1));
    them("ei_data = 2 (big-endian)", Box::new(|b| b[5] = 2));
    them("e_phnum = 0", Box::new(|b| dat_u16(b, E_PHNUM, 0)));
    them("e_phnum = 1 (chi con header rodata)", Box::new(|b| dat_u16(b, E_PHNUM, 1)));
    them("e_phnum = 2 (bo header thu ba)", Box::new(|b| dat_u16(b, E_PHNUM, 2)));
    them("e_phnum = 1000 (bang header vuot tep)", Box::new(|b| dat_u16(b, E_PHNUM, 1000)));
    them("header thu ba: p_type, p_flags, p_vaddr tuy y (khong duoc kiem)", Box::new(|b| {
        dat_u32(b, ph(2) + P_TYPE, 0x7777);
        dat_u32(b, ph(2) + P_FLAGS, 7);
        dat_u64(b, ph(2) + P_VADDR, 0x5_0000_0000);
    }));
    them("rodata: p_vaddr = 8", Box::new(|b| dat_u64(b, ph(0) + P_VADDR, 8)));
    them("rodata: p_flags = 6 (R+W)", Box::new(|b| dat_u32(b, ph(0) + P_FLAGS, 6)));
    them("rodata: p_type = 2 (PT_DYNAMIC)", Box::new(|b| dat_u32(b, ph(0) + P_TYPE, 2)));
    them("rodata: p_offset + 8", Box::new(move |b| dat_u64(b, ph(0) + P_OFFSET, ro_off as u64 + 8)));
    them("rodata: p_filesz = 4 (khong chia het cho 8)", Box::new(|b| {
        dat_u64(b, ph(0) + P_FILESZ, 4);
        dat_u64(b, ph(0) + P_MEMSZ, 4);
    }));
    them("ma: p_vaddr = 0x1_0000_0008", Box::new(|b| dat_u64(b, ph(1) + P_VADDR, 0x1_0000_0008)));
    them("ma: p_vaddr = 0x2_0000_0000", Box::new(|b| dat_u64(b, ph(1) + P_VADDR, 0x2_0000_0000)));
    them("ma: p_paddr = 0", Box::new(|b| dat_u64(b, ph(1) + P_PADDR, 0)));
    them("ma: p_flags = 5 (R+X)", Box::new(|b| dat_u32(b, ph(1) + P_FLAGS, 5)));
    them("ma: p_flags = 4 (R)", Box::new(|b| dat_u32(b, ph(1) + P_FLAGS, 4)));
    them("ma: p_filesz = p_memsz = 20 (khong chia het cho 8)", Box::new(|b| {
        dat_u64(b, ph(1) + P_FILESZ, 20);
        dat_u64(b, ph(1) + P_MEMSZ, 20);
    }));
    them("ma: p_filesz = p_memsz = 16 (bo lenh exit)", Box::new(|b| {
        dat_u64(b, ph(1) + P_FILESZ, 16);
        dat_u64(b, ph(1) + P_MEMSZ, 16);
    }));
    them("ma: p_memsz = p_filesz + 8", Box::new(move |b| dat_u64(b, ph(1) + P_MEMSZ, ma_len as u64 + 8)));
    them("ma: p_filesz = p_memsz = 1 << 32 (vuot tep)", Box::new(|b| {
        dat_u64(b, ph(1) + P_FILESZ, 1 << 32);
        dat_u64(b, ph(1) + P_MEMSZ, 1 << 32);
    }));
    them("doi cho hai header rodata va ma", Box::new(|b| {
        let (a, c) = (b[ph(0)..ph(1)].to_vec(), b[ph(1)..ph(2)].to_vec());
        b[ph(0)..ph(1)].copy_from_slice(&c);
        b[ph(1)..ph(2)].copy_from_slice(&a);
    }));
    for n in [0usize, 32, 63, 64, 120, 232, 240, 256, 263] {
        them(&format!("cat cut con {n} byte"), Box::new(move |b| b.truncate(n)));
    }
    them("cat cut con 264 byte (het doan ma, bo bang section)", Box::new(move |b| b.truncate(ma_off + ma_len)));
    them("opcode lenh dau = 0xff", Box::new(move |b| b[ma_off] = 0xff));
    them("lenh cuoi (exit) doi thanh mov64 r0, 0", Box::new(move |b| b[ma_off + ma_len - 8] = 0xb7));
    let _ = ro_len;

    println!("== cac ban hong: Executable::load va kiem tra tinh (moi truong thuc thi | moi truong trien khai), goi tren SVM, trien khai bang giao dich");
    for (ten, sua) in &ds {
        let mut elf = goc.clone();
        sua(&mut elf);
        println!("  {ten}");
        let mut dong = vec![];
        for mt in [Arc::clone(&*thuc_thi), trien_khai.clone()] {
            dong.push(match Executable::load(&elf, mt) {
                Err(l) => format!("nap Err({l:?})"),
                Ok(ct) => match ct.verify::<RequisiteVerifier>() {
                    Err(l) => format!("nap Ok, kiem tra tinh Err({l:?})"),
                    Ok(()) => format!("nap Ok (pc_vao={}, {} o lenh), kiem tra tinh Ok", ct.get_entrypoint_instruction_offset(), ct.get_text_bytes().1.len() / 8),
                },
            });
        }
        if dong[0] == dong[1] {
            println!("    {} (hai moi truong nhu nhau)", dong[0]);
        } else {
            println!("    thuc thi: {} | trien khai: {}", dong[0], dong[1]);
        }
        if elf.is_empty() {
            println!("    (tep rong: khong dat duoc vao tai khoan bo dem, bo qua hai buoc SVM)");
            continue;
        }
        let kq = may.goi(&elf);
        println!("    goi tren SVM: {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));
        let kq = may.trien_khai(&elf);
        println!("    trien khai: {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));
    }

    println!("== ELF SBPF v0 ({} byte, e_flags={}) duoi tap cong mang chinh (SIMD-0500: disable_sbpf_v0_v1_v2_deployment da bat)", v0.len(), u32_tai(&v0, E_FLAGS));
    for (ten, mt) in [("thuc thi", Arc::clone(&*thuc_thi)), ("trien khai", trien_khai.clone())] {
        let kq = match Executable::load(&v0, mt) {
            Err(l) => format!("nap Err({l:?}) \"{l}\""),
            Ok(ct) => format!("nap Ok ({:?}, {} o lenh), kiem tra tinh {:?}", ct.get_sbpf_version(), ct.get_text_bytes().1.len() / 8, ct.verify::<RequisiteVerifier>()),
        };
        println!("  moi truong {ten}: {kq}");
    }
    let kq = may.goi(&v0);
    println!("  goi tren SVM (chuong trinh v0 da co san trong kho): {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));
    let kq = may.trien_khai(&v0);
    println!("  trien khai bang giao dich: {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));

    println!("== cung ELF v0 khi tat cong disable_sbpf_v0_v1_v2_deployment (gia dinh, truoc slot 479.952.000)");
    let mut cong = cong_mainnet();
    cong.deactivate(&feature_set::disable_sbpf_v0_v1_v2_deployment::id());
    let mut may_cu = May::moi(MoiTruong::moi(cong, SLOT_MAINNET, EPOCH_MAINNET));
    let kq = may_cu.trien_khai(&v0);
    println!("  trien khai bang giao dich: {:?} cu={} | {}", kq.trang_thai, kq.don_vi_tinh_toan, nhat_ky_loi(&kq));
}
