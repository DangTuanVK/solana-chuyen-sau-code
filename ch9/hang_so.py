"""Hằng số của chương 9 (Votor: phiếu, chứng chỉ, thời gian chờ), mỗi hằng số kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: Agave v4.5.0 (code-solana/agave) và code-solana/solana-sdk. Crate solana-bls-signatures trong solana-sdk đã đặt
về thẻ 4.0.2 mà Agave ghim; crate solana-signer-store trong solana-sdk là nhánh chính, mới hơn bản 0.1.0 mà Agave ghim
(hai bản chỉ khác phần giải mã và kiểm thử; hàm encode_base2 và encode_base3 giống nhau, đã so bằng diff).

Giá trị viết sẵn trong tệp này; hàm hang mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại giá trị từ
dòng đó và dừng chương trình nếu lệch. Các chương trình khác của chương nhập hằng số từ đây."""
import os
import re
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
KHO = {"agave": os.path.join(GOC, "code-solana", "agave"), "sdk": os.path.join(GOC, "code-solana", "solana-sdk")}


def so(s):
    return int(s.replace("_", "").strip())


def duong_dan(tep):
    """'agave:votor/src/common.rs' -> đường dẫn thật. Tiền tố: agave:, sdk:."""
    kho, ten = tep.split(":", 1)
    return os.path.join(KHO[kho], ten)


def tim(tep, mau, tu_dong=1):
    """Trả (match, số dòng) của dòng đầu tiên khớp mẫu kể từ dòng tu_dong."""
    for so_dong, dong in enumerate(open(duong_dan(tep), encoding="utf8"), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


def doc_dong(tep, dau, cuoi):
    """Các dòng dau..cuoi (tính từ 1) của tệp mã, dùng để chép dữ liệu kiểm thử."""
    return open(duong_dan(tep), encoding="utf8").read().split("\n")[dau - 1:cuoi]


_NGUON = {}
_THU_TU = []
_GIA_TRI = {}


def hang(ten, gia_tri, tep, mau, tinh=lambda m: so(m.group(1)), tu_dong=1):
    m, so_dong = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {tep}:{so_dong} cho {doc_duoc!r}, tep hang_so.py ghi {gia_tri!r} ({ten})")
    _NGUON[ten] = f"{tep}:{so_dong}"
    _THU_TU.append(ten)
    _GIA_TRI[ten] = gia_tri
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


def _pt(m):
    return Fraction(so(m.group(1)), 100)


_VC = "agave:votor/src/common.rs"
_CE = "agave:votor-messages/src/certificate.rs"
_MG = "agave:votor-messages/src/migration.rs"
_WI = "agave:votor-messages/src/wire.rs"
_TM = "agave:votor/src/timer_manager/timers.rs"
_TMG = "agave:votor/src/timer_manager.rs"
_EH = "agave:votor/src/event_handler.rs"
_SV = "agave:bls-sigverify/src/bls_sigverifier.rs"
_SP = "agave:bls-sigverify/src/vote_pool.rs"
_PS = "agave:votor/src/consensus_pool_service.rs"
_VS = "agave:votor/src/voting_service.rs"
_TV = "agave:core/src/tvu.rs"
_VA = "agave:core/src/validator.rs"
_BC = "agave:core/src/block_creation_loop.rs"
_SL = "agave:runtime/src/slot_params.rs"
_TR = "agave:votor-transport/src/lib.rs"
_BS = "sdk:bls-signatures/src/signature/bytes.rs"
_SS = "sdk:signer-store/src/lib.rs"

# --- Ngưỡng chứng chỉ (votor-messages/src/certificate.rs, hàm CertificateType::threshold) ---
NGUONG_CHUNG_CHI = {}
for _ten in ("Finalize", "Skip", "Notarize", "NotarizeFallback", "FinalizeFast"):
    NGUONG_CHUNG_CHI[_ten] = hang("NGUONG_" + _ten, Fraction(80 if _ten == "FinalizeFast" else 60, 100), _CE,
                                  rf"Self::{_ten}\(_\) => Fraction::from_percentage\((\d+)\),", tinh=_pt)
hang("NGUONG_Genesis_DUNG_HANG", 1, _CE, r"(Self::Genesis\(_\) => GENESIS_VOTE_THRESHOLD,)", tinh=lambda m: 1)
NGUONG_CHUNG_CHI["Genesis"] = hang("NGUONG_Genesis", Fraction(82, 100), _MG,
                                   r"pub const GENESIS_VOTE_THRESHOLD: Fraction = Fraction::from_percentage\((\d+)\);",
                                   tinh=_pt)

# --- votor/src/common.rs: mọi hằng của tệp ---
SO_KHOI_NOTAR_FALLBACK_TOI_DA = hang("MAX_NOTAR_FALLBACK_BLOCKS", 4, _VC,
                                     r"pub\(crate\) const MAX_NOTAR_FALLBACK_BLOCKS: usize = (\d+);")
AN_TOAN_NOTAR_40 = hang("SAFE_TO_NOTAR_MIN_NOTARIZE_ONLY", Fraction(40, 100), _VC,
                        r"SAFE_TO_NOTAR_MIN_NOTARIZE_ONLY: Fraction = Fraction::from_percentage\((\d+)\);", tinh=_pt)
_DNS = tim(_VC, r"SAFE_TO_NOTAR_MIN_NOTARIZE_FOR_NOTARIZE_OR_SKIP: Fraction =")[1]
AN_TOAN_NOTAR_20 = hang("SAFE_TO_NOTAR_MIN_NOTARIZE_FOR_NOTARIZE_OR_SKIP", Fraction(20, 100), _VC,
                        r"Fraction::from_percentage\((\d+)\);", tu_dong=_DNS, tinh=_pt)
AN_TOAN_NOTAR_60 = hang("SAFE_TO_NOTAR_MIN_NOTARIZE_AND_SKIP", Fraction(60, 100), _VC,
                        r"SAFE_TO_NOTAR_MIN_NOTARIZE_AND_SKIP: Fraction = Fraction::from_percentage\((\d+)\);", tinh=_pt)
AN_TOAN_SKIP_40 = hang("SAFE_TO_SKIP_THRESHOLD", Fraction(40, 100), _VC,
                       r"SAFE_TO_SKIP_THRESHOLD: Fraction = Fraction::from_percentage\((\d+)\);", tinh=_pt)
DELTA_MS = hang("DELTA_MS", 250, _VC, r"pub const DELTA: Duration = Duration::from_millis\((\d+)\);")
DELTA_TIMEOUT_MS = hang("DELTA_TIMEOUT_MS", 400, _VC,
                        r"pub\(crate\) const DELTA_TIMEOUT: Duration = Duration::from_millis\((\d+)\);")
DELTA_STANDSTILL_MS = hang("DELTA_STANDSTILL_MS", 10_000, _VC,
                           r"pub\(crate\) const DELTA_STANDSTILL: Duration = Duration::from_millis\(([\d_]+)\);")

# --- Bộ hẹn giờ ---
TRAN_TIMEOUT_S = hang("MAX_TIMEOUT_S", 3600, _TM, r"const MAX_TIMEOUT: Duration = Duration::from_secs\((\d+)\);")
HE_SO_GIAN = hang("HE_SO_GIAN", Fraction(105, 100), _TM, r"(\d+\.\d+)_f64\.powi\(leader_windows as i32\)",
                  tinh=lambda m: Fraction(m.group(1)))
hang("DELTA_FIRST_FEC_SET_BANG_DELTA_BLOCK", 1, _EH, r"(let delta_first_fec_set = delta_block;)", tinh=lambda m: 1)
hang("TIMER_DUNG_DELTA_TIMEOUT", 1, _TMG, r"(Timers::new\(DELTA_TIMEOUT\))", tinh=lambda m: 1)
NGU_KHI_RONG_MS = hang("TIMER_NGU_KHI_RONG_MS", 100, _TMG, r"Duration::from_millis\((\d+)\)")
_D200 = tim(_SL, r"pub\(crate\) const SLOT_PARAMS_200MS: SlotParams")[1]
NS_MOI_SLOT = hang("NS_MOI_SLOT_200", 200_000_000, _SL, r"ns_per_slot: ([\d_]+),", tu_dong=_D200)
DELTA_BLOCK_MS = NS_MOI_SLOT // 1_000_000
SO_SLOT_MOI_CUA_SO = hang("NUM_CONSECUTIVE_LEADER_SLOTS", 4, "agave:leader-schedule/src/lib.rs",
                          r"NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\((\d+)\)")
SLOT_MOI_EPOCH = hang("DEFAULT_SLOTS_PER_EPOCH", 432_000, "sdk:clock/src/lib.rs",
                      r"pub const DEFAULT_SLOTS_PER_EPOCH: u64 = ([\d_]+);")
HOAN_TAT_PHAT_KHOI_MS = hang("TIME_TO_COMPLETE_BLOCK_BROADCAST_MS", 6, _BC,
                             r"const TIME_TO_COMPLETE_BLOCK_BROADCAST: Duration = Duration::from_millis\((\d+)\);")
DEM_SAN_XUAT_KHOI_MS = hang("BLOCK_PRODUCTION_BUFFER_MS", 50, _BC,
                            r"const BLOCK_PRODUCTION_BUFFER: Duration = Duration::from_millis\((\d+)\);")

# --- Lọc phiếu ở bls-sigverify ---
SO_PHIEU_NOTAR_FALLBACK_TOI_DA = hang("MAX_NOTAR_FALLBACK_ENTRIES", 3, _SP,
                                      r"const MAX_NOTAR_FALLBACK_ENTRIES: usize = (\d+);")
SO_SLOT_KIEM_CHUNG_CHI = hang("NUM_SLOTS_FOR_VERIFY", 30_000, "agave:ledger/src/shred/filter.rs",
                              r"pub const MAX_SHRED_SLOT_DISTANCE_FROM_ROOT: Slot = ([\d_]+);")
hang("NUM_SLOTS_FOR_VERIFY_DUNG_HANG", 1, _SV,
     r"(pub const NUM_SLOTS_FOR_VERIFY: Slot = MAX_SHRED_SLOT_DISTANCE_FROM_ROOT;)", tinh=lambda m: 1)
PHIEU_XA_PARENT_READY = hang("MAX_VOTE_SLOT_DISTANCE_FROM_PARENT_READY", 40, _SV,
                             r"const MAX_VOTE_SLOT_DISTANCE_FROM_PARENT_READY: Slot = (\d+);")
hang("MAX_VOTE_SLOT_DISTANCE_FROM_ROOT_CONG_THUC", 1, _SV,
     r"(NUM_SLOTS_FOR_VERIFY \+ 1 \+ MAX_VOTE_SLOT_DISTANCE_FROM_PARENT_READY;)", tinh=lambda m: 1)
PHIEU_XA_GOC = SO_SLOT_KIEM_CHUNG_CHI + 1 + PHIEU_XA_PARENT_READY
CAM_KET_NOI_S = hang("BAN_TIMEOUT_S", 10, _SV, r"const BAN_TIMEOUT: Duration = Duration::from_secs\((\d+)\);")
GOM_MOI_VONG = hang("SOFT_RECEIVE_CAP", 5000, _SV, r"const SOFT_RECEIVE_CAP: usize = (\d+);")
SO_SLOT_CHO_THUONG = hang("NUM_SLOTS_FOR_REWARD", 8, "agave:votor-messages/src/reward_certificate.rs",
                          r"pub const NUM_SLOTS_FOR_REWARD: u64 = (\d+);")

# --- Dịch vụ pool và dịch vụ gửi ---
THONG_DIEP_MOI_LAN_NHAN = hang("MAX_MESSAGES_PER_RECEIVE", 128, _PS, r"const MAX_MESSAGES_PER_RECEIVE: u64 = (\d+);")
GOI_MOI_SLOT = hang("NEW_PACKETS_PER_SLOT", 6, _VS, r"const NEW_PACKETS_PER_SLOT: usize = (\d+);")
LO_PHAT_LAI = hang("STANDSTILL_REFRESH_BATCH_SIZE", 20, _VS, r"const STANDSTILL_REFRESH_BATCH_SIZE: usize = (\d+);")
CHU_KY_PHAT_LAI_S = hang("STANDSTILL_REFRESH_INTERVAL_S", 1, _VS,
                         r"const STANDSTILL_REFRESH_INTERVAL: Duration = Duration::from_secs\((\d+)\);")
GIOI_HAN_GOI_MOI_GIAY = -(-GOI_MOI_SLOT * 1000 // DELTA_BLOCK_MS) + LO_PHAT_LAI   # votor_rate_limit_pps()

# --- Kênh ---
KENH_GOI_ALPENGLOW = hang("MAX_ALPENGLOW_PACKET_NUM", 10_000, _TV,
                          r"pub\(crate\) const MAX_ALPENGLOW_PACKET_NUM: usize = ([\d_]+);")
KENH_BLS = hang("MAX_BLS_MESSAGES_TO_SEND", 1000, _TV, r"const MAX_BLS_MESSAGES_TO_SEND: usize = (\d+);")
KENH_CHUNG_CHI_TU_KHOI = hang("MAX_CERTIFICATES_FROM_BLOCKSTORE", 1024, _TV,
                              r"const MAX_CERTIFICATES_FROM_BLOCKSTORE: usize = ([\d_]+);")
KENH_SU_KIEN = hang("KENH_votor_event", 1000, _VA,
                    r"let \(votor_event_sender, votor_event_receiver\) = bounded\((\d+)\);")
KENH_CUA_SO = hang("KENH_leader_window_info", 7, _VA,
                   r"let \(leader_window_info_sender, leader_window_info_receiver\) = bounded\((\d+)\);")
KENH_SUA_CHUA = hang("KENH_repair_event", 100, _TV,
                     r"let \(repair_event_sender, repair_event_receiver\) = bounded\((\d+)\);")
_DCM = tim("agave:core/src/commitment_service.rs", r"Sender<AlpenglowCommitmentAggregationData>,")[1]
KENH_COMMITMENT = hang("KENH_commitment", 1000, "agave:core/src/commitment_service.rs", r"\) = bounded\((\d+)\);",
                       tu_dong=_DCM)

# --- Giới hạn số trình xác thực và tầng vận chuyển ---
SO_TRINH_XAC_THUC_TOI_DA = hang("MAX_ALPENGLOW_VOTE_ACCOUNTS", 2000, "agave:runtime/src/bank.rs",
                                r"pub const MAX_ALPENGLOW_VOTE_ACCOUNTS: usize = (\d+);")
hang("MAX_ALPENGLOW_VOTE_ACCOUNTS_BAN_SAO", 2000, _TR, r"pub const MAX_ALPENGLOW_VOTE_ACCOUNTS: usize = (\d+);")
KET_NOI_MOI_PEER = hang("MAX_INBOUND_CONNECTIONS_PER_PEER", 2, _TR,
                        r"pub const MAX_INBOUND_CONNECTIONS_PER_PEER: usize = (\d+);")
hang("BAN_CHANNEL_CAPACITY_CONG_THUC", 1, "agave:votor-transport/src/endpoint.rs",
     r"(const BAN_CHANNEL_CAPACITY: usize = MAX_ALPENGLOW_VOTE_ACCOUNTS \* 2;)", tinh=lambda m: 1)
KENH_CAM = SO_TRINH_XAC_THUC_TOI_DA * 2
hang("KENH_egress_CONG_THUC", 5, "agave:votor-transport/src/endpoint.rs",
     r"let egress_channel_capacity = max_datagrams_per_second_per_peer\.saturating_mul\((\d+)\);")
KENH_EGRESS = GIOI_HAN_GOI_MOI_GIAY * 5
MTU_DATAGRAM = hang("DATAGRAM_MTU", 1280, "agave:votor-transport/src/transport.rs",
                    r"const DATAGRAM_MTU: u16 = (\d+);")

# --- Định dạng dây ---
_DVP = tim(_WI, r"pub fn to_hashed_msg")[1]
PAYLOAD_KY_TOI_DA = hang("VotePayloadToSign_MAX_SERIALIZED_SIZE", 43, _WI,
                         r"const MAX_SERIALIZED_SIZE: usize = (\d+) \+ (\d+) \+ (\d+) \+ (\d+);", tu_dong=_DVP,
                         tinh=lambda m: sum(int(x) for x in m.groups()))
PAYLOAD_KY_THEO_SLOT = 1 + 8 + 2
CHU_KY_BLS_AFFINE = hang("BLS_SIGNATURE_AFFINE_SIZE", 192, _BS, r"pub const BLS_SIGNATURE_AFFINE_SIZE: usize = (\d+);")
CHU_KY_BLS_NEN = hang("BLS_SIGNATURE_COMPRESSED_SIZE", 96, _BS,
                      r"pub const BLS_SIGNATURE_COMPRESSED_SIZE: usize = (\d+);")
THE_DAY = {}
_d = tim(_WI, r"pub\(crate\) enum WireConsensusMessageKind")[1]
for _ten in ("NotarVote", "FinalizeVote", "SkipVote", "NotarFallbackVote", "SkipFallbackVote", "GenesisVote",
             "FinalizeCert", "FastFinalizeCert", "NotarCert", "NotarFallbackCert", "SkipCert", "GenesisCert"):
    _m, _d_the = tim(_WI, r"#\[wincode\(tag = (\d+)\)\]", tu_dong=_d + 1)
    _m2, _d = tim(_WI, rf"^\s+{_ten}\(", tu_dong=_d_the)
    if _d != _d_the + 1:
        raise SystemExit(f"LECH: the cua {_ten} khong nam ngay tren dong khai bao ({_WI}:{_d})")
    THE_DAY[_ten] = hang("THE_DAY_" + _ten, len(THE_DAY) + 1, _WI, r"#\[wincode\(tag = (\d+)\)\]", tu_dong=_d_the)
PHIEN_BAN_DAY = hang("THE_PHIEN_BAN_V1", 1, _WI, r"#\[wincode\(tag = (\d+)\)\]",
                     tu_dong=tim(_WI, r"pub enum VersionedWireConsensusMessage")[1])
# solana-signer-store: phần đầu của bitmap và số chữ số tam phân mỗi byte
BITMAP_BYTE_PHIEN_BAN = hang("signer_store_VERSION_BYTE_LEN", 1, _SS, r"const VERSION_BYTE_LEN: usize = (\d+);")
BITMAP_BYTE_DO_DAI = hang("signer_store_LENGTH_PREFIX_LEN", 2, _SS, r"const LENGTH_PREFIX_LEN: usize = (\d+);")
BITMAP_BASE2 = hang("signer_store_Version_Base2", 0, _SS, r"Base2 = (\d+),")
BITMAP_BASE3 = hang("signer_store_Version_Base3", 1, _SS, r"Base3 = (\d+),")
CHU_SO_TAM_PHAN_MOI_BYTE = hang("signer_store_BASE3_SYMBOLS_PER_BYTE", 5, _SS,
                                r"const BASE3_SYMBOLS_PER_BYTE: usize = (\d+);")
PHIEN_BAN_SHRED_LUU = hang("VOTE_HISTORY_SHRED_VERSION", 0, "agave:votor/src/vote_history.rs",
                           r"const VOTE_HISTORY_SHRED_VERSION: u16 = (\d+);")

# --- Tham số của sách trắng Alpenglow v1.1 (refs/txt/alpenglow-v1.1.txt, Bảng 10, dòng 2158-2165; mô phỏng) ---
SACH_TRANG = {"delta_block_ms": 400, "epoch_slot": 18_000, "epsilon": Fraction(5, 100), "standstill_s": 10,
              "n_max": 2000, "cua_so": 4}

# --- Ví dụ thu nhỏ xuyên suốt chương ---
NUT = ["A", "B", "C", "D", "E"]
CO_PHAN = {"A": 30, "B": 25, "C": 20, "D": 15, "E": 10}
RANK = {ten: i for i, ten in enumerate(NUT)}          # sắp theo cổ phần giảm dần: rank 0 là cổ phần lớn nhất
TONG_CO_PHAN = sum(CO_PHAN.values())
CUA_SO_VI_DU = (8, 11)
SLOT_CHA = 7


def han_lanh_dao_ms(i):
    """Hạn hoàn thành khối thứ i (0..3) của cửa sổ, tính từ block_timer: block_timeout ở block_creation_loop.rs."""
    return DELTA_BLOCK_MS * (i + 1) - HOAN_TAT_PHAT_KHOI_MS - DEM_SAN_XUAT_KHOI_MS


def _viet(gt):
    if isinstance(gt, Fraction):
        return f"{gt.numerator}/{gt.denominator}"
    if isinstance(gt, int):
        return cham(gt)
    return str(gt)


if __name__ == "__main__":
    print("# Hang so chuong 9 doc lai tu ma nguon (Agave v4.5.0, commit 889c59a6; solana-bls-signatures 4.0.2;")
    print("# solana-signer-store: nhanh chinh cua solana-sdk, ham ma hoa trung ban 0.1.0 ma Agave ghim).")
    print("# Moi dong: ten = gia tri, tep:dong da doc lai. Gia tri 1 o cac dong *_DUNG_HANG, *_CONG_THUC nghia la dong ma")
    print("# co dung bieu thuc mong doi.")
    for ten in _THU_TU:
        print(f"{ten:48} = {_viet(_GIA_TRI[ten]):>12}   {_NGUON[ten]}")
    print("\n# Gia tri suy ra")
    print(f"MAX_VOTE_SLOT_DISTANCE_FROM_ROOT = {cham(SO_SLOT_KIEM_CHUNG_CHI)} + 1 + {PHIEU_XA_PARENT_READY} = "
          f"{cham(PHIEU_XA_GOC)}   {_NGUON['MAX_VOTE_SLOT_DISTANCE_FROM_ROOT_CONG_THUC']}")
    print(f"VOTE_POOLS_CAPACITY = {cham(PHIEU_XA_GOC)} + 1 = {cham(PHIEU_XA_GOC + 1)}   "
          f"agave:votor/src/consensus_pool/vote_pool.rs:184")
    print(f"delta_block = delta_first_fec_set = ns_per_slot = {DELTA_BLOCK_MS} ms   {_NGUON['NS_MOI_SLOT_200']}; "
          f"{_NGUON['DELTA_FIRST_FEC_SET_BANG_DELTA_BLOCK']}")
    print(f"votor_rate_limit_pps = ceil({GOI_MOI_SLOT} x 1000 / {DELTA_BLOCK_MS}) + {LO_PHAT_LAI} = {GIOI_HAN_GOI_MOI_GIAY} "
          f"goi/giay   agave:votor/src/voting_service.rs:41-66")
    print(f"kenh egress (tokio mpsc) = {GIOI_HAN_GOI_MOI_GIAY} x 5 = {KENH_EGRESS}   {_NGUON['KENH_egress_CONG_THUC']}")
    print(f"kenh ban_sender (tokio mpsc) = {cham(SO_TRINH_XAC_THUC_TOI_DA)} x 2 = {cham(KENH_CAM)}   "
          f"{_NGUON['BAN_CHANNEL_CAPACITY_CONG_THUC']}")
    print(f"noi dung ky: phieu theo slot 1 + 8 + 2 = {PAYLOAD_KY_THEO_SLOT} byte; phieu theo khoi 1 + 8 + 32 + 2 = "
          f"{PAYLOAD_KY_TOI_DA} byte   {_NGUON['VotePayloadToSign_MAX_SERIALIZED_SIZE']}")
    print("han hoan thanh khoi cua lanh dao (ms tu block_timer): "
          + ", ".join(str(han_lanh_dao_ms(i)) for i in range(SO_SLOT_MOI_CUA_SO))
          + f"   agave:core/src/block_creation_loop.rs:465-470")
    print(f"the tren day: " + ", ".join(f"{t}={v}" for t, v in THE_DAY.items()))
    print("\n# Vi du thu nho: " + ", ".join(f"{t}={CO_PHAN[t]} (rank {RANK[t]})" for t in NUT)
          + f"; W = {TONG_CO_PHAN}; cua so slot {CUA_SO_VI_DU[0]}-{CUA_SO_VI_DU[1]}, khoi cha p o slot {SLOT_CHA}")
    print("# Tham so cua sach trang (Bang 10, mo phong so bo): " + ", ".join(f"{k}={_viet(v)}" for k, v in SACH_TRANG.items()))
