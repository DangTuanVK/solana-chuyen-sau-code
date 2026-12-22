"""Dựng từng byte giao dịch chuyển 0,01 SOL từ A sang B ở ba định dạng legacy, V0 và V1.

Mọi byte của message và của giao dịch được ghép bằng tay trong tệp này; solders chỉ dùng để
(1) sinh khóa và ký Ed25519, (2) tuần tự hóa cùng giao dịch làm đối chứng. Khóa và blockhash
như code/ch1/chuyen_sol.py (hạt giống [1]*32, [2]*32; blockhash [7]*32). Không gửi đi đâu.

Nguồn của bố cục byte (bản crate mà Agave v4.5.0 biên dịch, trong registry của cargo):
  legacy  solana-message-6.0.0/src/legacy.rs (struct Message: header, account_keys, recent_blockhash, instructions)
  V0      solana-message-6.0.0/src/versions/v0/mod.rs (thêm address_table_lookups); tiền tố 0x80 ở versions/mod.rs:40
  V1      solana-message-6.0.0/src/versions/v1/message.rs:422-471 (SchemaWrite::write; kho solana-sdk: 424-473)
          tiền tố 0x81 ở versions/v1/mod.rs:24; mặt nạ cấu hình ở versions/v1/config.rs
          chữ ký nằm sau message: agave-transaction-view-10.1.0/src/transaction_frame.rs:57-71
  đặc tả  solana-improvement-documents/proposals/0385-transaction-v1.md:53-72
  băm     VersionedMessage::hash_raw_message, solana-message-6.0.0/src/versions/mod.rs:198-205,
          gọi ở agave/runtime-transaction/src/runtime_transaction/transaction_view.rs:92
  quyền   is_writable_index, solana-message-6.0.0/src/lib.rs:170-177

Chạy: python3 dung_giao_dich.py > ket-qua/giao_dich_byte.txt"""
import struct

import blake3
import solders
from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.keypair import Keypair
from solders.message import Message, MessageV0, MessageV1, TransactionConfig, to_bytes_versioned
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction, VersionedTransaction

from compact_u16 import ma_hoa as cu16

# ---------- dữ liệu của ví dụ ----------
A = Keypair.from_seed(bytes([1] * 32))
B = Keypair.from_seed(bytes([2] * 32))
KHOA_A, KHOA_B = bytes(A.pubkey()), bytes(B.pubkey())
SYSTEM = bytes(32)                                              # System Program: 32 byte 0
COMPUTE_BUDGET = bytes(Pubkey.from_string("ComputeBudget111111111111111111111111111111"))
BLOCKHASH = bytes([7] * 32)
LAMPORT = 10_000_000                                            # 0,01 SOL
# Dữ liệu lệnh System::Transfer: chỉ số biến thể 2 (u32 LE), sau đó là số lamport (u64 LE)
DL_CHUYEN = struct.pack("<IQ", 2, LAMPORT)
# Cấu hình dùng cho bản V1 và cho bản legacy có lệnh ComputeBudget: cùng phí ưu tiên 2.000 lamport
GIOI_HAN_CU = 1_000
GIA_CU = 2_000_000                                              # micro-lamport mỗi CU (legacy/V0)
PHI_UU_TIEN_V1 = 2_000                                          # lamport, số tuyệt đối (V1)
assert -(-GIA_CU * GIOI_HAN_CU // 10**6) == PHI_UU_TIEN_V1

TEN_KHOA = {KHOA_A: "A", KHOA_B: "B", SYSTEM: "System Program", COMPUTE_BUDGET: "ComputeBudget"}


class Dung:
    """Ghép byte và ghi lại (tên trường, offset, độ dài) để in bảng."""

    def __init__(self):
        self.byte = bytearray()
        self.truong = []

    def them(self, ten, b):
        self.truong.append((ten, len(self.byte), len(b)))
        self.byte += b

    def noi(self, khac, tien_to=""):
        """Nối một khối đã dựng (message) vào sau, dịch offset."""
        goc = len(self.byte)
        for ten, off, dai in khac.truong:
            self.truong.append((tien_to + ten, goc + off, dai))
        self.byte += khac.byte


def them_lenh_compact(d, i, chi_so_ct, tai_khoan, du_lieu):
    """Lệnh biên dịch của legacy/V0: chỉ số chương trình, mảng chỉ số tài khoản, mảng dữ liệu."""
    d.them(f"lenh {i}: chi so chuong trinh", bytes([chi_so_ct]))
    d.them(f"lenh {i}: so tai khoan (compact-u16)", cu16(len(tai_khoan)))
    if tai_khoan:
        d.them(f"lenh {i}: chi so tai khoan", bytes(tai_khoan))
    d.them(f"lenh {i}: do dai du lieu (compact-u16)", cu16(len(du_lieu)))
    d.them(f"lenh {i}: du lieu", du_lieu)


def message_legacy(header, khoa, lenh):
    d = Dung()
    d.them("header: so chu ky bat buoc", bytes([header[0]]))
    d.them("header: so khoa ky chi doc", bytes([header[1]]))
    d.them("header: so khoa khong ky chi doc", bytes([header[2]]))
    d.them("so khoa (compact-u16)", cu16(len(khoa)))
    for i, k in enumerate(khoa):
        d.them(f"khoa {i} ({TEN_KHOA[k]})", k)
    d.them("recent_blockhash", BLOCKHASH)
    d.them("so lenh (compact-u16)", cu16(len(lenh)))
    for i, (ct, tk, dl) in enumerate(lenh):
        them_lenh_compact(d, i, ct, tk, dl)
    return d


def message_v0(header, khoa, lenh):
    d = Dung()
    d.them("tien to phien ban (0x80 | 0)", bytes([0x80]))
    d.noi(message_legacy(header, khoa, lenh))
    d.them("so bang tra dia chi (compact-u16)", cu16(0))
    return d


def message_v1(header, khoa, lenh, phi_uu_tien=None, cu=None, kich_thuoc_nap=None, heap=None):
    mat_na = 0
    if phi_uu_tien is not None:
        mat_na |= 0b11                 # bit 0-1: phí ưu tiên, u64 LE (config.rs:129)
    if cu is not None:
        mat_na |= 0b100                # bit 2: giới hạn CU, u32 LE (config.rs:134)
    if kich_thuoc_nap is not None:
        mat_na |= 0b1000               # bit 3: loaded accounts data size, u32 LE (config.rs:139)
    if heap is not None:
        mat_na |= 0b10000              # bit 4: heap, u32 LE (config.rs:144)
    d = Dung()
    d.them("byte phien ban (0x80 | 1)", bytes([0x81]))
    d.them("header: so chu ky bat buoc", bytes([header[0]]))
    d.them("header: so khoa ky chi doc", bytes([header[1]]))
    d.them("header: so khoa khong ky chi doc", bytes([header[2]]))
    d.them("mat na cau hinh (u32 LE)", struct.pack("<I", mat_na))
    d.them("lifetime_specifier (blockhash)", BLOCKHASH)
    d.them("so lenh (u8)", bytes([len(lenh)]))
    d.them("so dia chi (u8)", bytes([len(khoa)]))
    for i, k in enumerate(khoa):
        d.them(f"dia chi {i} ({TEN_KHOA[k]})", k)
    if phi_uu_tien is not None:
        d.them("cau hinh: phi uu tien, lamport (u64 LE)", struct.pack("<Q", phi_uu_tien))
    if cu is not None:
        d.them("cau hinh: gioi han CU (u32 LE)", struct.pack("<I", cu))
    if kich_thuoc_nap is not None:
        d.them("cau hinh: loaded accounts data size (u32 LE)", struct.pack("<I", kich_thuoc_nap))
    if heap is not None:
        d.them("cau hinh: heap (u32 LE)", struct.pack("<I", heap))
    for i, (ct, tk, dl) in enumerate(lenh):          # mọi tiêu đề lệnh đi trước
        d.them(f"tieu de lenh {i}: chi so chuong trinh", bytes([ct]))
        d.them(f"tieu de lenh {i}: so tai khoan (u8)", bytes([len(tk)]))
        d.them(f"tieu de lenh {i}: do dai du lieu (u16 LE)", struct.pack("<H", len(dl)))
    for i, (ct, tk, dl) in enumerate(lenh):          # sau đó tới phần thân của từng lệnh
        if tk:
            d.them(f"than lenh {i}: chi so tai khoan", bytes(tk))
        d.them(f"than lenh {i}: du lieu", dl)
    return d


def giao_dich_chu_ky_dau(msg, nguoi_ky):
    """Legacy và V0: [compact-u16 số chữ ký][chữ ký]...[message]."""
    d = Dung()
    d.them("so chu ky (compact-u16)", cu16(len(nguoi_ky)))
    for i, kp in enumerate(nguoi_ky):
        d.them(f"chu ky {i}", bytes(kp.sign_message(bytes(msg.byte))))
    d.noi(msg)
    return d


def giao_dich_chu_ky_cuoi(msg, nguoi_ky):
    """V1: [message][chữ ký]..., không có tiền tố độ dài; số chữ ký lấy từ header."""
    d = Dung()
    d.noi(msg)
    for i, kp in enumerate(nguoi_ky):
        d.them(f"chu ky {i}", bytes(kp.sign_message(bytes(msg.byte))))
    return d


def bam_message(byte_message):
    """BLAKE3("solana-tx-message-v1" || byte của message), versions/mod.rs:198-205."""
    return blake3.blake3(b"solana-tx-message-v1" + bytes(byte_message)).digest()


def rut_gon(b, toi_da=16):
    h = b.hex()
    return h if len(b) <= toi_da else f"{h[:16]}..{h[-8:]}"


def in_bang(ten, d):
    print(f"-- {ten}: {len(d.byte)} byte")
    print(f"{'offset':>6} {'dai':>4}  {'truong':<45} gia tri (hex)")
    cuoi = 0
    for t, off, dai in d.truong:
        assert off == cuoi, "cac truong phai lien nhau"
        cuoi = off + dai
        print(f"{off:>6} {dai:>4}  {t:<45} {rut_gon(bytes(d.byte[off:off + dai]))}")
    assert cuoi == len(d.byte)


def in_quyen(header, khoa, lenh):
    """Bốn vùng khóa suy từ header (is_writable_index) và hai phép hạ cấp ghi (lib.rs:258-268)."""
    n_sig, n_ro_s, n_ro_u = header
    n = len(khoa)
    co_loader_v3 = any(k == bytes(Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")) for k in khoa)
    for i, k in enumerate(khoa):
        ky = i < n_sig
        ghi = i < n_sig - n_ro_s or (n_sig <= i < n - n_ro_u)
        goi = any(ct == i for ct, _, _ in lenh)
        ghi_sau = ghi and not (goi and not co_loader_v3)
        vung = ("ky+ghi" if ky and ghi else "ky+doc" if ky else "khong ky+ghi" if ghi else "khong ky+doc")
        print(f"  khoa {i} {TEN_KHOA[k]:<15} vung: {vung:<13} ky={int(ky)} ghi theo header={int(ghi)} "
              f"duoc goi lam chuong trinh={int(goi)} ghi sau ha cap={int(ghi_sau)}")


def phan_biet(byte_gd):
    """Byte đầu của giao dịch và byte đầu của message (transaction_frame.rs:73-81)."""
    b0 = byte_gd[0]
    if b0 & 0x80:
        return f"byte dau giao dich {b0:#04x}: bit cao bat -> phien ban {b0 & 0x7f} (V1, chu ky o cuoi)"
    so_ck = b0
    m0 = byte_gd[1 + 64 * so_ck]
    if m0 & 0x80:
        return (f"byte dau giao dich {b0:#04x}: bit cao tat -> la so chu ky ({so_ck}); "
                f"byte dau message {m0:#04x}: bit cao bat -> phien ban {m0 & 0x7f} (V0)")
    return (f"byte dau giao dich {b0:#04x}: bit cao tat -> la so chu ky ({so_ck}); "
            f"byte dau message {m0:#04x}: bit cao tat -> legacy, byte nay la so chu ky bat buoc cua header")


# ---------- dựng ba định dạng ----------
HEADER = (1, 0, 1)
KHOA = [KHOA_A, KHOA_B, SYSTEM]
LENH = [(2, [0, 1], DL_CHUYEN)]

msg_legacy = message_legacy(HEADER, KHOA, LENH)
msg_v0 = message_v0(HEADER, KHOA, LENH)
msg_v1 = message_v1(HEADER, KHOA, LENH, phi_uu_tien=PHI_UU_TIEN_V1, cu=GIOI_HAN_CU)
gd_legacy = giao_dich_chu_ky_dau(msg_legacy, [A])
gd_v0 = giao_dich_chu_ky_dau(msg_v0, [A])
gd_v1 = giao_dich_chu_ky_cuoi(msg_v1, [A])

# ---------- đối chứng bằng solders ----------
bh = Hash.from_bytes(BLOCKHASH)
ix = transfer(TransferParams(from_pubkey=A.pubkey(), to_pubkey=B.pubkey(), lamports=LAMPORT))
assert bytes(ix.data) == DL_CHUYEN
s_legacy = Transaction([A], Message([ix], A.pubkey()), bh)
s_v0 = VersionedTransaction(MessageV0.try_compile(A.pubkey(), [ix], [], bh), [A])
cau_hinh = TransactionConfig(priority_fee=PHI_UU_TIEN_V1, compute_unit_limit=GIOI_HAN_CU)
s_m1 = MessageV1.try_compile(A.pubkey(), [ix], bh, cau_hinh)
s_v1 = VersionedTransaction(s_m1, [A])

print(f"# solders {solders.__version__}, blake3 {blake3.__version__}; khong dung mang")
print("nguoi gui A :", A.pubkey(), "=", KHOA_A.hex())
print("nguoi nhan B:", B.pubkey(), "=", KHOA_B.hex())
print("blockhash   :", bh, "=", BLOCKHASH.hex())
print(f"lenh System::Transfer: du lieu {DL_CHUYEN.hex()} = bien the 2 (u32 LE) + {LAMPORT} lamport (u64 LE)")
print()

print("== 1. Bang offset cua ba dinh dang")
in_bang("legacy", gd_legacy)
print()
in_bang("V0 (khong dung bang tra dia chi)", gd_v0)
print()
in_bang(f"V1 (phi uu tien {PHI_UU_TIEN_V1} lamport, gioi han CU {GIOI_HAN_CU})", gd_v1)
print()

print("== 2. Doi chieu voi solders")
doi_chieu = [
    ("legacy", gd_legacy, bytes(s_legacy), "Transaction([A], Message([ix], A), blockhash)"),
    ("V0", gd_v0, bytes(s_v0), "VersionedTransaction(MessageV0.try_compile(A, [ix], [], blockhash), [A])"),
    ("V1", gd_v1, bytes(s_v1), "VersionedTransaction(MessageV1.try_compile(A, [ix], blockhash, config), [A])"),
]
for ten, tay, thu_vien, cach in doi_chieu:
    khop = bytes(tay.byte) == thu_vien
    print(f"{ten:<6} tu dung {len(tay.byte)} byte, solders {len(thu_vien)} byte, trung tung byte: {khop}   [{cach}]")
    assert khop
assert bytes(msg_legacy.byte) == bytes(s_legacy.message)
assert bytes(msg_v0.byte) == to_bytes_versioned(s_v0.message)
assert bytes(msg_v1.byte) == to_bytes_versioned(s_m1)
print("message tu dung trung voi bytes(Message) va to_bytes_versioned(MessageV0 / MessageV1): True")
print(f"luu y: bytes(MessageV1) cua solders dai {len(bytes(s_m1))} byte, khong co byte phien ban 0x81; "
      f"to_bytes_versioned(MessageV1) dai {len(to_bytes_versioned(s_m1))} byte, co 0x81")
doc_lai = VersionedTransaction.from_bytes(bytes(gd_v1.byte))
print("solders doc lai giao dich V1 tu dung: phien ban", doc_lai.version(), "- chu ky hop le:", doc_lai.verify_with_results())
print("solders doc lai giao dich V0 tu dung: phien ban", VersionedTransaction.from_bytes(bytes(gd_v0.byte)).version())
print()

print("== 3. Day byte duoc ky, chu ky va ma bam message")
print("Chu ky Ed25519 tinh tren toan bo message; voi V0 va V1, message gom ca byte phien ban.")
for ten, msg, gd, s_msg in [("legacy", msg_legacy, gd_legacy, s_legacy.message),
                            ("V0", msg_v0, gd_v0, s_v0.message), ("V1", msg_v1, gd_v1, s_m1)]:
    byte_msg = bytes(msg.byte)
    ck = [bytes(gd.byte[o:o + d]) for t, o, d in gd.truong if t.startswith("chu ky ")][0]
    assert Signature.from_bytes(ck).verify(A.pubkey(), byte_msg)
    bam = bam_message(byte_msg)
    assert bam == bytes(s_msg.hash()), "ma bam phai trung voi solders"
    print(f"-- {ten}: message {len(byte_msg)} byte")
    print("   message  :", byte_msg.hex())
    print("   chu ky   :", ck.hex())
    print("   chu ky (base58, ma giao dich):", Signature.from_bytes(ck))
    print("   kiem chu ky tren message bang khoa A: True")
    print("   bam message = BLAKE3('solana-tx-message-v1' || message):", bam.hex(), "=", Hash.from_bytes(bam))
    print("   trung voi .hash() cua solders: True;  20 byte dau (khoa trong status cache):", bam[:20].hex())
if len(bytes(s_m1)) + 1 == len(msg_v1.byte):
    sai = Signature.from_bytes(bytes(A.sign_message(bytes(s_m1))))
    print("chu ky tren 167 byte V1 thieu 0x81 co trung chu ky cua giao dich khong:", bytes(sai) == bytes(s_v1.signatures[0]))
print()

print("== 4. Quyen cua tung khoa suy tu header (1, 0, 1) va 3 khoa")
in_quyen(HEADER, KHOA, LENH)
print("   System Program con la khoa danh rieng: ngay ca khi nam o vung ghi cung bi ha xuong chi doc.")
print()

print("== 5. Phan biet phien ban bang byte dau")
for ten, gd in [("legacy", gd_legacy), ("V0", gd_v0), ("V1", gd_v1)]:
    print(f"{ten:<6} {phan_biet(bytes(gd.byte))}")
print()

print("== 6. Kich thuoc cac bien the")
# Legacy có hai lệnh ComputeBudget: cùng giới hạn CU và cùng phí ưu tiên như bản V1.
# Khóa trong mỗi vùng xếp theo thứ tự byte tăng dần (System Program 00.. trước ComputeBudget 03..).
dl_gioi_han = bytes([2]) + struct.pack("<I", GIOI_HAN_CU)       # SetComputeUnitLimit: biến thể 2 (u8) + u32
dl_gia = bytes([3]) + struct.pack("<Q", GIA_CU)                 # SetComputeUnitPrice: biến thể 3 (u8) + u64
khoa_cb = [KHOA_A, KHOA_B, SYSTEM, COMPUTE_BUDGET]
lenh_cb = [(3, [], dl_gioi_han), (3, [], dl_gia), (2, [0, 1], DL_CHUYEN)]
gd_legacy_cb = giao_dich_chu_ky_dau(message_legacy((1, 0, 2), khoa_cb, lenh_cb), [A])
s_cb = Transaction([A], Message.new_with_blockhash(
    [set_compute_unit_limit(GIOI_HAN_CU), set_compute_unit_price(GIA_CU), ix], A.pubkey(), bh), bh)
assert bytes(gd_legacy_cb.byte) == bytes(s_cb)
gd_v0_cb = giao_dich_chu_ky_dau(message_v0((1, 0, 2), khoa_cb, lenh_cb), [A])
gd_v1_trong = giao_dich_chu_ky_cuoi(message_v1(HEADER, KHOA, LENH), [A])
gd_v1_du = giao_dich_chu_ky_cuoi(
    message_v1(HEADER, KHOA, LENH, phi_uu_tien=PHI_UU_TIEN_V1, cu=GIOI_HAN_CU, kich_thuoc_nap=1024, heap=32 * 1024), [A])
assert bytes(gd_v1_trong.byte) == bytes(VersionedTransaction(MessageV1.try_compile(A.pubkey(), [ix], bh, TransactionConfig()), [A]))
assert bytes(gd_v1_du.byte) == bytes(VersionedTransaction(MessageV1.try_compile(
    A.pubkey(), [ix], bh, TransactionConfig(priority_fee=PHI_UU_TIEN_V1, compute_unit_limit=GIOI_HAN_CU,
                                            loaded_accounts_data_size_limit=1024, heap_size=32 * 1024)), [A]))
bang = [
    ("legacy, chi lenh chuyen", gd_legacy),
    ("V0, chi lenh chuyen", gd_v0),
    ("V1, mat na 0 (khong cau hinh)", gd_v1_trong),
    ("V1, phi uu tien + gioi han CU (mat na 0x07)", gd_v1),
    ("V1, du bon truong cau hinh (mat na 0x1f)", gd_v1_du),
    ("legacy + SetComputeUnitLimit + SetComputeUnitPrice", gd_legacy_cb),
    ("V0 + SetComputeUnitLimit + SetComputeUnitPrice", gd_v0_cb),
]
for ten, gd in bang:
    print(f"{len(gd.byte):>4} byte  {ten}")
print("cac bien the tren deu trung tung byte voi solders (tru ban V0 co ComputeBudget, chi dem kich thuoc)")
print(f"du lieu SetComputeUnitLimit({GIOI_HAN_CU}): {dl_gioi_han.hex()};  SetComputeUnitPrice({GIA_CU}): {dl_gia.hex()}")
print(f"phi uu tien legacy/V0 = ceil({GIA_CU} x {GIOI_HAN_CU} / 10^6) = {-(-GIA_CU * GIOI_HAN_CU // 10**6)} lamport; "
      f"V1 ghi thang {PHI_UU_TIEN_V1} lamport")
print()


def tong(d, loc):
    return sum(dai for t, _, dai in d.truong if loc(t))


print("== 7. Dem lai kich thuoc theo nhom truong")
for ten, gd in [("legacy", gd_legacy), ("V0", gd_v0), ("V1", gd_v1)]:
    nhom = [
        ("chu ky (ke ca tien to do dai neu co)", tong(gd, lambda t: "chu ky" in t and "header" not in t)),
        ("byte phien ban", tong(gd, lambda t: "phien ban" in t)),
        ("header", tong(gd, lambda t: t.startswith("header"))),
        ("mat na va gia tri cau hinh", tong(gd, lambda t: "cau hinh" in t)),
        ("so khoa + cac khoa", tong(gd, lambda t: t.startswith(("so khoa", "khoa ", "so dia chi", "dia chi ")))),
        ("blockhash", tong(gd, lambda t: "blockhash" in t)),
        ("so lenh + lenh", tong(gd, lambda t: "lenh" in t)),
        ("so bang tra", tong(gd, lambda t: "bang tra" in t)),
    ]
    assert sum(v for _, v in nhom) == len(gd.byte)
    print(f"{ten:<6} = " + " + ".join(f"{v}" for _, v in nhom if v) + f" = {len(gd.byte)} byte")
    print("         (" + "; ".join(f"{t}: {v}" for t, v in nhom if v) + ")")
print()

print("== 8. Giao dich day du dang hex (bai tap giai ma bang tay)")
for ten, gd in [("legacy", gd_legacy), ("V0", gd_v0), ("V1", gd_v1)]:
    print(f"{ten}: {bytes(gd.byte).hex()}")
