"""Mã hóa bitmap người ký của chứng chỉ, viết lại theo crate solana-signer-store
(sdk:signer-store/src/lib.rs: encode_base2 dòng 78-94, encode_base3 dòng 101-158 ở nhánh chính; bản 0.1.0 mà Agave ghim
có hai hàm này giống hệt, ở dòng 76-92 và 99-156).

base2: 1 byte phiên bản (0) + 2 byte số bit (u16, little-endian) + các byte của vectơ bit, bit thứ i nằm ở byte i // 8,
       vị trí i % 8 (Lsb0).
base3: 1 byte phiên bản (1) + 2 byte số bit + ceil(n / 5) byte; mỗi byte chứa 5 chữ số tam phân, chữ số của rank i
       (0: không ký, 1: ký phiếu chính, 2: ký phiếu dự phòng) có trọng số 3^(i mod 5).

Mô đun dùng chung cho pool.py và kich_thuoc_day.py; chạy trực tiếp thì in vài ví dụ."""
from hang_so import (BITMAP_BASE2, BITMAP_BASE3, BITMAP_BYTE_DO_DAI, BITMAP_BYTE_PHIEN_BAN,
                     CHU_SO_TAM_PHAN_MOI_BYTE)

DAU_BITMAP = BITMAP_BYTE_PHIEN_BAN + BITMAP_BYTE_DO_DAI


def vecto_bit(ranks):
    """Tập rank -> danh sách bool đã cắt tới bit 1 cuối cùng (aggregate_accumulator.rs:107-109)."""
    if not ranks:
        return []
    n = max(ranks) + 1
    return [i in ranks for i in range(n)]


def encode_base2(bits):
    n = len(bits)
    assert n <= 0xFFFF
    du_lieu = bytearray((n + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            du_lieu[i // 8] |= 1 << (i % 8)
    return bytes([BITMAP_BASE2]) + n.to_bytes(2, "little") + bytes(du_lieu)


def encode_base3(chinh, du_phong):
    assert len(chinh) == len(du_phong)
    n = len(chinh)
    kq = bytearray([BITMAP_BASE3]) + n.to_bytes(2, "little")
    for dau in range(0, n, CHU_SO_TAM_PHAN_MOI_BYTE):
        gia_tri = 0
        for i in reversed(range(dau, min(dau + CHU_SO_TAM_PHAN_MOI_BYTE, n))):
            assert not (chinh[i] and du_phong[i]), "(true, true) khong hop le"
            gia_tri = gia_tri * 3 + (1 if chinh[i] else 2 if du_phong[i] else 0)
        kq.append(gia_tri)
    return bytes(kq)


def decode(du_lieu):
    """Trả ('base2', bits) hoặc ('base3', chinh, du_phong)."""
    phien_ban, n, than = du_lieu[0], int.from_bytes(du_lieu[1:3], "little"), du_lieu[3:]
    if phien_ban == BITMAP_BASE2:
        assert len(than) == (n + 7) // 8
        return "base2", [bool(than[i // 8] >> (i % 8) & 1) for i in range(n)]
    assert phien_ban == BITMAP_BASE3 and len(than) == -(-n // CHU_SO_TAM_PHAN_MOI_BYTE)
    chinh, du_phong = [], []
    for i in range(n):
        chu_so = than[i // CHU_SO_TAM_PHAN_MOI_BYTE] // 3 ** (i % CHU_SO_TAM_PHAN_MOI_BYTE) % 3
        chinh.append(chu_so == 1)
        du_phong.append(chu_so == 2)
    return "base3", chinh, du_phong


def kich_thuoc_base2(n):
    return DAU_BITMAP + (n + 7) // 8


def kich_thuoc_base3(n):
    return DAU_BITMAP + -(-n // CHU_SO_TAM_PHAN_MOI_BYTE)


def bitmap_base2(ranks):
    return encode_base2(vecto_bit(ranks))


def bitmap_base3(ranks_chinh, ranks_du_phong):
    """Hai tập rank -> bitmap base3; độ dài = bit 1 cuối cùng của cả hai + 1 (aggregate_accumulator.rs:161-165)."""
    n = max(list(ranks_chinh) + list(ranks_du_phong)) + 1
    return encode_base3([i in ranks_chinh for i in range(n)], [i in ranks_du_phong for i in range(n)])


def hex_byte(b):
    return " ".join(f"{x:02x}" for x in b)


if __name__ == "__main__":
    for ranks in ({0, 1, 2}, {0, 1, 2, 3}, {0, 2, 4}, {4}):
        b = bitmap_base2(ranks)
        assert decode(b) == ("base2", vecto_bit(ranks))
        print(f"base2 rank {sorted(ranks)}: {hex_byte(b)}  ({len(b)} byte)")
    for chinh, phu in (({3, 4}, {0, 1}), ({0, 1}, {2}), ({0, 1}, {3}), (set(), {0, 1, 2})):
        b = bitmap_base3(chinh, phu)
        loai, c, p = decode(b)
        assert {i for i, x in enumerate(c) if x} == chinh and {i for i, x in enumerate(p) if x} == phu
        print(f"base3 chinh {sorted(chinh)}, du phong {sorted(phu)}: {hex_byte(b)}  ({len(b)} byte; byte cuoi = {b[-1]})")
