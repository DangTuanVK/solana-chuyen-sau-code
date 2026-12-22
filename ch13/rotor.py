"""Rotor: các con số tính tay của chương 13 (sách trắng Alpenglow v1.1, mục 2.2 và 3.1).

TÍNH TAY bằng phân số chính xác (fractions.Fraction); không có mã Rotor trong Agave v4.5.0 hay Firedancer v26.11.3
để đối chiếu, và đây không phải số đo trên mạng. Nguồn quy tắc (số dòng của refs/txt/alpenglow-v1.1.txt):
  Định nghĩa 6 (Rotor thành công khi đủ gamma relay đúng): dòng 823-824
  Bổ đề 7 (kappa > 5/3; kỳ vọng 60% x Gamma): dòng 832-841
  Bổ đề 9 (nút i làm relay Gamma x rho_i lần theo kỳ vọng): dòng 869-886
  Định nghĩa 45 (phân hoạch), Định nghĩa 46 (PS-P, ba bước): dòng 1912-1937
  phân hoạch mẫu "xếp các nút, cắt sau mỗi 1/k cổ phần": dòng 1939-1945
  Bảng 10 (gamma = 32, Gamma = 64: tham số MÔ PHỎNG của sách trắng): dòng 2153-2155

Phần 2 (xác suất nhị thức) là VÍ DỤ MINH HỌA của sách với giả thiết mỗi relay lỗi độc lập cùng xác suất f. Giả thiết
đó ứng với cách lấy mẫu độc lập theo cổ phần khi mọi nút đều nhỏ; sách trắng không nêu con số này, và PS-P được
thiết kế để cho xác suất thất bại không lớn hơn (Bổ đề 47, Định lý 3).
"""
import itertools
import sys
from fractions import Fraction as F
from math import comb, floor

import hang_so as H


def nhi_thuc_it_nhat(n, k, p):
    """P[X >= k] với X ~ Bin(n, p); p là Fraction, kết quả chính xác."""
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def tp(x, chu_so=4):
    """Viết phân số dạng thập phân với dấu phẩy, như trong sách."""
    return f"{float(x):.{chu_so}f}".replace(".", ",")


def khoa_hoc(x):
    return f"{float(x):.3e}".replace(".", ",")


# ---------------------------------------------------------------------------------------------------------------
# PS-P (Định nghĩa 46)
def ps_p(co_phan, gamma_lon, thu_tu=None):
    """Lấy mẫu theo phân hoạch. co_phan: danh sách Fraction có tổng 1; gamma_lon: số mẫu (số bin).
    thu_tu: thứ tự xếp các nút ở bước 2 (mặc định theo chỉ số); phân hoạch là cách "cắt sau mỗi 1/k" của sách trắng.
    Trả về (bin: danh sách dict nút -> phần cổ phần trong bin, k, cổ phần còn lại)."""
    n = len(co_phan)
    assert sum(co_phan) == 1
    # Bước 1: nút có rho_i > 1/Gamma chiếm floor(rho_i * Gamma) bin nguyên.
    nguyen = [floor(r * gamma_lon) if r > F(1, gamma_lon) else 0 for r in co_phan]
    con_lai = [r - F(c, gamma_lon) for r, c in zip(co_phan, nguyen)]
    bins = []
    for i in range(n):
        bins += [{i: F(1, gamma_lon)} for _ in range(nguyen[i])]
    # Bước 2: chia phần còn lại vào k = Gamma - sum(floor) bin. Tổng phần còn lại bằng k / Gamma, nên mỗi bin nhận
    # đúng 1 / Gamma cổ phần gốc (tức 1/k của phần còn lại, điều kiện "bins are filled entirely" của Định nghĩa 45).
    k = gamma_lon - sum(nguyen)
    assert sum(con_lai) == F(k, gamma_lon)
    thu_tu = list(range(n)) if thu_tu is None else list(thu_tu)
    suc_chua, hien, bin_hien = F(1, gamma_lon), F(0), {}
    for i in thu_tu:
        can_xep = con_lai[i]
        while can_xep > 0:
            lay = min(can_xep, suc_chua - hien)
            bin_hien[i] = bin_hien.get(i, F(0)) + lay
            hien += lay
            can_xep -= lay
            if hien == suc_chua:
                bins.append(bin_hien)
                hien, bin_hien = F(0), {}
    assert not bin_hien and len(bins) == gamma_lon
    # Kiểm hai điều kiện của Định nghĩa 45 trên toàn bộ Gamma bin
    for i in range(n):
        assert sum(b.get(i, F(0)) for b in bins) == co_phan[i]
    assert all(sum(b.values()) == F(1, gamma_lon) for b in bins)
    return bins, k, con_lai


def phan_bo_so_lan(bins, tap):
    """Bước 3: mỗi bin lấy một nút theo tỷ lệ cổ phần trong bin. Trả về phân bố của số bin chọn trúng một nút thuộc
    `tap` (phân bố Poisson nhị thức), dạng danh sách xác suất theo số lần 0..Gamma."""
    pb = [F(1)]
    for b in bins:
        p = sum(v for i, v in b.items() if i in tap) / sum(b.values())
        moi = [F(0)] * (len(pb) + 1)
        for j, x in enumerate(pb):
            moi[j] += x * (1 - p)
            moi[j + 1] += x * p
        pb = moi
    return pb


def main():
    g, G = H.GAMMA_NHO, H.GAMMA_LON
    print("# Rotor: con so TINH TAY (phan so chinh xac). Khong co ma Rotor trong Agave v4.5.0 / Firedancer v26.11.3; khong phai so do.")
    print(f"# quy tac: sach trang Alpenglow v1.1, Dinh nghia 6, Bo de 7, 9, Dinh nghia 45, 46 ({H.SACH_TRANG.split(':')[1]} dong")
    print("# 823-841, 869-886, 1912-1945); gamma = 32, Gamma = 64 la tham so MO PHONG cua sach trang (Bang 10, dong 2153-2155).")
    print()
    print("== 1. Tham so va ky vong (Bo de 7)")
    kappa = F(G, g)
    print(f"gamma = {g}, Gamma = {G}, kappa = Gamma / gamma = {kappa}; nguong cua Bo de 7: kappa > 5/3 = {tp(F(5, 3))}: "
          f"{'thoa' if kappa > F(5, 3) else 'KHONG thoa'}")
    f_wp = F(H.TY_LE_LOI_WP, 100)
    ky_vong = (1 - f_wp) * G
    print(f"ty le relay loi toi da theo Bo de 7: {H.TY_LE_LOI_WP}% (20% Byzantine + 20% ngung chay)")
    print(f"ky vong so relay dung: (1 - {tp(f_wp, 1)}) x {G} = {tp(ky_vong, 1)} >= gamma = {g}: {ky_vong >= g}")
    print(f"tai nguong kappa = 5/3: Gamma = 5 gamma / 3, ky vong = 0,6 x 5 gamma / 3 = gamma (bang dung gamma, nen can kappa > 5/3)")
    assert ky_vong == F(192, 5)
    print()
    print("== 2. VI DU MINH HOA: xac suat nhan du gamma trong Gamma manh khi moi relay loi DOC LAP voi xac suat f")
    print("   (gia thiet doc lap la cua sach, khong phai cua sach trang; so relay dung X ~ Bin(Gamma, 1 - f))")
    p_ok = nhi_thuc_it_nhat(G, g, 1 - f_wp)
    print(f"f = 0,4, gamma = {g}, Gamma = {G}: P[X >= {g}] = {tp(p_ok, 6)}; xac suat that bai mot slice = {khoa_hoc(1 - p_ok)}")
    print()
    print("bang: xac suat that bai mot slice, gamma = 32 (cot: Gamma; hang: f)")
    cac_G = [48, 54, 64, 80, 96, 128, 256, 320]
    print("f \\ Gamma | " + " | ".join(f"{x} (kappa {tp(F(x, g), 2)})" for x in cac_G))
    for f in (F(1, 5), F(3, 10), F(2, 5), F(1, 2)):
        print(f"{tp(f, 1)} | " + " | ".join(khoa_hoc(1 - nhi_thuc_it_nhat(x, g, 1 - f)) for x in cac_G))
    print(f"ghi chu: Gamma = 54 la so nguyen nho nhat co kappa > 5/3 voi gamma = 32 (5 x 32 / 3 = {tp(F(160, 3), 2)}); "
          f"voi f = 0,4 ky vong la {tp(F(3, 5) * 54, 1)} > 32")
    so_slice = 64
    print(f"ca khoi (sach trang, Hinh 9, gia thiet {so_slice} slice moi khoi, khoi thanh cong khi moi slice thanh cong): "
          f"f = 0,4, Gamma = 64: 1 - {tp(p_ok, 6)}^{so_slice} = {tp(1 - p_ok ** so_slice, 4)}")
    print("   => duoi gia thiet doc lap va f = 0,4, mot khoi 64 slice voi tham so (32, 64) that bai voi xac suat tren 90%.")
    print("      Bo de 7 chi khang dinh khi gamma -> vo cung; Hinh 9 cua sach trang ve xac suat that bai cua PS-P, FA1-IID,")
    print("      lay mau theo co phan va Turbine, nhung ban van ban khong co gia tri so cua cac duong.")
    print()
    print("== 3. Bai tap 2: ty le relay loi lon nhat ma ky vong con khong nho hon gamma")
    print(f"(1 - f) x Gamma >= gamma  <=>  f <= 1 - gamma / Gamma = 1 - 1 / kappa")
    for gg, GG in ((32, 64), (32, 54), (3, 5), (32, 96), (32, 320)):
        print(f"gamma = {gg}, Gamma = {GG}: f <= {1 - F(gg, GG)} = {tp(1 - F(gg, GG), 4)}")
    print(f"voi (32, 64): f = 1/2, ky vong = 0,5 x 64 = 32 = gamma. Tai f = 0,5 xac suat nhan du chi la "
          f"P[Bin(64, 1/2) >= 32] = {tp(nhi_thuc_it_nhat(64, 32, F(1, 2)), 4)}: ky vong bang nguong khong bao dam thanh cong.")
    print()
    print("== 4. PS-P thu nho: Gamma = 4, co phan (0,4; 0,3; 0,2; 0,1) (Dinh nghia 46)")
    rho = [F(4, 10), F(3, 10), F(2, 10), F(1, 10)]
    Gn = 4
    bins, k, con_lai = ps_p(rho, Gn)
    print(f"1/Gamma = {tp(F(1, Gn), 2)}")
    print("buoc 1 (nut | rho | rho > 1/Gamma | floor(rho x Gamma) bin nguyen | phan con lai rho')")
    for i, r in enumerate(rho):
        print(f"v{i + 1} | {tp(r, 2)} | {'co' if r > F(1, Gn) else 'khong'} | {floor(r * Gn) if r > F(1, Gn) else 0} | {tp(con_lai[i], 2)}")
    print(f"buoc 2: k = Gamma - tong so bin nguyen = {Gn} - {Gn - k} = {k} bin; tong phan con lai = {tp(sum(con_lai), 2)} = k / Gamma; "
          f"moi bin chua {tp(F(1, Gn), 2)} co phan goc (1/k cua phan con lai)")
    print("phan hoach kieu 'xep cac nut theo thu tu v1, v2, v3, v4 va cat sau moi 1/k':")
    print("bin | noi dung (nut: co phan) | buoc 3: xac suat chon tung nut")
    for j, b in enumerate(bins, 1):
        nd = ", ".join(f"v{i + 1}: {tp(v, 2)}" for i, v in b.items())
        xs = ", ".join(f"v{i + 1}: {v / sum(b.values())}" for i, v in b.items())
        print(f"{j} | {nd} | {xs}")
    print("ky vong so lan moi nut duoc chon (Bo de 9: Gamma x rho_i):")
    for i, r in enumerate(rho):
        kv = sum(b.get(i, F(0)) / sum(b.values()) for b in bins)
        print(f"v{i + 1}: {tp(kv, 1)} = {Gn} x {tp(r, 1)}: {kv == Gn * r}")
        assert kv == Gn * r
    print()
    print("so sanh voi lay mau doc lap theo co phan (IID), gamma = 2 (kappa = 2): Rotor that bai khi tap nut loi A duoc chon")
    print("it nhat Gamma - gamma + 1 = 3 lan trong 4. Xac suat A duoc chon >= 3 lan (tap A | rho_A | IID | PS-P thu tu mac dinh |")
    print("PS-P nho nhat va lon nhat tren 24 thu tu xep nut):")
    nguong = Gn - 2 + 1
    for tap in ((0,), (1,), (2,), (3,), (2, 3), (1, 3), (1, 2), (0, 3)):
        ra = sum(rho[i] for i in tap)
        iid = nhi_thuc_it_nhat(Gn, nguong, ra)
        psp = sum(phan_bo_so_lan(bins, set(tap))[nguong:])
        moi = [sum(phan_bo_so_lan(ps_p(rho, Gn, tt)[0], set(tap))[nguong:]) for tt in itertools.permutations(range(4))]
        assert max(moi) <= iid
        print(f"{{{', '.join('v' + str(i + 1) for i in tap)}}} | {tp(ra, 1)} | {tp(iid)} | {tp(psp)} | {tp(min(moi))} .. {tp(max(moi))}")
    print("   (trong vi du nay PS-P khong lon hon IID o moi dong va moi thu tu. Sach trang chung minh dieu do so voi IID khi moi")
    print("    rho_i < 1/Gamma (Bo de 47) va so voi FA1-IID trong truong hop tong quat (Dinh ly 3); bang nay khong phai chung minh)")
    pb = phan_bo_so_lan(bins, {0})
    print(f"phan bo so lan v1 duoc chon, PS-P: " + ", ".join(f"P[{j}] = {tp(x, 2)}" for j, x in enumerate(pb) if x))
    print(f"   IID: P[v1 khong duoc chon lan nao] = 0,6^4 = {tp(F(6, 10) ** 4)}; PS-P: 0 (v1 giu tron mot bin)")
    print()
    print("== 5. Dat canh Turbine (chuong 7)")
    n = 1500
    print(f"Turbine: cay do rong F = {H.DO_RONG_TURBINE} ({H.nguon('DATA_PLANE_FANOUT')}); goc + {H.DO_RONG_TURBINE} + "
          f"{H.DO_RONG_TURBINE}^2 = {H.cham(1 + H.DO_RONG_TURBINE + H.DO_RONG_TURBINE ** 2)} nut trong ba tang; "
          f"mot shred di toi da 3 chang (lanh dao -> goc -> tang 1 -> tang 2).")
    print(f"Rotor: moi manh di 2 chang (lanh dao -> relay -> moi nut); mot relay gui cho n - 2 nut "
          f"(n = {H.cham(n)} cua sach trang: {H.cham(n - 2)} goi moi manh).")
    print(f"so goi tin moi slice: Rotor Gamma x (1 + n - 2) = {G} x {H.cham(n - 1)} = {H.cham(G * (n - 1))} voi n = {H.cham(n)} (tinh tay tu mo ta, "
          "khong tinh cac goi gui lai)")


if __name__ == "__main__":
    sys.exit(main())
