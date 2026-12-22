"""Cây Turbine: công thức vị trí con và cha, số nút mỗi tầng, mất gói qua nhiều chặng, xáo trộn theo cổ phần.

Công thức vị trí chép từ agave:turbine/src/cluster_nodes.rs: get_retransmit_peers (460-487), get_retransmit_parent
(492-503, chỉ dùng trong kiểm thử của Agave), get_root_distance (609-619).

Phép xáo trộn trong chương trình này là MÔ PHỎNG của sách: rút lần lượt không hoàn lại với xác suất tỉ lệ cổ phần
(đúng quy tắc của WeightedShuffle, agave:gossip/src/weighted_shuffle.rs:188-200: nút cổ phần 0 xếp sau cùng), nhưng
dùng bộ sinh số của Python với hạt cố định, KHÔNG tái tạo ChaCha8 với hạt SHA-256(slot, loại, index, khóa lãnh đạo).
Vì vậy tần suất là đúng về phân phối, còn dãy cụ thể của một shred thật thì không suy ra được từ đây.

Cách dùng: python3 turbine_cay.py 11   (cây 11 nút, độ rộng 2)
           python3 turbine_cay.py mainnet   (độ rộng 200, số nút lấy từ ket-qua/co_phan.json)"""
import itertools
import json
import math
import os
import random
import sys
from fractions import Fraction

import hang_so as H
from hang_so import cham
from mat_goi import mat_nhom


def con(chi_so, do_rong, so_nut):
    """get_retransmit_peers: các vị trí con của nút ở vị trí chi_so trong dãy đã xáo trộn dài so_nut."""
    offset = max(chi_so - 1, 0) % do_rong
    anchor = chi_so - offset
    step = 1 if chi_so == 0 else do_rong
    dau = anchor * do_rong + offset + 1
    return [k for k in range(dau, dau + step * do_rong, step) if k < so_nut]


def cha(chi_so, do_rong):
    """get_retransmit_parent: vị trí cha, None nếu là gốc."""
    if chi_so == 0:
        return None
    offset = (chi_so - 1) % do_rong
    c = (chi_so - 1) // do_rong
    c = c - max(c - 1, 0) % do_rong
    return c if c == 0 else c + offset


def tang(chi_so, do_rong):
    """get_root_distance."""
    if chi_so == 0:
        return 0
    if chi_so <= do_rong:
        return 1
    if chi_so <= (do_rong + 1) * do_rong:
        return 2
    return 3


def kiem_cay(do_rong, so_nut):
    """Mọi nút khác gốc là con của đúng một nút, và cha(con) khớp con(cha)."""
    dem = [0] * so_nut
    for i in range(so_nut):
        for k in con(i, do_rong, so_nut):
            dem[k] += 1
            assert cha(k, do_rong) == i, (i, k)
    return dem[0] == 0 and all(d == 1 for d in dem[1:])


def cay_11_nut():
    do_rong, so_nut = 2, 11
    print("# Cay Turbine thu nho: 11 nut da xao tron (vi tri 0..10), do rong 2")
    print("cong thuc (get_retransmit_peers): offset = (i - 1) mod F (bao hoa o 0); anchor = i - offset;")
    print("  buoc = 1 neu i = 0, nguoc lai F; con = anchor*F + offset + 1, cach nhau `buoc`, lay F vi tri (bo vi tri >= N)")
    print("\n vi tri  offset  anchor  tang  cha   con")
    for i in range(so_nut):
        offset = max(i - 1, 0) % do_rong
        c = cha(i, do_rong)
        print(f"   {i:2}      {offset}       {i - offset:2}     {tang(i, do_rong)}    {'-' if c is None else c:>2}   {con(i, do_rong, so_nut)}")
    print(f"\nmoi nut khac goc co dung mot cha: {kiem_cay(do_rong, so_nut)}")
    print("so nut moi tang: " + ", ".join(f"tang {t}: {sum(1 for i in range(so_nut) if tang(i, do_rong) == t)}" for t in range(4)))
    print("ghi chu: voi do rong 2, tang 2 gom vi tri 3..6, tang 3 tu vi tri 7 (get_root_distance tra 3 cho moi vi tri > (F+1)*F = 6)")
    print("so chang tu lanh dao toi nut o tang t la t + 1 (lanh dao gui cho goc la chang thu nhat)")
    print("\nkiem tinh chat cay voi cac kich thuoc khac: " + ", ".join(
        f"F={f}, N={n}: {kiem_cay(f, n)}" for f, n in ((2, 100), (3, 50), (200, 5000), (200, 45000))))


def xao_tron(co_phan, ngau_nhien):
    """Rút lần lượt không hoàn lại, xác suất tỉ lệ cổ phần (khóa mũ: -ln(u)/w nhỏ nhất đi trước); cổ phần 0 xếp cuối."""
    duong = sorted((-math.log(1.0 - ngau_nhien.random()) / w, i) for i, w in enumerate(co_phan) if w > 0)
    khong = [i for i, w in enumerate(co_phan) if w == 0]
    ngau_nhien.shuffle(khong)
    return [i for _k, i in duong] + khong


def mainnet():
    do_rong = H.DO_RONG
    tep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "co_phan.json")
    d = json.load(open(tep, encoding="utf8"))
    co_phan = [c for _nut, c in d["co_phan_theo_nut"]]
    tong = sum(co_phan)
    so_co_phan = len(co_phan)
    so_khong_co_phan = d["so_nut_co_tvu"] - d["so_nut_co_phan_co_tvu"]
    print(f"# Cay Turbine voi do rong {do_rong} ({H.nguon('DO_RONG')})")
    print(f"so lieu nut: ket-qua/co_phan.json, slot {d['slot']}, epoch {d['epoch']}, lay luc {d['lay_luc']}")

    print("\n## Vi tri 137 (bai toan 2)")
    i = 137
    cac_con = con(i, do_rong, 10 ** 9)
    print(f"offset = (137 - 1) mod 200 = {(i - 1) % do_rong}; anchor = 137 - 136 = {i - (i - 1) % do_rong}; buoc = {do_rong}")
    print(f"con dau = 1*200 + 136 + 1 = {cac_con[0]}; cac con: {cac_con[0]}, {cac_con[1]}, {cac_con[2]}, ..., {cac_con[-1]} "
          f"({len(cac_con)} vi tri, cach nhau {do_rong})")
    print(f"cha cua 137: vi tri {cha(i, do_rong)} (goc); tang {tang(i, do_rong)}")
    for k in (0, 1, 200, 201, 337, 400, 401, 40200, 40201):
        cc = con(k, do_rong, 10 ** 9)
        print(f"  vi tri {k:6}: tang {tang(k, do_rong)}, cha {str(cha(k, do_rong)):>5}, con {cc[0]}, {cc[1]}, ..., {cc[-1]}")
    print(f"suc chua: tang 0: 1; tang 1: {do_rong}; tang 2: {cham(do_rong * do_rong)}; ba tang dau: "
          f"1 + {do_rong} + {cham(do_rong * do_rong)} = {cham(1 + do_rong + do_rong * do_rong)} nut")

    print("\n## So nut moi tang voi so nut cua mang chinh")
    so_nut = so_co_phan + so_khong_co_phan - 1        # bỏ lãnh đạo của slot (một nút có cổ phần)
    print(f"nut co co phan: {so_co_phan}; nut khong co phan co dia chi tvu trong gossip: {cham(so_khong_co_phan)} "
          f"(goc nhin cua diem RPC; chua khu trung IP nhu dedup_tvu_addrs)")
    print(f"day xao tron cua mot shred (bo lanh dao cua slot): N = {so_co_phan} + {cham(so_khong_co_phan)} - 1 = {cham(so_nut)}")
    dem = [sum(1 for k in range(so_nut) if tang(k, do_rong) == t) for t in range(4)]
    print("so nut: " + ", ".join(f"tang {t}: {cham(dem[t])}" for t in range(4)))
    co_cp = so_co_phan - 1
    print(f"nut co co phan dung truoc nut khong co phan: {co_cp} nut co co phan chiem vi tri 0..{co_cp - 1}: "
          f"1 goc, {min(do_rong, co_cp - 1)} o tang 1, {max(co_cp - 1 - do_rong, 0)} o tang 2; moi nut khong co phan o tang 2")
    print(f"so chang toi da tu lanh dao: {1 + max(t for t in range(4) if dem[t])} (MAX_NUM_TURBINE_HOPS = {H.SO_CHANG_TOI_DA})")
    print(f"so goi mot nut tang 1 gui cho moi shred: toi da {do_rong}; voi N = {cham(so_nut)}: nut o vi tri 1 co "
          f"{len(con(1, do_rong, so_nut))} con, vi tri 200 co {len(con(200, do_rong, so_nut))} con")

    print("\n## Bai toan 2: mat goi doc lap p = 0,1 moi chang")
    p = Fraction(1, 10)
    for t in range(3):
        mat = 1 - (1 - p) ** (t + 1)
        print(f"nut tang {t} ({t + 1} chang): P(khong nhan mot shred) = 1 - 0,9^{t + 1} = {float(mat):.4f}; "
              f"P(mat nhom) = P(X > 32), X ~ Bin(64, {float(mat):.3f}) = {float(mat_nhom(64, 32, mat)):.3e}")
    print("gia dinh: 64 shred cua nhom di 64 cay doc lap (moi shred mot hat giong), bo qua shred khoi phuc duoc chuyen tiep lai")
    print("va bo qua sua chua (repair); vi tri cua nut thay doi theo tung shred nen tang 2 la truong hop xau nhat cua nut co co phan nho.")

    print("\n## Tan suat lam goc theo co phan (mo phong, hat 2026; 64.000 shred = 1.000 nhom FEC)")
    ngau_nhien = random.Random(2026)
    lanh_dao = 0                                       # giả định: lãnh đạo của slot là nút cổ phần lớn nhất
    cp = co_phan[1:]
    tong_cp = sum(cp)
    so_shred = 64_000
    dem_goc = [0] * len(cp)
    cdf, luy_ke = [], 0
    for c in cp:
        luy_ke += c
        cdf.append(luy_ke)
    import bisect
    for _ in range(so_shred):
        dem_goc[bisect.bisect_right(cdf, ngau_nhien.random() * tong_cp)] += 1
    print(f"gia dinh lanh dao la nut co co phan lon nhat (bi loai khoi day); con {len(cp)} nut, tong {cham(tong_cp // 10 ** 9)} SOL")
    print("  hang   co phan    ty phan   ky vong/64.000   mo phong   ky vong moi nhom 64 shred")
    for hang in (0, 1, 2, 9, 49, 199, 399, len(cp) - 1):
        ty = cp[hang] / tong_cp
        print(f"  {hang + 2:4}  {cham(cp[hang] // 10 ** 9):>11} SOL  {ty:8.4%}  {ty * so_shred:12.1f}  {dem_goc[hang]:9}   {ty * 64:8.4f}")
    print(f"P(nut i la goc cua mot shred) = co phan cua nut / tong co phan cua day (khong ke lanh dao): dung theo WeightedShuffle::first")

    print("\n## Vi tri cua mot nut qua 2.000 shred (mo phong xao tron day du cac nut co co phan, hat 7)")
    ngau_nhien = random.Random(7)
    theo_doi = [0, 9, 99, 399, len(cp) - 1]
    thong_ke = {h: [0, 0, 0, 0] for h in theo_doi}
    tong_vi_tri = {h: 0 for h in theo_doi}
    so_lan = 2_000
    for _ in range(so_lan):
        day = xao_tron(cp, ngau_nhien)
        vi_tri = {nut: k for k, nut in enumerate(day)}
        for h in theo_doi:
            thong_ke[h][tang(vi_tri[h], do_rong)] += 1
            tong_vi_tri[h] += vi_tri[h]
    print("  hang   ty phan    goc      tang 1    tang 2   vi tri trung binh")
    for h in theo_doi:
        g, t1, t2, _t3 = thong_ke[h]
        print(f"  {h + 2:4}  {cp[h] / tong_cp:8.4%}  {g / so_lan:7.2%}  {t1 / so_lan:7.2%}  {t2 / so_lan:7.2%}   {tong_vi_tri[h] / so_lan:8.1f}")

    print("\n## Bai tap 2: bon nut co phan 50, 30, 15, 5 (tinh chinh xac tren 24 hoan vi)")
    w = [50, 30, 15, 5]
    xs = {}
    for hv in itertools.permutations(range(4)):
        pr, con_lai = Fraction(1), sum(w)
        for nut in hv:
            pr *= Fraction(w[nut], con_lai)
            con_lai -= w[nut]
        xs[hv] = pr
    assert sum(xs.values()) == 1
    print("  nut (co phan)   P(vi tri 0 = goc)  P(vi tri 1)  P(vi tri 2)  P(vi tri 3)")
    for nut in range(4):
        hang = [sum(pr for hv, pr in xs.items() if hv[k] == nut) for k in range(4)]
        print(f"  nut {nut} ({w[nut]:2}%)     " + "   ".join(f"{float(x):10.4f}" for x in hang))
    print(f"  ky vong so shred trong 64 ma nut 5% lam goc = 64 x 0,05 = {64 * 0.05:.1f}")
    print(f"  P(nut 5% khong lam goc cua shred nao trong 64) = 0,95^64 = {0.95 ** 64:.4f}")
    w3 = [30, 15, 5]
    print(f"  neu nut 50% la lanh dao cua slot (bi loai khoi day): P(goc) = " + ", ".join(
        f"{x}/{sum(w3)} = {x / sum(w3):.2f}" for x in w3) + f"; nut 5%: ky vong {64 * 5 / 50:.1f} shred trong 64")
    ngau_nhien = random.Random(4)
    dem = [0] * 4
    for _ in range(64_000):
        dem[xao_tron(w, ngau_nhien)[0]] += 1
    print("  mo phong 64.000 shred (hat 4): so lan lam goc = " + ", ".join(f"nut {i}: {dem[i]}" for i in range(4)))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "mainnet":
        mainnet()
    else:
        cay_11_nut()
