"""Hằng số của chương 8 (PoH, TowerBFT, chuyển đổi sang Alpenglow), mỗi hằng số kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: Agave v4.5.0 (code-solana/agave) và ba crate của solana-sdk ở đúng phiên bản Agave ghim
(code-solana/solana-sdk: solana-clock 4.0.0, solana-vote-interface 7.3.0, solana-poh-config 3.1.1; thư mục src của
ba crate này trùng từng byte với bản trong registry của cargo).

Giá trị viết sẵn trong tệp này; hàm hang mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại giá trị từ
dòng đó và dừng chương trình nếu lệch. Các chương trình khác của chương nhập hằng số từ đây.

Trạng thái cổng tính năng đọc từ phan-tich/cong-tinh-nang.txt (ảnh chụp mạng chính, slot ghi trong tệp đó)."""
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
    """'agave:entry/src/poh.rs' -> đường dẫn thật. Tiền tố: agave:, sdk:."""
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


_CK = "sdk:clock/src/lib.rs"
_VI = "sdk:vote-interface/src/state/mod.rs"
_PO = "agave:entry/src/poh.rs"
_PS = "agave:poh/src/poh_service.rs"
_SP = "agave:runtime/src/slot_params.rs"
_CS = "agave:core/src/consensus.rs"
_CM = "agave:runtime/src/commitment.rs"
_RS = "agave:core/src/replay_stage.rs"
_MG = "agave:votor-messages/src/migration.rs"
_CE = "agave:votor-messages/src/certificate.rs"
_VC = "agave:votor/src/common.rs"
_TV = "agave:core/src/tvu.rs"


def _phan_so(m):
    return Fraction(so(m.group(1)), so(m.group(2)))


# --- PoH ---
SO_TICK_MOI_SLOT = hang("SO_TICK_MOI_SLOT", 64, _CK, r"pub const DEFAULT_TICKS_PER_SLOT: u64 = (\d+);")
SO_BAM_MOI_GIAY = hang("SO_BAM_MOI_GIAY", 10_000_000, _CK, r"pub const DEFAULT_HASHES_PER_SECOND: u64 = ([\d_]+);")
BAM_MOI_TICK = {}
for _ms, _gt in ((400, 62_500), (350, 54_687), (300, 46_875), (250, 39_062), (200, 31_250)):
    BAM_MOI_TICK[_ms] = hang(f"BAM_MOI_TICK_{_ms}MS", _gt, _CK,
                             rf"pub const DEFAULT_HASHES_PER_TICK_{_ms}_MS: u64 = ([\d_]+);")
BAM_MOI_TICK_CU = hang("BAM_MOI_TICK_CU", 62_500, _SP, r"pub const LEGACY_HASHES_PER_TICK: u64 = ([\d_]+);")
_D200 = tim(_SP, r"pub\(crate\) const SLOT_PARAMS_200MS: SlotParams")[1]
NS_MOI_SLOT_200 = hang("NS_MOI_SLOT_200", 200_000_000, _SP, r"ns_per_slot: ([\d_]+),", tu_dong=_D200)
BAM_MOI_TICK_200_AGAVE = hang("BAM_MOI_TICK_200_AGAVE", 31_250, _SP, r"hashes_per_tick: Some\(([\d_]+)\),",
                              tu_dong=_D200)
_DCU = tim(_SP, r"pub\(crate\) const LEGACY_SLOT_PARAMS: SlotParams")[1]
NS_MOI_SLOT_400 = hang("NS_MOI_SLOT_400", 400_000_000, _SP, r"ns_per_slot: ([\d_]+),", tu_dong=_DCU)
CHE_DO_TIET_KIEM = hang("CHE_DO_TIET_KIEM", 2**64 - 1, _PO, r"const LOW_POWER_MODE: u64 = (u64::MAX);",
                        tinh=lambda m: 2**64 - 1)
LO_BAM_MICRO_GIAY = hang("LO_BAM_MICRO_GIAY", 50, _PS, r"const TARGET_HASH_BATCH_TIME_US: u64 = (\d+);")
BU_SLOT_NS = hang("BU_SLOT_NS", 50_000_000, _PS, r"const TARGET_SLOT_ADJUSTMENT_NS: u64 = ([\d_]+);")
KENH_POH_CONTROLLER = hang("KENH_POH_CONTROLLER", 16, "agave:poh/src/poh_controller.rs",
                           r"const CHANNEL_SIZE: usize = (\d+);")
KENH_RECORD_RECEIVER = hang("KENH_RECORD_RECEIVER", 1, "agave:core/src/validator.rs",
                            r"let \(record_receiver_sender, record_receiver_receiver\) = bounded\((\d+)\);")

# --- Tháp phiếu (crate solana-vote-interface 7.3.0) ---
THAP_TOI_DA = hang("THAP_TOI_DA", 31, _VI, r"pub const MAX_LOCKOUT_HISTORY: usize = (\d+);")
KHOA_BAN_DAU = hang("KHOA_BAN_DAU", 2, _VI, r"pub const INITIAL_LOCKOUT: usize = (\d+);")
SO_EPOCH_GIU_CREDIT = hang("SO_EPOCH_GIU_CREDIT", 64, _VI, r"pub const MAX_EPOCH_CREDITS_HISTORY: usize = (\d+);")
CREDIT_AN_HAN = hang("CREDIT_AN_HAN", 2, _VI, r"pub const VOTE_CREDITS_GRACE_SLOTS: u8 = (\d+);")
CREDIT_TOI_DA = hang("CREDIT_TOI_DA", 16, _VI, r"pub const VOTE_CREDITS_MAXIMUM_PER_SLOT: u8 = (\d+);")

# --- Ngưỡng TowerBFT ---
DO_SAU_NGUONG = hang("DO_SAU_NGUONG", 8, _CS, r"pub const VOTE_THRESHOLD_DEPTH: usize = (\d+);")
DO_SAU_NGUONG_NONG = hang("DO_SAU_NGUONG_NONG", 4, _CS, r"const VOTE_THRESHOLD_DEPTH_SHALLOW: usize = (\d+);")
NGUONG_DOI_NHANH = hang("NGUONG_DOI_NHANH", 0.38, _CS, r"pub const SWITCH_FORK_THRESHOLD: f64 = ([\d.]+);",
                        tinh=lambda m: float(m.group(1)))
NGUONG_BO_PHIEU = hang("NGUONG_BO_PHIEU", 2.0 / 3.0, _CM, r"pub const VOTE_THRESHOLD_SIZE: f64 = (\d+)f64 / (\d+)f64;",
                       tinh=lambda m: float(m.group(1)) / float(m.group(2)))
NGUONG_THIEU_SO = hang("NGUONG_THIEU_SO", 1.0 / 3.0, _RS, r"pub const SUPERMINORITY_THRESHOLD: f64 = (\d+)f64 / (\d+)f64;",
                       tinh=lambda m: float(m.group(1)) / float(m.group(2)))
NGUONG_SONG_TRUNG = hang("NGUONG_SONG_TRUNG", 0.1, _RS, r"pub const DUPLICATE_LIVENESS_THRESHOLD: f64 = ([\d.]+);",
                         tinh=lambda m: float(m.group(1)))
NGUONG_TRUNG = hang("NGUONG_TRUNG", 1.0 - NGUONG_DOI_NHANH - NGUONG_SONG_TRUNG, _RS,
                    r"(pub const DUPLICATE_THRESHOLD: f64 = 1\.0 - SWITCH_FORK_THRESHOLD - DUPLICATE_LIVENESS_THRESHOLD;)",
                    tinh=lambda m: 1.0 - NGUONG_DOI_NHANH - NGUONG_SONG_TRUNG)
SO_CHU_KY_PHIEU_THEO_DOI = hang("SO_CHU_KY_PHIEU_THEO_DOI", 200, _RS,
                                r"pub\(crate\) const MAX_VOTE_SIGNATURES: usize = (\d+);")
GUI_LAI_PHIEU_MS = hang("GUI_LAI_PHIEU_MS", 5000, _RS, r"const MAX_VOTE_REFRESH_INTERVAL_MILLIS: usize = (\d+);")
GUI_LAI_PHIEU_SO_KHOI = hang("GUI_LAI_PHIEU_SO_KHOI", 16, _RS, r"const REFRESH_VOTE_BLOCKHEIGHT: usize = (\d+);")
CU_CHUONG_TRINH_VOTE = hang("CU_CHUONG_TRINH_VOTE", 2100, "agave:programs/vote/src/vote_processor.rs",
                            r"pub const DEFAULT_COMPUTE_UNITS: u64 = ([\d_]+);")

# --- Chuyển đổi ---
KHOANG_CHUYEN_DOI = hang("KHOANG_CHUYEN_DOI", 5000, _MG, r"pub const MIGRATION_SLOT_OFFSET: Slot = (\d+);")
KHOANG_CHUYEN_DOI_KIEM_THU = hang("KHOANG_CHUYEN_DOI_KIEM_THU", 32, _MG, r"pub const MIGRATION_SLOT_OFFSET: Slot = (\d+);",
                                  tu_dong=int(_NGUON["KHOANG_CHUYEN_DOI"].rsplit(":", 1)[1]) + 1)
NGUONG_GENESIS = hang("NGUONG_GENESIS", Fraction(82, 100), _MG,
                      r"pub const GENESIS_VOTE_THRESHOLD: Fraction = Fraction::from_percentage\((\d+)\);",
                      tinh=lambda m: Fraction(so(m.group(1)), 100))
NGUONG_GIAN_DOI = hang("NGUONG_GIAN_DOI", Fraction(20, 100), _MG,
                       r"pub const MIGRATION_MALICIOUS_THRESHOLD: f64 = (\d+)\.0 / (\d+)\.0;", tinh=_phan_so)
CHU_KY_PHIEU_GENESIS_MS = hang("CHU_KY_PHIEU_GENESIS_MS", 400, _MG,
                               r"pub const GENESIS_VOTE_REFRESH: Duration = Duration::from_millis\((\d+)\);")
HAT_GIONG_TAI_KHOAN = hang("HAT_GIONG_TAI_KHOAN", b"carlgration", _MG,
                           r'Address::find_program_address\(&\[b"(\w+)"\], &agave_feature_set::alpenglow::id\(\)\);',
                           tinh=lambda m: m.group(1).encode())
_DAG = tim("agave:feature-set/src/lib.rs", r"^pub mod alpenglow \{")[1]
CONG_ALPENGLOW = hang("CONG_ALPENGLOW", "A1pengvuM6JEcyNuTnMqepBKhwHE3N6PmUrdATGawhJS", "agave:feature-set/src/lib.rs",
                      r'solana_pubkey::declare_id!\("(\w+)"\);', tinh=lambda m: m.group(1), tu_dong=_DAG)
SO_SLOT_MOI_CUA_SO = hang("SO_SLOT_MOI_CUA_SO", 4, "agave:leader-schedule/src/lib.rs",
                          r"NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\((\d+)\)")
KENH_BLS = hang("KENH_BLS", 1000, _TV, r"const MAX_BLS_MESSAGES_TO_SEND: usize = (\d+);")
KENH_PHIEU_CUA_MINH = hang("KENH_PHIEU_CUA_MINH", 10_000, _TV, r"pub\(crate\) const MAX_ALPENGLOW_PACKET_NUM: usize = ([\d_]+);")

# --- Ngưỡng Alpenglow (mức tổng quan; chi tiết ở chương 9) ---
NGUONG_CHUNG_CHI = {}
for _ten in ("Finalize", "Skip", "Notarize", "NotarizeFallback", "FinalizeFast"):
    NGUONG_CHUNG_CHI[_ten] = hang("NGUONG_" + _ten, Fraction(80 if _ten == "FinalizeFast" else 60, 100), _CE,
                                  rf"Self::{_ten}\(_\) => Fraction::from_percentage\((\d+)\),",
                                  tinh=lambda m: Fraction(so(m.group(1)), 100))
hang("NGUONG_Genesis_DUNG_HANG", 1, _CE, r"(Self::Genesis\(_\) => GENESIS_VOTE_THRESHOLD,)", tinh=lambda m: 1)
NGUONG_AN_TOAN_NOTAR = hang("NGUONG_AN_TOAN_NOTAR", Fraction(40, 100), _VC,
                            r"SAFE_TO_NOTAR_MIN_NOTARIZE_ONLY: Fraction = Fraction::from_percentage\((\d+)\);",
                            tinh=lambda m: Fraction(so(m.group(1)), 100))
_DNS = tim(_VC, r"SAFE_TO_NOTAR_MIN_NOTARIZE_FOR_NOTARIZE_OR_SKIP: Fraction =")[1]
NGUONG_AN_TOAN_NOTAR_KEM_SKIP = hang("NGUONG_AN_TOAN_NOTAR_KEM_SKIP", Fraction(20, 100), _VC,
                                     r"Fraction::from_percentage\((\d+)\);", tu_dong=_DNS,
                                     tinh=lambda m: Fraction(so(m.group(1)), 100))
NGUONG_NOTAR_VA_SKIP = hang("NGUONG_NOTAR_VA_SKIP", Fraction(60, 100), _VC,
                            r"SAFE_TO_NOTAR_MIN_NOTARIZE_AND_SKIP: Fraction = Fraction::from_percentage\((\d+)\);",
                            tinh=lambda m: Fraction(so(m.group(1)), 100))
NGUONG_AN_TOAN_SKIP = hang("NGUONG_AN_TOAN_SKIP", Fraction(40, 100), _VC,
                           r"SAFE_TO_SKIP_THRESHOLD: Fraction = Fraction::from_percentage\((\d+)\);",
                           tinh=lambda m: Fraction(so(m.group(1)), 100))
DELTA_MS = hang("DELTA_MS", 250, _VC, r"pub const DELTA: Duration = Duration::from_millis\((\d+)\);")
DELTA_TIMEOUT_MS = hang("DELTA_TIMEOUT_MS", 400, _VC,
                        r"pub\(crate\) const DELTA_TIMEOUT: Duration = Duration::from_millis\((\d+)\);")
DELTA_STANDSTILL_MS = hang("DELTA_STANDSTILL_MS", 10_000, _VC,
                           r"pub\(crate\) const DELTA_STANDSTILL: Duration = Duration::from_millis\(([\d_]+)\);")

SLOT_MOI_EPOCH = 432_000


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


CONG = ["alpenglow", "validator_admission_ticket", "reduce_slot_time_to_350ms", "reduce_slot_time_to_300ms",
        "reduce_slot_time_to_250ms", "reduce_slot_time_to_200ms", "timely_vote_credits", "deprecate_legacy_vote_ixs",
        "update_hashes_per_tick", "update_hashes_per_tick2", "update_hashes_per_tick3", "update_hashes_per_tick4",
        "update_hashes_per_tick5", "update_hashes_per_tick6", "alpenglow_fast_leader_handover"]


def noi_doc_cong(ten):
    """Liệt kê tệp .rs của Agave (ngoài feature-set) còn đọc cổng, dạng `ten::id()`/`ten::ID` hoặc trường `.ten`."""
    dem = []
    for goc, _thu_muc, tep in os.walk(KHO["agave"]):
        if "/target" in goc or "/.git" in goc or goc.endswith("feature-set/src"):
            continue
        for t in tep:
            if t.endswith(".rs"):
                d = os.path.join(goc, t)
                if re.search(r"\b" + ten + r"::(id\(\)|ID\b)|\.\s*" + ten + r"\b(?!\()",
                             open(d, encoding="utf8", errors="replace").read()):
                    dem.append(os.path.relpath(d, KHO["agave"]))
    return sorted(dem)


def slot_alpenglow():
    """(slot kích hoạt cổng alpenglow, epoch) trên mạng chính theo cong-tinh-nang.txt."""
    cong, _ = cong_mainnet()
    return cong["alpenglow"]


def _viet(gt):
    if isinstance(gt, Fraction):
        return f"{gt.numerator}/{gt.denominator}"
    if isinstance(gt, float):
        return repr(gt)
    if isinstance(gt, bytes):
        return repr(gt)
    if isinstance(gt, int):
        return "u64::MAX" if gt == 2**64 - 1 else cham(gt)
    return str(gt)


if __name__ == "__main__":
    print("# Hang so chuong 8 doc lai tu ma nguon (Agave v4.5.0; solana-clock 4.0.0, solana-vote-interface 7.3.0)")
    for ten in _THU_TU:
        print(f"{ten:30} = {_viet(_GIA_TRI[ten]):>46}   {_NGUON[ten]}")

    print("\n# PoH: so bam moi tick va moi slot")
    for ms in (400, 350, 300, 250, 200):
        moi_slot = BAM_MOI_TICK[ms] * SO_TICK_MOI_SLOT
        chinh_xac = Fraction(SO_BAM_MOI_GIAY * ms, 1000 * SO_TICK_MOI_SLOT)
        ghi = "bang dung" if chinh_xac == BAM_MOI_TICK[ms] else f"lam tron xuong tu {float(chinh_xac)}"
        print(f"slot {ms} ms: {cham(BAM_MOI_TICK[ms]):>6} bam/tick x {SO_TICK_MOI_SLOT} tick = {cham(moi_slot):>9} bam/slot;"
              f" 10^7 x {ms}/1000 / 64 = {float(chinh_xac):9.2f} ({ghi}); toc do = {moi_slot * 1000 / ms:,.0f} bam/giay"
              .replace(",", "."))
    print(f"thoi gian mot tick: 400 ms / 64 = {400 / 64} ms; 200 ms / 64 = {200 / 64} ms")
    print(f"lo bam giua hai lan kiem kenh ghi: {LO_BAM_MICRO_GIAY} micro giay x 10^7 / 10^6 = "
          f"{LO_BAM_MICRO_GIAY * SO_BAM_MOI_GIAY // 1_000_000} bam   {_NGUON['LO_BAM_MICRO_GIAY']}")
    print(f"dich moi tick sau khi bu {BU_SLOT_NS // 1_000_000} ms moi slot: slot 400 ms -> "
          f"{(NS_MOI_SLOT_400 - BU_SLOT_NS) / SO_TICK_MOI_SLOT / 1e6} ms; slot 200 ms -> "
          f"{(NS_MOI_SLOT_200 - BU_SLOT_NS) / SO_TICK_MOI_SLOT / 1e6} ms")

    print("\n# Thap phieu: thoi gian toi goc")
    so_phieu = THAP_TOI_DA + 1
    print(f"goc khi thap du {THAP_TOI_DA} phieu va co phieu thu {so_phieu}: {so_phieu} slot lien tiep")
    for ms in (400, 200):
        print(f"  {so_phieu} x {ms} ms = {so_phieu * ms / 1000} giay; {THAP_TOI_DA} x {ms} ms = {THAP_TOI_DA * ms / 1000} giay")
    print(f"khoa cua phieu day khi conf = {THAP_TOI_DA}: {KHOA_BAN_DAU}^{THAP_TOI_DA} = {cham(KHOA_BAN_DAU ** THAP_TOI_DA)} slot"
          f" = {KHOA_BAN_DAU ** THAP_TOI_DA * 0.4 / 86400 / 365.25:.1f} nam o slot 400 ms,"
          f" {KHOA_BAN_DAU ** THAP_TOI_DA * 0.2 / 86400 / 365.25:.1f} nam o slot 200 ms")
    print(f"khoa cua phieu o do sau {DO_SAU_NGUONG} (dem tu 0 o dinh), thap lien tuc: conf = {DO_SAU_NGUONG + 1}, "
          f"2^{DO_SAU_NGUONG + 1} = {2 ** (DO_SAU_NGUONG + 1)} slot = {2 ** (DO_SAU_NGUONG + 1) * 0.4} giay (400 ms), "
          f"{2 ** (DO_SAU_NGUONG + 1) * 0.2} giay (200 ms)")

    print("\n# Nguong")
    print(f"VOTE_THRESHOLD_SIZE = 2/3 = {NGUONG_BO_PHIEU!r} (f64, so sanh >)   agave:core/src/consensus.rs:"
          f"{tim(_CS, r'\) \|\| lockout > threshold_size')[1]}")
    print(f"SWITCH_FORK_THRESHOLD = {NGUONG_DOI_NHANH!r} (f64, so sanh >)   agave:core/src/consensus.rs:"
          f"{tim(_CS, r'> SWITCH_FORK_THRESHOLD \{')[1]}")
    print(f"DUPLICATE_THRESHOLD = 1.0 - 0.38 - 0.1 = {NGUONG_TRUNG!r} (f64)")
    print(f"xac nhan lac quan: nguong [DUPLICATE_THRESHOLD, VOTE_THRESHOLD_SIZE]   agave:core/src/cluster_info_vote_listener.rs:"
          f"{tim('agave:core/src/cluster_info_vote_listener.rs', r'const THRESHOLDS_TO_CHECK: \[f64; 2\] = \[DUPLICATE_THRESHOLD, VOTE_THRESHOLD_SIZE\];')[1]}"
          f"; dieu kien old_stake <= floor(total x nguong) < new_stake   agave:core/src/consensus/vote_stake_tracker.rs:"
          f"{tim('agave:core/src/consensus/vote_stake_tracker.rs', r'old_stake <= threshold_stake && threshold_stake < new_stake')[1]}")
    print(f"super-OC va chung chi Genesis: Fraction(stake, total) >= 82/100 (so nguyen)   agave:core/src/consensus.rs:"
          f"{tim(_CS, r'>= GENESIS_VOTE_THRESHOLD;')[1]}")
    print(f"chung chi Alpenglow: chua du khi observed_fraction < threshold (tuc du khi >=)   agave:votor/src/aggregate_accumulator.rs:"
          f"{tim('agave:votor/src/aggregate_accumulator.rs', r'if observed_fraction < cert_type.threshold\(\) \{')[1]}")
    print(f"SWITCH_FORK_THRESHOLD - (1 - GENESIS_VOTE_THRESHOLD) = 38% - 18% = "
          f"{Fraction(38, 100) - (1 - NGUONG_GENESIS)} = MIGRATION_MALICIOUS_THRESHOLD ({NGUONG_GIAN_DOI})")

    print("\n# Chuyen doi tren mang chinh")
    cong, nguon_cong = cong_mainnet()
    x, ep = cong["alpenglow"]
    s = x + KHOANG_CHUYEN_DOI
    print(f"trang thai cong: phan-tich/cong-tinh-nang.txt ({nguon_cong})")
    print(f"slot kich hoat cong alpenglow X = {cham(x)} (epoch {ep}; slot dau epoch {ep} = {cham(ep * SLOT_MOI_EPOCH)})")
    print(f"migration_slot S = X + {cham(KHOANG_CHUYEN_DOI)} = {cham(s)} (epoch {s // SLOT_MOI_EPOCH})")
    x200, ep200 = cong["reduce_slot_time_to_200ms"]
    print(f"slot 200 ms: cong bat o slot {cham(x200)} (epoch {ep200}), hieu luc tu slot dau epoch {ep200 + 1} = "
          f"{cham((ep200 + 1) * SLOT_MOI_EPOCH)}; X thuoc epoch {ep} nen khi chuyen doi slot dai 200 ms")
    print(f"{cham(KHOANG_CHUYEN_DOI)} slot x 0,2 giay = {KHOANG_CHUYEN_DOI * 0.2:.0f} giay = {KHOANG_CHUYEN_DOI * 0.2 / 60:.2f} phut"
          f" (x 0,4 giay = {KHOANG_CHUYEN_DOI * 0.4:.0f} giay = {KHOANG_CHUYEN_DOI * 0.4 / 60:.2f} phut)")
    print(f"chu ky phieu Genesis {CHU_KY_PHIEU_GENESIS_MS} ms = {CHU_KY_PHIEU_GENESIS_MS // 200} slot 200 ms")
    print(f"epoch Alpenglow day du dau tien: {s // SLOT_MOI_EPOCH + 1} (slot dau {cham((s // SLOT_MOI_EPOCH + 1) * SLOT_MOI_EPOCH)})")

    print("\n# Cong tinh nang lien quan")
    print("cot: ten cong | slot bat (epoch) | so tep .rs ngoai feature-set con doc cong")
    for ten in CONG:
        if ten not in cong:
            raise SystemExit(f"khong thay cong {ten} trong cong-tinh-nang.txt")
        tt = cong[ten]
        tep = noi_doc_cong(ten)
        if tt is None:
            print(f"  {ten:34} chua bat                    {len(tep)} tep")
        else:
            slot, epoch = tt
            if slot // SLOT_MOI_EPOCH != epoch:
                raise SystemExit(f"epoch cua {ten} khong khop")
            print(f"  {ten:34} {cham(slot):>13} (epoch {epoch:4})  {len(tep)} tep" + (f": {', '.join(tep[:3])}" if tep else ""))
