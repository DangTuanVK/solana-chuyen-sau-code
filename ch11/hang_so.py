"""Hằng số của chương 11 (AccountsDB, băm trạng thái và bản chụp), mỗi hằng số kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: Agave v4.5.0 (code-solana/agave) và code-solana/solana-sdk (từng crate ở thẻ mà Agave ghim, xem
code/solana-sdk-the.tsv). Giá trị viết sẵn trong tệp này; hàm hang mở tệp mã, tìm dòng khai báo bằng biểu thức chính
quy, tính lại giá trị từ dòng đó và dừng chương trình nếu lệch. Các chương trình khác của chương nhập hằng số từ đây.

Nhóm số không nằm trong mã mà lấy từ mạng chính (tệp phan-tich/cong-tinh-nang.txt của sách, slot 484.308.550,
22/12/2026) có tên bắt đầu bằng MC_ (mạng chính): slot kích hoạt các cổng tính năng. Nếu tệp đó có mặt, chương trình
đối chiếu từng dòng; nếu không, giữ giá trị viết sẵn và ghi rõ."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
KHO = {"agave": os.path.join(GOC, "code-solana", "agave"), "sdk": os.path.join(GOC, "code-solana", "solana-sdk")}


def so(s):
    return int(s.replace("_", "").strip())


def tich(s):
    """'16 * 1024 * 1024 * 1024' -> 17179869184 (chỉ nhận số nguyên và dấu nhân)."""
    kq = 1
    for thua_so in s.split("*"):
        kq *= so(thua_so)
    return kq


def duong_dan(tep):
    kho, ten = tep.split(":", 1)
    return os.path.join(KHO[kho], ten)


def tim(tep, mau, tu_dong=1):
    for so_dong, dong in enumerate(open(duong_dan(tep), encoding="utf8"), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


def doc_dong(tep, dau, cuoi):
    return open(duong_dan(tep), encoding="utf8").read().split("\n")[dau - 1:cuoi]


_NGUON = {}
_THU_TU = []
_GIA_TRI = {}
_Y_NGHIA = {}


def hang(ten, gia_tri, tep, mau, y_nghia, tinh=lambda m: tich(m.group(1)), tu_dong=1):
    m, so_dong = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {tep}:{so_dong} cho {doc_duoc!r}, tep hang_so.py ghi {gia_tri!r} ({ten})")
    _NGUON[ten] = f"{tep}:{so_dong}"
    _THU_TU.append(ten)
    _GIA_TRI[ten] = gia_tri
    _Y_NGHIA[ten] = y_nghia
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


def _chuoi(m):
    return m.group(1)


def _thuc(m):
    return float(m.group(1))


_AV = "agave:accounts-db/src/append_vec.rs"
_AF = "agave:accounts-db/src/accounts_file.rs"
_AI = "agave:accounts-db/src/account_info.rs"
_ME = "agave:accounts-db/src/accounts_index/account_map_entry.rs"
_IX = "agave:accounts-db/src/accounts_index.rs"
_DB = "agave:accounts-db/src/accounts_db.rs"
_AN = "agave:accounts-db/src/ancient_append_vecs.rs"
_SM = "agave:accounts-db/src/split_file/meta.rs"
_BG = "agave:runtime/src/accounts_background_service.rs"
_LH = "agave:lattice-hash/src/lt_hash.rs"
_AL = "agave:runtime/src/bank/accounts_lt_hash.rs"
_SC = "agave:snapshots/src/snapshot_config.rs"
_AR = "agave:snapshots/src/archive.rs"
_SV = "agave:snapshots/src/snapshot_version.rs"
_SU = "agave:runtime/src/snapshot_utils.rs"
_CL = "agave:validator/src/cli.rs"
_GP = "agave:gossip/src/protocol.rs"
_CK = "sdk:clock/src/lib.rs"
_SL = "agave:runtime/src/slot_params.rs"

# --- Bản ghi AppendVec ---
PHAN_CO_DINH = hang("STORE_META_OVERHEAD", 136, _AV, r"pub const STORE_META_OVERHEAD: usize = (\d+);",
                    "byte co dinh cua moi ban ghi AppendVec (48 StoredMeta + 56 AccountMeta + 32 bam cu)")
TRAN_TEP = hang("MAXIMUM_APPEND_VEC_FILE_SIZE", 16 << 30, _AV,
                r"pub const MAXIMUM_APPEND_VEC_FILE_SIZE: u64 = ([\d *]+);", "kich thuoc toi da cua mot tep AppendVec (16 GiB)")
CAN_LOG2 = hang("APPEND_VEC_OFFSET_ALIGNMENT_LOG2", 3, _AV, r"const APPEND_VEC_OFFSET_ALIGNMENT_LOG2: u32 = (\d+);",
                "ban ghi can theo boi cua 2^3 = 8 byte")
CAN = 1 << CAN_LOG2
BO_DEM_GHI_TEP = hang("APPEND_BUFFER_CAPACITY", 256 * 1024, _AV, r"const APPEND_BUFFER_CAPACITY: usize = ([\d *]+);",
                      "bo dem cua BufWriter khi ghi tep (256 KiB)")
hang("u64_align!", 8, _AF, r"pub const ALIGN_BOUNDARY_OFFSET: usize = mem::size_of::<(u64)>\(\);",
     "macro u64_align! lam tron len boi cua size_of::<u64>() = 8", tinh=lambda m: 8)
OFFSET_LOGIC_TOI_DA = hang("MAX_OFFSET", (1 << 31) - 1, _AI, r"pub const MAX_OFFSET: Offset = \(1 << (\d+)\) - 1;",
                           "offset logic lon nhat (31 bit)", tinh=lambda m: (1 << int(m.group(1))) - 1)
BIT_OFFSET = hang("PackedOffsetAndFlags.offset", 31, _AI, r"^\s+offset: B(\d+),", "so bit cua offset logic")
KT_ACCOUNT_INFO = hang("size_of::<AccountInfo>", 8, _AI, r"assert!\(size_of::<AccountInfo>\(\) == (\d+)\);",
                       "byte cua mot vi tri luu tru trong chi muc")
KT_MUC_CHI_MUC = hang("size_of::<AccountMapEntry<AccountInfo>>", 48, _ME,
                      r"assert!\(size_of::<AccountMapEntry<AccountInfo>>\(\) == (\d+)\);", "byte cua mot muc chi muc trong bo nho")
SO_BIN = hang("BINS_DEFAULT", 8192, _IX, r"pub const BINS_DEFAULT: usize = (\d+);", "so bin cua chi muc tai khoan")
hang("SlotList inline", 1, _IX, r"pub type SlotList<T> = SmallVec<\[SlotListItem<T>; (\d+)\]>;",
     "so muc slot list nam ngay trong muc chi muc, khong cap phat them")
hang("IndexLimit mac dinh", "InMemOnly", _IX, r"index_limit: IndexLimit::(\w+),", "chi muc mac dinh nam tron trong bo nho",
     tinh=_chuoi, tu_dong=167)

# --- SplitFile (không mặc định) ---
SPLIT_MUC_CO_DINH = hang("META_ENTRY_FIXED_SIZE", 88, _SM, r"pub const META_ENTRY_FIXED_SIZE: usize = (\d+);",
                         "byte co dinh cua mot muc meta SplitFile")
SPLIT_MUC_TOI_DA = hang("META_ENTRY_MAX_SIZE", 4096, _SM, r"pub const META_ENTRY_MAX_SIZE: usize = ([\d *]+);",
                        "byte toi da cua mot muc meta; du lieu <= 4096 - 88 = 4008 byte nam trong tep meta")

# --- Bộ đệm ---
GIOI_HAN_BO_DEM_GHI = hang("WRITE_CACHE_LIMIT_BYTES_DEFAULT", 15_000_000_000, _DB,
                           r"const WRITE_CACHE_LIMIT_BYTES_DEFAULT: u64 = ([\d_]+);", "byte; vuot thi flush ca goc ngoai yeu cau")
BO_DEM_DOC_THAP = hang("DEFAULT_MAX_READ_ONLY_CACHE_DATA_SIZE_LO", 3_000_000_000, _DB,
                       r"const DEFAULT_MAX_READ_ONLY_CACHE_DATA_SIZE_LO: usize = ([\d_]+);", "byte; loai muc toi khi ve muc nay")
BO_DEM_DOC_CAO = hang("DEFAULT_MAX_READ_ONLY_CACHE_DATA_SIZE_HI", 3_100_000_000, _DB,
                      r"const DEFAULT_MAX_READ_ONLY_CACHE_DATA_SIZE_HI: usize = ([\d_]+);", "byte; vuot thi bat dau loai muc")
hang("DEFAULT_READ_ONLY_CACHE_EVICT_SAMPLE_SIZE", 8, _DB, r"const DEFAULT_READ_ONLY_CACHE_EVICT_SAMPLE_SIZE: usize = (\d+);",
     "so muc lay mau moi lan loai (LRU lay mau)")
hang("DEFAULT_READ_ONLY_CACHE_NUM_SHARDS", 65536, _DB, r"const DEFAULT_READ_ONLY_CACHE_NUM_SHARDS: usize = (\d+);",
     "so manh cua bo dem doc")
hang("MIN_DATA_LEN_TO_READ_CACHE_ON_FLUSH", 1 << 20, _DB, r"const MIN_DATA_LEN_TO_READ_CACHE_ON_FLUSH: usize = ([\d *]+);",
     "byte; tai khoan tu 1 MiB duoc dua lai vao bo dem doc khi flush")

# --- Luồng nền ---
SO_GOC_GIU = hang("ROOTED_SLOTS_TO_KEEP_IN_CACHE", 32, _BG, r"pub const ROOTED_SLOTS_TO_KEEP_IN_CACHE: Slot = (\d+);",
                  "so goc moi nhat giu trong bo dem ghi")
CHU_KY_DON_S = hang("CLEAN_INTERVAL", 60, _BG, r"const CLEAN_INTERVAL: Duration = Duration::from_secs\((\d+)\);",
                    "giay giua hai lan don (va flush ep buoc)")
CHU_KY_THU_NHO_S = hang("SHRINK_INTERVAL", 1, _BG, r"const SHRINK_INTERVAL: Duration = Duration::from_secs\((\d+)\);",
                        "giay giua hai lan xet thu nho")
VONG_LAP_MS = hang("MIN_LOOP_INTERVAL", 100, _BG, r"const MIN_LOOP_INTERVAL: Duration = Duration::from_millis\((\d+)\);",
                   "mili giay toi thieu cua mot vong lap solAcctsBgSvc")

# --- Thu nhỏ và ancient ---
TI_LE_THU_NHO = hang("DEFAULT_ACCOUNTS_SHRINK_RATIO", 0.80, _DB, r"pub const DEFAULT_ACCOUNTS_SHRINK_RATIO: f64 = ([\d.]+);",
                     "ti le byte song muc tieu (kieu TotalSpace)", tinh=_thuc)
hang("DEFAULT_ACCOUNTS_SHRINK_OPTIMIZE_TOTAL_SPACE", "true", _DB,
     r"pub const DEFAULT_ACCOUNTS_SHRINK_OPTIMIZE_TOTAL_SPACE: bool = (\w+);", "mac dinh xet theo tong dung luong", tinh=_chuoi)
NGUONG_THEM_ANCIENT = hang("SHRINK_INSERT_ANCIENT_THRESHOLD", 10, _DB, r"const SHRINK_INSERT_ANCIENT_THRESHOLD: usize = (\d+);",
                           "it ung vien hon thi them mot slot ancient")
LECH_ANCIENT = hang("ANCIENT_APPEND_VEC_DEFAULT_OFFSET", 100_000, _DB,
                    r"const ANCIENT_APPEND_VEC_DEFAULT_OFFSET: Option<i64> = Some\(([\d_]+)\);", "slot; do lech cua nguong ancient")
ANCIENT_LY_TUONG_TOI_THIEU = hang("DEFAULT_ANCIENT_STORAGE_IDEAL_SIZE", 100_000, _DB,
                                  r"const DEFAULT_ANCIENT_STORAGE_IDEAL_SIZE: u64 = ([\d_]+);",
                                  "byte; can duoi cua kich thuoc ly tuong (ancient_append_vecs.rs:369-373)")
SO_TEP_ANCIENT = hang("DEFAULT_MAX_ANCIENT_STORAGES", 100_000, _DB, r"pub const DEFAULT_MAX_ANCIENT_STORAGES: usize = ([\d_]+);",
                      "so tep ancient huong toi")
DUNG_LUONG_ANCIENT = hang("get_ancient_append_vec_capacity", 128 << 20, _AN, r"const RESULT: u64 = ([\d *]+);",
                          "byte; gia tri khoi dau cua kich thuoc ly tuong (128 MiB), bi tinh lai moi luot")
hang("max_resulting_storages", 10, _AN, r"max_resulting_storages: NonZeroU64::new\((\d+)\)", "so tep ket qua toi da moi luot gop")
SLOT_MOI_EPOCH = hang("DEFAULT_SLOTS_PER_EPOCH", 432_000, _CK, r"pub const DEFAULT_SLOTS_PER_EPOCH: u64 = ([\d_]+);",
                      "slot moi epoch")
_d200 = tim(_SL, r"SLOT_PARAMS_200MS")[1]
NS_MOI_SLOT = hang("ns_per_slot (200 ms)", 200_000_000, _SL, r"ns_per_slot: ([\d_]+),", "nano giay moi slot tren mang chinh",
                   tu_dong=_d200)

# --- LtHash ---
SO_PHAN_TU = hang("LtHash::NUM_ELEMENTS", 1024, _LH, r"pub const NUM_ELEMENTS: usize = (\d+);", "so phan tu u16 cua LtHash")
SO_BYTE_LTHASH = 2 * SO_PHAN_TU
SO_BYTE_CHECKSUM = hang("Checksum::NUM_ELEMENTS", 32, _LH, r"pub const NUM_ELEMENTS: usize = (\d+);",
                        "byte cua checksum (BLAKE3 cua 2048 byte)", tu_dong=100)
hang("BUFFERED_PREFIX_LEN", 16, _LH, r"const BUFFERED_PREFIX_LEN: usize = (\d+) \* blake3::CHUNK_LEN;",
     "x 1024 byte = 16 KiB dau duoc dem truoc khi dua vao BLAKE3")
SO_LUONG_BAM_TOI_DA = hang("MAX_ACCOUNTS_HASHER_THREADS", 8, _AL, r"const MAX_ACCOUNTS_HASHER_THREADS: usize = (\d+);",
                           "so luong solAcctsHashr toi da")
hang("OFF_CHAIN_CHUNK_LEN", 8, _AL, r"const OFF_CHAIN_CHUNK_LEN: usize = (\d+);", "so cap nhat moi viec tren duong off-chain")
hang("SPLIT_ACCOUNT_DATA_LEN", 16 * 1024, _AL, r"const SPLIT_ACCOUNT_DATA_LEN: usize = ([\d *]+);",
     "byte; tu nguong nay bam ban cu va ban moi o hai viec rieng")
hang("DEDUP_INTERVAL", 2, _AL, r"const DEDUP_INTERVAL: Duration = Duration::from_millis\((\d+)\);",
     "mili giay gom cap nhat de khu trung")
hang("MAX_UPDATES_TO_POP", 10_000, _AL, r"const MAX_UPDATES_TO_POP: usize = ([\d_]+);", "so cap nhat lay moi vong")

# --- Bản chụp ---
CHU_KY_DAY_DU = hang("DEFAULT_FULL_SNAPSHOT_ARCHIVE_INTERVAL_SLOTS", 200_000, _SC, r"NonZeroU64::new\(([\d_]+)\)\.unwrap\(\);",
                     "khoi (theo block_height) giua hai ban chup day du")
CHU_KY_TANG_DAN = hang("DEFAULT_INCREMENTAL_SNAPSHOT_ARCHIVE_INTERVAL_SLOTS", 200, _SC, r"NonZeroU64::new\(([\d_]+)\)\.unwrap\(\);",
                       "khoi giua hai ban chup tang dan", tu_dong=11)
GIU_DAY_DU = hang("DEFAULT_MAX_FULL_SNAPSHOT_ARCHIVES_TO_RETAIN", 2, _SC, r"NonZeroUsize::new\((\d+)\)\.unwrap\(\);",
                  "so ban day du giu lai")
GIU_TANG_DAN = hang("DEFAULT_MAX_INCREMENTAL_SNAPSHOT_ARCHIVES_TO_RETAIN", 4, _SC, r"NonZeroUsize::new\((\d+)\)\.unwrap\(\);",
                    "so ban tang dan giu lai", tu_dong=15)
KHUNG_ZSTD = hang("ZSTD_FRAME_SIZE", 32 << 20, _AR, r"const ZSTD_FRAME_SIZE: u32 = ([\d *]+);", "byte moi khung zstd (32 MiB)")
hang("INTERLEAVE_TAR_ENTRIES_SMALL_TO_LARGE_RATIO", (4, 1), _AR,
     r"const INTERLEAVE_TAR_ENTRIES_SMALL_TO_LARGE_RATIO: \(usize, usize\) = \((\d+), (\d+)\);",
     "xen 4 tep nho voi 1 tep lon trong tar", tinh=lambda m: (int(m.group(1)), int(m.group(2))))
MUC_NEN_ZSTD = hang("snapshot_zstd_compression_level (CLI)", "1", _CL, r'snapshot_zstd_compression_level: "(\d+)"\.to_string\(\)',
                    "muc nen zstd mac dinh cua agave-validator", tinh=_chuoi)
PHIEN_BAN_BAN_CHUP = hang("VERSION_STRING_V1_2_0", "1.2.0", _SV, r'const VERSION_STRING_V1_2_0: &str = "([\d.]+)";',
                          "noi dung tep version", tinh=_chuoi)
hang("SNAPSHOT_FASTBOOT_VERSION", (5, 0, 0), _SU, r"const SNAPSHOT_FASTBOOT_VERSION: Version = Version::new\((\d+), (\d+), (\d+)\);",
     "noi dung tep fastboot_version", tinh=lambda m: tuple(int(x) for x in m.groups()))
hang("MAX_SNAPSHOT_DATA_FILE_SIZE", 32 << 30, _SU, r"pub const MAX_SNAPSHOT_DATA_FILE_SIZE: u64 = ([\d *]+);",
     "byte; tran cua tep bank trong ban chup (32 GiB)")
hang("MAX_INCREMENTAL_SNAPSHOT_HASHES", 25, _GP, r"const MAX_INCREMENTAL_SNAPSHOT_HASHES: usize = (\d+);",
     "so muc tang dan toi da trong SnapshotHashes cua gossip")

# --- Mạng chính (không đọc từ mã): slot kích hoạt cổng, tệp phan-tich/cong-tinh-nang.txt, slot 484.308.550 ---
MC_SLOT_CONG = {
    "skip_rent_rewrites": 326_160_000,
    "disable_rent_fees_collection": 326_592_000,
    "accounts_lt_hash": 347_328_000,
    "remove_accounts_delta_hash": 348_624_000,
    "disable_partitioned_rent_collection": 349_056_000,
    "snapshots_lt_hash": 353_376_000,
}


def kiem_cong():
    """Đối chiếu MC_SLOT_CONG với tệp trạng thái cổng của sách nếu tệp có mặt. Trả về chuỗi mô tả."""
    tep = os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt")
    if not os.path.exists(tep):
        return "khong co tep phan-tich/cong-tinh-nang.txt, giu gia tri viet san"
    van = open(tep, encoding="utf8").read()
    for ten, slot in MC_SLOT_CONG.items():
        m = re.search(rf"^(\d+) ep (\d+) {ten} \|", van, re.M)
        if not m or int(m.group(1)) != slot:
            raise SystemExit(f"LECH: cong {ten}: tep ghi {m.group(1) if m else None}, hang_so.py ghi {slot}")
    return "khop tep phan-tich/cong-tinh-nang.txt"


def kich_thuoc_luu(so_byte_du_lieu):
    """AppendVec::calculate_stored_size: u64_align!(STORE_META_OVERHEAD + data_len)."""
    return (PHAN_CO_DINH + so_byte_du_lieu + CAN - 1) // CAN * CAN


if __name__ == "__main__":
    print("# Hang so cua chuong 11, doc lai tu ma nguon (Agave v4.5.0; solana-sdk theo the Agave ghim).")
    print("# Day la gia tri doc tu ma, khong phai so do. Moi dong: ten = gia tri   [tep:dong]   y nghia.")
    for ten in _THU_TU:
        v = _GIA_TRI[ten]
        print(f"{ten} = {cham(v) if isinstance(v, int) and not isinstance(v, bool) else v}   [{_NGUON[ten]}]   {_Y_NGHIA[ten]}")
    print("\n# Suy ra tu cac hang so tren (tinh lai bang Python)")
    print(f"48 + 56 + 32 = {48 + 56 + 32} = STORE_META_OVERHEAD: {48 + 56 + 32 == PHAN_CO_DINH}")
    print(f"(MAX_OFFSET + 1) x 8 = {cham((OFFSET_LOGIC_TOI_DA + 1) * CAN)} byte = MAXIMUM_APPEND_VEC_FILE_SIZE: "
          f"{(OFFSET_LOGIC_TOI_DA + 1) * CAN == TRAN_TEP}")
    print(f"so byte LtHash = 2 x {SO_PHAN_TU} = {cham(SO_BYTE_LTHASH)}")
    print(f"du lieu toi da nam trong tep meta SplitFile = {SPLIT_MUC_TOI_DA} - {SPLIT_MUC_CO_DINH} = "
          f"{cham(SPLIT_MUC_TOI_DA - SPLIT_MUC_CO_DINH)} byte")
    for ten, n in (("day du", CHU_KY_DAY_DU), ("tang dan", CHU_KY_TANG_DAN)):
        giay = n * NS_MOI_SLOT / 1e9
        print(f"chu ky ban chup {ten}: {cham(n)} khoi x {NS_MOI_SLOT // 1_000_000} ms = {giay:.0f} s = {giay / 3600:.2f} gio "
              f"(neu moi slot co mot khoi)")
    print(f"chu thich o agave:runtime/src/accounts_background_service.rs:42-44 ghi '200 slots ... 50 seconds': "
          f"200 x 250 ms = {200 * 0.25:.0f} s; voi slot 200 ms la {200 * 0.2:.0f} s")
    print(f"kich thuoc luu: 0 byte -> {kich_thuoc_luu(0)}; 165 -> {kich_thuoc_luu(165)}; 82 -> {kich_thuoc_luu(82)}; "
          f"200 -> {kich_thuoc_luu(200)}; 1000 -> {kich_thuoc_luu(1000)}")
    print("\n# Mang chinh (KHONG doc tu ma): slot kich hoat cong tinh nang, lay ngay 22/12/2026 o slot 484.308.550")
    print("#", kiem_cong())
    for ten, slot in MC_SLOT_CONG.items():
        print(f"MC {ten}: slot {cham(slot)}, epoch {slot // SLOT_MOI_EPOCH}")
