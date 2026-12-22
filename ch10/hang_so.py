"""Hằng số của chương 10 (cổ phần, phần thưởng và kinh tế), mỗi hằng số kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: Agave v4.5.0 (code-solana/agave), kho stake ở commit b24552c6 (code-solana/stake) và code-solana/solana-sdk
(từng crate đã đặt về thẻ mà Agave ghim, xem code/solana-sdk-the.tsv). Lưu ý về kho stake: Agave ghim crate
solana-stake-interface 5.1.1; thư mục stake/interface ở commit b24552c6 mới hơn thẻ interface@v5.1.1 (thêm thuộc tính
stable-abi và kiểm thử, số dòng của state.rs lệch 3 đến 8 dòng), còn tệp warmup_cooldown_allowance.rs và
program/src/lib.rs giống nhau từng byte giữa thẻ program@v5.1.0 và commit này.

Giá trị viết sẵn trong tệp này; hàm hang mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại giá trị từ
dòng đó và dừng chương trình nếu lệch. Các chương trình khác của chương nhập hằng số từ đây.

Hai nhóm số không nằm trong mã mà lấy từ mạng chính (tệp phan-tich/cong-tinh-nang.txt của sách, slot 484.308.550,
22/12/2026) được ghi ở cuối tệp với tên bắt đầu bằng MC_ (mạng chính): slot kích hoạt các cổng tính năng."""
import os
import re
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
KHO = {"agave": os.path.join(GOC, "code-solana", "agave"), "sdk": os.path.join(GOC, "code-solana", "solana-sdk"),
       "stake": os.path.join(GOC, "code-solana", "stake")}


def so(s):
    return int(s.replace("_", "").strip())


def duong_dan(tep):
    """'agave:runtime/src/bank.rs' -> đường dẫn thật. Tiền tố: agave:, sdk:, stake:."""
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


def _tp(m):
    """Số thập phân viết trong mã Rust -> Fraction chính xác ('157_784_629.968' -> 157784629968/1000)."""
    return Fraction(m.group(1).replace("_", ""))


def _co(m):
    return 1


_WC = "stake:interface/src/warmup_cooldown_allowance.rs"
_SP = "stake:program/src/lib.rs"
_ST = "stake:interface/src/state.rs"
_SI = "stake:interface/src/lib.rs"
_PR = "stake:program/src/processor.rs"
_BK = "agave:runtime/src/bank.rs"
_SL = "agave:runtime/src/slot_params.rs"
_IN = "sdk:inflation/src/lib.rs"
_PM = "agave:runtime/src/bank/partitioned_epoch_rewards/mod.rs"
_IR = "agave:runtime/src/inflation_rewards/mod.rs"
_VR = "agave:runtime/src/block_component_processor/vote_reward.rs"
_LS = "agave:leader-schedule/src/lib.rs"
_FS = "agave:feature-set/src/lib.rs"
_SH = "sdk:stake-history/src/lib.rs"
_VI = "sdk:vote-interface/src/state/mod.rs"
_V4 = "sdk:vote-interface/src/state/vote_state_v4.rs"
_RE = "sdk:rent/src/lib.rs"

# --- Chương trình stake (kho stake) ---
BPS = hang("BASIS_POINTS_PER_UNIT", 10_000, _WC, r"pub const BASIS_POINTS_PER_UNIT: u64 = ([\d_]+);")
TOC_DO_CU_BPS = hang("ORIGINAL_WARMUP_COOLDOWN_RATE_BPS", 2_500, _WC,
                     r"pub const ORIGINAL_WARMUP_COOLDOWN_RATE_BPS: u64 = ([\d_]+);")
TOC_DO_BPS = hang("TOWER_WARMUP_COOLDOWN_RATE_BPS", 900, _WC,
                  r"pub const TOWER_WARMUP_COOLDOWN_RATE_BPS: u64 = ([\d_]+);")
MOC_9_PHAN_TRAM_BPF = hang("PERPETUAL_NEW_WARMUP_COOLDOWN_RATE_EPOCH", 0, _SP,
                           r"const PERPETUAL_NEW_WARMUP_COOLDOWN_RATE_EPOCH: Option<u64> = Some\((\d+)\);")
TIEN_GIU_CHO_GIA = hang("PSEUDO_RENT_EXEMPT_RESERVE", 2_282_880, _SP,
                        r"const PSEUDO_RENT_EXEMPT_RESERVE: u64 = ([\d_]+);")
UY_QUYEN_TOI_THIEU_SOL = hang("MINIMUM_DELEGATION_SOL", 1, _SP, r"const MINIMUM_DELEGATION_SOL: u64 = (\d+);")
LAMPORT_MOI_SOL = 1_000_000_000
UY_QUYEN_TOI_THIEU = UY_QUYEN_TOI_THIEU_SOL * LAMPORT_MOI_SOL
_DSO = tim(_ST, r"pub const fn size_of\(\) -> usize \{", tu_dong=tim(_ST, r"^impl StakeStateV2 \{")[1])[1]
KICH_THUOC_STAKE = hang("StakeStateV2::size_of", 200, _ST, r"^\s+(\d+) // see test_size_of", tu_dong=_DSO)
SO_EPOCH_VANG_DE_NGUNG_HO = hang("MINIMUM_DELINQUENT_EPOCHS_FOR_DEACTIVATION", 5, _SI,
                                 r"pub const MINIMUM_DELINQUENT_EPOCHS_FOR_DEACTIVATION: usize = (\d+);")
hang("CHAN_LENH_KHI_CHIA_THUONG", 1, _PR, r"(return Err\(StakeError::EpochRewardsActive\.into\(\)\);)", tinh=_co)

# --- Lịch sử cổ phần và tài khoản vote (solana-sdk) ---
SO_MUC_LICH_SU = hang("StakeHistory::MAX_ENTRIES", 512, _SH, r"pub const MAX_ENTRIES: usize = (\d+);")
KICH_THUOC_MUC_LICH_SU = hang("EPOCH_AND_ENTRY_SERIALIZED_SIZE", 32, _SH,
                              r"const EPOCH_AND_ENTRY_SERIALIZED_SIZE: usize = (\d+);")
KICH_THUOC_LICH_SU = hang("StakeHistory::SIZE", 16_392, _SH, r"const _: \(\) = assert!\(SIZE == ([\d_]+)\);")
assert KICH_THUOC_LICH_SU == 8 + SO_MUC_LICH_SU * KICH_THUOC_MUC_LICH_SU
_DV4 = tim(_V4, r"pub const fn size_of\(\) -> usize \{")[1]
KICH_THUOC_VOTE = hang("VoteStateV4::size_of", 3762, _V4, r"^\s+(\d+) // Same size as V3", tu_dong=_DV4)
SO_MUC_EPOCH_CREDITS = hang("MAX_EPOCH_CREDITS_HISTORY", 64, _VI, r"pub const MAX_EPOCH_CREDITS_HISTORY: usize = (\d+);")
KICH_THUOC_KHOA_BLS = hang("BLS_PUBLIC_KEY_COMPRESSED_SIZE", 48, _VI,
                           r"pub const BLS_PUBLIC_KEY_COMPRESSED_SIZE: usize = (\d+);")

# --- Tiền giữ chỗ (rent) ---
PHU_PHI_LUU_TRU = hang("ACCOUNT_STORAGE_OVERHEAD", 128, _RE, r"pub const ACCOUNT_STORAGE_OVERHEAD: u64 = (\d+);")
_D2575 = tim(_FS, r"pub mod set_lamports_per_byte_to_2575 \{")[1]
LAMPORT_MOI_BYTE = hang("set_lamports_per_byte_to_2575::LAMPORTS_PER_BYTE", 2575, _FS,
                        r"pub const LAMPORTS_PER_BYTE: u64 = (\d+);", tu_dong=_D2575)


def tien_giu_cho(so_byte, lamport_moi_byte=LAMPORT_MOI_BYTE):
    """Rent::minimum_balance với ngưỡng miễn 1.0 (sdk:rent/src/lib.rs:156-157): (128 + số byte) x giá mỗi byte."""
    return (PHU_PHI_LUU_TRU + so_byte) * lamport_moi_byte


# --- Lạm phát ---
LP_BAN_DAU = hang("DEFAULT_INITIAL", Fraction(8, 100), _IN, r"const DEFAULT_INITIAL: f64 = ([\d.]+);", tinh=_tp)
LP_CUOI = hang("DEFAULT_TERMINAL", Fraction(15, 1000), _IN, r"const DEFAULT_TERMINAL: f64 = ([\d.]+);", tinh=_tp)
LP_TAPER = hang("DEFAULT_TAPER", Fraction(15, 100), _IN, r"const DEFAULT_TAPER: f64 = ([\d.]+);", tinh=_tp)
LP_QUY = hang("DEFAULT_FOUNDATION", Fraction(5, 100), _IN, r"const DEFAULT_FOUNDATION: f64 = ([\d.]+);", tinh=_tp)
LP_QUY_SO_NAM = hang("DEFAULT_FOUNDATION_TERM", Fraction(7), _IN, r"const DEFAULT_FOUNDATION_TERM: f64 = ([\d.]+);",
                     tinh=_tp)
_DFU = tim(_IN, r"pub fn full\(\) -> Self \{")[1]
LP_QUY_MANG_CHINH = hang("Inflation::full.foundation", Fraction(0), _IN, r"foundation: ([\d.]+),", tinh=_tp, tu_dong=_DFU)
LP_TAPER_0550 = hang("double_disinflation_rate::TAPER", Fraction(30, 100), _FS, r"pub const TAPER: f64 = ([\d.]+);",
                     tinh=_tp)
LP_BAN_DAU_NGUYEN = hang("INITIAL_RATE", 80_000_000_000_000, _BK, r"^const INITIAL_RATE: u64 = ([\d_]+);")
LP_CUOI_NGUYEN = hang("TERMINAL_RATE", 15_000_000_000_000, _BK, r"^const TERMINAL_RATE: u64 = ([\d_]+);")
hang("SECONDS_PER_YEAR_365_25", Fraction(36525, 100), _BK,
     r"pub const SECONDS_PER_YEAR: f64 = ([\d.]+) \* 24\.0 \* 60\.0 \* 60\.0;", tinh=_tp)

# --- Tham số theo độ dài slot (runtime/src/slot_params.rs) ---
THAM_SO_SLOT = {}       # ms -> dict(ns, slot_nam, ghi_moi_khoi, vat)
for _ms, _ten, _spy, _ghi, _vat in (
        (400, "LEGACY_SLOT_PARAMS", "78892314.984", 4096, 1_600_000_000),
        (350, "SLOT_PARAMS_350MS", "90162645.696", 3584, 1_400_000_000),
        (300, "SLOT_PARAMS_300MS", "105189753.312", 3072, 1_200_000_000),
        (250, "SLOT_PARAMS_250MS", "126227703.974", 2560, 1_000_000_000),
        (200, "SLOT_PARAMS_200MS", "157784629.968", 2048, 800_000_000)):
    _d = tim(_SL, rf"pub\(crate\) const {_ten}: SlotParams = SlotParams \{{")[1]
    THAM_SO_SLOT[_ms] = dict(
        ns=hang(f"ns_per_slot_{_ms}", _ms * 1_000_000, _SL, r"ns_per_slot: ([\d_]+),", tu_dong=_d),
        slot_nam=hang(f"slots_per_year_{_ms}", Fraction(_spy), _SL, r"slots_per_year: ([\d_.]+),", tinh=_tp,
                      tu_dong=_d),
        ghi_moi_khoi=hang(f"stores_per_block_{_ms}", _ghi, _SL,
                          r"partitioned_epoch_rewards_stake_account_stores_per_block: ([\d_]+),", tu_dong=_d),
        vat=hang(f"vat_to_burn_per_epoch_{_ms}", _vat, _SL, r"vat_to_burn_per_epoch: ([\d_]+),", tu_dong=_d))
SLOT_MOI_NAM = THAM_SO_SLOT[200]["slot_nam"]            # 157.784.629,968
VAT = THAM_SO_SLOT[200]["vat"]                          # 800.000.000 lamport = 0,8 SOL
GHI_MOI_KHOI = THAM_SO_SLOT[200]["ghi_moi_khoi"]        # 2.048

# --- Giới hạn của ranh giới epoch ---
SO_VOTE_TOI_DA = hang("MAX_ALPENGLOW_VOTE_ACCOUNTS", 2000, _BK, r"pub const MAX_ALPENGLOW_VOTE_ACCOUNTS: usize = (\d+);")
SO_EPOCH_STAKES_GIU = hang("MAX_LEADER_SCHEDULE_STAKES", 5, _BK, r"pub const MAX_LEADER_SCHEDULE_STAKES: Epoch = (\d+);")
SO_KHOI_TINH_THUONG = hang("REWARD_CALCULATION_NUM_BLOCKS", 1, _PM, r"const REWARD_CALCULATION_NUM_BLOCKS: u64 = (\d+);")
HE_SO_TRAN_KHOI_CHIA = hang("MAX_FACTOR_OF_REWARD_BLOCKS_IN_EPOCH", 10, _PM,
                            r"const MAX_FACTOR_OF_REWARD_BLOCKS_IN_EPOCH: u64 = (\d+);")
SO_UY_QUYEN_TRO_GO = hang("MAX_INERT_STAKES_REMOVED_PER_EPOCH", 10_000, "agave:runtime/src/stakes.rs",
                          r"const MAX_INERT_STAKES_REMOVED_PER_EPOCH: usize = ([\d_]+);")
HOA_HONG_TOI_DA_BPS = hang("MAX_BPS", 10_000, _IR, r"pub\(crate\) const MAX_BPS: u16 = ([\d_]+);")

# --- Thưởng mỗi slot ---
SO_SLOT_CHO_THUONG = hang("NUM_SLOTS_FOR_REWARD", 8, "agave:votor-messages/src/reward_certificate.rs",
                          r"pub const NUM_SLOTS_FOR_REWARD: u64 = (\d+);")
hang("AG_MIGRATION_EPOCH_CREDIT_BA_MAX", 1, "agave:votor-messages/src/migration.rs",
     r"(pub const AG_MIGRATION_EPOCH_CREDIT: \(Epoch, u64, u64\) = \(Epoch::MAX, u64::MAX, u64::MAX\);)", tinh=_co)
MOC_CHUYEN_DOI = (2**64 - 1, 2**64 - 1, 2**64 - 1)
hang("THUONG_CHIA_DOI", 2, _VR, r"let validator_reward_lamports = reward_lamports / (\d+);")

# --- Lịch lãnh đạo, epoch ---
SO_SLOT_MOI_CUA_SO = hang("NUM_CONSECUTIVE_LEADER_SLOTS", 4, _LS,
                          r"NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\((\d+)\)")
SLOT_MOI_EPOCH = hang("DEFAULT_SLOTS_PER_EPOCH", 432_000, "sdk:clock/src/lib.rs",
                      r"pub const DEFAULT_SLOTS_PER_EPOCH: u64 = ([\d_]+);")
hang("DEFAULT_LEADER_SCHEDULE_SLOT_OFFSET_BANG_EPOCH", 1, "sdk:epoch-schedule/src/lib.rs",
     r"(pub const DEFAULT_LEADER_SCHEDULE_SLOT_OFFSET: u64 = DEFAULT_SLOTS_PER_EPOCH;)", tinh=_co)
SO_LICH_TRONG_BO_DEM = hang("MAX_SCHEDULES", 10, "agave:ledger/src/leader_schedule_cache.rs",
                            r"const MAX_SCHEDULES: usize = (\d+);")

# --- Phí giao dịch ---
TI_LE_DOT_PHI = hang("DEFAULT_BURN_PERCENT", 50, "sdk:fee-calculator/src/lib.rs",
                     r"pub const DEFAULT_BURN_PERCENT: u8 = (\d+);")

# --- Địa chỉ ---
CONG_ALPENGLOW = hang("alpenglow::ID", "A1pengvuM6JEcyNuTnMqepBKhwHE3N6PmUrdATGawhJS", _FS,
                      r'solana_pubkey::declare_id!\("(A1peng\w+)"\);', tinh=lambda m: m.group(1),
                      tu_dong=tim(_FS, r"^pub mod alpenglow \{")[1])
hang("HAT_PDA_vote_reward_account", "vote_reward_account",
     "agave:runtime/src/block_component_processor/vote_reward/epoch_inflation_account_state.rs",
     r'&\[b"(\w+)"\],', tinh=lambda m: m.group(1))
hang("HAT_PDA_reward_epoch_delegated_stakes", "reward_epoch_delegated_stakes",
     "agave:runtime/src/alpenglow_epoch_type.rs", r'&\[b"(\w+)"\],', tinh=lambda m: m.group(1))
HAT_PDA_THUONG = b"vote_reward_account"
HAT_PDA_CO_PHAN = b"reward_epoch_delegated_stakes"

# --- Số của mạng chính (không đọc từ mã): slot kích hoạt cổng, theo phan-tich/cong-tinh-nang.txt ---
MC_SLOT_FULL_INFLATION = 64_800_004          # full_inflation::mainnet::certusone::enable, epoch 150
MC_SLOT_GIAM_SLOT = {350: 440_208_000, 300: 441_936_000, 250: 447_552_000, 200: 454_464_000}   # reduce_slot_time_to_*
MC_SLOT_ALPENGLOW = 459_648_000              # cổng alpenglow, epoch 1064
MC_SLOT_GENESIS_ALPENGLOW = 459_652_999      # slot G của chương 8 (khối TowerBFT cuối cùng)
MC_EPOCH_CHUYEN_DOI = MC_SLOT_GENESIS_ALPENGLOW // SLOT_MOI_EPOCH     # 1064


def cac_moc_slot():
    """Danh sách (slot hiệu lực, mili giây mỗi slot) theo SlotParamsArchive::new: cổng bật ở epoch E có hiệu lực từ
    slot đầu của epoch E + 1 (agave:runtime/src/slot_params.rs, hàm feature_effective_slot)."""
    moc = [(0, 400)]
    for ms in (350, 300, 250, 200):
        moc.append(((MC_SLOT_GIAM_SLOT[ms] // SLOT_MOI_EPOCH + 1) * SLOT_MOI_EPOCH, ms))
    return moc


def slot_bat_dau_lam_phat():
    """Bank::inflation_start_slot_aligned_to_rewards: slot đầu của epoch liền trước epoch kích hoạt cổng."""
    return (MC_SLOT_FULL_INFLATION // SLOT_MOI_EPOCH - 1) * SLOT_MOI_EPOCH


def nam_lam_phat(epoch):
    """Bank::slot_in_year_for_inflation ở slot đầu của epoch: cộng từng đoạn (số slot / slots_per_year của đoạn),
    bằng f64 và theo đúng thứ tự phép tính của Bank::slot_range_duration_in_years."""
    dau, cuoi = slot_bat_dau_lam_phat(), epoch * SLOT_MOI_EPOCH
    if dau >= cuoi:
        return 0.0
    con_tro, ms, tong = dau, 400, 0.0
    for slot_hl, ms_moi in cac_moc_slot():
        if slot_hl <= dau:
            ms = ms_moi
            continue
        if slot_hl >= cuoi:
            break
        tong += float(slot_hl - con_tro) / float(THAM_SO_SLOT[ms]["slot_nam"])
        con_tro, ms = slot_hl, ms_moi
    return tong + float(cuoi - con_tro) / float(THAM_SO_SLOT[ms]["slot_nam"])


def ti_le_lam_phat(t, taper=float(LP_TAPER)):
    """Inflation::total với tham số của Inflation::full (sdk:inflation/src/lib.rs): max(0,08 x (1 - taper)^t, 0,015)."""
    giam = float(LP_BAN_DAU) * (1.0 - taper) ** t
    return giam if giam > float(LP_CUOI) else float(LP_CUOI)


def ngan_sach_epoch(cung, epoch):
    """Bank::calculate_epoch_inflation_rewards, nhánh f64 đang chạy: (rate x cung x d) cắt về u64."""
    ms = [m for s, m in cac_moc_slot() if s <= epoch * SLOT_MOI_EPOCH][-1]
    d = float(SLOT_MOI_EPOCH) / float(THAM_SO_SLOT[ms]["slot_nam"])
    return int(ti_le_lam_phat(nam_lam_phat(epoch)) * float(cung) * d)


def thuong_slot(ngan_sach, co_phan, tong_co_phan, so_slot=None):
    """calculate_reward (agave:runtime/src/block_component_processor/vote_reward.rs): trả (người bỏ phiếu, lãnh đạo)."""
    so_slot = SLOT_MOI_EPOCH if so_slot is None else so_slot
    thuong = ngan_sach * co_phan // (so_slot * tong_co_phan)
    nguoi_bo_phieu = thuong // 2
    return nguoi_bo_phieu, thuong - nguoi_bo_phieu


def chia_hoa_hong(thuong, bps):
    """commission_split_preserve_lamports (agave:runtime/src/inflation_rewards/mod.rs): trả (voter, staker)."""
    bps = min(bps, HOA_HONG_TOI_DA_BPS)
    if bps == 0:
        return 0, thuong
    if bps == HOA_HONG_TOI_DA_BPS:
        return thuong, 0
    staker = thuong * (HOA_HONG_TOI_DA_BPS - bps) // HOA_HONG_TOI_DA_BPS
    return thuong - staker, staker


def chia_hoa_hong_tower(thuong, bps):
    """commission_split (bản TowerBFT): hai phía tính độc lập, phần dư bị mất. Trả (voter, staker)."""
    bps = min(bps, HOA_HONG_TOI_DA_BPS)
    if bps == 0:
        return 0, thuong
    if bps == HOA_HONG_TOI_DA_BPS:
        return thuong, 0
    return thuong * bps // HOA_HONG_TOI_DA_BPS, thuong * (HOA_HONG_TOI_DA_BPS - bps) // HOA_HONG_TOI_DA_BPS


def han_muc(a, c, e, bps=TOC_DO_BPS):
    """calculate_stake_change_allowance (stake:interface/src/warmup_cooldown_allowance.rs:55-93)."""
    if a == 0 or c == 0 or e == 0:
        return 0
    u128 = 2**128 - 1
    tu = min(min(a * e, u128) * bps, u128)
    mau = min(c * BPS, u128)
    return min(tu // mau, a)


def so_khoi_chia(n, ghi_moi_khoi=GHI_MOI_KHOI, slot_moi_epoch=SLOT_MOI_EPOCH):
    """get_reward_distribution_num_blocks (epoch thường): clamp(ceil(N / ghi mỗi khối), 1, max(slot/10, 1))."""
    return max(1, min(-(-n // ghi_moi_khoi), max(slot_moi_epoch // HE_SO_TRAN_KHOI_CHIA, 1)))


def in_bang():
    print("# Hang so cua chuong 10, doc lai tu ma nguon (Agave v4.5.0, kho stake b24552c6, solana-sdk theo the Agave ghim).")
    print("# Day la gia tri doc tu ma, khong phai so do. Moi dong: ten = gia tri   [tep:dong].")
    for ten in _THU_TU:
        gt = _GIA_TRI[ten]
        if isinstance(gt, Fraction):
            gt = f"{float(gt)!r} (= {gt.numerator}/{gt.denominator})" if gt.denominator != 1 else str(gt.numerator)
        elif isinstance(gt, int) and not isinstance(gt, bool):
            gt = cham(gt)
        print(f"{ten} = {gt}   [{_NGUON[ten]}]")
    print()
    print("# Gia tri suy ra")
    print(f"uy quyen toi thieu = {cham(UY_QUYEN_TOI_THIEU)} lamport")
    print(f"tien giu cho thuc cua tai khoan stake 200 byte o gia {cham(LAMPORT_MOI_BYTE)} lamport/byte = "
          f"{cham(tien_giu_cho(KICH_THUOC_STAKE))} lamport (gia tri ghi trong Meta la {cham(TIEN_GIU_CHO_GIA)})")
    print(f"tien giu cho cua tai khoan vote 3762 byte = {cham(tien_giu_cho(KICH_THUOC_VOTE))} lamport; "
          f"so du toi thieu de qua loc VAT = {cham(tien_giu_cho(KICH_THUOC_VOTE) + VAT)} lamport")
    print(f"do dai epoch tinh theo nam d = 432000 / {float(SLOT_MOI_NAM)!r} = {SLOT_MOI_EPOCH / float(SLOT_MOI_NAM)!r}")
    print(f"slots_per_year(200 ms) / slots_per_year(400 ms) = {SLOT_MOI_NAM / THAM_SO_SLOT[400]['slot_nam']}")
    print(f"so ngay moi nam ung voi slots_per_year: {float(SLOT_MOI_NAM) * 0.2 / 86400!r} (hang SECONDS_PER_YEAR dung 365,25)")
    print(f"tran so khoi chia thuong = {cham(SLOT_MOI_EPOCH // HE_SO_TRAN_KHOI_CHIA)}; VAT toi da moi epoch = "
          f"{SO_VOTE_TOI_DA} x {VAT / 1e9} = {SO_VOTE_TOI_DA * VAT / 1e9:.0f} SOL")
    print()
    print("# So cua mang chinh dung trong chuong (khong doc tu ma; nguon: phan-tich/cong-tinh-nang.txt, slot 484.308.550)")
    print(f"slot kich hoat full_inflation = {cham(MC_SLOT_FULL_INFLATION)} (epoch {MC_SLOT_FULL_INFLATION // SLOT_MOI_EPOCH}); "
          f"moc bat dau lam phat (slot dau epoch lien truoc) = {cham(slot_bat_dau_lam_phat())}")
    for slot_hl, ms in cac_moc_slot():
        print(f"slot {ms} ms co hieu luc tu slot {cham(slot_hl)} (epoch {slot_hl // SLOT_MOI_EPOCH})")
    print(f"cong alpenglow bat o slot {cham(MC_SLOT_ALPENGLOW)}; slot G = {cham(MC_SLOT_GENESIS_ALPENGLOW)}; "
          f"epoch chuyen doi = {MC_EPOCH_CHUYEN_DOI}")


if __name__ == "__main__":
    in_bang()
