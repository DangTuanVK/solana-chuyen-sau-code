"""LtHash thuần Python cho chương 11: cài lại của sách, đối chiếu với véc-tơ kiểm thử có sẵn của Agave.

Cài lại: LtHash::with, mix_in, mix_out, checksum (agave:lattice-hash/src/lt_hash.rs:28-57); hàm băm là BLAKE3 ở chế độ
đầu ra dài (XOF), lấy 2.048 byte và đọc thành 1.024 số u16, byte thấp trước. Véc-tơ đối chiếu được đọc thẳng từ kiểm
thử test_hello_world của chính tệp lt_hash.rs (hai đầu vào "hello" và "world!", mỗi đầu vào 1.024 số và một checksum).
Các chương trình khác của chương nhập hàm từ đây. Chương 2 có bản tương tự (code/ch2/lthash.py); phần 4 so hai bản.
Chạy: python3 lthash.py > ket-qua/lthash.txt"""
import os
import re
import struct

import base58
import blake3

import hang_so as H

SO_PHAN_TU = H.SO_PHAN_TU
MOD = 1 << 16
LT_HASH_RS = H.duong_dan("agave:lattice-hash/src/lt_hash.rs")


def lthash(du_lieu):
    """LtHash::with: BLAKE3 XOF 2.048 byte -> 1.024 số u16 little-endian."""
    return list(struct.unpack(f"<{SO_PHAN_TU}H", blake3.blake3(du_lieu).digest(length=2 * SO_PHAN_TU)))


def don_vi(n=SO_PHAN_TU):
    return [0] * n


def mix_in(a, b):
    return [(x + y) % MOD for x, y in zip(a, b)]


def mix_out(a, b):
    return [(x - y) % MOD for x, y in zip(a, b)]


def thanh_byte(a):
    return struct.pack(f"<{len(a)}H", *a)


def checksum(a):
    return blake3.blake3(thanh_byte(a)).digest()


def b58(b):
    return base58.b58encode(b).decode()


def hex4(a):
    return "[" + ", ".join(f"{x:04x}" for x in a) + "]"


def doc_vecto_kiem_thu():
    """Đọc test_hello_world: danh sách (đầu vào, 1.024 số, checksum, dòng của mảng, dòng của checksum) và dòng của hàm."""
    dong = open(LT_HASH_RS, encoding="utf-8").read().split("\n")
    van = "\n".join(dong)

    def mang(ten, mau):
        dau = van.index(f"let expected_{ten} = ")
        cuoi = van.index("]);", dau)
        return [int(x, 0) for x in re.findall(mau, van[van.index("[", dau):cuoi])], van.count("\n", 0, dau) + 1

    kq = []
    for dau_vao, ten in re.findall(r'\("([^"]+)", expected_(\w+)_lt_hash, expected_\w+_checksum\)', van):
        cac_so, d1 = mang(f"{ten}_lt_hash", r"0x[0-9a-f]{4}")
        ck, d2 = mang(f"{ten}_checksum", r"\d+")
        kq.append((dau_vao, cac_so, bytes(ck), d1, d2))
    return kq, next(i for i, d in enumerate(dong, 1) if "fn test_hello_world" in d)


def kiem_vecto():
    """Dừng chương trình nếu bản Python lệch véc-tơ của Agave. Trả về số véc-tơ đã khớp."""
    vecto, _ = doc_vecto_kiem_thu()
    for dau_vao, mong_doi, ck, _, _ in vecto:
        tinh = lthash(dau_vao.encode())
        if tinh != mong_doi or checksum(tinh) != ck or len(mong_doi) != SO_PHAN_TU:
            raise SystemExit(f"LECH vecto kiem thu LtHash voi dau vao {dau_vao!r}")
    return len(vecto)


if __name__ == "__main__":
    print("# LtHash: CAI LAI CUA SACH bang Python (goi blake3", blake3.__version__ + "), doi chieu voi vecto kiem thu cua Agave.")
    print(f"# quy tac: agave:lattice-hash/src/lt_hash.rs:28-57 (with, mix_in, mix_out, checksum); {H.nguon('LtHash::NUM_ELEMENTS')} "
          f"(1.024 phan tu); SIMD-0215 dong 80-89")
    print("# dau vao la hai chuoi cua kiem thu test_hello_world; khong co so ngau nhien.")

    print("\n## 1. Doi chieu voi test_hello_world")
    vecto, dong_test = doc_vecto_kiem_thu()
    print(f"ham kiem thu o agave:lattice-hash/src/lt_hash.rs:{dong_test}")
    for dau_vao, mong_doi, ck, d1, d2 in vecto:
        tinh = lthash(dau_vao.encode())
        print(f'"{dau_vao}": 4 phan tu dau = {hex4(tinh[:4])}, 4 phan tu cuoi = {hex4(tinh[-4:])}')
        print(f"   khop {len(mong_doi)} phan tu (mang o dong {d1}): {tinh == mong_doi}")
        print(f"   checksum = {checksum(tinh).hex()}")
        print(f"   checksum Base58 = {b58(checksum(tinh))}; khop mang 32 byte o dong {d2}: {checksum(tinh) == ck}")
    print("so vecto khop:", kiem_vecto())

    print("\n## 2. Che do dau ra dai (XOF) cua BLAKE3")
    x = blake3.blake3(b"hello")
    dai = x.digest(length=2 * SO_PHAN_TU)
    print(f"so byte lay ra = {len(dai)} = 2 x {SO_PHAN_TU}")
    print("32 byte dau cua dau ra dai trung voi ma bam BLAKE3 32 byte thuong:", dai[:32] == x.digest())
    print("64 byte dau la tien to cua 2048 byte:", x.digest(length=64) == dai[:64])
    print(f"hai byte dau {dai[:2].hex()} doc byte thap truoc thanh phan tu dau {struct.unpack('<H', dai[:2])[0]:04x}; "
          f"doc byte cao truoc se la {struct.unpack('>H', dai[:2])[0]:04x} (khong khop kiem thu)")

    print("\n## 3. Tinh chat nhom tren 1.024 phan tu")
    h, w = lthash(b"hello"), lthash(b"world!")
    print("giao hoan  h(hello) + h(world!) = h(world!) + h(hello):", mix_in(h, w) == mix_in(w, h))
    print("ket hop    (h + w) + h = h + (w + h):", mix_in(mix_in(h, w), h) == mix_in(h, mix_in(w, h)))
    print("nghich dao (h(hello) + h(world!)) - h(world!) = h(hello):", mix_out(mix_in(h, w), w) == h)
    print("don vi     h(hello) + 0 = h(hello):", mix_in(h, don_vi()) == h)
    print("checksum cua phan tu don vi (Base58) =", b58(checksum(don_vi())))
    tran = sum(1 for a, b in zip(h, w) if a + b >= MOD)
    print(f"so toa do bi tran khi cong h(hello) + h(world!): {tran} / {SO_PHAN_TU}")

    print("\n## 4. So voi ban cua chuong 2 (code/ch2/ket-qua/lthash.txt)")
    tep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ch2", "ket-qua", "lthash.txt")
    if os.path.exists(tep):
        van = open(tep, encoding="utf8").read()
        for dau_vao, _, _, _, _ in vecto:
            print(f'checksum Base58 cua "{dau_vao}" co trong tep cua chuong 2:', b58(checksum(lthash(dau_vao.encode()))) in van)
    else:
        print("khong co tep cua chuong 2, bo qua")
