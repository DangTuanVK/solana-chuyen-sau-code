"""Hằng số của chương 6, mỗi hằng số kèm chỗ đọc lại trong mã nguồn (tệp:dòng).

Nguồn: sbpf v0.27.0 (code-solana/sbpf, trùng từng byte với crate solana-sbpf-0.27.0 trong registry của cargo
mà Agave biên dịch; hàm so_voi_registry kiểm lại), Agave v4.5.0 (code-solana/agave) và hai crate của
solana-sdk trong registry (solana-program-entrypoint 3.1.1, solana-account-info 3.1.1).

Giá trị viết sẵn trong tệp này; hàm doi_chieu mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại
giá trị từ dòng đó và dừng chương trình nếu lệch. Bảng opcode (OPCODE) được tính lại từ các hằng `pub const`
của src/ebpf.rs (phép `|` trên các cờ lớp lệnh), không chép từ tài liệu.

Registry của cargo được tìm theo biến môi trường CARGO_HOME (env.sh của solana-tools đặt sẵn); nếu không có
thì tìm ở ../solana-tools/cargo cạnh thư mục sách."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402,F401  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
AGAVE = os.path.join(GOC, "code-solana", "agave")
SBPF = os.path.join(GOC, "code-solana", "sbpf")
_CARGO = os.environ.get("CARGO_HOME") or os.path.join(GOC, "..", "solana-tools", "cargo")
REGISTRY = sorted(glob.glob(os.path.join(_CARGO, "registry", "src", "index.crates.io-*")))


def so(s):
    s = s.replace("_", "").strip()
    return int(s, 16) if s.lower().startswith("0x") else int(s)


def tich(s):
    """Tính biểu thức hằng dạng '10 * 1024 * 1024' hoặc '1_024 * 10'."""
    kq = 1
    for thua_so in s.split("*"):
        kq *= so(thua_so)
    return kq


def duong_dan(tep):
    """'sbpf:src/vm.rs' -> (đường dẫn thật, nhãn). Tiền tố: sbpf:, agave:, registry:."""
    kho, ten = tep.split(":", 1)
    if kho == "registry":
        if not REGISTRY:
            raise SystemExit("khong tim thay registry cua cargo; hay source env.sh cua solana-tools")
        return os.path.join(REGISTRY[0], ten), tep
    return os.path.join({"sbpf": SBPF, "agave": AGAVE}[kho], ten), tep


def tim(tep, mau, tu_dong=1):
    """Trả (match, số dòng, nhãn tệp) của dòng đầu tiên khớp mẫu kể từ dòng tu_dong."""
    duong, nhan = duong_dan(tep)
    for so_dong, dong in enumerate(open(duong, encoding="utf8"), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong, nhan
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


def doi_chieu(gia_tri, tep, mau, tinh=lambda m: tich(m.group(1)), tu_dong=1):
    m, so_dong, nhan = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {nhan}:{so_dong} cho {doc_duoc}, tep hang_so.py ghi {gia_tri}")
    return f"{nhan}:{so_dong}"


_NGUON = {}


def hang(ten, gia_tri, tep, mau, **kw):
    _NGUON[ten] = doi_chieu(gia_tri, tep, mau, **kw)
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


# ---------------------------------------------------------------------------------------------
# Hằng của src/ebpf.rs: đọc mọi dòng `pub const TEN: KIEU = BIEU_THUC;` và tính lại biểu thức.
# ---------------------------------------------------------------------------------------------
def doc_ebpf():
    """Trả {tên: (giá trị, số dòng)} cho mọi hằng số nguyên của src/ebpf.rs."""
    kq = {}
    moi_truong = {}
    for so_dong, dong in enumerate(open(os.path.join(SBPF, "src", "ebpf.rs"), encoding="utf8"), start=1):
        m = re.match(r"pub const (\w+): (u8|u64|usize) = ([^;]+);", dong)
        if not m:
            continue
        bieu_thuc = m.group(3)
        if not re.fullmatch(r"[\w\s|*<>()+\-]+", bieu_thuc):
            raise SystemExit(f"bieu thuc la o ebpf.rs:{so_dong}: {bieu_thuc}")
        gia_tri = eval(bieu_thuc, {"__builtins__": {}}, moi_truong)  # chỉ gồm tên hằng, số, | * << +
        moi_truong[m.group(1)] = gia_tri
        kq[m.group(1)] = (gia_tri, so_dong)
    return kq


EBPF = doc_ebpf()


def ebpf(ten, gia_tri):
    doc_duoc, so_dong = EBPF[ten]
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: sbpf:src/ebpf.rs:{so_dong} {ten} = {doc_duoc:#x}, tep hang_so.py ghi {gia_tri:#x}")
    _NGUON[ten] = f"sbpf:src/ebpf.rs:{so_dong}"
    return gia_tri


# --- Lệnh và vùng nhớ (sbpf:src/ebpf.rs) ---
INSN_SIZE = ebpf("INSN_SIZE", 8)
PROG_MAX_INSNS = ebpf("PROG_MAX_INSNS", 65_536)        # còn khai báo, verifier không dùng
FRAME_PTR_REG = ebpf("FRAME_PTR_REG", 10)
FIRST_SCRATCH_REG = ebpf("FIRST_SCRATCH_REG", 6)
SCRATCH_REGS = ebpf("SCRATCH_REGS", 4)
HOST_ALIGN = ebpf("HOST_ALIGN", 16)
VIRTUAL_ADDRESS_BITS = ebpf("VIRTUAL_ADDRESS_BITS", 32)
MM_REGION_SIZE = ebpf("MM_REGION_SIZE", 1 << 32)
MM_RODATA_START = ebpf("MM_RODATA_START", 0)
MM_BYTECODE_START = ebpf("MM_BYTECODE_START", 0x1_0000_0000)
MM_STACK_START = ebpf("MM_STACK_START", 0x2_0000_0000)
MM_HEAP_START = ebpf("MM_HEAP_START", 0x3_0000_0000)
MM_INPUT_START = ebpf("MM_INPUT_START", 0x4_0000_0000)

# --- Opcode dùng trong chương: tên hằng trong ebpf.rs -> giá trị. Được kiểm với EBPF ở cuối tệp. ---
OPCODE = {
    "LD_DW_IMM": 0x18,
    "LD_B_REG": 0x71, "LD_H_REG": 0x69, "LD_W_REG": 0x61, "LD_DW_REG": 0x79,
    "ST_B_IMM": 0x72, "ST_H_IMM": 0x6a, "ST_W_IMM": 0x62, "ST_DW_IMM": 0x7a,
    "ST_B_REG": 0x73, "ST_H_REG": 0x6b, "ST_W_REG": 0x63, "ST_DW_REG": 0x7b,
    "ADD32_IMM": 0x04, "ADD32_REG": 0x0c, "SUB32_IMM": 0x14, "SUB32_REG": 0x1c,
    "MOV32_IMM": 0xb4, "MOV32_REG": 0xbc, "LE": 0xd4, "BE": 0xdc,
    "ADD64_IMM": 0x07, "ADD64_REG": 0x0f, "SUB64_IMM": 0x17, "SUB64_REG": 0x1f,
    "MUL64_IMM": 0x27, "MUL64_REG": 0x2f, "DIV64_IMM": 0x37, "DIV64_REG": 0x3f,
    "OR64_IMM": 0x47, "AND64_IMM": 0x57, "LSH64_IMM": 0x67, "LSH64_REG": 0x6f,
    "RSH64_IMM": 0x77, "NEG64": 0x87, "MOD64_IMM": 0x97, "MOD64_REG": 0x9f,
    "XOR64_IMM": 0xa7, "MOV64_IMM": 0xb7, "MOV64_REG": 0xbf, "ARSH64_IMM": 0xc7, "HOR64_IMM": 0xf7,
    "DIV32_IMM": 0x34, "DIV32_REG": 0x3c,
    "UDIV32_IMM": 0x46, "UDIV64_IMM": 0x56, "UDIV64_REG": 0x5e, "SDIV64_IMM": 0xd6, "SDIV64_REG": 0xde,
    "UHMUL64_IMM": 0x36, "LMUL64_IMM": 0x96,
    "JA": 0x05, "JEQ64_IMM": 0x15, "JEQ64_REG": 0x1d, "JGT64_IMM": 0x25, "JGE64_IMM": 0x35,
    "JSET64_IMM": 0x45, "JNE64_IMM": 0x55, "JNE64_REG": 0x5d, "JSGT64_IMM": 0x65, "JLT64_IMM": 0xa5,
    "JEQ32_IMM": 0x16, "JEQ32_REG": 0x1e, "JGT32_IMM": 0x26, "JGE32_IMM": 0x36, "JSET32_IMM": 0x46,
    "JNE32_IMM": 0x56, "JNE32_REG": 0x5e, "JSGT32_IMM": 0x66, "JSLE32_IMM": 0xd6, "JSLE32_REG": 0xde,
    "CALL_IMM": 0x85, "CALL_REG": 0x8d, "EXIT": 0x95,
    # V2 dời lệnh nạp/ghi sang lớp ALU (trùng byte với mul/div/mod/neg cũ)
    "LD_1B_REG": 0x2c, "LD_8B_REG": 0x9c, "ST_1B_IMM": 0x27, "ST_8B_IMM": 0x97, "ST_8B_REG": 0x9f,
}
LOP_LENH = {"BPF_LD": 0, "BPF_LDX": 1, "BPF_ST": 2, "BPF_STX": 3, "BPF_ALU32_LOAD": 4, "BPF_JMP64": 5,
            "BPF_JMP32": 6, "BPF_PQR": 6, "BPF_ALU64_STORE": 7}
for _ten, _gt in {**OPCODE, **LOP_LENH}.items():
    if EBPF[_ten][0] != _gt:
        raise SystemExit(f"LECH opcode {_ten}: ebpf.rs:{EBPF[_ten][1]} cho {EBPF[_ten][0]:#04x}, bang ghi {_gt:#04x}")

_VM = "sbpf:src/vm.rs"
_JIT = "sbpf:src/jit.rs"
_MR = "sbpf:src/memory_region.rs"
_INT = "sbpf:src/interpreter.rs"
_EB = "agave:program-runtime/src/execution_budget.rs"
_SC = "agave:syscalls/src/lib.rs"
_PE = "registry:solana-program-entrypoint-3.1.1/src/lib.rs"
_AI = "registry:solana-account-info-3.1.1/src/lib.rs"

# --- Ngăn xếp và heap ---
CO_FRAME = hang("CO_FRAME", 4_096, _VM, r"const DEFAULT_STACK_FRAME_SIZE: usize = ([\d_]+);")
SO_FRAME_TOI_DA = hang("SO_FRAME_TOI_DA", 64, _EB, r"pub const MAX_CALL_DEPTH: usize = ([\d_]+);")
SO_FRAME_MAC_DINH_SBPF = hang("SO_FRAME_MAC_DINH_SBPF", 64, _VM, r"^\s+max_call_depth: ([\d_]+),")
CO_NGAN_XEP = CO_FRAME * SO_FRAME_TOI_DA           # Config::stack_size, sbpf:src/vm.rs:148-150
_NGUON["CO_NGAN_XEP"] = doi_chieu(1, _VM, r"(self\.stack_frame_size \* self\.max_call_depth)", tinh=lambda m: 1)
HEAP_MAC_DINH = hang("HEAP_MAC_DINH", 32 * 1024, _PE, r"pub const HEAP_LENGTH: usize = ([\d_ *]+);")
HEAP_TOI_DA = hang("HEAP_TOI_DA", 256 * 1024, _EB, r"pub const MAX_HEAP_FRAME_BYTES: u32 = ([\d_ *]+);")
GIA_HEAP = hang("GIA_HEAP", 8, _EB, r"pub const DEFAULT_HEAP_COST: u64 = ([\d_]+);")
TRANG_HEAP_KIB = hang("TRANG_HEAP_KIB", 32, "agave:program-runtime/src/vm.rs", r"const PAGE_SIZE_KB: u64 = ([\d_]+);")
DU_TRU_REALLOC = hang("DU_TRU_REALLOC", 10_240, _AI, r"pub const MAX_PERMITTED_DATA_INCREASE: usize = ([\d_ *]+);")
CO_TAI_KHOAN_TOI_DA = hang("CO_TAI_KHOAN_TOI_DA", 10 * 1024 * 1024, "registry:solana-system-interface-3.3.0/src/lib.rs",
                           r"pub const MAX_PERMITTED_DATA_LENGTH: u64 = ([\d_ *]+);")
CO_PROGRAMDATA_METADATA = hang("CO_PROGRAMDATA_METADATA", 45, "registry:solana-loader-v3-interface-9.0.0/src/state.rs",
                               r"^\s+(\d+) // see test_state_size_of_programdata_metadata")

# --- Đồng hồ lệnh ---
CU_MOI_LENH = hang("CU_MOI_LENH", 1, _INT, r"self\.vm\.due_insn_count \+= (\d+);")
KHOANG_KIEM_JIT_AGAVE = hang("KHOANG_KIEM_JIT_AGAVE", 10_000, _SC, r"instruction_meter_checkpoint_distance: ([\d_]+),")
KHOANG_KIEM_JIT_SBPF = hang("KHOANG_KIEM_JIT_SBPF", 1_000, _VM, r"instruction_meter_checkpoint_distance: ([\d_]+),")
TI_LE_NOP_AGAVE = hang("TI_LE_NOP_AGAVE", 256, _SC, r"noop_instruction_rate: ([\d_]+),")
TI_LE_NOP_SBPF = hang("TI_LE_NOP_SBPF", 256, _VM, r"noop_instruction_rate: ([\d_]+),")

# --- JIT ---
JIT_MA_RONG = hang("JIT_MA_RONG", 4_096, _JIT, r"pub const MAX_EMPTY_PROGRAM_MACHINE_CODE_LENGTH: usize = ([\d_]+);")
JIT_MOI_LENH = hang("JIT_MOI_LENH", 110, _JIT, r"pub const MAX_MACHINE_CODE_LENGTH_PER_INSTRUCTION: usize = ([\d_]+);")
JIT_MOI_DIEM_KIEM = hang("JIT_MOI_DIEM_KIEM", 24, _JIT,
                         r"pub const MACHINE_CODE_PER_INSTRUCTION_METER_CHECKPOINT: usize = ([\d_]+);")
JIT_DEM_DAU = hang("JIT_DEM_DAU", 256, _JIT, r"pub const MAX_START_PADDING_LENGTH: usize = ([\d_]+);")

# --- Khác ---
BO_DEM_TRA_VUNG = hang("BO_DEM_TRA_VUNG", 4, _MR, r"const SIZE: usize = ([\d_]+);")
TRE_HIEU_LUC = hang("TRE_HIEU_LUC", 1, "agave:program-runtime/src/program_cache_entry.rs",
                    r"pub const DELAY_VISIBILITY_SLOT_OFFSET: Slot = ([\d_]+);")
KHOA_ENTRYPOINT = hang("KHOA_ENTRYPOINT", 0x71E3CF81, "agave:program-runtime/src/invoke_context.rs",
                       r"const ENTRYPOINT_KEY: u32 = (0x[0-9A-Fa-f]+);", tinh=lambda m: so(m.group(1)))
CU_LOADER_V3 = hang("CU_LOADER_V3", 2_370, "agave:programs/bpf_loader/src/lib.rs",
                    r"const UPGRADEABLE_LOADER_COMPUTE_UNITS: u64 = ([\d_]+);")

# r10 lúc vào chương trình (EbpfVm::new, sbpf:src/vm.rs:380-385): V0, V3 = MM_STACK_START + một frame;
# V1, V2 = MM_STACK_START + cả ngăn xếp.
R10_DAU_V0_V3 = MM_STACK_START + CO_FRAME
R10_DAU_V1_V2 = MM_STACK_START + CO_NGAN_XEP
_NGUON["R10_DAU_V0_V3"] = doi_chieu(1, _VM, r"(registers\[ebpf::FRAME_PTR_REG\] =)", tinh=lambda m: 1)
_NGUON["R10_DAU_V1_V2"] = _NGUON["R10_DAU_V0_V3"]
# r1, r2 lúc vào chương trình (agave:program-runtime/src/vm.rs)
_NGUON["R1_DAU"] = doi_chieu(1, "agave:program-runtime/src/vm.rs", r"(vm\.registers\[1\] = ebpf::MM_INPUT_START;)", tinh=lambda m: 1)
_NGUON["R2_DAU"] = doi_chieu(1, "agave:program-runtime/src/vm.rs",
                             r"(vm\.registers\[2\] = instruction_data_offset as u64;)", tinh=lambda m: 1)
R1_DAU = MM_INPUT_START


def phi_heap(co_heap, gia=GIA_HEAP):
    """calculate_heap_cost (agave:program-runtime/src/vm.rs:36-47): làm tròn lên bội 32 KiB, trừ một trang miễn phí."""
    trang = TRANG_HEAP_KIB * 1024
    return max((co_heap + trang - 1) // trang - 1, 0) * gia


def syscall_dang_ky():
    """Đọc create_program_runtime_environment: trả [(tên syscall, điều kiện | None, dòng)] theo thứ tự đăng ký.
    Điều kiện là tên biến cục bộ (có thể kèm '!') truyền cho register_feature_gated_function!."""
    dong = open(os.path.join(AGAVE, "syscalls", "src", "lib.rs"), encoding="utf8").read().split("\n")
    dau = next(i for i, d in enumerate(dong) if d.startswith("pub fn create_program_runtime_environment("))
    cuoi = next(i for i in range(dau, len(dong)) if dong[i] == "}")
    bien = {}   # biến cục bộ -> trường của feature_set
    kq = []
    i = dau
    while i < cuoi:
        d = dong[i]
        m = re.match(r"\s+let (\w+) =\s*(?:feature_set\.(\w+);)?$", d)
        if m:
            m2 = re.search(r"^\s+feature_set\.(\w+);$", dong[i + 1])
            if m.group(2) or m2:
                bien[m.group(1)] = m.group(2) or m2.group(1)
        m = re.search(r'::register\(&mut result, "(\w+)"\)\?;', d)
        if m:
            kq.append((m.group(1), None, i + 1))
        elif "::register(" in d:   # lời gọi trải nhiều dòng
            ten = re.search(r'"(\w+)"', dong[i + 2]).group(1)
            kq.append((ten, None, i + 3))
        if "register_feature_gated_function!(" in d:
            dk = dong[i + 2].strip().rstrip(",")
            ten = re.search(r'"(\w+)"', dong[i + 3]).group(1)
            phu_dinh = dk.startswith("!")
            ten_bien = dk.lstrip("!")
            cong = bien.get(ten_bien, ten_bien)   # reject_deployment_of_broken_elfs là tham số, không phải cổng
            kq.append((ten, ("!" if phu_dinh else "") + cong, i + 4))
        i += 1
    return kq, dau + 1, cuoi + 1


def cong_mainnet():
    """Đọc phan-tich/cong-tinh-nang.txt: trả ({tên cổng: (slot, epoch) | None nếu chưa bật}, dòng ghi nguồn)."""
    kq = {}
    nguon_cong = ""
    for dong in open(os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt"), encoding="utf8"):
        if dong.startswith("lay luc"):
            nguon_cong = dong.strip()
        m = re.match(r"(\d+) ep (\d+) (\S+) \|", dong)
        if m:
            kq[m.group(3)] = (int(m.group(1)), int(m.group(2)))
            continue
        m = re.match(r"(None|khong-phai-feature) (\S+) \|", dong)
        if m:
            kq[m.group(2)] = None
    return kq, nguon_cong


def so_voi_registry():
    """So từng byte mọi tệp .rs trong src/ của code-solana/sbpf với crate solana-sbpf-0.27.0 trong registry."""
    if not REGISTRY:
        return None
    goc_reg = os.path.join(REGISTRY[0], "solana-sbpf-0.27.0")
    tep = sorted(glob.glob(os.path.join(SBPF, "src", "**", "*.rs"), recursive=True))
    lech = [os.path.relpath(t, SBPF) for t in tep
            if open(t, "rb").read() != open(os.path.join(goc_reg, os.path.relpath(t, SBPF)), "rb").read()]
    return len(tep), lech


if __name__ == "__main__":
    print("# Hang so chuong 6 doc lai tu ma nguon (sbpf v0.27.0, Agave v4.5.0, registry cua cargo)")
    kq = so_voi_registry()
    if kq is None:
        print("so voi registry: khong tim thay registry cua cargo")
    else:
        if kq[1]:
            raise SystemExit(f"LECH giua code-solana/sbpf va registry: {kq[1]}")
        print(f"so voi registry: {kq[0]} tep .rs trong src/ cua code-solana/sbpf trung tung byte voi solana-sbpf-0.27.0")
    for ten in _NGUON:
        gt = globals().get(ten)
        if gt is None:
            print(f"{ten:26}   (xem ma)        {_NGUON[ten]}")
        elif ten.startswith(("MM_", "R10_", "R1_", "KHOA_")):
            print(f"{ten:26} = {gt:#14x}   {_NGUON[ten]}")
        else:
            print(f"{ten:26} = {cham(gt):>14}   {_NGUON[ten]}")
    print(f"ngan xep = {SO_FRAME_TOI_DA} x {cham(CO_FRAME)} = {cham(CO_NGAN_XEP)} byte; dia chi cuoi + 1 = {MM_STACK_START + CO_NGAN_XEP:#x}")
    print(f"ELF toi da qua loader v3 = {cham(CO_TAI_KHOAN_TOI_DA)} - {CO_PROGRAMDATA_METADATA} = "
          f"{cham(CO_TAI_KHOAN_TOI_DA - CO_PROGRAMDATA_METADATA)} byte")
    print("phi heap (CU): " + ", ".join(f"{k} KiB -> {phi_heap(k * 1024)}" for k in (32, 33, 64, 128, 256)))

    print("\n# Bang opcode dung trong chuong (tinh lai tu cac hang pub const cua sbpf:src/ebpf.rs)")
    for ten, gt in OPCODE.items():
        print(f"  {ten:12} = {gt:#04x}   lop {gt & 7}   ebpf.rs:{EBPF[ten][1]}")
    trung = {}
    for ten, (gt, _d) in EBPF.items():
        if re.fullmatch(r"[A-Z0-9_]+", ten) and not ten.startswith(("BPF_", "MM_")) and ten not in (
                "PROG_MAX_INSNS", "INSN_SIZE", "FRAME_PTR_REG", "FIRST_SCRATCH_REG", "SCRATCH_REGS", "HOST_ALIGN",
                "VIRTUAL_ADDRESS_BITS"):
            trung.setdefault(gt, []).append(ten)
    print(f"so hang opcode trong ebpf.rs: {sum(len(v) for v in trung.values())}; so gia tri byte khac nhau: {len(trung)}")
    print("cac byte mang hai ten (nghia phu thuoc phien ban):")
    for gt in sorted(trung):
        if len(trung[gt]) > 1:
            print(f"  {gt:#04x}: " + " = ".join(trung[gt]))

    print("\n# Syscall dang ky trong create_program_runtime_environment")
    ds, d1, d2 = syscall_dang_ky()
    cong, nguon_cong = cong_mainnet()
    print(f"ham o agave:syscalls/src/lib.rs:{d1}-{d2}; trang thai cong: phan-tich/cong-tinh-nang.txt ({nguon_cong})")
    co, khong = [], []
    for ten, dk, dong in ds:
        if dk is None:
            trang_thai, bat = "khong dieu kien", True
        elif dk == "!reject_deployment_of_broken_elfs":
            trang_thai, bat = "chi co o moi truong thuc thi (tham so reject_deployment_of_broken_elfs = false)", True
        else:
            phu_dinh = dk.startswith("!")
            ten_cong = dk.lstrip("!")
            if ten_cong not in cong:
                raise SystemExit(f"khong thay cong {ten_cong} trong cong-tinh-nang.txt")
            tt = cong[ten_cong]
            da_bat = tt is not None
            bat = da_bat != phu_dinh
            mo_ta = f"bat o slot {cham(tt[0])} (epoch {tt[1]})" if da_bat else "chua bat"
            trang_thai = f"{'KHONG ' if phu_dinh else ''}{ten_cong}: {mo_ta}"
        (co if bat else khong).append(ten)
        print(f"  {dong:4}  {ten:38} {'co ' if bat else 'KHONG'}  {trang_thai}")
    print(f"tong so loi goi dang ky trong ham: {len(ds)}; dang ky tren mang chinh (moi truong thuc thi): {len(co)}; "
          f"chua dang ky: {len(khong)} ({', '.join(khong)})")
    print(f"moi truong trien khai (morph_into_deployment_environment bo sol_alloc_free_): {len(co) - 1}")
