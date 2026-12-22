"""LtHash (băm đồng cấu trên dàn) thuần Python, băm một tài khoản và băm của Bank.

Cài lại LtHash::with, mix_in, mix_out, checksum (agave/lattice-hash/src/lt_hash.rs:28-57),
lt_hash_account_with_hasher và write_account_hash_input (agave/accounts-db/src/accounts_db.rs:
3027-3039, 3059-3070), process (agave/runtime/src/bank/accounts_lt_hash.rs:423-438) và đoạn
đầu của hash_internal_state (agave/runtime/src/bank.rs:5592-5607). Véc-tơ đối chiếu được đọc
thẳng từ kiểm thử test_hello_world trong lt_hash.rs. Tài khoản và đầu vào băm Bank là số liệu
minh họa tự đặt, không phải dữ liệu của mạng.
Chạy: python3 lthash.py > ket-qua/lthash.txt"""
import hashlib
import os
import re
import struct

import base58
import blake3

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
LT_HASH_RS = os.path.join(GOC, "code-solana", "agave", "lattice-hash", "src", "lt_hash.rs")
SO_PHAN_TU = 1024  # LtHash::NUM_ELEMENTS, lt_hash.rs:16
MOD = 1 << 16


def lthash(du_lieu):
    """LtHash::with: BLAKE3 ở chế độ XOF, lấy 2048 byte, đọc thành 1024 số u16 little-endian."""
    xof = blake3.blake3(du_lieu).digest(length=2 * SO_PHAN_TU)
    return list(struct.unpack(f"<{SO_PHAN_TU}H", xof))


def don_vi(n=SO_PHAN_TU):
    return [0] * n


def mix_in(a, b):
    """Cộng từng phần tử mod 2^16 (wrapping_add)."""
    return [(x + y) % MOD for x, y in zip(a, b)]


def mix_out(a, b):
    """Trừ từng phần tử mod 2^16 (wrapping_sub)."""
    return [(x - y) % MOD for x, y in zip(a, b)]


def thanh_byte(a):
    return struct.pack(f"<{len(a)}H", *a)


def checksum(a):
    """BLAKE3 32 byte của 2048 byte."""
    return blake3.blake3(thanh_byte(a)).digest()


def dau_vao_tai_khoan(lamports, data, executable, owner, pubkey):
    """Thứ tự trường của write_account_hash_input; không có rent_epoch."""
    return struct.pack("<Q", lamports) + data + bytes([1 if executable else 0]) + owner + pubkey


def lthash_tai_khoan(tk):
    """lt_hash_account_with_hasher: tài khoản 0 lamport cho phần tử đơn vị."""
    if tk["lamports"] == 0:
        return don_vi()
    return lthash(dau_vao_tai_khoan(tk["lamports"], tk["data"], tk["executable"], tk["owner"], tk["pubkey"]))


def xu_ly(tich_luy, truoc, sau):
    """process: trộn ra phiên bản trước (nếu có), trộn vào phiên bản sau (nếu có)."""
    if truoc is not None:
        tich_luy = mix_out(tich_luy, lthash_tai_khoan(truoc))
    if sau is not None:
        tich_luy = mix_in(tich_luy, lthash_tai_khoan(sau))
    return tich_luy


def bam_bank(bam_cha, so_chu_ky, blockhash_cuoi, lt):
    """Hai lần SHA-256 của hash_internal_state (chưa kể dữ liệu hard fork)."""
    buoc_1 = hashlib.sha256(bam_cha + struct.pack("<Q", so_chu_ky) + blockhash_cuoi).digest()
    return buoc_1, hashlib.sha256(buoc_1 + thanh_byte(lt)).digest()


def doc_vecto_kiem_thu():
    """Đọc test_hello_world: trả về danh sách (đầu vào, 1024 số, checksum, dòng của mảng, dòng checksum)."""
    dong = open(LT_HASH_RS, encoding="utf-8").read().split("\n")
    van = "\n".join(dong)

    def mang(ten, mau):
        dau = van.index(f"let expected_{ten} = ")
        cuoi = van.index("]);", dau)
        so_dong = van.count("\n", 0, dau) + 1
        return [int(x, 0) for x in re.findall(mau, van[van.index("[", dau):cuoi])], so_dong

    cap = re.findall(r'\("([^"]+)", expected_(\w+)_lt_hash, expected_\w+_checksum\)', van)
    kq = []
    for dau_vao, ten in cap:
        so, d1 = mang(f"{ten}_lt_hash", r"0x[0-9a-f]{4}")
        ck, d2 = mang(f"{ten}_checksum", r"\d+")
        kq.append((dau_vao, so, bytes(ck), d1, d2))
    dong_test = next(i for i, d in enumerate(dong, 1) if "fn test_hello_world" in d)
    return kq, dong_test


def hex4(a):
    return "[" + ", ".join(f"{x:04x}" for x in a) + "]"


if __name__ == "__main__":
    print("# LtHash thuan Python (blake3", blake3.__version__ + "); 1024 phan tu u16, mod 2^16")

    print("\n== 1. Doi chieu voi kiem thu test_hello_world cua agave/lattice-hash/src/lt_hash.rs")
    vecto, dong_test = doc_vecto_kiem_thu()
    print("ham kiem thu o dong", dong_test)
    for dau_vao, mong_doi, ck_mong_doi, d1, d2 in vecto:
        tinh = lthash(dau_vao.encode())
        print(f'"{dau_vao}": 4 phan tu dau = {hex4(tinh[:4])}, phan tu cuoi = {tinh[-1]:04x}')
        print(f"   khop 1024 phan tu (mang o dong {d1}): {tinh == mong_doi} ({len(mong_doi)} so)")
        print(f"   checksum = {checksum(tinh).hex()}")
        print(f"   checksum base58 = {base58.b58encode(checksum(tinh)).decode()}")
        print(f"   khop checksum (dong {d2}): {checksum(tinh) == ck_mong_doi}")

    print("\n== 2. Vi du thu nho: 4 phan tu mod 2^16 (so tu dat de tinh tay)")
    lam = [0xFFFF, 0x0001, 0x8000, 0x1234]
    a = [0x0002, 0xFFFF, 0x8000, 0x0001]
    b = [0x0010, 0x0020, 0x0030, 0xF000]
    print("Lambda =", hex4(lam))
    print("H(a)   =", hex4(a))
    print("H(b)   =", hex4(b))
    la = mix_in(lam, a)
    print("Lambda + H(a)        =", hex4(la), f"(0xffff + 0x0002 = {(0xFFFF + 2) % MOD:#06x}; 0x8000 + 0x8000 = {(0x8000 + 0x8000) % MOD:#06x})")
    lab = mix_in(la, b)
    lba = mix_in(mix_in(lam, b), a)
    print("Lambda + H(a) + H(b) =", hex4(lab))
    print("Lambda + H(b) + H(a) =", hex4(lba), "| giao hoan:", lab == lba)
    print("(...) - H(a)         =", hex4(mix_out(lab, a)), "| bang Lambda + H(b):", mix_out(lab, a) == mix_in(lam, b))
    print("(...) - H(a) - H(b)  =", hex4(mix_out(mix_out(lab, a), b)), "| tro ve Lambda:", mix_out(mix_out(lab, a), b) == lam)
    print("0x0001 - 0x0002 mod 2^16 =", f"{(1 - 2) % MOD:#06x}")

    print("\n== 3. Tinh chat nhom tren ban du 1024 phan tu")
    h, w = lthash(b"hello"), lthash(b"world!")
    print("giao hoan  H(hello) + H(world!) = H(world!) + H(hello):", mix_in(h, w) == mix_in(w, h))
    print("nghich dao (H(hello) + H(world!)) - H(world!) = H(hello):", mix_out(mix_in(h, w), w) == h)
    print("don vi     H(hello) + 0 = H(hello):", mix_in(h, don_vi()) == h)
    print("checksum cua phan tu don vi =", base58.b58encode(checksum(don_vi())).decode())

    print("\n== 4. Bam tai khoan (so lieu MINH HOA, khong phai du lieu mang)")
    SYSTEM = bytes(32)
    chu = hashlib.sha256(b"chuong trinh minh hoa").digest()  # owner giả định
    tk = [
        {"ten": "A", "pubkey": hashlib.sha256(b"tai khoan A").digest(), "lamports": 1_000_000_000, "data": b"", "executable": False, "owner": SYSTEM},
        {"ten": "B", "pubkey": hashlib.sha256(b"tai khoan B").digest(), "lamports": 2_039_280, "data": bytes(range(8)), "executable": False, "owner": chu},
        {"ten": "C", "pubkey": hashlib.sha256(b"tai khoan C").digest(), "lamports": 0, "data": b"", "executable": False, "owner": SYSTEM},
    ]
    for t in tk:
        dv = dau_vao_tai_khoan(t["lamports"], t["data"], t["executable"], t["owner"], t["pubkey"])
        hh = lthash_tai_khoan(t)
        print(f"tai khoan {t['ten']}: pubkey {base58.b58encode(t['pubkey']).decode()}, {t['lamports']} lamport, data {len(t['data'])} byte")
        print(f"   dau vao bam {len(dv)} byte = lamports {dv[:8].hex()} || data {t['data'].hex() or '(rong)'} || executable {dv[8 + len(t['data']):9 + len(t['data'])].hex()} || owner || pubkey")
        print(f"   LtHash 4 phan tu dau = {hex4(hh[:4])}", "(phan tu don vi vi 0 lamport)" if t["lamports"] == 0 else "")
    trang_thai = don_vi()
    for t in tk:
        trang_thai = xu_ly(trang_thai, None, t)
    print("Lambda (A, B, C) 4 phan tu dau =", hex4(trang_thai[:4]), "; checksum =", base58.b58encode(checksum(trang_thai)).decode())
    nguoc = don_vi()
    for t in reversed(tk):
        nguoc = xu_ly(nguoc, None, t)
    print("tron theo thu tu C, B, A cho cung ket qua:", nguoc == trang_thai)

    print("\n== 5. Cap nhat: A chuyen 250.000.000 lamport cho C")
    a_sau = dict(tk[0], lamports=tk[0]["lamports"] - 250_000_000)
    c_sau = dict(tk[2], lamports=250_000_000)
    moi = xu_ly(xu_ly(trang_thai, tk[0], a_sau), tk[2], c_sau)
    print("H(A truoc) 4 phan tu dau =", hex4(lthash_tai_khoan(tk[0])[:4]))
    print("H(A sau)   4 phan tu dau =", hex4(lthash_tai_khoan(a_sau)[:4]))
    print("H(C truoc) 4 phan tu dau =", hex4(lthash_tai_khoan(tk[2])[:4]))
    print("H(C sau)   4 phan tu dau =", hex4(lthash_tai_khoan(c_sau)[:4]))
    print("Lambda' = Lambda - H(A truoc) + H(A sau) - H(C truoc) + H(C sau), 4 phan tu dau =", hex4(moi[:4]))
    tu_dau = don_vi()
    for t in (a_sau, tk[1], c_sau):
        tu_dau = xu_ly(tu_dau, None, t)
    print("bang ket qua tinh lai tu dau tren ba tai khoan moi:", moi == tu_dau)
    print("checksum Lambda' =", base58.b58encode(checksum(moi)).decode())

    print("\n== 6. Bam cua Bank theo hash_internal_state (dau vao MINH HOA)")
    bam_cha = hashlib.sha256(b"bam cha minh hoa").digest()
    blockhash = hashlib.sha256(b"blockhash cuoi minh hoa").digest()
    so_chu_ky = 3
    b1, b2 = bam_bank(bam_cha, so_chu_ky, blockhash, moi)
    print("bam cha        =", base58.b58encode(bam_cha).decode())
    print("so chu ky      =", so_chu_ky, "->", struct.pack("<Q", so_chu_ky).hex())
    print("blockhash cuoi =", base58.b58encode(blockhash).decode())
    print("buoc 1: SHA-256(bam cha || so chu ky || blockhash cuoi) [72 byte] =", b1.hex())
    print(f"buoc 2: SHA-256(buoc 1 || {len(thanh_byte(moi))} byte LtHash) [{32 + len(thanh_byte(moi))} byte] =", b2.hex())
    print("bam Bank (base58) =", base58.b58encode(b2).decode())
    print("neu dung checksum 32 byte thay cho 2048 byte thi ra bam khac:",
          hashlib.sha256(b1 + checksum(moi)).digest() != b2)
