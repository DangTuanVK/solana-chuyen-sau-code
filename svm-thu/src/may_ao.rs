//! Chương 6: gọi thẳng máy ảo `solana-sbpf` 0.27.0, không qua `InvokeContext` của Agave.
//!
//! Dùng cho các chương trình hợp ngữ vài lệnh (`assemble`) và các ELF dựng tay. `Config`
//! lấy nguyên từ `create_program_runtime_environment` với tập cổng mạng chính, nên giống
//! cấu hình mà `Bank` dùng. Ba điểm khác với đường thực thi của Agave
//! (`program-runtime/src/vm.rs`):
//!
//! 1. Đối tượng ngữ cảnh là `NguCanh` (một bộ đếm lệnh và một bản đồ bộ nhớ), không phải
//!    `InvokeContext`; loader không đăng ký syscall nào, trừ khi ví dụ tự đăng ký.
//! 2. Bản đồ bộ nhớ gồm bốn vùng: rodata, ngăn xếp, heap và MỘT vùng đầu vào ghi được; Agave
//!    chia vùng đầu vào thành nhiều vùng theo tài khoản và gắn trình xử lý vi phạm truy cập
//!    của `TransactionContext`. Ở đây dùng trình xử lý mặc định của sbpf (không sửa vùng).
//! 3. Ngăn xếp và heap cấp mới cho mỗi lần chạy (Agave lấy từ `MEMORY_POOL` theo luồng).

use {
    crate::cong_mainnet,
    solana_program_runtime::execution_budget::SVMTransactionExecutionBudget,
    solana_sbpf::{
        aligned_memory::AlignedMemory,
        assembler::assemble,
        ebpf,
        elf::Executable,
        error::{EbpfError, ProgramResult},
        memory_region::{MemoryMapping, MemoryRegion},
        program::{BuiltinProgram, SBPFVersion},
        vm::{CallFrame, Config, ContextObject, EbpfVm, ExecutionMode},
    },
    solana_syscalls::create_program_runtime_environment,
    std::{ptr, sync::Arc},
};

/// Ngữ cảnh tối thiểu của máy ảo: số CU còn lại và bản đồ bộ nhớ đang dùng.
pub struct NguCanh {
    pub con_lai: u64,
    pub anh_xa: MemoryMapping,
}

impl NguCanh {
    pub fn moi(ngan_sach: u64) -> Self {
        Self {
            con_lai: ngan_sach,
            anh_xa: unsafe {
                MemoryMapping::new(vec![], &Config::default(), SBPFVersion::Reserved).unwrap()
            },
        }
    }
}

impl ContextObject for NguCanh {
    fn consume(&mut self, so_luong: u64) {
        self.con_lai = self.con_lai.saturating_sub(so_luong);
    }
    fn get_remaining(&self) -> u64 {
        self.con_lai
    }
    fn active_mapping_ptr(&mut self) -> ptr::NonNull<MemoryMapping> {
        ptr::NonNull::from_ref(&self.anh_xa)
    }
}

/// `Config` mà Agave v4.5.0 dựng cho môi trường thực thi trên mạng chính
/// (`agave/syscalls/src/lib.rs:339–354`), lấy bằng cách gọi đúng hàm đó.
pub fn cau_hinh_agave() -> Config {
    let cong = cong_mainnet();
    let ngan_sach =
        SVMTransactionExecutionBudget::new_with_defaults(cong.snapshot().raise_cpi_nesting_limit_to_8);
    create_program_runtime_environment(&cong.runtime_features(), &ngan_sach, false, false)
        .expect("tạo môi trường thực thi")
        .get_config()
        .clone()
}

/// Môi trường chạy chương trình của Agave trên mạng chính (đủ syscall), để nạp ELF thật:
/// `trien_khai = false` là môi trường thực thi, `true` là môi trường mà
/// `create_program_runtime_environment` dựng với `reject_deployment_of_broken_elfs = true`.
pub fn moi_truong_agave(
    trien_khai: bool,
) -> solana_program_runtime::loaded_programs::ProgramRuntimeEnvironment {
    let cong = cong_mainnet();
    let ngan_sach =
        SVMTransactionExecutionBudget::new_with_defaults(cong.snapshot().raise_cpi_nesting_limit_to_8);
    create_program_runtime_environment(&cong.runtime_features(), &ngan_sach, trien_khai, false)
        .expect("tạo môi trường")
}

/// Như `cau_hinh_agave`, nhưng chỉ bật đúng một phiên bản SBPF (`assemble` lấy phiên bản từ
/// cận trên của `enabled_sbpf_versions`).
pub fn cau_hinh_phien_ban(phien_ban: SBPFVersion) -> Config {
    Config {
        enabled_sbpf_versions: phien_ban..=phien_ban,
        ..cau_hinh_agave()
    }
}

pub type ChuongTrinh = Executable<NguCanh>;

/// Hợp dịch thành `Executable` (không qua ELF). Ở V3, `new_from_text_bytes` đặt vùng rodata
/// trùng với chính các byte lệnh, tại địa chỉ 0 (`sbpf/src/elf.rs:439–476`).
pub fn hop_dich(nguon: &str, cau_hinh: Config) -> Result<ChuongTrinh, String> {
    assemble::<NguCanh>(nguon, Arc::new(BuiltinProgram::new_loader(cau_hinh)))
}

/// Dựng một ELF SBPF v3 nhỏ nhất mà bộ phân tích chặt nhận: header 64 byte, hai program
/// header 56 byte (rodata `PF_R` ở địa chỉ 0, mã `PF_X` ở `1 << 32`), sau đó là rodata và mã.
/// Không có section header nào.
pub fn dung_elf_v3(rodata: &[u8], ma: &[u8], pc_vao: u64) -> Vec<u8> {
    const EHDR: u64 = 64;
    const PHDR: u64 = 56;
    assert_eq!(rodata.len() % 8, 0);
    let dau_rodata = EHDR + 2 * PHDR;
    let dau_ma = dau_rodata + rodata.len() as u64;
    let mut elf = Vec::new();
    elf.extend_from_slice(&[0x7f, b'E', b'L', b'F', 2, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    elf.extend_from_slice(&3u16.to_le_bytes()); // e_type = ET_DYN
    elf.extend_from_slice(&247u16.to_le_bytes()); // e_machine = EM_BPF
    elf.extend_from_slice(&1u32.to_le_bytes()); // e_version
    elf.extend_from_slice(&(ebpf::MM_BYTECODE_START + pc_vao * 8).to_le_bytes()); // e_entry
    elf.extend_from_slice(&EHDR.to_le_bytes()); // e_phoff
    elf.extend_from_slice(&0u64.to_le_bytes()); // e_shoff
    elf.extend_from_slice(&3u32.to_le_bytes()); // e_flags = 3 (SBPF v3)
    elf.extend_from_slice(&(EHDR as u16).to_le_bytes()); // e_ehsize
    elf.extend_from_slice(&(PHDR as u16).to_le_bytes()); // e_phentsize
    elf.extend_from_slice(&2u16.to_le_bytes()); // e_phnum
    elf.extend_from_slice(&64u16.to_le_bytes()); // e_shentsize
    elf.extend_from_slice(&0u16.to_le_bytes()); // e_shnum
    elf.extend_from_slice(&0u16.to_le_bytes()); // e_shstrndx
    for (co, vaddr, vi_tri, do_dai) in [
        (4u32, ebpf::MM_RODATA_START, dau_rodata, rodata.len() as u64), // PF_R
        (1u32, ebpf::MM_BYTECODE_START, dau_ma, ma.len() as u64),       // PF_X
    ] {
        elf.extend_from_slice(&1u32.to_le_bytes()); // p_type = PT_LOAD
        elf.extend_from_slice(&co.to_le_bytes());
        elf.extend_from_slice(&vi_tri.to_le_bytes());
        elf.extend_from_slice(&vaddr.to_le_bytes()); // p_vaddr
        elf.extend_from_slice(&vaddr.to_le_bytes()); // p_paddr
        elf.extend_from_slice(&do_dai.to_le_bytes()); // p_filesz
        elf.extend_from_slice(&do_dai.to_le_bytes()); // p_memsz
        elf.extend_from_slice(&8u64.to_le_bytes()); // p_align
    }
    elf.extend_from_slice(rodata);
    elf.extend_from_slice(ma);
    elf
}

/// Hợp dịch `nguon` ở V3, sau đó gói các byte lệnh vào một ELF v3 có vùng rodata riêng và
/// nạp lại bằng `Executable::load` (bộ phân tích chặt), như một chương trình đã triển khai.
pub fn hop_dich_thanh_elf(nguon: &str, rodata: &[u8], cau_hinh: Config) -> Result<Vec<u8>, String> {
    let tam = hop_dich(nguon, cau_hinh_phien_ban(SBPFVersion::V3))?;
    let pc_vao = tam.get_entrypoint_instruction_offset() as u64;
    let elf = dung_elf_v3(rodata, tam.get_text_bytes().1, pc_vao);
    nap_elf(&elf, cau_hinh).map_err(|l| format!("{l:?}"))?;
    Ok(elf)
}

pub fn nap_elf(elf: &[u8], cau_hinh: Config) -> Result<ChuongTrinh, EbpfError> {
    Executable::<NguCanh>::from_elf(elf, Arc::new(BuiltinProgram::new_loader(cau_hinh)))
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum CheDo {
    ThongDich,
    Jit,
}

impl CheDo {
    pub fn ten(self) -> &'static str {
        match self {
            CheDo::ThongDich => "thong_dich",
            CheDo::Jit => "jit",
        }
    }
}

/// Kết quả một lần chạy.
#[derive(Debug, Clone)]
pub struct KetQuaChay {
    /// Số lệnh đã tính (CU), là giá trị đầu của `EbpfVm::execute_program`.
    pub cu: u64,
    /// `Ok(r0)` hoặc `Err((tên biến thể kiểu Debug, thông báo kiểu Display))`.
    pub ket_qua: Result<u64, (String, String)>,
    /// `vm.registers[11]` sau khi dừng.
    pub pc: u64,
    pub thanh_ghi: [u64; 12],
    /// `vm.call_depth` sau khi dừng.
    pub do_sau: u64,
    /// Nội dung vùng đầu vào sau khi chạy.
    pub vao: Vec<u8>,
}

impl KetQuaChay {
    pub fn mo_ta(&self) -> String {
        match &self.ket_qua {
            Ok(r0) => format!("Ok(r0={r0})"),
            Err((ten, _)) => format!("Err({ten})"),
        }
    }
}

pub const KICH_THUOC_HEAP: usize = 32 * 1024;

/// Cấp ngăn xếp, heap và vùng đầu vào, dựng bản đồ bốn vùng như
/// `configure_program_regions` (`agave/program-runtime/src/vm.rs:79–106`), gọi `chay_vm`.
pub fn voi_may_ao<R>(
    ct: &ChuongTrinh,
    ngan_sach: u64,
    vao: &[u8],
    viec: impl FnOnce(&mut EbpfVm<NguCanh>, &mut [CallFrame]) -> R,
) -> (R, Vec<u8>) {
    let cau_hinh = ct.get_config();
    let phien_ban = ct.get_sbpf_version();
    let mut ngan_xep = AlignedMemory::<{ ebpf::HOST_ALIGN }>::zero_filled(cau_hinh.stack_size());
    let mut heap = AlignedMemory::<{ ebpf::HOST_ALIGN }>::zero_filled(KICH_THUOC_HEAP);
    let mut vao = vao.to_vec();
    let do_dai_ngan_xep = ngan_xep.len();
    let cac_vung = vec![
        ct.get_ro_region(),
        MemoryRegion::new_gapped(
            &raw mut *ngan_xep.as_slice_mut(),
            ebpf::MM_STACK_START,
            if phien_ban.stack_frame_gaps() && cau_hinh.enable_stack_frame_gaps {
                cau_hinh.stack_frame_size as u64
            } else {
                0
            },
        ),
        MemoryRegion::new(&raw mut *heap.as_slice_mut(), ebpf::MM_HEAP_START),
        MemoryRegion::new(&raw mut vao[..], ebpf::MM_INPUT_START),
    ];
    let mut ngu_canh = NguCanh::moi(ngan_sach);
    ngu_canh.anh_xa = unsafe { MemoryMapping::new(cac_vung, cau_hinh, phien_ban).unwrap() };
    let mut khung = vec![CallFrame::default(); cau_hinh.max_call_depth];
    let kq = {
        let mut vm = EbpfVm::new(ct.get_loader().clone(), phien_ban, &mut ngu_canh, do_dai_ngan_xep);
        vm.registers[1] = ebpf::MM_INPUT_START;
        viec(&mut vm, &mut khung)
    };
    drop(ngu_canh);
    (kq, vao)
}

/// Chạy chương trình một lần ở chế độ đã chọn. Chế độ JIT biên dịch trước nếu chưa có mã máy.
pub fn chay(ct: &ChuongTrinh, che_do: CheDo, ngan_sach: u64, vao: &[u8]) -> KetQuaChay {
    if che_do == CheDo::Jit && ct.get_compiled_program().is_none() {
        ct.jit_compile().expect("biên dịch JIT");
    }
    let ((cu, ket_qua, thanh_ghi, do_sau), vao) = voi_may_ao(ct, ngan_sach, vao, |vm, khung| {
        let mut che_do_vm = match che_do {
            CheDo::ThongDich => ExecutionMode::Interpreted,
            CheDo::Jit => ExecutionMode::Jit,
        };
        let (cu, ket_qua) = vm.execute_program(ct, &mut che_do_vm, khung);
        (cu, ket_qua, vm.registers, vm.call_depth)
    });
    KetQuaChay {
        cu,
        ket_qua: match ket_qua {
            ProgramResult::Ok(r0) => Ok(r0),
            ProgramResult::Err(loi) => Err((format!("{loi:?}"), format!("{loi}"))),
        },
        pc: thanh_ghi[11],
        thanh_ghi,
        do_sau,
        vao,
    }
}

/// 8 byte của từng ô lệnh, dạng hex cách nhau bằng dấu cách.
pub fn hex_lenh(ma: &[u8]) -> Vec<String> {
    ma.chunks(8)
        .map(|o| o.iter().map(|b| format!("{b:02x}")).collect::<Vec<_>>().join(" "))
        .collect()
}

/// Triển khai `elf` bằng một giao dịch thật của loader v3 (`DeployWithMaxDataLen`), không
/// đặt thẳng vào kho như `MoiTruong::trien_khai`. Tài khoản bộ đệm (Buffer) chứa sẵn ELF được
/// đặt vào kho trước; giao dịch gồm hai lệnh do `deploy_with_max_program_len` dựng: tạo tài
/// khoản chương trình và triển khai. ELF được nạp và kiểm trong môi trường triển khai
/// (`deploy_program`, `agave/program-runtime/src/deploy.rs:52`).
pub fn trien_khai_bang_giao_dich(
    mt: &crate::MoiTruong,
    nguoi_tra: &solana_keypair::Keypair,
    chuong_trinh: &solana_keypair::Keypair,
    elf: &[u8],
) -> crate::KetQua {
    use {
        solana_account::{AccountSharedData, WritableAccount, state_traits::StateMutWincode as _},
        solana_loader_v3_interface::{instruction::deploy_with_max_program_len, state::UpgradeableLoaderState},
        solana_sdk_ids::bpf_loader_upgradeable,
        solana_signer::Signer,
        solana_transaction::Transaction,
    };
    let bo_dem = solana_pubkey::Pubkey::new_from_array(
        solana_hash::Hash::new_from_array(chuong_trinh.pubkey().to_bytes()).to_bytes().map(|b| b ^ 0x5a),
    );
    let dau = UpgradeableLoaderState::size_of_buffer_metadata();
    let kich_thuoc = dau + elf.len();
    let mut tk = AccountSharedData::new_data_with_space(
        mt.rent.minimum_balance(kich_thuoc),
        &UpgradeableLoaderState::Buffer { authority_address: Some(nguoi_tra.pubkey()) },
        kich_thuoc,
        &bpf_loader_upgradeable::id(),
    )
    .unwrap();
    tk.data_as_mut_slice()[dau..].copy_from_slice(elf);
    mt.dat_tai_khoan(bo_dem, tk);
    let cac_lenh = deploy_with_max_program_len(
        &nguoi_tra.pubkey(),
        &chuong_trinh.pubkey(),
        &bo_dem,
        &nguoi_tra.pubkey(),
        mt.rent.minimum_balance(UpgradeableLoaderState::size_of_program()),
        elf.len(),
    )
    .unwrap();
    let gd = Transaction::new_signed_with_payer(
        &cac_lenh,
        Some(&nguoi_tra.pubkey()),
        &[nguoi_tra, chuong_trinh],
        mt.blockhash,
    );
    mt.thuc_thi(vec![gd]).remove(0)
}
