"""So thời gian chốt của TowerBFT và Alpenglow trên cùng một ma trận độ trễ: MÔ PHỎNG CỦA SÁCH, không phải số đo
mạng chính. Hạt giống cố định, không gọi mạng.

Đầu vào thật: phân bố cổ phần theo nút của mạng chính (code/ch7/ket-qua/co_phan.json, slot ghi trong tệp đó).
Đầu vào GIẢ ĐỊNH (do sách chọn, nêu ở đầu ra): mỗi nút được gán ngẫu nhiên vào một trong sáu vùng theo xác suất
VUNG; độ trễ một chiều giữa hai nút = TRE[vùng a][vùng b] + đoạn cuối của nút a + đoạn cuối của nút b, đoạn cuối
lấy đều trong [0, 3] ms; độ trễ không đổi theo thời gian, không mất gói.

Mô hình Alpenglow (hai đường chốt chạy đồng thời, sách trắng mục 1.3 và 1.5, dòng 221-229 và 510-521 của
refs/txt/alpenglow-v1.1.txt; mô tả mô phỏng của sách trắng ở dòng 2311-2317):
  t = 0 là lúc lãnh đạo gửi xong khối; nút v nhận khối lúc d(L, v) (một chặng, không mô phỏng Turbine hay Rotor)
  và gửi phiếu notarize ngay; nút u đạt 80% (60%) cổ phần phiếu notarize lúc T80(u) (T60(u)); u gửi phiếu finalize
  lúc T60(u); u chốt lúc min(T80(u), thời điểm nhận phiếu finalize của 60% cổ phần). Không mô phỏng việc chuyển
  tiếp chứng chỉ, thời gian thực thi khối, kiểm chữ ký.
Công thức của sách trắng min(delta_80%, 2 delta_60%) được tính riêng: delta_theta(u) là thời điểm nút u nhận đủ
thông điệp của theta cổ phần khi mọi nút gửi cùng lúc (phân vị theta, tính theo cổ phần, của d(v, u)).

Mô hình TowerBFT (slot dài T = 400 ms hoặc 200 ms):
  nút v nhận khối lúc d(L, v), gửi giao dịch phiếu tới lãnh đạo kế L1; phiếu tới L1 trong khoảng ((k-1)T, kT] thì
  nằm trong khối thứ k sau khối đang xét; khối thứ k gửi xong lúc kT và tới nút u lúc kT + d(L1, u).
  Xác nhận lạc quan tại u: khối thứ k đầu tiên mà cổ phần phiếu cộng dồn > floor(tổng x 2/3) (không tính phiếu
  qua gossip). Gốc tại u: nút bỏ phiếu cho khối thứ 31 sau khối đang xét (tháp đủ 32 phiếu liên tiếp), lúc
  31T + d(L31, u); không có nhánh rẽ, không slot nào bị bỏ.

Ghi ket-qua/so_thoi_gian_chot.csv (phân vị theo cổ phần) và ket-qua/so_thoi_gian_chot_cdf.csv (phân bố tích lũy)."""
import json
import os
import random

from hang_so import NGUONG_BO_PHIEU, NGUONG_CHUNG_CHI, THAP_TOI_DA, cham

THU_MUC = os.path.dirname(os.path.abspath(__file__))
HAT_GIONG = 8
SO_LAN = 400
VUNG = [("Au trung tam", 0.45), ("Au tay", 0.20), ("My dong", 0.15), ("My tay", 0.07), ("A", 0.10), ("Nam My", 0.03)]
# Độ trễ một chiều giữa các vùng, ms (giả định của sách).
TRE = [
    [4, 8, 45, 75, 120, 100],
    [8, 4, 40, 70, 125, 95],
    [45, 40, 5, 32, 100, 60],
    [75, 70, 32, 5, 60, 90],
    [120, 125, 100, 60, 8, 160],
    [100, 95, 60, 90, 160, 8],
]
DOAN_CUOI_MS = 3.0


def doc_co_phan():
    d = json.load(open(os.path.join(THU_MUC, "..", "ch7", "ket-qua", "co_phan.json")))
    return [cp for _, cp in d["co_phan_theo_nut"]], f"slot {cham(d['slot'])}, {d['lay_luc']}"


def chon_theo_co_phan(rng, cong_don, tong):
    x = rng.randrange(tong)
    lo, hi = 0, len(cong_don) - 1
    while lo < hi:
        m = (lo + hi) // 2
        if cong_don[m] > x:
            hi = m
        else:
            lo = m + 1
    return lo


def moc_theo_vung(khoa, co_phan, vung, doan, nguong_tu, nguong_mau, chat=False):
    """Với mỗi vùng đích r: thời điểm cổ phần cộng dồn của các thông điệp tới (gửi lúc khoa[v], chưa cộng đoạn cuối
    của nút đích) đạt ngưỡng: >= nguong_tu/nguong_mau của tổng, hoặc > nếu chat."""
    tong = sum(co_phan)
    kq = []
    for r in range(len(VUNG)):
        den = sorted((khoa[v] + doan[v] + TRE[vung[v]][r], co_phan[v]) for v in range(len(co_phan)))
        cong = 0
        moc = None
        for t, cp in den:
            cong += cp
            dat = cong * nguong_mau > nguong_tu * tong if chat else cong * nguong_mau >= nguong_tu * tong
            if dat:
                moc = t
                break
        kq.append(moc)
    return kq


def phan_vi_theo_co_phan(mau, cac_p):
    """mau: danh sách (giá trị, trọng số). Trả các phân vị theo trọng số."""
    mau = sorted(mau)
    tong = sum(w for _, w in mau)
    kq, cong, i = [], 0, 0
    for p in cac_p:
        dich = p * tong
        while cong + mau[i][1] < dich:
            cong += mau[i][1]
            i += 1
        kq.append(mau[i][0])
    return kq


def trung_binh(mau):
    return sum(x * w for x, w in mau) / sum(w for _, w in mau)


def chay():
    co_phan, nguon_cp = doc_co_phan()
    n = len(co_phan)
    tong = sum(co_phan)
    rng = random.Random(HAT_GIONG)
    ten_vung = [t for t, _ in VUNG]
    vung = rng.choices(range(len(VUNG)), weights=[p for _, p in VUNG], k=n)
    doan = [rng.uniform(0, DOAN_CUOI_MS) for _ in range(n)]
    cong_don, c = [], 0
    for cp in co_phan:
        c += cp
        cong_don.append(c)

    def d(a, b):
        return 0.0 if a == b else TRE[vung[a]][vung[b]] + doan[a] + doan[b]

    n80 = NGUONG_CHUNG_CHI["FinalizeFast"]
    n60 = NGUONG_CHUNG_CHI["Notarize"]
    nguong_oc = int(tong * NGUONG_BO_PHIEU)

    # Công thức của sách trắng, không phụ thuộc lãnh đạo: mọi nút gửi lúc 0.
    khong = [0.0] * n
    d80 = moc_theo_vung(khong, co_phan, vung, doan, n80.numerator, n80.denominator)
    d60 = moc_theo_vung(khong, co_phan, vung, doan, n60.numerator, n60.denominator)
    cong_thuc = [(min(d80[vung[u]] + doan[u], 2 * (d60[vung[u]] + doan[u])), co_phan[u]) for u in range(n)]

    mau = {"alpenglow": [], "alpenglow_chi_nhanh_80": [], "alpenglow_chi_cham_60": [], "tower_oc_400": [],
           "tower_oc_200": [], "tower_goc_400": [], "tower_goc_200": []}
    nhan_khoi = []
    nhanh_thang = 0
    so_khoi_oc = {400: {}, 200: {}}
    for _ in range(SO_LAN):
        ld = chon_theo_co_phan(rng, cong_don, tong)
        ld1 = chon_theo_co_phan(rng, cong_don, tong)
        ld31 = chon_theo_co_phan(rng, cong_don, tong)
        t = [d(ld, v) for v in range(n)]
        nhan_khoi.extend((t[v], co_phan[v]) for v in range(n))
        # --- Alpenglow ---
        q80 = moc_theo_vung(t, co_phan, vung, doan, n80.numerator, n80.denominator)
        q60 = moc_theo_vung(t, co_phan, vung, doan, n60.numerator, n60.denominator)
        t80 = [q80[vung[u]] + doan[u] for u in range(n)]
        t60 = [max(t[u], q60[vung[u]] + doan[u]) for u in range(n)]
        qf = moc_theo_vung(t60, co_phan, vung, doan, n60.numerator, n60.denominator)
        for u in range(n):
            cham_ = qf[vung[u]] + doan[u]
            mau["alpenglow"].append((min(t80[u], cham_), co_phan[u]))
            mau["alpenglow_chi_nhanh_80"].append((t80[u], co_phan[u]))
            mau["alpenglow_chi_cham_60"].append((cham_, co_phan[u]))
            if t80[u] <= cham_:
                nhanh_thang += co_phan[u]
        # --- TowerBFT ---
        toi = sorted((t[v] + d(v, ld1), co_phan[v]) for v in range(n))
        for T in (400, 200):
            cong, k_oc = 0, None
            for luc, cp in toi:
                cong += cp
                if cong > nguong_oc:
                    k_oc = max(1, -(-luc // T))      # ceil(luc / T), ít nhất là khối kế
                    k_oc = int(k_oc)
                    break
            so_khoi_oc[T][k_oc] = so_khoi_oc[T].get(k_oc, 0) + 1
            for u in range(n):
                mau[f"tower_oc_{T}"].append((k_oc * T + d(ld1, u), co_phan[u]))
                mau[f"tower_goc_{T}"].append((THAP_TOI_DA * T + d(ld31, u), co_phan[u]))
    return {"co_phan": co_phan, "nguon_cp": nguon_cp, "vung": vung, "ten_vung": ten_vung, "mau": mau,
            "cong_thuc": cong_thuc, "d80": d80, "d60": d60, "nhan_khoi": nhan_khoi,
            "nhanh_thang": nhanh_thang / (tong * SO_LAN), "so_khoi_oc": so_khoi_oc}


TEN = [("alpenglow", "Alpenglow: min(chot nhanh 80%, chot cham 60%)"),
       ("alpenglow_chi_nhanh_80", "Alpenglow: chi duong chot nhanh (80%)"),
       ("alpenglow_chi_cham_60", "Alpenglow: chi duong chot cham (2 vong 60%)"),
       ("tower_oc_200", "TowerBFT slot 200 ms: xac nhan lac quan"),
       ("tower_oc_400", "TowerBFT slot 400 ms: xac nhan lac quan"),
       ("tower_goc_200", "TowerBFT slot 200 ms: goc (32 phieu lien tiep)"),
       ("tower_goc_400", "TowerBFT slot 400 ms: goc (32 phieu lien tiep)")]

if __name__ == "__main__":
    kq = chay()
    cp, vung = kq["co_phan"], kq["vung"]
    tong = sum(cp)
    print("# So thoi gian chot TowerBFT va Alpenglow: MO PHONG CUA SACH (khong phai so do mang chinh)")
    print(f"co phan: {len(cp)} nut cua mang chinh (code/ch7/ket-qua/co_phan.json, {kq['nguon_cp']})")
    print(f"hat giong random.Random({HAT_GIONG}); {SO_LAN} lan lap, moi lan chon lanh dao L, lanh dao ke L1 va lanh dao thu 31 theo co phan")
    print("GIA DINH: gan vung ngau nhien theo xac suat duoi day; do tre mot chieu = TRE[vung][vung] + doan cuoi hai dau (deu trong [0, 3] ms)")
    print("vung           xac suat  so nut  co phan")
    for r, (ten, p) in enumerate(VUNG):
        so = sum(1 for v in vung if v == r)
        phan = sum(cp[v] for v in range(len(cp)) if vung[v] == r) / tong
        print(f"  {ten:13} {p:>6.2f}  {so:>6}  {phan * 100:>6.1f}%")
    print("ma tran TRE (ms, mot chieu):")
    for r, hang in enumerate(TRE):
        print(f"  {VUNG[r][0]:13} " + " ".join(f"{x:>4}" for x in hang))
    p = phan_vi_theo_co_phan(kq["nhan_khoi"], [0.5, 0.9])
    print(f"thoi diem nhan khoi d(L, v), theo co phan: trung vi {p[0]:.0f} ms, p90 {p[1]:.0f} ms")

    print("\n## 1. Cong thuc cua sach trang: min(delta_80%, 2 delta_60%), tinh tu luc moi nut da co khoi")
    print("delta_theta theo vung dich (ms, chua cong doan cuoi cua nut dich):")
    for r, (ten, _) in enumerate(VUNG):
        print(f"  {ten:13} delta_80% = {kq['d80'][r]:6.1f}   delta_60% = {kq['d60'][r]:6.1f}   2 delta_60% = {2 * kq['d60'][r]:6.1f}   "
              f"min = {min(kq['d80'][r], 2 * kq['d60'][r]):6.1f}")
    p = phan_vi_theo_co_phan(kq["cong_thuc"], [0.1, 0.5, 0.9])
    print(f"min(delta_80%, 2 delta_60%) theo co phan: p10 {p[0]:.0f} ms, trung vi {p[1]:.0f} ms, p90 {p[2]:.0f} ms")

    print("\n## 2. Phan vi theo co phan (ms, tinh tu luc lanh dao gui xong khoi)")
    print(f"{'phuong an':52} {'p10':>8} {'p50':>8} {'p90':>8} {'tr.binh':>8}")
    dong_csv = ["phuong_an,p10,p50,p90,trung_binh"]
    for khoa, ten in TEN:
        p = phan_vi_theo_co_phan(kq["mau"][khoa], [0.1, 0.5, 0.9])
        tb = trung_binh(kq["mau"][khoa])
        print(f"{ten:52} {p[0]:>8.0f} {p[1]:>8.0f} {p[2]:>8.0f} {tb:>8.0f}")
        dong_csv.append(f"{khoa},{p[0]:.1f},{p[1]:.1f},{p[2]:.1f},{tb:.1f}")
    with open(os.path.join(THU_MUC, "ket-qua", "so_thoi_gian_chot.csv"), "w") as f:
        f.write("\n".join(dong_csv) + "\n")
    print(f"phan co phan chot bang duong nhanh (T80 <= duong cham): {kq['nhanh_thang'] * 100:.1f}%")
    for T in (400, 200):
        print(f"TowerBFT slot {T} ms: khoi thu k sau khoi dang xet dat xac nhan lac quan, so lan theo k: "
              f"{dict(sorted(kq['so_khoi_oc'][T].items()))}")
    print(f"moc khong phu thuoc do tre: 31 x 400 ms = {31 * 400} ms; 31 x 200 ms = {31 * 200} ms; tinh tu dau slot cua khoi "
          f"dang xet thi cong mot slot: 32 x 400 = {32 * 400} ms, 32 x 200 = {32 * 200} ms")
    a = phan_vi_theo_co_phan(kq["mau"]["alpenglow"], [0.5])[0]
    for khoa in ("tower_oc_200", "tower_oc_400", "tower_goc_200", "tower_goc_400"):
        b = phan_vi_theo_co_phan(kq["mau"][khoa], [0.5])[0]
        print(f"ti so trung vi {khoa} / alpenglow = {b:.0f} / {a:.0f} = {b / a:.1f}")

    print("\n## 3. Phan bo tich luy (ket-qua/so_thoi_gian_chot_cdf.csv)")
    cot = ["alpenglow", "alpenglow_chi_nhanh_80", "alpenglow_chi_cham_60", "tower_oc_200", "tower_oc_400"]
    sap = {k: sorted(kq["mau"][k]) for k in cot}
    tong_w = {k: sum(w for _, w in sap[k]) for k in cot}
    vi_tri = {k: 0 for k in cot}
    cong = {k: 0 for k in cot}
    dong = ["ms," + ",".join(cot)]
    for ms in range(0, 1001, 10):
        o = [str(ms)]
        for k in cot:
            while vi_tri[k] < len(sap[k]) and sap[k][vi_tri[k]][0] <= ms:
                cong[k] += sap[k][vi_tri[k]][1]
                vi_tri[k] += 1
            o.append(f"{cong[k] / tong_w[k]:.4f}")
        dong.append(",".join(o))
        if ms in (50, 100, 150, 200, 250, 300, 400, 500, 600, 800, 1000):
            print("  " + f"{ms:>5} ms: " + "  ".join(f"{k} {float(x) * 100:5.1f}%" for k, x in zip(cot, o[1:])))
    with open(os.path.join(THU_MUC, "ket-qua", "so_thoi_gian_chot_cdf.csv"), "w") as f:
        f.write("\n".join(dong) + "\n")
    print(f"da ghi {len(dong) - 1} dong (0..1000 ms, buoc 10 ms); cot la phan co phan da chot toi thoi diem do")

    print("\n## 4. Gioi han cua mo hinh")
    print("- vi tri dia ly cua cac nut la gia dinh; sach trang dung so do tre thuc va phan bo co phan epoch 780 (dong 2289-2294)")
    print("- khong mo phong Turbine/Rotor, thuc thi khoi, kiem chu ky, mat goi, nhanh re, slot bi bo, phieu TowerBFT qua gossip")
    print("- muc finalized cua RPC thoi TowerBFT con cho hon 2/3 co phan cung dat goc; mo hinh chi tinh goc cuc bo")
