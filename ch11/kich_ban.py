"""Kịch bản thu nhỏ dùng chung của chương 11: ba tài khoản A, B, C ghi ở các slot 10, 11, 12 và 12'.

Đây là SỐ LIỆU MINH HỌA do sách tự đặt, cố định, không ngẫu nhiên, không phải dữ liệu của mạng. Phần Rust của chương
(code/ch11/kho-thu) dùng đúng các giá trị này để đối chiếu.

  Địa chỉ: A = 32 byte 0xA1, B = 32 byte 0xB2, C = 32 byte 0xC3.
  Chủ sở hữu: A thuộc System Program (32 byte 0); B và C thuộc chương trình Token.
  Dữ liệu: A rỗng; B 165 byte (byte thứ i = i mod 251); C 82 byte (byte thứ i = 7i mod 251).
  executable = false; rent_epoch = 2^64 - 1.
  Slot 10 (gốc): A 5.000.000.000 lamport, B 2.039.280, C 1.461.600.
  Slot 11 (con của 10): A còn 4.000.000.000; B đổi byte dữ liệu đầu thành 0xFF.
  Slot 12 (con của 11): A còn 3.000.000.000; C bị đóng (0 lamport, dữ liệu rỗng).
  Slot 12' (bank khác cùng số slot 12, con của 11): B đổi byte dữ liệu đầu thành 0xEE.
  BankId (số cục bộ của tiến trình, sách tự gán): slot 10 -> 1, slot 11 -> 2, slot 12 -> 3, slot 12' -> 4."""
import base58

HE_THONG = bytes(32)
TOKEN = base58.b58decode("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
RENT_EPOCH = (1 << 64) - 1
DIA_CHI = {"A": bytes([0xA1]) * 32, "B": bytes([0xB2]) * 32, "C": bytes([0xC3]) * 32}
TEN = {v: k for k, v in DIA_CHI.items()}
DL_B = bytes(i % 251 for i in range(165))
DL_C = bytes((7 * i) % 251 for i in range(82))


def tk(lamports, data=b"", owner=HE_THONG, executable=False, rent_epoch=RENT_EPOCH):
    return {"lamports": lamports, "data": data, "owner": owner, "executable": executable, "rent_epoch": rent_epoch}


def dong_tai_khoan():
    """Tài khoản bị đóng: Agave ghi bản mặc định (0 lamport, dữ liệu rỗng, chủ là System Program, rent_epoch 0)
    qua account_default_if_zero_lamport (agave:accounts-db/src/accounts_db.rs:4224)."""
    return tk(0, b"", HE_THONG, False, 0)


A10, B10, C10 = tk(5_000_000_000), tk(2_039_280, DL_B, TOKEN), tk(1_461_600, DL_C, TOKEN)
A11, B11 = tk(4_000_000_000), tk(2_039_280, b"\xff" + DL_B[1:], TOKEN)
A12, C12 = tk(3_000_000_000), dong_tai_khoan()
B12P = tk(2_039_280, b"\xee" + DL_B[1:], TOKEN)

# (tên bank, slot, bank_id, bank cha, danh sách ghi theo thứ tự)
BANK = [
    ("10", 10, 1, None, [("A", A10), ("B", B10), ("C", C10)]),
    ("11", 11, 2, "10", [("A", A11), ("B", B11)]),
    ("12", 12, 3, "11", [("A", A12), ("C", C12)]),
    ("12'", 12, 4, "11", [("B", B12P)]),
]
# Trạng thái nhìn từ từng nhánh (tên -> tài khoản; tài khoản đã đóng không có mặt)
TRANG_THAI = {
    "10": {"A": A10, "B": B10, "C": C10},
    "11": {"A": A11, "B": B11, "C": C10},
    "12": {"A": A12, "B": B11},
    "12'": {"A": A11, "B": B12P, "C": C10},
}


def mo_ta(t):
    if t is None:
        return "khong co"
    dau = f", byte dau {t['data'][0]:02x}" if t["data"] else ""
    return f"{t['lamports']} lamport, {len(t['data'])} byte{dau}"
