"""Hằng số của chương 4, mỗi hằng số kèm chỗ đọc lại trong mã Agave v4.5.0 (tệp:dòng).

Giá trị viết sẵn trong tệp này; hàm doi_chieu mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy,
tính lại giá trị từ dòng đó và dừng chương trình nếu lệch. Nhờ vậy số in ra luôn khớp mã nguồn cố định
trong code-solana/ và trong registry của cargo (crate ngoài mà Agave biên dịch)."""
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


def tim(tep, mau):
    """Trả (match, số dòng, nhãn tệp) của dòng đầu tiên khớp mẫu. tep bắt đầu bằng 'registry:' thì tìm trong registry."""
    if tep.startswith("registry:"):
        ten = tep[len("registry:"):]
        duong = os.path.join(REGISTRY[0], ten)
        nhan = ten
    else:
        duong = os.path.join(AGAVE, tep)
        nhan = "agave/" + tep
    for so_dong, dong in enumerate(open(duong, encoding="utf8"), start=1):
        m = re.search(mau, dong)
        if m:
            return m, so_dong, nhan
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


def doi_chieu(ten, gia_tri, tep, mau, tinh=lambda m: so(m.group(1))):
    """Kiểm giá trị viết sẵn với mã nguồn; trả chuỗi 'tệp:dòng'."""
    m, so_dong, nhan = tim(tep, mau)
    doc = tinh(m)
    if doc != gia_tri:
        raise SystemExit(f"{ten}: tep ma ghi {doc}, chuong trinh ghi {gia_tri} ({nhan}:{so_dong})")
    return f"{nhan}:{so_dong}"


BCL = "cost-model/src/block_cost_limits.rs"
SP = "runtime/src/slot_params.rs"

# ---------- mô hình chi phí (cost-model/src/block_cost_limits.rs, cost_model.rs) ----------
CU_MOI_MICRO_GIAY = 30                     # COMPUTE_UNIT_TO_US_RATIO
CP_CHU_KY = 30 * 24                        # SIGNATURE_COST = 720
CP_SECP256K1 = 30 * 223                    # SECP256K1_VERIFY_COST = 6.690
CP_ED25519 = 30 * 80                       # ED25519_VERIFY_STRICT_COST = 2.400
CP_SECP256R1 = 30 * 160                    # SECP256R1_VERIFY_COST = 4.800
CP_KHOA_GHI = 30 * 10                      # WRITE_LOCK_UNITS = 300
BYTE_MOI_CU = 140 // 30                    # INSTRUCTION_DATA_BYTES_COST = 4 byte dữ liệu lệnh mỗi CU
TRANG_NAP = 32 * 1024                      # ACCOUNT_DATA_COST_PAGE_SIZE
CU_MOI_TRANG = 8                           # DEFAULT_HEAP_COST
NAP_MAC_DINH = 64 * 1024 * 1024            # MAX_LOADED_ACCOUNTS_DATA_SIZE_BYTES
MAX_BLOCK_UNITS = 60_000_000               # hằng mặc định; bộ lập lịch dùng để đặt target_scheduled_cus
HE_SO_UU_TIEN = 1_000_000                  # MULTIPLIER trong calculate_priority_and_cost

# ---------- bảng tham số theo độ dài slot (runtime/src/slot_params.rs) ----------
# ms mỗi slot -> (giới hạn mỗi tài khoản ghi, giới hạn khối, byte cấp phát, byte entry mỗi slot)
BANG_SLOT = {
    400: (24_000_000, 60_000_000, 100_000_000, 20 * 1024 * 1024),
    350: (21_000_000, 52_500_000, 87_500_000, 18_350_080),
    300: (18_000_000, 45_000_000, 75_000_000, 15_728_640),
    250: (15_000_000, 37_500_000, 62_500_000, 13_107_200),
    200: (12_000_000, 30_000_000, 50_000_000, 10_485_760),
}
TEN_BANG_SLOT = {400: "LEGACY_SLOT_PARAMS", 350: "SLOT_PARAMS_350MS", 300: "SLOT_PARAMS_300MS",
                 250: "SLOT_PARAMS_250MS", 200: "SLOT_PARAMS_200MS"}

# ---------- bộ lập lịch ----------
SO_WORKER_MAC_DINH = 4                     # DEFAULT_NUM_WORKERS
GD_MOI_LO = 64                             # TARGET_NUM_TRANSACTIONS_PER_BATCH
ENTRY_OVERHEAD = 48                        # ENTRY_OVERHEAD_BYTES
QUET_TOI_DA = 100_000                      # max_scanned_transactions_per_scheduling_pass
DUNG_LUONG_KENH_WORKER = 10_000            # CHANNEL_CAPACITY trong spawn_internal_central
MS_SLOT_MAC_DINH_SDK = 300                 # DEFAULT_MS_PER_SLOT của solana-clock 4.0.0 (bản Agave biên dịch)
MS_KHONG_RAI = 50                          # DEFAULT_SCHEDULER_PACING_NON_FILL_TIME_MILLIS
BYTE_SHRED_DU_LIEU = 963                   # Data::SIZE_OF_BODY: phần thân của một shred dữ liệu
SHRED_MOI_LO_FEC = 32                      # DATA_SHREDS_PER_FEC_BLOCK

# ---------- vòng lặp tạo khối ----------
MS_HOAN_TAT = 6                            # TIME_TO_COMPLETE_BLOCK_BROADCAST
MS_DU_PHONG = 50                           # BLOCK_PRODUCTION_BUFFER
SLOT_MOI_CUA_SO = 4                        # NUM_CONSECUTIVE_LEADER_SLOTS


def ngoac(m):
    """Biểu thức 'A * B' trong mã: nhân hai thừa số."""
    return so(m.group(1)) * so(m.group(2))


def tat_ca():
    """Danh sách (tên, giá trị, tệp:dòng) của mọi hằng số trên, đã đối chiếu với mã."""
    ds = []

    def them(ten, gia_tri, tep, mau, tinh=lambda m: so(m.group(1))):
        ds.append((ten, gia_tri, doi_chieu(ten, gia_tri, tep, mau, tinh)))

    r = CU_MOI_MICRO_GIAY
    them("COMPUTE_UNIT_TO_US_RATIO", r, BCL, r"pub const COMPUTE_UNIT_TO_US_RATIO: u64 = ([\d_]+);")
    them("SIGNATURE_COST", CP_CHU_KY, BCL, r"pub const SIGNATURE_COST: u64 = COMPUTE_UNIT_TO_US_RATIO \* ([\d_]+);",
         lambda m: r * so(m.group(1)))
    them("SECP256K1_VERIFY_COST", CP_SECP256K1, BCL,
         r"pub const SECP256K1_VERIFY_COST: u64 = COMPUTE_UNIT_TO_US_RATIO \* ([\d_]+);", lambda m: r * so(m.group(1)))
    them("ED25519_VERIFY_STRICT_COST", CP_ED25519, BCL,
         r"pub const ED25519_VERIFY_STRICT_COST: u64 = COMPUTE_UNIT_TO_US_RATIO \* ([\d_]+);",
         lambda m: r * so(m.group(1)))
    them("SECP256R1_VERIFY_COST", CP_SECP256R1, BCL,
         r"pub const SECP256R1_VERIFY_COST: u64 = COMPUTE_UNIT_TO_US_RATIO \* ([\d_]+);", lambda m: r * so(m.group(1)))
    them("WRITE_LOCK_UNITS", CP_KHOA_GHI, BCL, r"pub const WRITE_LOCK_UNITS: u64 = COMPUTE_UNIT_TO_US_RATIO \* ([\d_]+);",
         lambda m: r * so(m.group(1)))
    them("INSTRUCTION_DATA_BYTES_COST", BYTE_MOI_CU, BCL,
         r"pub const INSTRUCTION_DATA_BYTES_COST: u64 = ([\d_]+) /\*bytes per us\*/ / COMPUTE_UNIT_TO_US_RATIO;",
         lambda m: so(m.group(1)) // r)
    them("ACCOUNT_DATA_COST_PAGE_SIZE", TRANG_NAP, "cost-model/src/cost_model.rs",
         r"const ACCOUNT_DATA_COST_PAGE_SIZE: u64 = ([\d_]+)_u64.saturating_mul\(([\d_]+)\);", ngoac)
    them("DEFAULT_HEAP_COST", CU_MOI_TRANG, "program-runtime/src/execution_budget.rs",
         r"pub const DEFAULT_HEAP_COST: u64 = ([\d_]+);")
    them("MAX_LOADED_ACCOUNTS_DATA_SIZE_BYTES", NAP_MAC_DINH, "program-runtime/src/execution_budget.rs",
         r"NonZeroU32::new\(([\d_]+) \* ([\d_]+) \* ([\d_]+)\)",
         lambda m: so(m.group(1)) * so(m.group(2)) * so(m.group(3)))
    them("MAX_BLOCK_UNITS_SIMD_0256", MAX_BLOCK_UNITS, BCL, r"pub const MAX_BLOCK_UNITS_SIMD_0256: u64 = ([\d_]+);")
    them("MULTIPLIER (uu tien)", HE_SO_UU_TIEN, "core/src/transaction_priority.rs",
         r"const MULTIPLIER: u64 = ([\d_]+);")
    for ms, (tk, khoi, cap, entry) in BANG_SLOT.items():
        ten = TEN_BANG_SLOT[ms]
        # dòng cost_tracker_limits đầu tiên nằm sau dòng khai báo hằng tương ứng
        _, dong_dau, _ = tim(SP, rf"const {ten}: SlotParams")
        duong = os.path.join(AGAVE, SP)
        cac_dong = open(duong, encoding="utf8").read().split("\n")
        for i in range(dong_dau, dong_dau + 12):
            m = re.search(r"cost_tracker_limits: CostTrackerLimits::new\(([\d_]+), ([\d_]+), ([\d_]+)\)", cac_dong[i])
            if m:
                assert (so(m.group(1)), so(m.group(2)), so(m.group(3))) == (tk, khoi, cap), (ten, m.groups())
                ds.append((f"{ten}.cost_tracker_limits", (tk, khoi, cap), f"agave/{SP}:{i + 1}"))
            m = re.search(r"max_entry_bytes_per_slot: ([\d_ *]+),", cac_dong[i])
            if m:
                tich = 1
                for thua_so in m.group(1).split("*"):
                    tich *= so(thua_so.strip())
                assert tich == entry, (ten, tich)
                ds.append((f"{ten}.max_entry_bytes_per_slot", entry, f"agave/{SP}:{i + 1}"))
    them("DEFAULT_NUM_WORKERS", SO_WORKER_MAC_DINH, "core/src/banking_stage.rs",
         r"const DEFAULT_NUM_WORKERS: NonZeroUsize = NonZeroUsize::new\(([\d_]+)\)")
    them("TARGET_NUM_TRANSACTIONS_PER_BATCH", GD_MOI_LO, "core/src/banking_stage/consumer.rs",
         r"pub const TARGET_NUM_TRANSACTIONS_PER_BATCH: usize = ([\d_]+);")
    them("ENTRY_OVERHEAD_BYTES", ENTRY_OVERHEAD, "core/src/banking_stage/consumer.rs",
         r"pub\(crate\) const ENTRY_OVERHEAD_BYTES: u64 = ([\d_]+);")
    gs = "core/src/banking_stage/transaction_scheduler/greedy_scheduler.rs"
    them("target_scheduled_cus = MAX_BLOCK_UNITS / 4", MAX_BLOCK_UNITS // 4, gs,
         r"target_scheduled_cus: MAX_BLOCK_UNITS / ([\d_]+),", lambda m: MAX_BLOCK_UNITS // so(m.group(1)))
    them("max_scanned_transactions_per_scheduling_pass", QUET_TOI_DA, gs,
         r"max_scanned_transactions_per_scheduling_pass: ([\d_]+),")
    them("CHANNEL_CAPACITY (kenh toi worker)", DUNG_LUONG_KENH_WORKER, "core/src/banking_stage.rs",
         r"const CHANNEL_CAPACITY: usize = ([\d_]+);")
    sc = "core/src/banking_stage/transaction_scheduler/scheduler_controller.rs"
    them("DEFAULT_SCHEDULER_PACING_NON_FILL_TIME_MILLIS", MS_KHONG_RAI, sc,
         r"const DEFAULT_SCHEDULER_PACING_NON_FILL_TIME_MILLIS: u64 = ([\d_]+);")
    them("DEFAULT_MS_PER_SLOT (solana-clock 4.0.0)", MS_SLOT_MAC_DINH_SDK, "registry:solana-clock-4.0.0/src/lib.rs",
         r"pub const DEFAULT_MS_PER_SLOT: u64 = DEFAULT_MS_PER_SLOT_([\d]+)_MS;")
    them("Data::SIZE_OF_BODY (byte than cua shred du lieu)", BYTE_SHRED_DU_LIEU, "shred/wire-format/src/constants.rs",
         r"const_assert_eq!\(Data::SIZE_OF_BODY, ([\d_]+)\);")
    them("DATA_SHREDS_PER_FEC_BLOCK", SHRED_MOI_LO_FEC, "shred/wire-format/src/constants.rs",
         r"pub const DATA_SHREDS_PER_FEC_BLOCK: u32 = ([\d_]+);")
    bcl = "core/src/block_creation_loop.rs"
    them("TIME_TO_COMPLETE_BLOCK_BROADCAST (ms)", MS_HOAN_TAT, bcl,
         r"const TIME_TO_COMPLETE_BLOCK_BROADCAST: Duration = Duration::from_millis\(([\d_]+)\);")
    them("BLOCK_PRODUCTION_BUFFER (ms)", MS_DU_PHONG, bcl,
         r"const BLOCK_PRODUCTION_BUFFER: Duration = Duration::from_millis\(([\d_]+)\);")
    them("NUM_CONSECUTIVE_LEADER_SLOTS", SLOT_MOI_CUA_SO, "leader-schedule/src/lib.rs",
         r"pub const NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\(([\d_]+)\)")
    return ds


def gioi_han(ms_slot=200, cong_100m=True):
    """SlotParams::cost_limits (slot_params.rs:94-119): nhân 100/60 cho hai giới hạn CU khi cổng
    raise_block_limits_to_100m bật; byte cấp phát không nhân. Trả (mỗi tài khoản, khối, cấp phát)."""
    tk, khoi, cap, _ = BANG_SLOT[ms_slot]
    if cong_100m:
        tk, khoi = tk * 100 // 60, khoi * 100 // 60
    return tk, khoi, cap


def in_hang_so(loc=None):
    for ten, gia_tri, cho in tat_ca():
        if loc and not loc(ten):
            continue
        if isinstance(gia_tri, tuple):
            gt = " / ".join(cham(x) for x in gia_tri)
        else:
            gt = cham(gia_tri)
        print(f"{ten:<52} = {gt:>38}   {cho}")


if __name__ == "__main__":
    in_hang_so()
