"""Hằng số và bố cục của chương 12 (lập trình ứng dụng và token), mỗi giá trị kèm chỗ đọc lại trong mã (tệp:dòng).

Nguồn: code-solana/token (p-token ở pinocchio/, commit ba7df652), code-solana/token-2022 (bb1cb315),
code-solana/anchor (v1.2.2), code-solana/solana-sdk (từng crate ở thẻ mà Agave ghim), code-solana/agave (v4.5.0).
Giá trị viết sẵn trong tệp này; hàm hang mở tệp mã, tìm dòng khai báo bằng biểu thức chính quy, tính lại giá trị từ
dòng đó và dừng chương trình nếu lệch. Các hàm liet_ke và cau_truc đọc cả một enum hoặc struct và so với bảng viết
sẵn. Các chương trình khác của chương nhập hằng số từ đây.

Nhóm số không nằm trong mã mà lấy từ mạng chính (tệp phan-tich/cong-tinh-nang.txt của sách, slot 484.308.550,
22/12/2026) có tên bắt đầu bằng MC_ (mạng chính): slot kích hoạt các cổng tính năng. Nếu tệp đó có mặt, chương trình
đối chiếu từng dòng; nếu không, giữ giá trị viết sẵn và ghi rõ."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
_CS = os.path.join(GOC, "code-solana")
KHO = {"token": os.path.join(_CS, "token"), "t22": os.path.join(_CS, "token-2022"),
       "anchor": os.path.join(_CS, "anchor"), "sdk": os.path.join(_CS, "solana-sdk"),
       "agave": os.path.join(_CS, "agave")}


def so(s):
    s = s.replace("_", "").strip()
    return int(s, 16) if s.startswith("0x") else int(s)


def tich(s):
    kq = 1
    for thua_so in s.split("*"):
        kq *= so(thua_so)
    return kq


def duong_dan(tep):
    kho, ten = tep.split(":", 1)
    return os.path.join(KHO[kho], ten)


def cac_dong(tep):
    return open(duong_dan(tep), encoding="utf8").read().split("\n")


def tim(tep, mau, tu_dong=1):
    for so_dong, dong in enumerate(cac_dong(tep), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


_NGUON, _THU_TU, _GIA_TRI, _Y_NGHIA = {}, [], {}, {}


def _ghi(ten, gia_tri, nguon, y_nghia):
    _NGUON[ten] = nguon
    _THU_TU.append(ten)
    _GIA_TRI[ten] = gia_tri
    _Y_NGHIA[ten] = y_nghia


def hang(ten, gia_tri, tep, mau, y_nghia, tinh=lambda m: tich(m.group(1)), tu_dong=1):
    m, so_dong = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {tep}:{so_dong} cho {doc_duoc!r}, tep hang_so.py ghi {gia_tri!r} ({ten})")
    _ghi(ten, gia_tri, f"{tep}:{so_dong}", y_nghia)
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


def _chuoi(m):
    return m.group(1)


def liet_ke(tep, ten_enum):
    """Đọc một enum Rust: trả về [(tên biến thể, giá trị, số dòng)], dòng mở và dòng đóng. Giá trị tăng dần từ 0, trừ khi
    biến thể ghi '= số'. Biến thể đứng sau #[cfg(test)] bị bỏ qua."""
    dong = cac_dong(tep)
    dau = next(i for i, d in enumerate(dong, 1) if re.match(rf"pub enum {ten_enum}\b", d))
    kq, gia_tri, bo_qua = [], 0, False
    for i in range(dau + 1, len(dong) + 1):
        d = dong[i - 1]
        if d.startswith("}"):
            return kq, dau, i
        if re.match(r"    #\[cfg\(test\)\]", d):
            bo_qua = True
            continue
        m = re.match(r"    ([A-Z]\w*)\s*(?:=\s*([\w: ()<-]+?))?\s*(,|\{|\(|$)", d)
        if m:
            if bo_qua:
                bo_qua = False
                continue
            if m.group(2):
                gia_tri = so(m.group(2))
            kq.append((m.group(1), gia_tri, i))
            gia_tri += 1
    raise SystemExit(f"enum {ten_enum} khong dong trong {tep}")


# Kích thước (byte) của các kiểu trường, mọi kiểu căn 1 byte trừ u64 và i32 của RuntimeAccount (căn tự nhiên, xem dưới).
_KT_KIEU = {
    "u8": 1, "u64": 8, "i32": 4, "Pubkey": 32, "Address": 32, "[u8; 4]": 4, "[u8; 8]": 8, "COption<Pubkey>": 36,
    "[Pubkey; MAX_SIGNERS as usize]": 11 * 32, "MaybeNull<Address>": 32, "MaybeNull<PodElGamalPubkey>": 32,
    "U64": 8, "U16": 2, "I16": 2, "I64": 8, "Bool": 1, "PodF64": 8, "PodElGamalCiphertext": 64, "PodAeCiphertext": 36,
    "PodElGamalPubkey": 32, "PodAccountState": 1, "TransferFee": 18, "AccountApproval": 1, "EncryptedBalance": 64,
    "DecryptableBalance": 36, "EncryptedWithheldAmount": 64, "UnixTimestamp": 8, "BasisPoints": 2,
}


def cau_truc(tep, ten_struct):
    """Đọc một struct Rust #[repr(C)] gồm các trường căn 1 byte: trả về [(tên trường, offset, kích thước, số dòng)],
    tổng kích thước, dòng mở và dòng đóng. Struct không có thân (`pub struct X;`) dài 0 byte."""
    dong = cac_dong(tep)
    dau = next(i for i, d in enumerate(dong, 1) if re.match(rf"pub(\(crate\))? struct {ten_struct}\b", d))
    if dong[dau - 1].rstrip().endswith(";"):
        return [], 0, dau, dau
    kq, off = [], 0
    for i in range(dau + 1, len(dong) + 1):
        d = dong[i - 1]
        if d.startswith("}"):
            return kq, off, dau, i
        m = re.match(r"    (?:pub(?:\(crate\))? )?(\w+): (.+?),\s*(?://.*)?$", d)
        if m:
            kieu = m.group(2).strip()
            if kieu not in _KT_KIEU:
                raise SystemExit(f"{tep}:{i}: chua biet kich thuoc kieu {kieu!r}")
            kq.append((m.group(1), off, _KT_KIEU[kieu], i))
            off += _KT_KIEU[kieu]
    raise SystemExit(f"struct {ten_struct} khong dong trong {tep}")


def _so_bo_cuc(ten, tep, ten_struct, mong_doi, tong):
    truong, kt, dau, cuoi = cau_truc(tep, ten_struct)
    doc = [(t, o, k) for t, o, k, _ in truong]
    if doc != mong_doi or kt != tong:
        raise SystemExit(f"LECH bo cuc {ten_struct} ({tep}:{dau}): doc duoc {doc} tong {kt}")
    _ghi(ten, tong, f"{tep}:{dau}-{cuoi}", f"byte cua {ten_struct}; " + ", ".join(
        f"{t}@{o}+{k}" for t, o, k in mong_doi))
    return {t: (o, k, d) for t, o, k, d in truong}


_PI = "token:pinocchio/interface/src/"
_PP = "token:pinocchio/program/src/"
_EP = _PP + "entrypoint.rs"
_SE = "sdk:program-entrypoint/src/lib.rs"
_TX = "t22:interface/src/extension/"

# --- Ba cấu trúc của chương trình Token (p-token; bố cục trùng SPL Token gốc) ---
COPTION_THE = hang("COption (the)", 4, _PI + "state/mod.rs", r"pub type COption<T> = \(\[u8; (\d+)\], T\);",
                   "byte cua the COption; chi byte dau co nghia (0 = None, 1 = Some), 3 byte dem")
BO_CUC_MINT = [("mint_authority", 0, 36), ("supply", 36, 8), ("decimals", 44, 1), ("is_initialized", 45, 1),
               ("freeze_authority", 46, 36)]
BO_CUC_ACCOUNT = [("mint", 0, 32), ("owner", 32, 32), ("amount", 64, 8), ("delegate", 72, 36), ("state", 108, 1),
                  ("is_native", 109, 4), ("native_amount", 113, 8), ("delegated_amount", 121, 8),
                  ("close_authority", 129, 36)]
BO_CUC_MULTISIG = [("m", 0, 1), ("n", 1, 1), ("is_initialized", 2, 1), ("signers", 3, 352)]
MINT_LEN, ACCOUNT_LEN, MULTISIG_LEN = 82, 165, 355
DONG_MINT = _so_bo_cuc("Mint::LEN", _PI + "state/mint.rs", "Mint", BO_CUC_MINT, MINT_LEN)
DONG_ACCOUNT = _so_bo_cuc("Account::LEN", _PI + "state/account.rs", "Account", BO_CUC_ACCOUNT, ACCOUNT_LEN)
DONG_MULTISIG = _so_bo_cuc("Multisig::LEN", _PI + "state/multisig.rs", "Multisig", BO_CUC_MULTISIG, MULTISIG_LEN)
hang("Mint::LEN (SPL goc)", 82, "token:interface/src/state.rs", r"const LEN: usize = (\d+);", "Pack::LEN cua Mint, ban SPL goc")
hang("Account::LEN (SPL goc)", 165, "token:interface/src/state.rs", r"const LEN: usize = (\d+);",
     "Pack::LEN cua Account, ban SPL goc", tu_dong=100)
hang("Multisig::LEN (SPL goc)", 355, "token:interface/src/state.rs", r"const LEN: usize = (\d+);",
     "Pack::LEN cua Multisig, ban SPL goc", tu_dong=200)
MIN_SIGNERS = hang("MIN_SIGNERS", 1, _PI + "state/multisig.rs", r"pub const MIN_SIGNERS: u8 = (\d+);", "so khoa toi thieu cua multisig")
MAX_SIGNERS = hang("MAX_SIGNERS", 11, _PI + "state/multisig.rs", r"pub const MAX_SIGNERS: u8 = (\d+);",
                   "so khoa toi da cua multisig; 3 + 11 x 32 = 355")
TRANG_THAI = {t: g for t, g, _ in liet_ke(_PI + "state/account_state.rs", "AccountState")[0]}
if TRANG_THAI != {"Uninitialized": 0, "Initialized": 1, "Frozen": 2}:
    raise SystemExit(f"LECH AccountState: {TRANG_THAI}")
_ghi("AccountState", "0/1/2", _PI + "state/account_state.rs:5-17", "Uninitialized / Initialized / Frozen (byte 108 cua Account)")

# --- Số lệnh của chương trình Token ---
_lenh, _d, _c = liet_ke(_PI + "instruction.rs", "TokenInstruction")
LENH = {t: g for t, g, _ in _lenh}
DONG_LENH = {t: d for t, _, d in _lenh}
LENH_MONG_DOI = {
    "InitializeMint": 0, "InitializeAccount": 1, "InitializeMultisig": 2, "Transfer": 3, "Approve": 4, "Revoke": 5,
    "SetAuthority": 6, "MintTo": 7, "Burn": 8, "CloseAccount": 9, "FreezeAccount": 10, "ThawAccount": 11,
    "TransferChecked": 12, "ApproveChecked": 13, "MintToChecked": 14, "BurnChecked": 15, "InitializeAccount2": 16,
    "SyncNative": 17, "InitializeAccount3": 18, "InitializeMultisig2": 19, "InitializeMint2": 20,
    "GetAccountDataSize": 21, "InitializeImmutableOwner": 22, "AmountToUiAmount": 23, "UiAmountToAmount": 24,
    "WithdrawExcessLamports": 38, "UnwrapLamports": 45, "Batch": 255,
}
if LENH != LENH_MONG_DOI:
    raise SystemExit(f"LECH TokenInstruction: {LENH}")
_ghi("TokenInstruction", "28 lenh: 0..24, 38, 45, 255", f"{_PI}instruction.rs:{_d}-{_c}",
     "so lenh (byte dau cua du lieu lenh); 38 WithdrawExcessLamports, 45 UnwrapLamports, 255 Batch")
QUYEN = {t: g for t, g, _ in liet_ke(_PI + "instruction.rs", "AuthorityType")[0]}
if QUYEN != {"MintTokens": 0, "FreezeAccount": 1, "AccountOwner": 2, "CloseAccount": 3}:
    raise SystemExit(f"LECH AuthorityType: {QUYEN}")
IX_HEADER_SIZE = hang("IX_HEADER_SIZE", 2, _PP + "processor/batch.rs", r"const IX_HEADER_SIZE: usize = (\d+);",
                      "byte dau moi lenh con cua Batch: so tai khoan (u8) + do dai du lieu (u8)")

# --- Mã lỗi của chương trình Token ---
_loi, _d, _c = liet_ke(_PI + "error.rs", "TokenError")
LOI_TOKEN = {t: g for t, g, _ in _loi}
DONG_LOI_TOKEN = {t: d for t, _, d in _loi}
LOI_TOKEN_MONG_DOI = [
    "NotRentExempt", "InsufficientFunds", "InvalidMint", "MintMismatch", "OwnerMismatch", "FixedSupply", "AlreadyInUse",
    "InvalidNumberOfProvidedSigners", "InvalidNumberOfRequiredSigners", "UninitializedState", "NativeNotSupported",
    "NonNativeHasBalance", "InvalidInstruction", "InvalidState", "Overflow", "AuthorityTypeNotSupported",
    "MintCannotFreeze", "AccountFrozen", "MintDecimalsMismatch", "NonNativeNotSupported"]
if [t for t, _, _ in _loi] != LOI_TOKEN_MONG_DOI or [g for _, g, _ in _loi] != list(range(20)):
    raise SystemExit(f"LECH TokenError: {LOI_TOKEN}")
for _ten, _gt in LOI_TOKEN.items():  # đối chiếu với bảng TryFrom<u32> trong cùng tệp
    tim(_PI + "error.rs", rf"^\s+{_gt} => Ok\(TokenError::{_ten}\),")
_ghi("TokenError", "20 ma: 0..19", f"{_PI}error.rs:{_d}-{_c}",
     "ProgramError::Custom(n); 1 InsufficientFunds, 3 MintMismatch, 4 OwnerMismatch, 11 NonNativeHasBalance, "
     "12 InvalidInstruction, 17 AccountFrozen, 18 MintDecimalsMismatch")

# Mã của ProgramError dựng sẵn: giá trị n trong to_builtin!(n); mã trả về qua r0 là n << 32.
_PE = "sdk:program-error/src/lib.rs"
LOI_CHUNG = {}
for _ten, _hang, _n in [
        ("InvalidArgument", "INVALID_ARGUMENT", 2), ("InvalidInstructionData", "INVALID_INSTRUCTION_DATA", 3),
        ("InvalidAccountData", "INVALID_ACCOUNT_DATA", 4), ("InsufficientFunds", "INSUFFICIENT_FUNDS", 6),
        ("IncorrectProgramId", "INCORRECT_PROGRAM_ID", 7), ("MissingRequiredSignature", "MISSING_REQUIRED_SIGNATURES", 8),
        ("AccountAlreadyInitialized", "ACCOUNT_ALREADY_INITIALIZED", 9), ("UninitializedAccount", "UNINITIALIZED_ACCOUNT", 10),
        ("NotEnoughAccountKeys", "NOT_ENOUGH_ACCOUNT_KEYS", 11), ("InvalidSeeds", "INVALID_SEEDS", 14),
        ("IllegalOwner", "ILLEGAL_OWNER", 18), ("InvalidAccountOwner", "INVALID_ACCOUNT_OWNER", 23)]:
    LOI_CHUNG[_ten] = hang(f"ProgramError::{_ten}", _n, _PE, rf"pub const {_hang}: u64 = to_builtin!\((\d+)\);",
                           "ma dung san; gia tri tra ve qua r0 la n << 32")


def ma_loi(ten):
    """Tên lỗi -> chuỗi in trong kết quả: 'TokenError::X (Custom 17)' hoặc 'ProgramError::Y (builtin 8)'."""
    if ten in LOI_TOKEN:
        return f"TokenError::{ten} (Custom {LOI_TOKEN[ten]})"
    return f"ProgramError::{ten} (dung san {LOI_CHUNG[ten]})"


# --- Vùng đầu vào (ABI v1) ---
NON_DUP_MARKER = hang("NON_DUP_MARKER", 255, _SE, r"pub const NON_DUP_MARKER: u8 = (u8::MAX);",
                      "byte dau cua mot tai khoan khong trung", tinh=lambda m: 255)
BPF_ALIGN = hang("BPF_ALIGN_OF_U128", 8, _SE, r"pub const BPF_ALIGN_OF_U128: usize = (\d+);", "moc can cua vung dau vao")
DU_TRU = hang("MAX_PERMITTED_DATA_INCREASE", 10_240, "sdk:account-info/src/lib.rs",
              r"pub const MAX_PERMITTED_DATA_INCREASE: usize = ([\d_ *]+);", "byte du tru sau du lieu moi tai khoan")
HEAP_LENGTH = hang("HEAP_LENGTH", 32 * 1024, _SE, r"pub const HEAP_LENGTH: usize = ([\d *]+);", "heap mac dinh")
hang("HEAP_START_ADDRESS", 0x3_0000_0000, _SE, r"pub const HEAP_START_ADDRESS: u64 = (0x[0-9a-f]+);", "dia chi ao dau heap")
hang("SUCCESS", 0, _SE, r"pub const SUCCESS: u64 = (\d+);", "gia tri tra ve khi thanh cong")
BO_CUC_DAU_TK = [("borrow_state", 0, 1), ("is_signer", 1, 1), ("is_writable", 2, 1), ("executable", 3, 1),
                 ("padding", 4, 4), ("address", 8, 32), ("owner", 40, 32), ("lamports", 72, 8), ("data_len", 80, 8)]
DAU_TK = 88
DONG_DAU_TK = _so_bo_cuc("RuntimeAccount", "sdk:account-view/src/lib.rs", "RuntimeAccount", BO_CUC_DAU_TK, DAU_TK)
# Hằng số đường nhanh trong entrypoint của p-token
DUONG_NHANH = {}
for _ten, _gt in [("ACCOUNT1_HEADER_OFFSET", 0x0008), ("ACCOUNT1_DATA_LEN", 0x0058), ("ACCOUNT2_HEADER_OFFSET", 0x2910),
                  ("ACCOUNT2_DATA_LEN", 0x2960), ("IX12_ACCOUNT3_HEADER_OFFSET", 0x51c8),
                  ("IX12_ACCOUNT3_DATA_LEN", 0x5218), ("IX12_ACCOUNT4_HEADER_OFFSET", 0x7ad0),
                  ("IX12_ACCOUNT4_DATA_LEN", 0x7b20), ("IX12_EXPECTED_INSTRUCTION_DATA_LEN_OFFSET", 0xa330),
                  ("IX3_ACCOUNT3_HEADER_OFFSET", 0x5218), ("IX3_ACCOUNT3_DATA_LEN", 0x5268),
                  ("IX3_INSTRUCTION_DATA_LEN_OFFSET", 0x7a78)]:
    DUONG_NHANH[_ten] = hang(_ten, _gt, _EP, rf"const {_ten}: usize = (0x[0-9a-f]+);", "offset duong nhanh cua entrypoint p-token")
DL_TOI_THIEU_12 = hang("duong nhanh TransferChecked: do dai du lieu toi thieu", 10, _EP,
                       r"if input\.add\(offset\)\.cast::<u64>\(\)\.read\(\) >= (\d+) \{", "1 + 8 + 1 byte")
DL_TOI_THIEU_3 = hang("duong nhanh Transfer: do dai du lieu toi thieu", 9, _EP,
                      r"if likely\(input\.add\(offset\)\.cast::<u64>\(\)\.read\(\) >= (\d+)\) \{", "1 + 8 byte")
hang("Token-2022 (dia chi trong p-token)", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb", _PP + "processor/mod.rs",
     r'pinocchio_pubkey::declare_id!\("(\w+)"\);', "multisig do Token-2022 so huu cung duoc validate_owner nhan", tinh=_chuoi)

# --- Chi phí ---
CPI_CO_SO = hang("DEFAULT_INVOCATION_COST", 946, "agave:program-runtime/src/execution_budget.rs",
                 r"pub const DEFAULT_INVOCATION_COST: u64 = (\d+);", "CU co so cua mot loi goi cheo (sau SIMD-0339; truoc do 1.000)")
CPI_BYTE_MOI_CU = hang("cpi_bytes_per_unit", 250, "agave:program-runtime/src/execution_budget.rs",
                       r"cpi_bytes_per_unit: (\d+),", "byte du lieu chuyen qua loi goi cheo cho moi CU")
_ZK = "agave:programs/zk-elgamal-proof/src/lib.rs"
CU_ZK = {}
for _ten, _gt in [("CLOSE_CONTEXT_STATE", 3_300), ("VERIFY_ZERO_CIPHERTEXT", 6_000),
                  ("VERIFY_CIPHERTEXT_CIPHERTEXT_EQUALITY", 8_000), ("VERIFY_CIPHERTEXT_COMMITMENT_EQUALITY", 6_400),
                  ("VERIFY_PUBKEY_VALIDITY", 2_600), ("VERIFY_PERCENTAGE_WITH_CAP", 6_500),
                  ("VERIFY_BATCHED_RANGE_PROOF_U64", 111_000), ("VERIFY_BATCHED_RANGE_PROOF_U128", 200_000),
                  ("VERIFY_BATCHED_RANGE_PROOF_U256", 368_000), ("VERIFY_GROUPED_CIPHERTEXT_2_HANDLES_VALIDITY", 6_400),
                  ("VERIFY_BATCHED_GROUPED_CIPHERTEXT_2_HANDLES_VALIDITY", 13_000),
                  ("VERIFY_GROUPED_CIPHERTEXT_3_HANDLES_VALIDITY", 8_100),
                  ("VERIFY_BATCHED_GROUPED_CIPHERTEXT_3_HANDLES_VALIDITY", 16_400)]:
    CU_ZK[_ten] = hang(_ten + "_COMPUTE_UNITS", _gt, _ZK, rf"pub const {_ten}_COMPUTE_UNITS: u64 = ([\d_]+);",
                       "CU cua mot lenh cua chuong trinh ZK ElGamal Proof")

# --- Token-2022 ---
LOAI_TK = {t: g for t, g, _ in liet_ke(_TX + "mod.rs", "AccountType")[0]}
if LOAI_TK != {"Uninitialized": 0, "Mint": 1, "Account": 2}:
    raise SystemExit(f"LECH AccountType: {LOAI_TK}")
_ghi("AccountType", "0/1/2", _TX + f"mod.rs:{tim(_TX + 'mod.rs', r'pub enum AccountType')[1]}",
     "Uninitialized / Mint / Account; byte o offset 165 cua tai khoan co phan mo rong")
_mr, _d, _c = liet_ke(_TX + "mod.rs", "ExtensionType")
PHAN_MO_RONG = [t for t, _, _ in _mr]
MO_RONG_MONG_DOI = [
    "Uninitialized", "TransferFeeConfig", "TransferFeeAmount", "MintCloseAuthority", "ConfidentialTransferMint",
    "ConfidentialTransferAccount", "DefaultAccountState", "ImmutableOwner", "MemoTransfer", "NonTransferable",
    "InterestBearingConfig", "CpiGuard", "PermanentDelegate", "NonTransferableAccount", "TransferHook",
    "TransferHookAccount", "ConfidentialTransferFeeConfig", "ConfidentialTransferFeeAmount", "MetadataPointer",
    "TokenMetadata", "GroupPointer", "TokenGroup", "GroupMemberPointer", "TokenGroupMember", "ConfidentialMintBurn",
    "ScaledUiAmount", "Pausable", "PausableAccount", "PermissionedBurn"]
if PHAN_MO_RONG != MO_RONG_MONG_DOI or [g for _, g, _ in _mr] != list(range(29)):
    raise SystemExit(f"LECH ExtensionType: {_mr}")
_ghi("ExtensionType", "29 gia tri: 0..28 (0 = Uninitialized)", f"{_TX}mod.rs:{_d}-{_c}",
     "so loai trong muc TLV (u16 LE); 28 loai phan mo rong that")


def _gan_vao():
    """Đọc thân hàm get_account_type: tên phần mở rộng -> 'Mint' / 'Account' / 'Uninitialized'."""
    dong = cac_dong(_TX + "mod.rs")
    dau = tim(_TX + "mod.rs", r"pub fn get_account_type\(&self\) -> AccountType")[1]
    kq, cho, bo_qua = {}, [], False
    for i in range(dau + 1, len(dong)):
        d = dong[i - 1].strip()
        if d == "}":
            return kq, dau, i
        if d.startswith("#[cfg(test)]"):
            bo_qua = True
            continue
        cho += re.findall(r"ExtensionType::(\w+)", d)
        m = re.search(r"=> AccountType::(\w+),", d)
        if m:
            if not bo_qua:
                for t in cho:
                    kq[t] = m.group(1)
            cho, bo_qua = [], False
    raise SystemExit("khong doc duoc get_account_type")


GAN_VAO, _d, _c = _gan_vao()
if set(GAN_VAO) != set(PHAN_MO_RONG):
    raise SystemExit(f"LECH get_account_type: {sorted(set(PHAN_MO_RONG) ^ set(GAN_VAO))}")
_ghi("get_account_type", f"{sum(v == 'Mint' for v in GAN_VAO.values())} mint / "
     f"{sum(v == 'Account' for v in GAN_VAO.values())} account", f"{_TX}mod.rs:{_d}-{_c}",
     "phan mo rong gan vao mint hay vao tai khoan token")
# Kích thước giá trị của từng phần mở rộng: đọc struct, cộng kích thước trường (mọi kiểu Pod căn 1 byte).
_STRUCT_MR = {
    "TransferFeeConfig": ("transfer_fee/mod.rs", "TransferFeeConfig", 108),
    "TransferFeeAmount": ("transfer_fee/mod.rs", "TransferFeeAmount", 8),
    "MintCloseAuthority": ("mint_close_authority.rs", "MintCloseAuthority", 32),
    "ConfidentialTransferMint": ("confidential_transfer/mod.rs", "ConfidentialTransferMint", 65),
    "ConfidentialTransferAccount": ("confidential_transfer/mod.rs", "ConfidentialTransferAccount", 295),
    "DefaultAccountState": ("default_account_state/mod.rs", "DefaultAccountState", 1),
    "ImmutableOwner": ("immutable_owner.rs", "ImmutableOwner", 0),
    "MemoTransfer": ("memo_transfer/mod.rs", "MemoTransfer", 1),
    "NonTransferable": ("non_transferable.rs", "NonTransferable", 0),
    "InterestBearingConfig": ("interest_bearing_mint/mod.rs", "InterestBearingConfig", 52),
    "CpiGuard": ("cpi_guard/mod.rs", "CpiGuard", 1),
    "PermanentDelegate": ("permanent_delegate.rs", "PermanentDelegate", 32),
    "NonTransferableAccount": ("non_transferable.rs", "NonTransferableAccount", 0),
    "TransferHook": ("transfer_hook/mod.rs", "TransferHook", 64),
    "TransferHookAccount": ("transfer_hook/mod.rs", "TransferHookAccount", 1),
    "ConfidentialTransferFeeConfig": ("confidential_transfer_fee/mod.rs", "ConfidentialTransferFeeConfig", 129),
    "ConfidentialTransferFeeAmount": ("confidential_transfer_fee/mod.rs", "ConfidentialTransferFeeAmount", 64),
    "MetadataPointer": ("metadata_pointer/mod.rs", "MetadataPointer", 64),
    "GroupPointer": ("group_pointer/mod.rs", "GroupPointer", 64),
    "GroupMemberPointer": ("group_member_pointer/mod.rs", "GroupMemberPointer", 64),
    "ConfidentialMintBurn": ("confidential_mint_burn/mod.rs", "ConfidentialMintBurn", 196),
    "ScaledUiAmount": ("scaled_ui_amount/mod.rs", "ScaledUiAmountConfig", 56),
    "Pausable": ("pausable/mod.rs", "PausableConfig", 33),
    "PausableAccount": ("pausable/mod.rs", "PausableAccount", 0),
    "PermissionedBurn": ("permissioned_burn/mod.rs", "PermissionedBurnConfig", 32),
}
# Ba loại không đọc được từ kho token-2022: TokenMetadata dài thay đổi; TokenGroup và TokenGroupMember khai báo ở crate
# ngoài spl-token-group-interface 0.7.2 (đã đọc trong bộ đệm cargo: 32 + 32 + 8 + 8 = 80 và 32 + 32 + 8 = 72 byte).
KT_MO_RONG = {"Uninitialized": 0, "TokenMetadata": None, "TokenGroup": 80, "TokenGroupMember": 72}
NGUON_MO_RONG = {"TokenGroup": "crate ngoai spl-token-group-interface 0.7.2, src/state.rs:17",
                 "TokenGroupMember": "crate ngoai spl-token-group-interface 0.7.2, src/state.rs:68",
                 "TokenMetadata": "do dai thay doi (sized() = false)", "Uninitialized": "-"}
for _ten, (_tep, _st, _kt) in _STRUCT_MR.items():
    _tr, _doc, _d, _c = cau_truc(_TX + _tep, _st)
    if _doc != _kt:
        raise SystemExit(f"LECH kich thuoc {_st}: doc duoc {_doc}, ghi {_kt}")
    KT_MO_RONG[_ten] = _kt
    NGUON_MO_RONG[_ten] = f"{_TX}{_tep}:{_d}"
_ghi("kich thuoc phan mo rong", "25 struct doc tu ma", _TX, "xem bang ExtensionType o cuoi tep ket qua")
TLV_DAU = 4  # 2 byte loại + 2 byte độ dài
hang("Length (TLV)", "U16", _TX + "mod.rs", r"pub struct Length\((U16)\);", "do dai trong muc TLV la u16 LE", tinh=_chuoi)
hang("BASE_ACCOUNT_LENGTH", "Account::LEN", _TX + "mod.rs", r"const BASE_ACCOUNT_LENGTH: usize = (Account::LEN);",
     "TLV bat dau sau byte 165 + 1 byte AccountType, ke ca voi mint (dem 0 tu byte 82)", tinh=_chuoi)
hang("Account::LEN (Token-2022)", 165, "t22:interface/src/state.rs", r"const LEN: usize = (\d+);", "", tu_dong=100)
hang("Multisig::LEN (Token-2022)", 355, "t22:interface/src/state.rs", r"const LEN: usize = (\d+);",
     "do dai bi cam cho tai khoan co phan mo rong", tu_dong=200)
MAX_FEE_BPS = hang("MAX_FEE_BASIS_POINTS", 10_000, _TX + "transfer_fee/mod.rs",
                   r"pub const MAX_FEE_BASIS_POINTS: u16 = ([\d_]+);", "100% tinh bang diem co ban")
BIT_THAP = hang("PENDING_BALANCE_LO_BIT_LENGTH", 16, _TX + "confidential_transfer/mod.rs",
                r"pub const PENDING_BALANCE_LO_BIT_LENGTH: u32 = (\d+);", "so bit cua nua thap khi tach so tien bao mat")
hang("MAXIMUM_DEPOSIT_TRANSFER_AMOUNT", (1 << 48) - 1, _TX + "confidential_transfer/mod.rs",
     r"pub const MAXIMUM_DEPOSIT_TRANSFER_AMOUNT: u64 = \(u16::MAX as u64\) \+ \(1 << (16)\) \* \(u32::MAX as u64\);",
     "so tien toi da mot lan nap/chuyen bao mat = 2^48 - 1", tinh=lambda m: 0xFFFF + (1 << 16) * 0xFFFF_FFFF)
hang("DEFAULT_MAXIMUM_PENDING_BALANCE_CREDIT_COUNTER", 65_536, _TX + "confidential_transfer/mod.rs",
     r"pub const DEFAULT_MAXIMUM_PENDING_BALANCE_CREDIT_COUNTER: u64 = (\d+);", "so lan cong vao so du cho truoc khi phai ap dung")
_l22, _d, _c = liet_ke("t22:interface/src/error.rs", "TokenError")
LOI_T22 = {t: g for t, g, _ in _l22}
for _ten, _gt in [("MintRequiredForTransfer", 31), ("FeeMismatch", 32), ("NonTransferable", 37),
                  ("CpiGuardTransferBlocked", 42), ("ExtensionNotFound", 48), ("InvalidExtensionCombination", 51),
                  ("MintPaused", 67)]:
    if LOI_T22.get(_ten) != _gt:
        raise SystemExit(f"LECH TokenError (Token-2022) {_ten}: {LOI_T22.get(_ten)}")
if [LOI_T22[t] for t in LOI_TOKEN_MONG_DOI] != list(range(20)):
    raise SystemExit("LECH: 20 ma dau cua Token-2022 khac Token")
_ghi("TokenError (Token-2022)", f"{len(LOI_T22)} ma: 0..{len(LOI_T22) - 1}", f"t22:interface/src/error.rs:{_d}-{_c}",
     "20 ma dau trung Token; 31 MintRequiredForTransfer, 32 FeeMismatch, 37 NonTransferable, "
     "42 CpiGuardTransferBlocked, 48 ExtensionNotFound, 67 MintPaused")

# --- Anchor ---
_AC = "anchor:lang/syn/src/codegen/program/common.rs"
hang("SIGHASH_GLOBAL_NAMESPACE", "global", _AC, r'pub const SIGHASH_GLOBAL_NAMESPACE: &str = "(\w+)";',
     "khong gian ten cua discriminator lenh", tinh=_chuoi)
DISC_LEN = hang("do dai discriminator", 8, _AC, r"let mut sighash = \[0u8; (\d+)\];", "byte dau cua SHA-256(namespace:name)")
hang("ERROR_CODE_OFFSET", 6000, "anchor:lang/error/src/lib.rs", r"pub const ERROR_CODE_OFFSET: u32 = (\d+);",
     "ma loi do nguoi dung khai bao bat dau tu day")
hang("EVENT_IX_TAG", 0x1d9acb512ea545e4, "anchor:lang/src/event.rs", r"pub const EVENT_IX_TAG: u64 = (0x[0-9a-f]+);", "the cua lenh event-CPI")
_la, _d, _c = liet_ke("anchor:lang/error/src/lib.rs", "ErrorCode")
LOI_ANCHOR = {t: g for t, g, _ in _la}
DONG_LOI_ANCHOR = {t: d for t, _, d in _la}
LOI_ANCHOR_MONG_DOI = {
    "InstructionFallbackNotFound": 101, "InstructionDidNotDeserialize": 102, "ConstraintMut": 2000,
    "ConstraintHasOne": 2001, "ConstraintSigner": 2002, "ConstraintRaw": 2003, "ConstraintOwner": 2004,
    "ConstraintRentExempt": 2005, "ConstraintSeeds": 2006, "ConstraintExecutable": 2007, "ConstraintAssociated": 2009,
    "ConstraintClose": 2011, "ConstraintAddress": 2012, "ConstraintZero": 2013, "ConstraintTokenMint": 2014,
    "ConstraintTokenOwner": 2015, "ConstraintDuplicateMutableAccount": 2040, "AccountDiscriminatorNotFound": 3001,
    "AccountDiscriminatorMismatch": 3002, "AccountDidNotDeserialize": 3003, "AccountNotEnoughKeys": 3005,
    "AccountOwnedByWrongProgram": 3007, "InvalidProgramId": 3008, "InvalidProgramExecutable": 3009,
    "AccountNotSigner": 3010, "AccountNotInitialized": 3012, "DeclaredProgramIdMismatch": 4100,
}
for _ten, _gt in LOI_ANCHOR_MONG_DOI.items():
    if LOI_ANCHOR.get(_ten) != _gt:
        raise SystemExit(f"LECH ErrorCode cua Anchor {_ten}: doc duoc {LOI_ANCHOR.get(_ten)}, ghi {_gt}")
_ghi("ErrorCode (Anchor)", f"{len(LOI_ANCHOR)} ma", f"anchor:lang/error/src/lib.rs:{_d}-{_c}",
     "2000.. rang buoc; 3000.. tai khoan; 4100 DeclaredProgramIdMismatch; xem bang cuoi tep ket qua")

# --- Mạng chính: slot kích hoạt cổng (không nằm trong mã) ---
MC_CONG = {
    "replace_spl_token_with_p_token": (419_472_000, 971),
    "provide_instruction_data_offset_in_vm_r2": (410_400_000, 950),
    "create_account_allow_prefund": (422_928_004, 979),
    "direct_account_pointers_in_program_input": (476_064_000, 1102),
    "increase_cpi_account_info_limit": (403_056_000, 933),
    "zk_elgamal_proof_program_enabled": (315_792_000, 731),
    "disable_zk_elgamal_proof_program": (347_760_000, 805),
    "reenable_zk_elgamal_proof_program": (424_224_000, 982),
    "virtual_address_space_adjustments": (473_472_000, 1096),
    "account_data_direct_mapping": (473_904_000, 1097),
    "enable_sbpf_v3_deployment_and_execution": (428_976_000, 993),
    "disable_sbpf_v0_v1_v2_deployment": (479_952_000, 1111),
}
MC_CHUA_BAT = ["replace_ata_with_p_ata", "raise_cpi_nesting_limit_to_8", "zk_token_sdk_enabled",
               "pass_input_metadata_in_vm_r3_r5", "invoke_signed_v2"]
_TEP_CONG = os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt")
MC_DA_DOI_CHIEU = os.path.exists(_TEP_CONG)
if MC_DA_DOI_CHIEU:
    _vb = open(_TEP_CONG, encoding="utf8").read().split("\n")
    for _ten, (_slot, _ep) in MC_CONG.items():
        if not any(re.match(rf"{_slot} ep {_ep} {re.escape(_ten)} \|", d) for d in _vb):
            raise SystemExit(f"LECH cong {_ten}: tep cong-tinh-nang.txt khong co dong '{_slot} ep {_ep} {_ten}'")
    for _ten in MC_CHUA_BAT:
        if not any(re.match(rf"(None|khong-phai-feature) {re.escape(_ten)} \|", d) for d in _vb):
            raise SystemExit(f"LECH cong {_ten}: tep cong-tinh-nang.txt khong ghi la chua bat")


def in_bang():
    dong = ["# Hang so va bo cuc cua chuong 12, doc lai tu ma nguon (token ba7df652, token-2022 bb1cb315, anchor v1.2.2,",
            "# Agave v4.5.0; solana-sdk theo the Agave ghim). Day la gia tri doc tu ma, khong phai so do.",
            "# Moi dong: ten = gia tri   [tep:dong]   y nghia. Tien to kho: token, t22 (token-2022), anchor, sdk, agave."]
    for ten in _THU_TU:
        gt = _GIA_TRI[ten]
        if isinstance(gt, int) and not isinstance(gt, bool):
            gt = f"0x{gt:04x} ({cham(gt)})" if ten in DUONG_NHANH else cham(gt)
        dong.append(f"{ten} = {gt}   [{_NGUON[ten]}]   {_Y_NGHIA[ten]}")
    dong.append("")
    dong.append("# Bo cuc tung truong (ten | offset | byte | tep:dong)")
    for ten, tep, bo_cuc, vt in [("Mint", _PI + "state/mint.rs", BO_CUC_MINT, DONG_MINT),
                                 ("Account", _PI + "state/account.rs", BO_CUC_ACCOUNT, DONG_ACCOUNT),
                                 ("Multisig", _PI + "state/multisig.rs", BO_CUC_MULTISIG, DONG_MULTISIG),
                                 ("RuntimeAccount (88 byte dau moi tai khoan)", "sdk:account-view/src/lib.rs",
                                  BO_CUC_DAU_TK, DONG_DAU_TK)]:
        dong.append(f"## {ten}")
        for t, o, k in bo_cuc:
            dong.append(f"{t} | {o} | {k} | {tep}:{vt[t][2]}")
    dong.append("")
    dong.append("# So lenh cua chuong trinh Token (ten | so | tep:dong)")
    for t, g in LENH.items():
        dong.append(f"{t} | {g} | {_PI}instruction.rs:{DONG_LENH[t]}")
    dong.append("")
    dong.append("# TokenError (so | ten | tep:dong)")
    for t, g in LOI_TOKEN.items():
        dong.append(f"{g} | {t} | {_PI}error.rs:{DONG_LOI_TOKEN[t]}")
    dong.append("")
    dong.append("# ExtensionType cua Token-2022 (so | ten | gan vao | byte gia tri | do dai tai khoan chi co phan mo rong nay | nguon)")
    for i, t in enumerate(PHAN_MO_RONG):
        kt = KT_MO_RONG[t]
        if kt is None or i == 0:
            tk = "-"
        else:
            tk = ACCOUNT_LEN + 1 + TLV_DAU + kt
            tk = tk + 2 if tk == MULTISIG_LEN else tk
        dong.append(f"{i} | {t} | {GAN_VAO[t]} | {'thay doi' if kt is None else kt} | {tk} | {NGUON_MO_RONG[t]}")
    dong.append("")
    dong.append("# ErrorCode cua Anchor dung trong chuong (so | ten | tep:dong)")
    for t, g in LOI_ANCHOR_MONG_DOI.items():
        dong.append(f"{g} | {t} | anchor:lang/error/src/lib.rs:{DONG_LOI_ANCHOR[t]}")
    dong.append("")
    dong.append("# Cong tinh nang tren mang chinh (ten | slot kich hoat | epoch); nguon phan-tich/cong-tinh-nang.txt, slot 484.308.550"
                + ("" if MC_DA_DOI_CHIEU else " (KHONG co tep de doi chieu, giu gia tri viet san)"))
    for t, (s, e) in MC_CONG.items():
        dong.append(f"{t} | {cham(s)} | {e}")
    for t in MC_CHUA_BAT:
        dong.append(f"{t} | chua bat | -")
    return dong


if __name__ == "__main__":
    print("\n".join(in_bang()))
