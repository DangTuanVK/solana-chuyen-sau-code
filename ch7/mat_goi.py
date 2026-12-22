"""Xác suất mất một nhóm FEC khi mỗi shred mất độc lập với xác suất p.

Nhóm (Gamma, gamma) = (64, 32) dựng lại được khi nhận ít nhất 32 trong 64 shred (fec_set_actions,
agave:ledger/src/blockstore.rs:531: num_shreds >= DATA_SHREDS_PER_FEC_BLOCK), tức mất nhóm khi số shred mất X > 32,
X ~ Bin(64, p). Tính chính xác bằng số hữu tỉ (fractions) rồi mới đổi sang số thực; kèm Monte Carlo hạt cố định.
Cột so sánh: mã (96, 32) của bài tập 4 (mất nhóm khi X > 64, X ~ Bin(96, p)) và trường hợp không có mã xóa
(mất nhóm khi mất bất kỳ shred nào trong 32).

Ghi mat_goi.csv (cho hình fig:ch7-xac-suat-mat-nhom) vào thư mục ket-qua/ và in bảng tóm tắt ra đầu ra chuẩn."""
import os
import random
from fractions import Fraction
from math import comb

import hang_so as H

GAMMA_LON = H.SO_SHRED_MOI_NHOM          # 64
GAMMA_NHO = H.SO_SHRED_DU_LIEU_MOI_NHOM  # 32


def mat_nhom(n, k, p):
    """P(X > n - k), X ~ Bin(n, p), p là Fraction. Trả Fraction."""
    q = 1 - p
    return sum(comb(n, x) * p ** x * q ** (n - x) for x in range(n - k + 1, n + 1))


def khong_ma(k, p):
    return 1 - (1 - p) ** k


def monte_carlo(n, k, p, so_lan, hat):
    ngau_nhien = random.Random(hat)
    hong = 0
    for _ in range(so_lan):
        mat = sum(1 for _ in range(n) if ngau_nhien.random() < p)
        if mat > n - k:
            hong += 1
    return hong / so_lan


if __name__ == "__main__":
    thu_muc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua")
    dong_csv = ["p,mat_nhom_64_32,mat_nhom_96_32,mat_nhom_khong_ma_32"]
    bang = {}
    for phan_tram in range(5, 61):
        p = Fraction(phan_tram, 100)
        a, b, c = mat_nhom(GAMMA_LON, GAMMA_NHO, p), mat_nhom(96, 32, p), khong_ma(GAMMA_NHO, p)
        bang[phan_tram] = (float(a), float(b), float(c))
        dong_csv.append(f"{phan_tram / 100:.2f},{float(a):.6e},{float(b):.6e},{float(c):.6e}")
    with open(os.path.join(thu_muc, "mat_goi.csv"), "w", encoding="utf8") as f:
        f.write("\n".join(dong_csv) + "\n")

    print("# Xac suat mat mot nhom FEC khi moi shred mat doc lap voi xac suat p (tinh chinh xac bang so huu ti)")
    print(f"(64, 32): mat nhom khi so shred mat X > {GAMMA_LON - GAMMA_NHO}, X ~ Bin({GAMMA_LON}, p)")
    print("(96, 32): mat nhom khi X > 64, X ~ Bin(96, p); khong ma: mat nhom khi mat bat ky shred nao trong 32")
    print(f"da ghi {len(dong_csv) - 1} dong (p = 0,05 .. 0,60, buoc 0,01) vao ket-qua/mat_goi.csv")
    print()
    print("    p     (64, 32)      (96, 32)      khong ma (32)")
    for phan_tram in (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60):
        a, b, c = bang[phan_tram]
        print(f"  {phan_tram / 100:.2f}   {a:.3e}    {b:.3e}    {c:.4f}")

    print("\n# Diem dac biet")
    nua = mat_nhom(GAMMA_LON, GAMMA_NHO, Fraction(1, 2))
    print(f"p = 1/2: P = (1 - C(64,32)/2^64)/2 = {float(nua):.6f}   (C(64,32) = {comb(64, 32)})")
    assert nua == (1 - Fraction(comb(64, 32), 2 ** 64)) / 2
    for nguong in (Fraction(1, 10 ** 9), Fraction(1, 10 ** 6), Fraction(1, 1000), Fraction(1, 100)):
        p_lon_nhat = max(pt for pt in range(1, 61) if mat_nhom(GAMMA_LON, GAMMA_NHO, Fraction(pt, 100)) <= nguong)
        print(f"p lon nhat (buoc 0,01) de P(mat nhom) <= {float(nguong):.0e}: p = {p_lon_nhat / 100:.2f}")

    print("\n# Khoi co m nhom FEC: P(mat khoi) = 1 - (1 - P_nhom)^m, cac nhom doc lap")
    for phan_tram in (20, 30, 40):
        pn = mat_nhom(GAMMA_LON, GAMMA_NHO, Fraction(phan_tram, 100))
        print(f"  p = {phan_tram / 100:.2f}: " + ", ".join(f"m = {m}: {float(1 - (1 - pn) ** m):.3e}" for m in (1, 36, 512)))

    print("\n# Bai tap 4: (96, 32) so voi (64, 32) o p = 0,4")
    a, b, _ = bang[40]
    print(f"  (64, 32): {a:.4e};  (96, 32): {b:.4e};  ti so = {a / b:.3e}")
    print("  gia: 96 shred thay cho 64 moi nhom, bang thong gap 1,5 lan (ti le mo rong 3 thay cho 2)")

    print("\n# Monte Carlo kiem (hat co dinh 2026, 200.000 lan moi diem)")
    for phan_tram in (40, 45, 50, 55):
        mc = monte_carlo(GAMMA_LON, GAMMA_NHO, phan_tram / 100, 200_000, 2026 + phan_tram)
        chinh_xac = bang[phan_tram][0]
        sai_so = (chinh_xac * (1 - chinh_xac) / 200_000) ** 0.5
        print(f"  p = {phan_tram / 100:.2f}: chinh xac {chinh_xac:.5f}, Monte Carlo {mc:.5f}, "
              f"lech {abs(mc - chinh_xac) / sai_so:.2f} do lech chuan")
        assert abs(mc - chinh_xac) < 4 * sai_so
