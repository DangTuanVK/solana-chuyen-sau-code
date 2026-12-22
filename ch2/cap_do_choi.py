"""Mô hình ghép cặp thu nhỏ để tính tay phép gộp chữ ký BLS và tấn công khóa giả mạo.

KHÔNG AN TOÀN, chỉ để minh họa. Hai nhóm nguồn đều là nhóm cộng Z_q với phần tử sinh 1; nhóm
đích là nhóm con bậc q của Z_p^* sinh bởi g. "Ghép cặp" là e(x, y) = g^(x*y) mod p, song tuyến
tính vì số mũ nhân với nhau. Trong mô hình này khóa công khai pk = sk * 1 bằng chính khóa bí
mật (lôgarit rời rạc trong Z_q là phép chia), nên mô hình chỉ cho thấy đại số của phép gộp,
không cho thấy độ khó.
Chạy: python3 cap_do_choi.py > ket-qua/cap_do_choi.txt"""
import hashlib

P_MOD = 23  # mô-đun của nhóm đích
Q = 11  # bậc nguyên tố của ba nhóm
G = 2  # phần tử sinh của nhóm con bậc 11 trong Z_23^*
G1 = 1  # phần tử sinh của nhóm nguồn (Z_11, +)
NHAN_KY = b"ky:"  # thẻ tách miền của chữ ký
NHAN_POP = b"pop:"  # thẻ tách miền của bằng chứng sở hữu


def e(x, y):
    """Ghép cặp đồ chơi: e(x, y) = g^(x*y) mod p."""
    return pow(G, (x * y) % Q, P_MOD)


def bam_vao_nhom(nhan, du_lieu):
    """Băm vào Z_q \\ {0}: (SHA-256(nhãn || dữ liệu) mod (q - 1)) + 1."""
    return int.from_bytes(hashlib.sha256(nhan + du_lieu).digest(), "big") % (Q - 1) + 1


def khoa_cong_khai(sk):
    return sk * G1 % Q


def ky(sk, m):
    """sigma = sk * H(m)."""
    return sk * bam_vao_nhom(NHAN_KY, m) % Q


def kiem(pk, m, sigma):
    """e(pk, H(m)) = e(g1, sigma)."""
    return e(pk, bam_vao_nhom(NHAN_KY, m)) == e(G1, sigma)


def tao_pop(sk):
    """pi = sk * H_pop(pk): chữ ký trên chính khóa công khai, với thẻ miền khác."""
    return sk * bam_vao_nhom(NHAN_POP, bytes([khoa_cong_khai(sk)])) % Q


def kiem_pop(pk, pi):
    return e(pk, bam_vao_nhom(NHAN_POP, bytes([pk]))) == e(G1, pi)


if __name__ == "__main__":
    print("# Mo hinh ghep cap do choi (KHONG an toan): e(x, y) = g^(x*y) mod p")
    print(f"p = {P_MOD}, q = {Q}, g = {G}, g1 = {G1}")
    luy_thua = [pow(G, i, P_MOD) for i in range(Q + 1)]
    print("g^0..g^11 mod 23 =", luy_thua, "| bac cua g:", next(i for i in range(1, P_MOD) if pow(G, i, P_MOD) == 1))
    assert luy_thua[Q] == 1 and len(set(luy_thua[:Q])) == Q
    print("song tuyen tinh: e(3 + 4, 5) =", e(3 + 4, 5), "= e(3, 5) * e(4, 5) mod 23 =", e(3, 5) * e(4, 5) % P_MOD,
          "; e(2 * 3, 5) =", e(6, 5), "= e(3, 5)^2 =", pow(e(3, 5), 2, P_MOD))

    print("\n== 1. Bon trinh xac thuc, ky cung mot thong diep")
    m = b"notar slot 7"
    h = bam_vao_nhom(NHAN_KY, m)
    sk = [3, 5, 7, 9]  # khóa bí mật tự đặt, khác 0
    pk = [khoa_cong_khai(s) for s in sk]
    sig = [ky(s, m) for s in sk]
    print("thong diep m =", m, "; H(m) =", h)
    for i in range(4):
        trai, phai = e(pk[i], h), e(G1, sig[i])
        print(f"thu hang {i}: sk = {sk[i]}, pk = {pk[i]}, sigma = sk * H(m) = {sk[i]} * {h} mod 11 = {sig[i]};"
              f" e(pk, H) = 2^{pk[i] * h % Q} = {trai}, e(g1, sigma) = 2^{sig[i]} = {phai}, kiem: {trai == phai}")
    assert h != 0 and all(sig) and all(pk)

    print("\n== 2. Gop chu ky cua ba nguoi ky (thu hang 0, 1, 3)")
    nguoi_ky = [0, 1, 3]
    apk = sum(pk[i] for i in nguoi_ky) % Q
    asig = sum(sig[i] for i in nguoi_ky) % Q
    print("khoa gop  apk   =", " + ".join(str(pk[i]) for i in nguoi_ky), "mod 11 =", apk)
    print("chu ky gop sigma =", " + ".join(str(sig[i]) for i in nguoi_ky), "mod 11 =", asig)
    print(f"e(apk, H(m)) = 2^({apk} * {h} mod 11) = 2^{apk * h % Q} = {e(apk, h)}")
    print(f"e(g1, sigma) = 2^{asig} = {e(G1, asig)}")
    print("kiem bang khoa gop:", kiem(apk, m, asig))
    print("tich ba ghep cap rieng le:", " * ".join(str(e(pk[i], h)) for i in nguoi_ky), "mod 23 =",
          eval("*".join(str(e(pk[i], h)) for i in nguoi_ky)) % P_MOD)
    sai_apk = sum(pk) % Q
    print("neu gop nham ca thu hang 2: apk =", sai_apk, "-> kiem:", kiem(sai_apk, m, asig))
    assert apk != 0 and asig != 0 and kiem(apk, m, asig) and not kiem(sai_apk, m, asig)
    print("kich thuoc: 3 chu ky rieng = 3 phan tu, chu ky gop = 1 phan tu")

    print("\n== 3. Tan cong khoa gia mao (rogue key) voi hai nguoi")
    sk1 = sk[0]
    pk1 = pk[0]
    sk_x = 2  # vô hướng do kẻ tấn công chọn
    pk2 = (khoa_cong_khai(sk_x) - pk1) % Q  # khóa giả mạo: [sk_x]g1 - pk1
    apk2 = (pk1 + pk2) % Q
    m2 = b"finalize slot 7"
    h2 = bam_vao_nhom(NHAN_KY, m2)
    gia = sk_x * h2 % Q  # chỉ kẻ tấn công ký
    print(f"nguoi trung thuc: sk1 = {sk1}, pk1 = {pk1}")
    print(f"ke tan cong chon sk_x = {sk_x}, cong bo pk2 = sk_x * g1 - pk1 = {sk_x} - {pk1} mod 11 = {pk2}")
    print(f"khoa gop apk = pk1 + pk2 = {pk1} + {pk2} mod 11 = {apk2} (= sk_x * g1)")
    print(f"thong diep m' = {m2}, H(m') = {h2}; nguoi trung thuc KHONG ky")
    print(f"chu ky gia sigma = sk_x * H(m') = {sk_x} * {h2} mod 11 = {gia}")
    print(f"e(apk, H(m')) = 2^{apk2 * h2 % Q} = {e(apk2, h2)} ; e(g1, sigma) = 2^{gia} = {e(G1, gia)} ; kiem: {kiem(apk2, m2, gia)}")
    assert pk2 not in (0, pk1) and apk2 != 0 and gia != 0 and kiem(apk2, m2, gia)

    print("\n== 4. Bang chung so huu (PoP) chan khoa gia mao")
    pi1 = tao_pop(sk1)
    print(f"nguoi trung thuc: H_pop(pk1) = {bam_vao_nhom(NHAN_POP, bytes([pk1]))}, pi1 = sk1 * H_pop(pk1) = {pi1}, kiem PoP: {kiem_pop(pk1, pi1)}")
    h_pop2 = bam_vao_nhom(NHAN_POP, bytes([pk2]))
    can = pk2 * h_pop2 % Q  # bằng chứng đúng cần khóa bí mật của pk2, tức sk_x - sk1
    thu = sk_x * h_pop2 % Q  # kẻ tấn công chỉ có sk_x
    print(f"ke tan cong: H_pop(pk2) = {h_pop2}; bang chung dung phai la (sk_x - sk1) * H_pop(pk2) = {can}, can biet sk1")
    print(f"thu dung sk_x: pi' = sk_x * H_pop(pk2) = {thu}; e(pk2, H_pop) = 2^{pk2 * h_pop2 % Q} = {e(pk2, h_pop2)},"
          f" e(g1, pi') = 2^{thu} = {e(G1, thu)}; kiem PoP: {kiem_pop(pk2, thu)}")
    dung_lai = pi1  # dùng lại bằng chứng của người trung thực
    print(f"thu dung lai pi1 = {dung_lai} cho pk2: kiem PoP: {kiem_pop(pk2, dung_lai)}")
    so_dung = [x for x in range(Q) if kiem_pop(pk2, x)]
    print(f"so gia tri pi trong Z_11 qua duoc phep kiem cua pk2: {len(so_dung)} ({so_dung}); doan mo trung voi xac suat 1/{Q}")
    assert kiem_pop(pk1, pi1) and not kiem_pop(pk2, thu) and not kiem_pop(pk2, dung_lai) and so_dung == [can]
    print("the mien khac nhau: H(m) dung nhan", NHAN_KY, "; H_pop dung nhan", NHAN_POP,
          "; chu ky tren thong diep bang byte cua pk1 =", ky(sk1, bytes([pk1])), "khac pi1 =", pi1, ":", ky(sk1, bytes([pk1])) != pi1)
