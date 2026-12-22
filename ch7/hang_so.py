"""Hằng số của chương 7 (shred, Turbine, sửa chữa, phát lại), mỗi hằng số kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: Agave v4.5.0 (code-solana/agave) và ba crate trong registry của cargo mà Agave biên dịch
(solana-packet 4.4.1, reed-solomon-erasure 6.0.0, solana-shred-version 3.0.1).

Giá trị viết sẵn trong tệp này; hàm doi_chieu mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại
giá trị từ dòng đó và dừng chương trình nếu lệch. Các kích thước của shred trong crate agave-shred-wire-format
được tính lúc biên dịch từ lược đồ wincode; tệp constants.rs ghim từng giá trị bằng const_assert_eq!, và
chương trình này đọc chính các dòng ghim đó.

Registry của cargo được tìm theo biến môi trường CARGO_HOME (env.sh của solana-tools đặt sẵn); nếu không có
thì tìm ở ../solana-tools/cargo cạnh thư mục sách."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
AGAVE = os.path.join(GOC, "code-solana", "agave")
_CARGO = os.environ.get("CARGO_HOME") or os.path.join(GOC, "..", "solana-tools", "cargo")
REGISTRY = sorted(glob.glob(os.path.join(_CARGO, "registry", "src", "index.crates.io-*")))


def so(s):
    s = s.replace("_", "").strip()
    return int(s, 16) if s.lower().startswith("0x") else int(s, 2) if s.lower().startswith("0b") else int(s)


def bieu_thuc(s):
    """Tính biểu thức hằng chỉ gồm số, + - * << và ngoặc, vd. '1280 - 40 - 8', '1024 * 64', '1 << 18'."""
    s = s.replace("_", "")
    if not re.fullmatch(r"[0-9a-fA-Fxb\s+\-*<()]+", s):
        raise SystemExit(f"bieu thuc la: {s!r}")
    return eval(s, {"__builtins__": {}}, {})


def duong_dan(tep):
    """'agave:ledger/src/shred.rs' -> đường dẫn thật. Tiền tố: agave:, registry:."""
    kho, ten = tep.split(":", 1)
    if kho == "registry":
        if not REGISTRY:
            raise SystemExit("khong tim thay registry cua cargo; hay source env.sh cua solana-tools")
        return os.path.join(REGISTRY[0], ten)
    return os.path.join({"agave": AGAVE}[kho], ten)


def tim(tep, mau, tu_dong=1):
    """Trả (match, số dòng) của dòng đầu tiên khớp mẫu kể từ dòng tu_dong."""
    for so_dong, dong in enumerate(open(duong_dan(tep), encoding="utf8"), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


_NGUON = {}
_THU_TU = []


def hang(ten, gia_tri, tep, mau, tinh=lambda m: bieu_thuc(m.group(1)), tu_dong=1):
    m, so_dong = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {tep}:{so_dong} cho {doc_duoc!r}, tep hang_so.py ghi {gia_tri!r} ({ten})")
    _NGUON[ten] = f"{tep}:{so_dong}"
    _THU_TU.append(ten)
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


_WF = "agave:shred/wire-format/src/constants.rs"
_SH = "agave:ledger/src/shred.rs"
_MT = "agave:ledger/src/shred/merkle_tree.rs"
_FI = "agave:ledger/src/shred/filter.rs"
_SP = "agave:runtime/src/slot_params.rs"
_CN = "agave:turbine/src/cluster_nodes.rs"
_RT = "agave:turbine/src/retransmit_stage.rs"
_SV = "agave:turbine/src/sigverify_shreds.rs"
_BS = "agave:turbine/src/broadcast_stage.rs"
_BU = "agave:turbine/src/broadcast_stage/broadcast_utils.rs"
_SF = "agave:core/src/shred_fetch_stage.rs"
_RS = "agave:core/src/repair/repair_service.rs"
_SR = "agave:core/src/repair/serve_repair.rs"
_BI = "agave:core/src/repair/block_id_repair_service.rs"
_BL = "agave:ledger/src/blockstore.rs"
_CI = "agave:gossip/src/contact_info.rs"
_TV = "agave:core/src/tvu.rs"


def ghim(ten_rust):
    """Mẫu của dòng `static_assertions::const_assert_eq!(TEN, gia_tri);` trong constants.rs."""
    return r"const_assert_eq!\(" + re.escape(ten_rust) + r", (\d+)\);"


# --- Gói tin và kích thước shred ---
PACKET_DATA_SIZE = hang("PACKET_DATA_SIZE", 1232, "registry:solana-packet-4.4.1/src/lib.rs",
                        r"pub const PACKET_DATA_SIZE: usize = ([\d\s\-]+);")
CO_NONCE = hang("CO_NONCE", 4, _WF, ghim("SIZE_OF_NONCE"))
CO_CHU_KY = hang("CO_CHU_KY", 64, _WF, ghim("SIZE_OF_SIGNATURE"))
CO_HEADER_CHUNG = hang("CO_HEADER_CHUNG", 19, _WF, ghim("SIZE_OF_COMMON_HEADER"))
CO_GOC_MERKLE = hang("CO_GOC_MERKLE", 32, _WF, ghim("SIZE_OF_MERKLE_ROOT"))
SO_MUC_PROOF = hang("SO_MUC_PROOF", 6, _WF, ghim("MERKLE_PROOF_ENTRIES"))
CO_MUC_PROOF = hang("CO_MUC_PROOF", 20, _WF, ghim("SIZE_OF_MERKLE_PROOF_ENTRY"))
CO_DUOI = hang("CO_DUOI", 152, _WF, ghim("SIZE_OF_TRAILER"))                       # chained root + proof
CO_DUOI_KY_LAI = hang("CO_DUOI_KY_LAI", 216, _WF, ghim("SIZE_OF_TRAILER_RESIGNED"))
CO_SHRED_DU_LIEU = hang("CO_SHRED_DU_LIEU", 1203, _WF, ghim("SIZE_OF_DATA_PAYLOAD"))
CO_SHRED_MA = hang("CO_SHRED_MA", 1228, _WF, ghim("SIZE_OF_CODE_PAYLOAD"))
CO_HEADER_DU_LIEU = hang("CO_HEADER_DU_LIEU", 88, _WF, ghim("Data::SIZE_OF_HEADERS"))  # gồm cả chữ ký
CO_HEADER_MA = hang("CO_HEADER_MA", 89, _WF, ghim("Code::SIZE_OF_HEADERS"))
CO_THAN_DU_LIEU = hang("CO_THAN_DU_LIEU", 963, _WF, ghim("Data::SIZE_OF_BODY"))
CO_THAN_DU_LIEU_KY_LAI = hang("CO_THAN_DU_LIEU_KY_LAI", 899, _WF, ghim("Data::SIZE_OF_BODY_RESIGNED"))
CO_THAN_MA = hang("CO_THAN_MA", 987, _WF, ghim("Code::SIZE_OF_BODY"))
CO_THAN_MA_KY_LAI = hang("CO_THAN_MA_KY_LAI", 923, _WF, ghim("Code::SIZE_OF_BODY_RESIGNED"))

# --- Offset của các trường header ---
OFFSET = {}
for _ten, _gt in (("VARIANT", 64), ("SLOT", 65), ("INDEX", 73), ("VERSION", 77), ("FEC_SET_INDEX", 79),
                  ("KIND_HEADER", 83), ("PARENT_OFFSET", 83), ("FLAGS", 85), ("DATA_SIZE", 86),
                  ("NUM_DATA_SHREDS", 83), ("NUM_CODE_SHREDS", 85), ("POSITION", 87)):
    OFFSET[_ten] = hang("OFFSET_" + _ten, _gt, _WF, ghim("OFFSET_OF_" + _ten))

# --- Nhóm FEC và cây Merkle ---
SO_SHRED_DU_LIEU_MOI_NHOM = hang("SO_SHRED_DU_LIEU_MOI_NHOM", 32, _WF,
                                 r"pub const DATA_SHREDS_PER_FEC_BLOCK: u32 = (\d+);")
SO_SHRED_MA_MOI_NHOM = hang("SO_SHRED_MA_MOI_NHOM", 1, _WF, r"(pub const CODE_SHREDS: usize = DATA_SHREDS;)",
                            tinh=lambda m: 1) * SO_SHRED_DU_LIEU_MOI_NHOM
SO_SHRED_MOI_NHOM = hang("SO_SHRED_MOI_NHOM", 1, _WF, r"(pub const SHARDS: usize = DATA_SHREDS \+ CODE_SHREDS;)",
                         tinh=lambda m: 1) * (SO_SHRED_DU_LIEU_MOI_NHOM + SO_SHRED_MA_MOI_NHOM)
TIEN_TO_LA = hang("TIEN_TO_LA", b"\x00SOLANA_MERKLE_SHREDS_LEAF", _MT,
                  r'MERKLE_HASH_PREFIX_LEAF: &\[u8\] = b"\\x00(\w+)";', tinh=lambda m: b"\x00" + m.group(1).encode())
TIEN_TO_NUT = hang("TIEN_TO_NUT", b"\x01SOLANA_MERKLE_SHREDS_NODE", _MT,
                   r'MERKLE_HASH_PREFIX_NODE: &\[u8\] = b"\\x01(\w+)";', tinh=lambda m: b"\x01" + m.group(1).encode())
DA_THUC_GF256 = hang("DA_THUC_GF256", 29, "registry:reed-solomon-erasure-6.0.0/build.rs",
                     r"const GENERATING_POLYNOMIAL: usize = (\d+);")     # 0x1d: x^8 = x^4 + x^3 + x^2 + 1
_NGUON["MA_TRAN_RS"] = tim("registry:reed-solomon-erasure-6.0.0/src/core.rs",
                           r"vandermonde\.multiply\(&top\.invert\(\)\.unwrap\(\)\)")[1]
_NGUON["MA_TRAN_RS"] = f"registry:reed-solomon-erasure-6.0.0/src/core.rs:{_NGUON['MA_TRAN_RS']}"

# --- Byte variant, loại shred, cờ ---
VARIANT_MA = hang("VARIANT_MA", 0x60, _SH, r"\} => proof_size \| (0x60),", tinh=lambda m: so(m.group(1)))
VARIANT_MA_KY_LAI = hang("VARIANT_MA_KY_LAI", 0x70, _SH, r"\} => proof_size \| (0x70),", tinh=lambda m: so(m.group(1)))
VARIANT_DU_LIEU = hang("VARIANT_DU_LIEU", 0x90, _SH, r"\} => proof_size \| (0x90),", tinh=lambda m: so(m.group(1)))
VARIANT_DU_LIEU_KY_LAI = hang("VARIANT_DU_LIEU_KY_LAI", 0xb0, _SH, r"\} => proof_size \| (0xb0),",
                              tinh=lambda m: so(m.group(1)))
LOAI_DU_LIEU = hang("LOAI_DU_LIEU", 0xa5, _SH, r"^\s+Data = (0b[01_]+),", tinh=lambda m: so(m.group(1)))
LOAI_MA = hang("LOAI_MA", 0x5a, _SH, r"^\s+Code = (0b[01_]+),", tinh=lambda m: so(m.group(1)))
CO_TICK = hang("CO_TICK", 0x3f, _SH, r"const SHRED_TICK_REFERENCE_MASK = (0b[01_]+);", tinh=lambda m: so(m.group(1)))
CO_DATA_COMPLETE = hang("CO_DATA_COMPLETE", 0x40, _SH, r"const DATA_COMPLETE_SHRED\s+= (0b[01_]+);",
                        tinh=lambda m: so(m.group(1)))
CO_LAST_IN_SLOT = hang("CO_LAST_IN_SLOT", 0xc0, _SH, r"const LAST_SHRED_IN_SLOT\s+= (0b[01_]+);",
                       tinh=lambda m: so(m.group(1)))

# --- Giới hạn theo slot ---
TRAN_TINH_SHRED_DU_LIEU = hang("TRAN_TINH_SHRED_DU_LIEU", 32_768, "agave:cost-model/src/shred_limit.rs",
                               r"pub const DEFAULT_MAX_DATA_SHREDS_PER_SLOT: u32 = ([\d_]+);")
_D200 = tim(_SP, r"pub\(crate\) const SLOT_PARAMS_200MS: SlotParams")[1]
NS_MOI_SLOT = hang("NS_MOI_SLOT", 200_000_000, _SP, r"ns_per_slot: ([\d_]+),", tu_dong=_D200)
TRAN_SHRED_DU_LIEU = hang("TRAN_SHRED_DU_LIEU", 16_384, _SP, r"max_data_shreds_per_slot: ([\d_]+),", tu_dong=_D200)
TRAN_SHRED_MA = hang("TRAN_SHRED_MA", 16_384, _SP, r"max_code_shreds_per_slot: ([\d_]+),", tu_dong=_D200)
NGAN_SACH_ENTRY = hang("NGAN_SACH_ENTRY", 10_485_760, _SP, r"max_entry_bytes_per_slot: ([\d_]+),", tu_dong=_D200)
KHOANG_CACH_ROOT = hang("KHOANG_CACH_ROOT", 30_000, _FI, r"pub const MAX_SHRED_SLOT_DISTANCE_FROM_ROOT: Slot = ([\d_]+);")
SO_SLOT_MOI_CUA_SO = hang("SO_SLOT_MOI_CUA_SO", 4, "agave:leader-schedule/src/lib.rs",
                          r"NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\((\d+)\)")

# --- Turbine ---
DO_RONG = hang("DO_RONG", 200, _CN, r"pub\(crate\) const DATA_PLANE_FANOUT: usize = (\d+);")
SO_CHANG_TOI_DA = hang("SO_CHANG_TOI_DA", 4, _CN, r"pub\(crate\) const MAX_NUM_TURBINE_HOPS: usize = (\d+);")
SO_NUT_MOI_IP = hang("SO_NUT_MOI_IP", 1, _CN, r"const MAX_NUM_NODES_PER_IP_ADDRESS: usize = (\d+);")
SO_BAN_TRUNG = hang("SO_BAN_TRUNG", 2, _RT, r"const MAX_DUPLICATE_COUNT: usize = (\d+);")
HANG_DOI_RETRANSMIT = hang("HANG_DOI_RETRANSMIT", 16 * 1024, _RT,
                           r"CHANNEL_SIZE_RETRANSMIT_INGRESS: NonZeroUsize = NonZeroUsize::new\(([\d\s*]+)\)")
TTL_CAY_GIAY = hang("TTL_CAY_GIAY", 5, _RT, r"const CLUSTER_NODES_CACHE_TTL: Duration = Duration::from_secs\((\d+)\);")
LO_RETRANSMIT = hang("LO_RETRANSMIT", 16, _FI, r"pub const RETRANSMIT_SHRED_BATCH_SIZE: usize = (\d+);")
LO_SIGVERIFY = hang("LO_SIGVERIFY", 128, _SV, r"SIGVERIFY_SHRED_BATCH_SIZE: NonZeroUsize = NonZeroUsize::new\((\d+)\)")
BO_DEM_SIGVERIFY = hang("BO_DEM_SIGVERIFY", 1 << 18, _SV, r"const SIGVERIFY_LRU_CACHE_CAPACITY: usize = ([\d\s<]+);")
GOM_ENTRY_MS = hang("GOM_ENTRY_MS", 50, _BU, r"const ENTRY_COALESCE_DURATION: Duration = Duration::from_millis\((\d+)\);")

# --- Kênh ---
KENH_FETCH = hang("KENH_FETCH", 65_536, _SF, r"pub\(crate\) const SHRED_FETCH_CHANNEL_SIZE: usize = ([\d\s*]+);")
KENH_FETCH_REPAIR = hang("KENH_FETCH_REPAIR", 128, _SF, r"const REPAIR_FETCH_CHANNEL_SIZE: usize = (\d+);")
SO_NHOM_TOI_DA_TINH = TRAN_TINH_SHRED_DU_LIEU // SO_SHRED_DU_LIEU_MOI_NHOM          # MAX_FEC_SETS_PER_SLOT, shred.rs
_NGUON["SO_NHOM_TOI_DA_TINH"] = f"{_SH}:{tim(_SH, r'pub const MAX_FEC_SETS_PER_SLOT: u32 =')[1]}"
KENH_BROADCAST = hang("KENH_BROADCAST", 4, _BS, r"const BROADCAST_CHANNEL_CAPACITY: usize = MAX_FEC_SETS_PER_SLOT as usize \* (\d+);") \
    * SO_NHOM_TOI_DA_TINH
KENH_REPAIR_EVENT = hang("KENH_REPAIR_EVENT", 100, _TV,
                         r"let \(repair_event_sender, repair_event_receiver\) = bounded\((\d+)\);")
KENH_VOTOR_EVENT = hang("KENH_VOTOR_EVENT", 1000, "agave:core/src/validator.rs",
                        r"let \(votor_event_sender, votor_event_receiver\) = bounded\((\d+)\);")
KENH_BAO_THUC_REPLAY = hang("KENH_BAO_THUC_REPLAY", 1, _BL, r"pub const MAX_REPLAY_WAKE_UP_SIGNALS: usize = (\d+);")
KENH_SLOT_DAY = hang("KENH_SLOT_DAY", 100_000, _BL, r"pub const MAX_COMPLETED_SLOTS_IN_CHANNEL: usize = ([\d_]+);")

# --- Sửa chữa ---
REPAIR_CHO_NHOM_MS = hang("REPAIR_CHO_NHOM_MS", 250, _RS, r"const FEC_REPAIR_DELAY: Duration = Duration::from_millis\((\d+)\);")
REPAIR_HET_HAN_MS = hang("REPAIR_HET_HAN_MS", 150, _RS, r"pub\(crate\) const REPAIR_REQUEST_TIMEOUT_MS: u64 = (\d+);")
REPAIR_MOI_VONG = hang("REPAIR_MOI_VONG", 512, _RS, r"pub const MAX_REPAIR_LENGTH: usize = (\d+);")
REPAIR_NGHI_MS = hang("REPAIR_NGHI_MS", 1, _RS, r"pub const REPAIR_MS: u64 = (\d+);")
REPAIR_MO_COI = hang("REPAIR_MO_COI", 5, _RS, r"pub const MAX_ORPHANS: usize = (\d+);")
TRA_LOI_MO_COI = hang("TRA_LOI_MO_COI", 11, _SR, r"pub const MAX_ORPHAN_REPAIR_RESPONSES: usize = (\d+);")
HAN_YEU_CAU_GIAY = hang("HAN_YEU_CAU_GIAY", 600, _SR,
                        r"const SIGNED_REPAIR_TIME_WINDOW: Duration = Duration::from_secs\(([\d\s*]+)\);")
BID_MOI_VONG = hang("BID_MOI_VONG", 200, _BI, r"const MAX_REPAIR_REQUESTS_PER_ITERATION: usize = (\d+);")
BID_KHOI_THAY_THE = hang("BID_KHOI_THAY_THE", 6, _BI, r"const MAX_ALTERNATE_BLOCKS_PER_SLOT: usize = (\d+);")
BID_SU_KIEN_CHO = hang("BID_SU_KIEN_CHO", 10_000, _BI, r"const MAX_PENDING_REPAIR_EVENTS: usize = ([\d_]+);")
BID_NGHI_MS = hang("BID_NGHI_MS", 10, _BI, r"const IDLE_TICK: Duration = Duration::from_millis\((\d+)\);")
BID_KENH_TRA_LOI = hang("BID_KENH_TRA_LOI", 1, _BI,
                        r"(const RESPONSE_CHANNEL_SIZE: usize = SHRED_FETCH_CHANNEL_SIZE / DATA_SHREDS_PER_FEC_BLOCK;)",
                        tinh=lambda m: 1) * (KENH_FETCH // SO_SHRED_DU_LIEU_MOI_NHOM)
DELTA_MS = hang("DELTA_MS", 250, "agave:votor/src/common.rs", r"pub const DELTA: Duration = Duration::from_millis\((\d+)\);")

# --- Thẻ socket trong ContactInfo ---
THE_SOCKET = {}
for _ten, _gt in (("GOSSIP", 0), ("SERVE_REPAIR_QUIC", 1), ("RPC", 2), ("RPC_PUBSUB", 3), ("SERVE_REPAIR", 4),
                  ("TPU", 5), ("TPU_FORWARDS", 6), ("TPU_FORWARDS_QUIC", 7), ("TPU_QUIC", 8), ("TPU_VOTE", 9),
                  ("TVU", 10), ("TVU_QUIC", 11), ("TPU_VOTE_QUIC", 12), ("ALPENGLOW", 13)):
    THE_SOCKET[_ten] = hang("THE_" + _ten, _gt, _CI, r"const SOCKET_TAG_" + _ten + r": u8 = (\d+);")

# --- Đại lượng suy ra ---
DU_LIEU_MOI_NHOM = SO_SHRED_DU_LIEU_MOI_NHOM * CO_THAN_DU_LIEU          # get_data_shred_bytes_per_batch_typical
_NGUON["DU_LIEU_MOI_NHOM"] = f"{_SH}:{tim(_SH, r'pub const fn get_data_shred_bytes_per_batch_typical')[1]}"
CO_MANH_MA_XOA = CO_THAN_MA                                               # erasure shard: 987 byte ở cả hai loại
CO_PROOF = SO_MUC_PROOF * CO_MUC_PROOF
SO_NHOM_TOI_DA = TRAN_SHRED_DU_LIEU // SO_SHRED_DU_LIEU_MOI_NHOM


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


# Cổng liên quan shred và Turbine: (tên trong agave-feature-set, cổng shred có hiệu lực trễ một epoch hay không)
CONG = [
    ("add_shred_type_to_shred_seed", False), ("drop_redundant_turbine_path", False),
    ("revise_turbine_epoch_stakes", False), ("enable_turbine_fanout_experiments", False),
    ("drop_legacy_shreds", False), ("enable_chained_merkle_shreds", False), ("vote_only_full_fec_sets", False),
    ("drop_unchained_merkle_shreds", False), ("disable_turbine_fanout_experiments", False),
    ("enforce_fixed_fec_set", False), ("switch_to_chacha8_turbine", False), ("validate_chained_block_id", False),
    ("validate_chained_block_id_2", False), ("discard_unexpected_data_complete_shreds", False),
    ("reduce_slot_time_to_350ms", True), ("reduce_slot_time_to_300ms", True), ("reduce_slot_time_to_250ms", True),
    ("reduce_slot_time_to_200ms", True), ("alpenglow", False), ("enforce_correct_proof_size", True),
    ("stricter_shred_validation", True), ("alpenglow_fast_leader_handover", False),
    ("verify_retransmitter_signature", False), ("vote_only_retransmitter_signed_fec_sets", False),
    ("chained_merkle_conflict_duplicate_proofs", False),
]
SLOT_MOI_EPOCH = 432_000


def noi_doc_cong(ten):
    """Liệt kê tệp .rs của Agave (ngoài feature-set) còn đọc cổng, dạng `ten::id()` hoặc trường `.ten` của ảnh chụp
    FeatureSet: danh sách rỗng nghĩa là mã không còn rẽ nhánh theo cổng (hành vi sau khi bật đã thành mặc định)."""
    dem = []
    for goc, _thu_muc, tep in os.walk(AGAVE):
        if "/target" in goc or "/.git" in goc or goc.endswith("feature-set/src"):
            continue
        for t in tep:
            if t.endswith(".rs"):
                d = os.path.join(goc, t)
                if re.search(r"\b" + ten + r"::(id\(\)|ID\b)|\.\s*" + ten + r"\b(?!\()",
                             open(d, encoding="utf8", errors="replace").read()):
                    dem.append(os.path.relpath(d, AGAVE))
    return sorted(dem)


if __name__ == "__main__":
    print("# Hang so chuong 7 doc lai tu ma nguon (Agave v4.5.0, registry cua cargo)")
    for ten in _THU_TU:
        gt = globals().get(ten)
        if gt is None:
            for tu_dien, tien_to in ((OFFSET, "OFFSET_"), (THE_SOCKET, "THE_")):
                if ten.startswith(tien_to) and ten[len(tien_to):] in tu_dien:
                    gt = tu_dien[ten[len(tien_to):]]
        if isinstance(gt, bytes):
            print(f"{ten:28} = {gt!r:>32}  ({len(gt)} byte)   {_NGUON[ten]}")
        elif ten.startswith(("VARIANT_", "LOAI_", "CO_TICK", "CO_DATA_COMPLETE", "CO_LAST_IN_SLOT")):
            print(f"{ten:28} = {gt:#14x}   {_NGUON[ten]}")
        else:
            print(f"{ten:28} = {cham(gt):>14}   {_NGUON[ten]}")
    print(f"MA_TRAN_RS                   = V * inv(V[0..k])   {_NGUON['MA_TRAN_RS']}")
    print(f"DA_THUC_GF256 = {DA_THUC_GF256} = {DA_THUC_GF256:#x}: x^8 = x^4 + x^3 + x^2 + 1, tuc da thuc truong 0x{0x100 | DA_THUC_GF256:x}")

    print("\n# Dai luong suy ra")
    print(f"shred du lieu  = {CO_CHU_KY} + {CO_HEADER_CHUNG} + {CO_HEADER_DU_LIEU - CO_CHU_KY - CO_HEADER_CHUNG} + "
          f"{CO_THAN_DU_LIEU} + {CO_GOC_MERKLE} + {CO_PROOF} = "
          f"{cham(CO_HEADER_DU_LIEU + CO_THAN_DU_LIEU + CO_GOC_MERKLE + CO_PROOF)}")
    print(f"shred ma       = {CO_CHU_KY} + {CO_HEADER_CHUNG} + {CO_HEADER_MA - CO_CHU_KY - CO_HEADER_CHUNG} + "
          f"{CO_THAN_MA} + {CO_GOC_MERKLE} + {CO_PROOF} = {cham(CO_HEADER_MA + CO_THAN_MA + CO_GOC_MERKLE + CO_PROOF)}")
    print(f"du lieu moi nhom FEC = {SO_SHRED_DU_LIEU_MOI_NHOM} x {CO_THAN_DU_LIEU} = {cham(DU_LIEU_MOI_NHOM)} byte   "
          f"{_NGUON['DU_LIEU_MOI_NHOM']}")
    print(f"so nhom FEC toi da moi slot (slot 200 ms) = {cham(TRAN_SHRED_DU_LIEU)} / {SO_SHRED_DU_LIEU_MOI_NHOM} = "
          f"{SO_NHOM_TOI_DA}; tran tinh MAX_FEC_SETS_PER_SLOT = {cham(SO_NHOM_TOI_DA_TINH)}   {_NGUON['SO_NHOM_TOI_DA_TINH']}")
    print(f"kenh broadcast (socket_sender, blockstore_sender) = 4 x {cham(SO_NHOM_TOI_DA_TINH)} = {cham(KENH_BROADCAST)}")
    print(f"kenh tra loi cua BlockIdRepairService = {cham(KENH_FETCH)} / {SO_SHRED_DU_LIEU_MOI_NHOM} = {cham(BID_KENH_TRA_LOI)}")
    print(f"han thu lai cua BlockIdRepairService = 2 x DELTA = {2 * DELTA_MS} ms")
    print(f"hang doi retransmit = {cham(HANG_DOI_RETRANSMIT)} lo x {LO_RETRANSMIT} shred = "
          f"{cham(HANG_DOI_RETRANSMIT * LO_RETRANSMIT)} shred")

    print("\n# Cong tinh nang lien quan shred va Turbine")
    cong, nguon_cong = cong_mainnet()
    print(f"trang thai: phan-tich/cong-tinh-nang.txt ({nguon_cong}); 1 epoch = {cham(SLOT_MOI_EPOCH)} slot")
    print("cot: ten cong | slot bat (epoch) | hieu luc voi shred | so tep .rs ngoai feature-set con doc cong")
    for ten, tre in CONG:
        if ten not in cong:
            raise SystemExit(f"khong thay cong {ten} trong cong-tinh-nang.txt")
        tt = cong[ten]
        tep = noi_doc_cong(ten)
        if tt is None:
            print(f"  {ten:42} chua bat                      -                         {len(tep)} tep")
        else:
            slot, epoch = tt
            if slot // SLOT_MOI_EPOCH != epoch:
                raise SystemExit(f"epoch cua {ten} khong khop: {slot} // {SLOT_MOI_EPOCH} != {epoch}")
            hieu_luc = f"tu slot {cham((epoch + 1) * SLOT_MOI_EPOCH)} (epoch {epoch + 1})" if tre else "ngay khi bat"
            if not tep:
                hieu_luc = "ma khong con doc cong"
            print(f"  {ten:42} {cham(slot):>13} (epoch {epoch:4})  {hieu_luc:38} {len(tep)} tep")
