"""Hằng số của chương 5, mỗi hằng số kèm chỗ đọc lại trong mã Agave v4.5.0 (tệp:dòng).

Giá trị viết sẵn trong tệp này; hàm doi_chieu mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy,
tính lại giá trị từ dòng đó và dừng chương trình nếu lệch. Nhờ vậy số in ra luôn khớp mã nguồn cố định
trong code-solana/ và trong registry của cargo (crate ngoài mà Agave biên dịch).

Registry của cargo được tìm theo biến môi trường CARGO_HOME (env.sh của solana-tools đặt sẵn); nếu không
có thì tìm ở ../solana-tools/cargo cạnh thư mục sách."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402,F401  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
AGAVE = os.path.join(GOC, "code-solana", "agave")
_CARGO = os.environ.get("CARGO_HOME") or os.path.join(GOC, "..", "solana-tools", "cargo")
REGISTRY = sorted(glob.glob(os.path.join(_CARGO, "registry", "src", "index.crates.io-*")))


def so(s):
    return int(s.replace("_", ""))


def tich(s):
    """Tính biểu thức hằng dạng '10 * 1024 * 1024' hoặc '1_024 * 10'."""
    kq = 1
    for thua_so in s.split("*"):
        kq *= so(thua_so.strip())
    return kq


def tim(tep, mau, tu_dong=1):
    """Trả (match, số dòng, nhãn tệp) của dòng đầu tiên khớp mẫu kể từ dòng tu_dong.
    tep bắt đầu bằng 'registry:' thì tìm trong registry của cargo."""
    if tep.startswith("registry:"):
        if not REGISTRY:
            raise SystemExit("khong tim thay registry cua cargo; hay source env.sh cua solana-tools")
        ten = tep[len("registry:"):]
        duong = os.path.join(REGISTRY[0], ten)
        nhan = "registry:" + ten
    else:
        duong = os.path.join(AGAVE, tep)
        nhan = "agave:" + tep
    for so_dong, dong in enumerate(open(duong, encoding="utf8"), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong, nhan
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


def doi_chieu(gia_tri, tep, mau, tinh=lambda m: tich(m.group(1)), tu_dong=1):
    """Kiểm giá trị viết sẵn với mã nguồn; trả chuỗi 'tệp:dòng'."""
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


_AL = "svm/src/account_loader.rs"
_EB = "program-runtime/src/execution_budget.rs"
_TC = "transaction-context/src/lib.rs"
_CPI = "program-runtime/src/cpi.rs"
_V3 = "registry:solana-loader-v3-interface-9.0.0/src/state.rs"

# --- Kích thước dữ liệu nạp (SIMD-0186) ---
CO_SO_TAI_KHOAN = hang("CO_SO_TAI_KHOAN", 64, _AL, r"const TRANSACTION_ACCOUNT_BASE_SIZE: usize = ([\d_]+);")
CO_SO_BANG_TRA = hang("CO_SO_BANG_TRA", 8248, _AL, r"const ADDRESS_LOOKUP_TABLE_BASE_SIZE: usize = ([\d_]+);")
GIOI_HAN_NAP_MAC_DINH = hang("GIOI_HAN_NAP_MAC_DINH", 64 * 1024 * 1024, _EB,
                             r"NonZeroU32::new\(([\d_ *]+)\)\.unwrap\(\);")
CO_PROGRAMDATA_METADATA = hang("CO_PROGRAMDATA_METADATA", 45, _V3, r"^\s+(\d+) // see test_state_size_of_programdata_metadata")
CO_TAI_KHOAN_PROGRAM = hang("CO_TAI_KHOAN_PROGRAM", 36, _V3, r"^\s+(\d+) // see test_state_size_of_program$")
CO_TAI_KHOAN_TOI_DA = hang("CO_TAI_KHOAN_TOI_DA", 10 * 1024 * 1024, _TC, r"pub const MAX_ACCOUNT_DATA_LEN: u64 = ([\d_ *]+);")

# --- Ngân sách tính toán ---
CU_TOI_DA = hang("CU_TOI_DA", 1_400_000, _EB, r"pub const MAX_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);")
CU_LENH_THUONG = hang("CU_LENH_THUONG", 200_000, _EB, r"pub const DEFAULT_INSTRUCTION_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);")
CU_LENH_BUILTIN = hang("CU_LENH_BUILTIN", 3_000, _EB, r"pub const MAX_BUILTIN_ALLOCATION_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);")
CU_GOI_CHEO = hang("CU_GOI_CHEO", 946, _EB, r"pub const DEFAULT_INVOCATION_COST: u64 = ([\d_]+);")
BYTE_MOI_CU = hang("BYTE_MOI_CU", 250, _EB, r"cpi_bytes_per_unit: ([\d_]+),")
CU_DAN_XUAT_PDA = hang("CU_DAN_XUAT_PDA", 1500, _EB, r"create_program_address_units: ([\d_]+),")
CO_ACCOUNT_INFO = hang("CO_ACCOUNT_INFO", 80, _CPI, r"const ACCOUNT_INFO_BYTE_SIZE: usize = ([\d_]+);")
CO_ACCOUNT_META = hang("CO_ACCOUNT_META", 34, _CPI, r"Charge for the translated `AccountMeta` \((\d+) bytes\)")
SO_ACCOUNT_INFO_TOI_DA = hang("SO_ACCOUNT_INFO_TOI_DA", 255, _CPI, r"const MAX_CPI_ACCOUNT_INFOS: usize = ([\d_]+);")
SO_BO_HAT_GIONG_TOI_DA = hang("SO_BO_HAT_GIONG_TOI_DA", 16, _CPI, r"const MAX_SIGNERS: usize = ([\d_]+);")
DU_LIEU_LENH_TOI_DA = hang("DU_LIEU_LENH_TOI_DA", 10 * 1024, _TC, r"pub const MAX_INSTRUCTION_DATA_LEN: usize = ([\d_ *]+);")
DO_SAU_NGAN_XEP = hang("DO_SAU_NGAN_XEP", 5, _EB, r"pub const MAX_INSTRUCTION_STACK_DEPTH: usize = ([\d_]+);")
VET_TOI_DA = hang("VET_TOI_DA", 64, _TC, r"pub const MAX_INSTRUCTION_TRACE_LENGTH: usize = ([\d_]+);")

# --- CU mà builtin tiêu khi chạy ---
CU_SYSTEM = hang("CU_SYSTEM", 150, "programs/system/src/system_processor.rs", r"pub const DEFAULT_COMPUTE_UNITS: u64 = ([\d_]+);")
CU_COMPUTE_BUDGET = hang("CU_COMPUTE_BUDGET", 150, "programs/compute-budget/src/lib.rs", r"pub const DEFAULT_COMPUTE_UNITS: u64 = ([\d_]+);")
CU_VOTE = hang("CU_VOTE", 2_100, "programs/vote/src/vote_processor.rs", r"pub const DEFAULT_COMPUTE_UNITS: u64 = ([\d_]+);")
CU_LOADER_V3 = hang("CU_LOADER_V3", 2_370, "programs/bpf_loader/src/lib.rs", r"const UPGRADEABLE_LOADER_COMPUTE_UNITS: u64 = ([\d_]+);")
CU_LOADER_V2 = hang("CU_LOADER_V2", 570, "programs/bpf_loader/src/lib.rs", r"const DEFAULT_LOADER_COMPUTE_UNITS: u64 = ([\d_]+);")
CU_LOADER_V1 = hang("CU_LOADER_V1", 1_140, "programs/bpf_loader/src/lib.rs", r"const DEPRECATED_LOADER_COMPUTE_UNITS: u64 = ([\d_]+);")


def bang_builtin_cap_phat():
    """Đọc builtins-default-costs/src/lib.rs: trả (danh sách không di trú, danh sách di trú kèm cổng, dòng đầu, dòng cuối).
    Đây là danh sách dùng để CẤP PHÁT CU mặc định, khác danh sách BUILTINS (các builtin được nạp để chạy)."""
    tep = os.path.join(AGAVE, "builtins-default-costs", "src", "lib.rs")
    dong = open(tep, encoding="utf8").read().split("\n")
    d_mig = next(i for i, d in enumerate(dong) if d.startswith("pub const MIGRATING_BUILTINS_COSTS"))
    d_non = next(i for i, d in enumerate(dong) if d.startswith("const NON_MIGRATING_BUILTINS_COSTS"))
    d_het = next(i for i in range(d_non, len(dong)) if dong[i] == "];")
    di_tru = []
    for i in range(d_mig, d_non):
        m = re.search(r"^\s+(\w+)::id\(\),$", dong[i])
        if m:
            cong = next(re.search(r"core_bpf_migration_feature: (\w+)::id\(\)", dong[j]).group(1)
                        for j in range(i, d_non) if "core_bpf_migration_feature:" in dong[j])
            di_tru.append((m.group(1), cong))
    khong_di_tru = [m.group(1) for i in range(d_non, d_het)
                    if (m := re.search(r"\((\w+)::id\(\), BuiltinCost::NotMigrating\)", dong[i]))]
    return khong_di_tru, di_tru, d_mig + 1, d_het + 1


if __name__ == "__main__":
    print("# Hang so chuong 5 doc lai tu ma nguon (Agave v4.5.0 va registry cua cargo)")
    for ten in _NGUON:
        print(f"{ten:26} = {cham(globals()[ten]):>12}   {_NGUON[ten]}")
    kdt, dt, d1, d2 = bang_builtin_cap_phat()
    print(f"bang cap phat CU (agave:builtins-default-costs/src/lib.rs:{d1}-{d2}):")
    print("  khong di tru:", ", ".join(kdt))
    print("  di tru (kem cong):", ", ".join(f"{a} [{b}]" for a, b in dt))
