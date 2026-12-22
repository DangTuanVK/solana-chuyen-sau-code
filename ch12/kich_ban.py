"""Kịch bản thu nhỏ dùng chung của chương 12: khóa, địa chỉ và số dư cố định cho mọi ví dụ.

Đây là SỐ LIỆU MINH HỌA do sách tự đặt, cố định, không ngẫu nhiên, không phải dữ liệu của mạng. Phần Rust của chương
(code/chuong-trinh/ky-quy, code/svm-thu) dùng đúng các giá trị này để đối chiếu.

  Địa chỉ là 32 byte lặp lại một giá trị (không có khóa bí mật tương ứng; chữ ký được mô phỏng bằng cờ is_signer):
    NGUOI_BAN  = 32 byte 0xA1   ví người bán, chủ token của tài khoản A
    NGUOI_MUA  = 32 byte 0xB2   ví người mua
    MINT_X     = 32 byte 0xC3   mint của token X (6 chữ số thập phân)
    MINT_Y     = 32 byte 0xC4   mint của token Y (6 chữ số thập phân)
    UY_QUYEN_D = 32 byte 0xD4   delegate D của tài khoản A
    TK_A       = 32 byte 0x0A   tài khoản token A: 100 đơn vị X của người bán, delegate D hạn mức 30
    TK_B       = 32 byte 0x0B   tài khoản token B: 5 đơn vị X của người mua (đích của ví dụ chuyển)
    TK_Y_MUA   = 32 byte 0x0C   tài khoản token của người mua giữ 30 Y
    TK_Y_BAN   = 32 byte 0x0D   tài khoản token của người bán nhận Y
    DA_KY      = 32 byte 0xE5   tài khoản multisig 2-trong-3
    KY_1..3    = 32 byte 0xE1, 0xE2, 0xE3   ba khóa của multisig
    NGUOI_LA   = 32 byte 0xF6   một khóa không liên quan (dùng cho các trường hợp lỗi)
    KY_QUY     = 32 byte 0x4B   địa chỉ chương trình ký quỹ (ĐỀ XUẤT của phần Python; phần Rust có thể dùng địa chỉ khác,
                                khi đó PDA ở ata.txt phải tính lại)
  Số lượng: A có 100 X, hạn mức của D là 30, D chuyển 30; người mua trả 30 Y; phí Token-2022 bps = 250,
  maximum_fee = 5.000.
  Lamport: tài khoản token 165 byte giữ 2.039.280 lamport, mint 82 byte giữ 1.461.600 lamport, tức (128 + số byte)
  x 6.960 lamport, mức tối thiểu theo Rent mặc định của SDK (3.480 lamport/byte-năm x 2 năm); mạng chính ngày
  22/12/2026 dùng giá thấp hơn (xem code/svm-thu). Hai con số này chỉ để điền trường lamports của ví dụ, không ảnh
  hưởng tới phép kiểm nào."""
import base58

TOKEN = base58.b58decode("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
TOKEN_2022 = base58.b58decode("TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb")
ATA = base58.b58decode("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")
HE_THONG = bytes(32)
INCINERATOR = base58.b58decode("1nc1nerator11111111111111111111111111111111")


def lap(b):
    return bytes([b]) * 32


NGUOI_BAN, NGUOI_MUA = lap(0xA1), lap(0xB2)
MINT_X, MINT_Y = lap(0xC3), lap(0xC4)
UY_QUYEN_D = lap(0xD4)
TK_A, TK_B, TK_Y_MUA, TK_Y_BAN = lap(0x0A), lap(0x0B), lap(0x0C), lap(0x0D)
DA_KY, KY_1, KY_2, KY_3 = lap(0xE5), lap(0xE1), lap(0xE2), lap(0xE3)
NGUOI_LA = lap(0xF6)
KY_QUY = lap(0x4B)

TEN = {
    NGUOI_BAN: "NGUOI_BAN", NGUOI_MUA: "NGUOI_MUA", MINT_X: "MINT_X", MINT_Y: "MINT_Y", UY_QUYEN_D: "UY_QUYEN_D",
    TK_A: "TK_A", TK_B: "TK_B", TK_Y_MUA: "TK_Y_MUA", TK_Y_BAN: "TK_Y_BAN", DA_KY: "DA_KY", KY_1: "KY_1",
    KY_2: "KY_2", KY_3: "KY_3", NGUOI_LA: "NGUOI_LA", KY_QUY: "KY_QUY", TOKEN: "TOKEN", TOKEN_2022: "TOKEN_2022",
    HE_THONG: "HE_THONG", INCINERATOR: "INCINERATOR", ATA: "ATA",
}

SO_DU_A, HAN_MUC_D, SO_CHUYEN = 100, 30, 30
SO_DU_B = 5
SO_Y = 30
THAP_PHAN = 6
BPS, PHI_TOI_DA = 250, 5_000
LAMPORT_TK, LAMPORT_MINT = 2_039_280, 1_461_600
M_DA_KY, N_DA_KY = 2, 3


def b58(b):
    return base58.b58encode(b).decode()


def ten(b):
    return TEN.get(bytes(b), b58(b))


def in_bang():
    dong = ["# Dia chi co dinh cua kich ban chuong 12 (so lieu minh hoa cua sach; 32 byte lap mot gia tri)",
            "# ten | byte lap | Base58"]
    for khoa, nhan in TEN.items():
        lap_lai = f"0x{khoa[0]:02X} x 32" if len(set(khoa)) == 1 else "(dia chi that)"
        dong.append(f"{nhan} | {lap_lai} | {b58(khoa)}")
    return dong


if __name__ == "__main__":
    print("\n".join(in_bang()))
