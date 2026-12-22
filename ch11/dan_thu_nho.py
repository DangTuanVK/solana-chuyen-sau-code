"""Dàn thu nhỏ n = 4, mô-đun 2^16: phép mix_in, mix_out của LtHash tính tay được. TÍNH TAY kiểm bằng Python.

Số do sách tự đặt để có tọa độ tràn và không tràn. Quy tắc: wrapping_add và wrapping_sub trên từng phần tử u16
(agave:lattice-hash/src/lt_hash.rs:38-51). Chương 2 có một ví dụ 4 tọa độ khác (viết hệ 16); ví dụ này viết hệ 10.
Chạy: python3 dan_thu_nho.py > ket-qua/dan_thu_nho.txt"""
import lthash as L

MOD = L.MOD
a = [65530, 3, 40000, 7]       # h(A): mã băm thu nhỏ của tài khoản A
b = [10, 65535, 30000, 1]      # h(B)
c = [100, 65000, 12345, 65535]  # h(A'): mã băm của A sau khi đổi số dư


def chi_tiet(x, y, dau):
    kq = []
    for u, v in zip(x, y):
        s = u + v if dau == "+" else u - v
        ghi = "" if 0 <= s < MOD else (f" - {MOD}" if s >= MOD else f" + {MOD}")
        kq.append(f"{u} {dau} {v} = {s}{ghi} -> {s % MOD}")
    return kq


def tinh():
    ab = L.mix_in(a, b)
    return {"a": a, "b": b, "c": c, "a+b": ab, "(a+b)-b": L.mix_out(ab, b), "moi": L.mix_in(L.mix_out(ab, a), c),
            "tu_dau": L.mix_in(b, c)}


if __name__ == "__main__":
    print("# Dan thu nho n = 4, mo-dun 2^16 = 65536: TINH TAY kiem bang Python; so do sach tu dat (vi du minh hoa).")
    print(f"# quy tac: agave:lattice-hash/src/lt_hash.rs:38-51 (mix_in = wrapping_add, mix_out = wrapping_sub tren u16)")
    T = tinh()
    print("\n## 1. Cong va tru")
    print("a = h(A)  =", a)
    print("b = h(B)  =", b)
    print("a + b     =", T["a+b"])
    for d in chi_tiet(a, b, "+"):
        print("   ", d)
    print("(a + b) - b =", T["(a+b)-b"], "| bang a:", T["(a+b)-b"] == a)
    for d in chi_tiet(T["a+b"], b, "-"):
        print("   ", d)
    print("b + a     =", L.mix_in(b, a), "| giao hoan:", L.mix_in(b, a) == T["a+b"])
    assert T["a+b"] == [4, 2, 4464, 8] and T["(a+b)-b"] == a

    print("\n## 2. Cap nhat mot phan tu: A doi so du, h(A) = a doi thanh h(A') = c (bai toan co loi giai 2)")
    lam = T["a+b"]
    print("Lambda = a + b =", lam)
    print("c = h(A')      =", c)
    buoc1 = L.mix_out(lam, a)
    print("Lambda - a     =", buoc1, "(mix_out ban cu)")
    for d in chi_tiet(lam, a, "-"):
        print("   ", d)
    print("(Lambda - a) + c =", T["moi"], "(mix_in ban moi)")
    for d in chi_tiet(buoc1, c, "+"):
        print("   ", d)
    print("bam lai tu dau b + c =", T["tu_dau"], "| trung nhau:", T["moi"] == T["tu_dau"])
    print("doi thu tu: (Lambda + c) - a =", L.mix_out(L.mix_in(lam, c), a), "| trung:", L.mix_out(L.mix_in(lam, c), a) == T["moi"])
    assert T["moi"] == T["tu_dau"]

    print("\n## 3. Tai khoan bi dong: ma bam la vec-to 0")
    print("Lambda - b + 0 =", L.mix_in(L.mix_out(lam, b), L.don_vi(4)), "| bang a:", L.mix_out(lam, b) == a)
    print("\n## 4. Byte cua vec-to (moi phan tu 2 byte, byte thap truoc)")
    print("a + b ->", L.thanh_byte(lam).hex(), f"({len(L.thanh_byte(lam))} byte; ban that la {2 * L.SO_PHAN_TU} byte)")
