"""Ed25519 thuần Python theo RFC 8032 mục 5.1, chạy trên véc-tơ kiểm thử 1 (mục 7.1).

Tệp cài số học trên trường p = 2^255 - 19, phép cộng điểm, nén và giải nén điểm, sinh khóa,
ký và bốn biến thể của phép kiểm; in các giá trị trung gian để chạy tay, sau đó đối chiếu với
solders. Các tệp khác của chương (pda.py) nhập lại hàm giải nén ở đây.
Không dùng cho mục đích thật: mã không chạy trong thời gian hằng.
Chạy: python3 ed25519_tay.py > ket-qua/ed25519.txt"""
import hashlib
import os
import re

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RFC8032 = os.path.join(GOC, "refs", "txt", "rfc8032.txt")
SIMD0376 = os.path.join(GOC, "code-solana", "solana-improvement-documents", "proposals", "0376-verify-strict.md")

# Tham số của edwards25519 (RFC 8032 mục 5.1).
P = 2**255 - 19  # số nguyên tố của trường
L = 2**252 + 27742317777372353535851937790883648493  # bậc của nhóm con sinh bởi B
D = -121665 * pow(121666, -1, P) % P  # hệ số d của phương trình -x^2 + y^2 = 1 + d x^2 y^2
CAN_TRU_1 = pow(2, (P - 1) // 4, P)  # căn bậc hai của -1 trong F_p


def can_x(y, dau):
    """Tìm x sao cho (x, y) nằm trên đường cong và bit thấp của x bằng `dau`; trả None nếu
    x^2 = (y^2 - 1)/(d y^2 + 1) không có căn. Không kiểm trường hợp x = 0 với dau = 1."""
    x2 = (y * y - 1) * pow(D * y * y + 1, -1, P) % P
    x = pow(x2, (P + 3) // 8, P)  # ứng viên căn, RFC 8032 mục 5.1.3
    if (x * x - x2) % P != 0:
        x = x * CAN_TRU_1 % P
    if (x * x - x2) % P != 0:
        return None
    if x & 1 != dau:
        x = (P - x) % P
    return x


def giai_nen(b, chinh_tac=True):
    """Giải nén 32 byte thành điểm (X, Y, Z, T) ở tọa độ mở rộng, hoặc None.

    chinh_tac=True: quy tắc của RFC 8032 mục 5.1.3, loại y >= p và loại x = 0 kèm bit dấu 1.
    chinh_tac=False: quy tắc của curve25519-dalek 4.1.3 (edwards.rs:194-241) mà solana-address
    2.9.0 gọi: y được rút gọn mod p, bit dấu chỉ dùng để đổi dấu x, không loại trường hợp nào
    ngoài việc x^2 không có căn."""
    if len(b) != 32:
        return None
    so = int.from_bytes(b, "little")
    dau, y = so >> 255, so & (2**255 - 1)
    if chinh_tac and y >= P:
        return None
    y %= P
    x = can_x(y, dau)
    if x is None:
        return None
    if chinh_tac and x == 0 and dau == 1:
        return None
    return (x, y, 1, x * y % P)


def nen(diem):
    """Mã hóa điểm thành 32 byte: y little-endian, bit cao nhất là bit thấp của x."""
    X, Y, Z, _ = diem
    nghich = pow(Z, -1, P)
    x, y = X * nghich % P, Y * nghich % P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def cong(p1, p2):
    """Cộng hai điểm ở tọa độ mở rộng (công thức của RFC 8032 mục 5.1.4)."""
    X1, Y1, Z1, T1 = p1
    X2, Y2, Z2, T2 = p2
    a = (Y1 - X1) * (Y2 - X2) % P
    b = (Y1 + X1) * (Y2 + X2) % P
    c = 2 * T1 * T2 * D % P
    d = 2 * Z1 * Z2 % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f % P, g * h % P, f * g % P, e * h % P)


O = (0, 1, 1, 0)  # phần tử trung hòa


def nhan(k, diem):
    """Nhân vô hướng [k]diem bằng nhân đôi và cộng."""
    kq = O
    while k > 0:
        if k & 1:
            kq = cong(kq, diem)
        diem = cong(diem, diem)
        k >>= 1
    return kq


def bang(p1, p2):
    """So hai điểm ở tọa độ xạ ảnh."""
    return (p1[0] * p2[2] - p2[0] * p1[2]) % P == 0 and (p1[1] * p2[2] - p2[1] * p1[2]) % P == 0


def doi(diem):
    X, Y, Z, T = diem
    return ((P - X) % P, Y, Z, (P - T) % P)


B = giai_nen((4 * pow(5, -1, P) % P).to_bytes(32, "little"))  # điểm cơ sở: y = 4/5, x dương


def bac_nho(diem):
    """Điểm có bậc là ước của 8 (đồng thừa số)."""
    return bang(nhan(8, diem), O)


def sha512_so(*phan):
    return int.from_bytes(hashlib.sha512(b"".join(phan)).digest(), "little")


def mo_rong_khoa(hat_giong):
    """RFC 8032 mục 5.1.5: băm hạt giống, kẹp 32 byte đầu thành vô hướng a, giữ 32 byte sau."""
    bam = hashlib.sha512(hat_giong).digest()
    a = int.from_bytes(bam[:32], "little")
    a &= (1 << 254) - 8  # xóa ba bit thấp và bit 255
    a |= 1 << 254  # đặt bit 254
    return a, bam[32:]


def khoa_cong_khai(hat_giong):
    a, _ = mo_rong_khoa(hat_giong)
    return nen(nhan(a, B))


def ky(hat_giong, thong_diep):
    """RFC 8032 mục 5.1.6. Trả về chữ ký 64 byte và các giá trị trung gian."""
    a, tien_to = mo_rong_khoa(hat_giong)
    A = nen(nhan(a, B))
    r = sha512_so(tien_to, thong_diep) % L
    R = nen(nhan(r, B))
    h = sha512_so(R, A, thong_diep) % L
    S = (r + h * a) % L
    return R + S.to_bytes(32, "little"), {"a": a, "tien_to": tien_to, "r": r, "h": h, "S": S}


def kiem(khoa, thong_diep, chu_ky, kieu):
    """Kiểm chữ ký theo một trong bốn quy tắc.

    "tu-do":  không ràng buộc S (đọc S như số 256 bit), phương trình [S]B = R + [h]A.
    "rfc":    RFC 8032 mục 5.1.7: S < L, giải nén chính tắc, phương trình không nhân 8.
    "strict": như verify_dalek của solana-ed25519 0.2.4 (ed_sigs/verification_key.rs:396-428):
              giải nén A kiểu dalek, loại A bậc nhỏ, loại R bậc nhỏ, S < L, sau đó so 32 byte
              của [S]B - [h]A với R.
    "nhan-8": phương trình [8][S]B = [8]R + [8][h]A, S < L, giải nén kiểu dalek."""
    if len(chu_ky) != 64:
        return False
    R_byte, S = chu_ky[:32], int.from_bytes(chu_ky[32:], "little")
    chinh_tac = kieu == "rfc"
    A = giai_nen(khoa, chinh_tac)
    if A is None:
        return False
    if kieu == "strict" and bac_nho(A):
        return False
    R = giai_nen(R_byte, chinh_tac)
    if R is None:
        return False
    if kieu == "strict" and bac_nho(R):
        return False
    if kieu != "tu-do" and S >= L:
        return False
    h = sha512_so(R_byte, khoa, thong_diep) % L
    if kieu == "strict":
        return nen(cong(nhan(S, B), nhan(h, doi(A)))) == R_byte
    trai, phai = nhan(S, B), cong(R, nhan(h, A))
    if kieu == "nhan-8":
        trai, phai = nhan(8, trai), nhan(8, phai)
    return bang(trai, phai)


def doc_vecto_1():
    """Đọc véc-tơ kiểm thử 1 của RFC 8032 mục 7.1 từ bản văn bản của RFC."""
    van = open(RFC8032, encoding="utf-8").read()
    khoi = van[van.index("-----TEST 1"):van.index("-----TEST 2")]

    def truong(ten, ke):
        doan = khoi[khoi.index(ten):khoi.index(ke)] if ke else khoi[khoi.index(ten):]
        return bytes.fromhex("".join(re.findall(r"^\s+([0-9a-f]{2,})\s*$", doan, re.M)))

    return truong("SECRET KEY:", "PUBLIC KEY:"), truong("PUBLIC KEY:", "MESSAGE"), b"", truong("SIGNATURE:", None)


def tam_diem_bac_nho():
    """Tám điểm của nhóm con xoắn: tìm một điểm bậc 8 bằng cách nhân L vào một điểm bất kỳ,
    sau đó lấy các bội 0..7 của điểm đó. Trả về danh sách (bội, bậc, mã hóa)."""
    y = 2
    while True:
        diem = giai_nen(y.to_bytes(32, "little"))
        if diem is not None:
            T = nhan(L, diem)
            if not bang(nhan(4, T), O):  # bậc đúng bằng 8
                break
        y += 1
    kq = []
    for k in range(8):
        Q = nhan(k, T)
        bac = next(n for n in (1, 2, 4, 8) if bang(nhan(n, Q), O))
        kq.append((k, bac, nen(Q)))
    return y, kq


def doc_bac_nho_simd0376():
    """Tám mã hóa chính tắc của điểm bậc nhỏ trong mục Test Vectors của SIMD-0376."""
    dong = open(SIMD0376, encoding="utf-8").read().splitlines()
    kq = {}
    for i, d in enumerate(dong, 1):
        m = re.match(r"^([0-9a-f]{64})\s+\(order (\d)\)", d)
        if m:
            kq[m.group(1)] = (int(m.group(2)), i)
    return kq


if __name__ == "__main__":
    from solders.keypair import Keypair
    from solders.pubkey import Pubkey
    from solders.signature import Signature

    print("# Ed25519 thuan Python theo RFC 8032 muc 5.1; vec-to kiem thu 1 (muc 7.1), thong diep rong")
    print("p =", P)
    print("L =", L)
    print("d =", D)
    print("B (nen) =", nen(B).hex())
    print("kiem [L]B = O:", bang(nhan(L, B), O))

    hat_giong, A_rfc, M, ck_rfc = doc_vecto_1()
    print("\n== 1. Sinh khoa (muc 5.1.5)")
    a, tien_to = mo_rong_khoa(hat_giong)
    A = khoa_cong_khai(hat_giong)
    print("hat giong (khoa bi mat) =", hat_giong.hex())
    print("SHA-512(hat giong)      =", hashlib.sha512(hat_giong).hexdigest())
    print("vo huong a (da kep)     =", a)
    print("a (32 byte LE)          =", a.to_bytes(32, "little").hex())
    print("tien to (32 byte sau)   =", tien_to.hex())
    print("A = [a]B (nen)          =", A.hex())
    print("khop khoa cong khai cua RFC:", A == A_rfc)

    print("\n== 2. Ky (muc 5.1.6)")
    ck, tg = ky(hat_giong, M)
    R_byte, S = ck[:32], tg["S"]
    print("r = SHA-512(tien to || M) mod L =", tg["r"])
    print("R = [r]B (nen)                  =", R_byte.hex())
    print("h = SHA-512(R || A || M) mod L  =", tg["h"])
    print("h (hex)                         =", format(tg["h"], "064x"))
    print("S = (r + h*a) mod L             =", S)
    print("S (32 byte LE)                  =", ck[32:].hex())
    print("chu ky R || S                   =", ck.hex())
    print("khop chu ky cua RFC:", ck == ck_rfc)

    print("\n== 3. Kiem (muc 5.1.7): [S]B = R + [h]A")
    trai = nhan(S, B)
    hA = nhan(tg["h"], giai_nen(A))
    phai = cong(giai_nen(R_byte), hA)
    print("[S]B (nen)     =", nen(trai).hex())
    print("[h]A (nen)     =", nen(hA).hex())
    print("R + [h]A (nen) =", nen(phai).hex())
    print("hai ve bang nhau:", bang(trai, phai))
    for kieu in ("tu-do", "rfc", "strict", "nhan-8"):
        print(f"kiem kieu {kieu:7}:", kiem(A, M, ck, kieu))

    print("\n== 4. Doi chieu voi solders (Keypair.from_seed, sign_message)")
    kp = Keypair.from_seed(hat_giong)
    print("khoa cong khai solders =", bytes(kp.pubkey()).hex(), "| khop:", bytes(kp.pubkey()) == A)
    print("khoa cong khai base58  =", kp.pubkey())
    ck_solders = bytes(kp.sign_message(M))
    print("chu ky solders khop    :", ck_solders == ck)
    print("Signature.verify       :", Signature.from_bytes(ck).verify(kp.pubkey(), M))
    day_du = bytes(kp)
    print("Keypair 64 byte        =", day_du.hex())
    print("32 byte dau = hat giong:", day_du[:32] == hat_giong, "| 32 byte sau = khoa cong khai:", day_du[32:] == A)

    print("\n== 5. Tinh de uon: S' = S + L")
    S2 = S + L
    ck2 = R_byte + S2.to_bytes(32, "little")
    print("S' = S + L      =", S2)
    print("S' (32 byte LE) =", ck2[32:].hex())
    print("S' < 2^253:", S2 < 2**253, "| ba bit cao cua byte cuoi:", format(ck2[63] >> 5, "03b"))
    for kieu in ("tu-do", "rfc", "strict", "nhan-8"):
        print(f"kiem kieu {kieu:7}:", kiem(A, M, ck2, kieu))
    print("solders Signature.verify:", Signature.from_bytes(ck2).verify(kp.pubkey(), M))
    # S' = S + L đặt bit 253 chỉ khi S >= 2^253 - L; đếm số S như vậy trong [0, L).
    so_s = L - (2**253 - L)
    print("so S trong [0, L) ma S + L >= 2^253:", so_s, f"(xap xi 2^{so_s.bit_length() - 1}, ti le 2^-{L.bit_length() - so_s.bit_length()})")

    print("\n== 6. Tam diem bac nho")
    y0, tam = tam_diem_bac_nho()
    simd = doc_bac_nho_simd0376()
    print(f"diem bac 8 lay tu [L]P voi P co y = {y0}")
    for k, bac, ma in tam:
        co = simd.get(ma.hex())
        ghi = f"SIMD-0376 dong {co[1]}, bac {co[0]}" if co else "khong co trong SIMD-0376"
        print(f"[{k}]T bac {bac}: {ma.hex()} | 8P = O: {bac_nho(giai_nen(ma))} | "
              f"solders is_on_curve: {Pubkey.from_bytes(ma).is_on_curve()} | {ghi}")
    print("tap ma hoa khop tam dong cua SIMD-0376:", {m.hex() for _, _, m in tam} == set(simd))
    print("dia chi 32 byte 0 (System Program) la ma hoa cua diem bac:",
          next(b for _, b, m in tam if m == bytes(32)))

    print("\n== 7. Chu ky gia voi khoa bac nho")
    A0 = nen(O)  # khóa là phần tử trung hòa
    ck0 = nen(O) + bytes(32)  # R = O, S = 0
    tin = b"thong diep bat ky"
    print("A = R =", A0.hex(), "; S = 0 ; thong diep =", tin)
    for kieu in ("tu-do", "rfc", "strict", "nhan-8"):
        print(f"kiem kieu {kieu:7}:", kiem(A0, tin, ck0, kieu))
    print("solders Signature.verify:", Signature.from_bytes(ck0).verify(Pubkey.from_bytes(A0), tin))

    print("\n== 8. Ma hoa khong chinh tac (y >= p)")
    for them in range(19):
        ma = (P + them).to_bytes(32, "little")
        rfc, dalek = giai_nen(ma, True), giai_nen(ma, False)
        if dalek is not None:
            print(f"y = p + {them:2}: {ma.hex()} | RFC: {'nhan' if rfc else 'loai'} | dalek: nhan"
                  f" | bac nho: {bac_nho(dalek)} | solders is_on_curve: {Pubkey.from_bytes(ma).is_on_curve()}")
    am0 = (1 | (1 << 255)).to_bytes(32, "little")
    print("x = 0 kem bit dau 1:", am0.hex(), "| RFC:", "nhan" if giai_nen(am0, True) else "loai",
          "| dalek:", "nhan" if giai_nen(am0, False) else "loai",
          "| solders is_on_curve:", Pubkey.from_bytes(am0).is_on_curve())
