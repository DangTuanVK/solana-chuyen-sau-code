"""Lịch lạm phát và ngân sách của một epoch: tính tay, kiểm bằng Python. Ghi thêm ket-qua/lam_phat.csv cho hình pgfplots.

Quy tắc đọc từ mã:
  Inflation::full và Inflation::total      sdk:inflation/src/lib.rs:81-102   rate(t) = max(0,08 x 0,85^t, 0,015)
  Bank::calculate_epoch_inflation_rewards  agave:runtime/src/bank.rs:3187-3214 (nhánh f64 đang chạy: :3210-3213)
  Bank::slot_in_year_for_inflation         agave:runtime/src/bank.rs:3118-3122 (t tính theo số slot của từng chế độ)
  SLOT_PARAMS_200MS.slots_per_year         agave:runtime/src/slot_params.rs:173
Đường taper 0,30 (SIMD-0550, cổng double_disinflation_rate CHƯA bật trên mạng chính) vẽ theo công thức của nhánh f64:
Bank::apply_double_disinflation_rate (bank.rs:6315-6320) chỉ đổi trường taper, nên Inflation::total trả
0,08 x 0,70^t với cùng t tính từ mốc bắt đầu lạm phát. Nhánh số nguyên (SIMD-0607, cũng chưa bật) neo tỉ lệ tại slot kích
hoạt (bank.rs:3167-3178) và cho đường khác; tệp csv ghi cả hai cách với mốc kích hoạt giả định t0 = 5,083 năm (đầu epoch
1121). Số của mục 3 là số MINH HỌA (cung 600 triệu SOL, t = 5,9); số của mạng chính nằm ở kinh_te_rpc.txt."""
import csv
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
import hang_so as H  # noqa: E402

TEP_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "lam_phat.csv")
T0_GIA_DINH = 5.083          # năm; đầu epoch 1121 theo kinh_te_rpc.txt (t = 5,0829)


def rate_neo(t, t0=T0_GIA_DINH):
    """Cách của nhánh số nguyên (bank.rs:3167-3178): taper 0,15 tới t0, sau đó taper 0,30 từ tỉ lệ tại t0."""
    if t <= t0:
        return H.ti_le_lam_phat(t)
    return max(max(0.08 * 0.85 ** t0, 0.015) * 0.70 ** (t - t0), 0.015)


def main():
    khoi, cuoi, taper = float(H.LP_BAN_DAU), float(H.LP_CUOI), float(H.LP_TAPER)
    print("# Lich lam phat: TINH TAY, kiem bang Python (f64 nhu ma). So o muc 3 la so MINH HOA, khong phai so cua mang chinh.")
    print(f"# quy tac: {H.nguon('DEFAULT_INITIAL')}, {H.nguon('DEFAULT_TERMINAL')}, {H.nguon('DEFAULT_TAPER')}, "
          f"{H.nguon('Inflation::full.foundation')} (phan quy = 0), agave:runtime/src/bank.rs:3210-3213, {H.nguon('slots_per_year_200')}")
    print("\n## 1. rate(t) = max(0,08 x 0,85^t, 0,015)")
    for t in (0, 1, 2, 3, 4, 5, 5.9, 6, 8, 10, 10.3, 11, 15):
        print(f"  t = {t:>5}: {H.ti_le_lam_phat(t) * 100:.4f}%")
    t_cham = math.log(cuoi / khoi) / math.log(1 - taper)
    t_cham_30 = math.log(cuoi / khoi) / math.log(1 - float(H.LP_TAPER_0550))
    print(f"  cham 1,5% tai t = ln(0,015/0,08) / ln(0,85) = {t_cham:.4f} nam")
    print(f"  Inflation::default con phan quy {float(H.LP_QUY)} trong {float(H.LP_QUY_SO_NAM)} nam; Inflation::full dat phan quy = 0, "
          "nen validator(t) = total(t)")

    print("\n## 2. Do dai epoch tinh theo nam")
    for ms in (400, 350, 300, 250, 200):
        spy = float(H.THAM_SO_SLOT[ms]["slot_nam"])
        print(f"  slot {ms} ms: slots_per_year = {spy!r}; d = 432000 / slots_per_year = {H.SLOT_MOI_EPOCH / spy:.8f} nam = "
              f"{H.SLOT_MOI_EPOCH * ms / 1000 / 86400:.2f} ngay; slots_per_year x {ms} ms = {spy * ms / 1000 / 86400:.6f} ngay")
    d = H.SLOT_MOI_EPOCH / float(H.SLOT_MOI_NAM)
    print(f"  d (200 ms) = {d!r}; 1 / d = {1 / d:.6f} epoch moi nam; d x 365,25 = {d * 365.25:.6f} ngay")
    print("  he qua SIMD-0525: slots_per_year gap doi so voi 400 ms, nen ngan sach moi epoch giam mot nua, lam phat theo nam khong doi")

    print("\n## 3. Ngan sach epoch I = floor(rate x cung x d): vi du MINH HOA (cung 600 trieu SOL, t = 5,9)")
    cung = 600_000_000 * H.LAMPORT_MOI_SOL
    r = H.ti_le_lam_phat(5.9)
    I = int(r * float(cung) * d)
    print(f"  rate(5,9) = {r!r} = {r * 100:.4f}%")
    print(f"  I = floor({r!r} x {cung} x {d!r}) = {cham(I)} lamport = {I / 1e9:,.3f} SOL")
    print(f"  mot nam: I / d = {I / d / 1e9:,.0f} SOL = {I / d / cung * 100:.4f}% cung")
    r2 = 0.030666
    print(f"  neu lam tron rate ve 3,0666% truoc khi nhan (cach cua ban khao sat luot dau): I = {cham(int(r2 * float(cung) * d))} lamport")
    kep = int(((1 + r) ** d - 1) * cung)
    print(f"  cong thuc lai kep cua SIMD-0326 ((1 + rate)^d - 1) x cung = {cham(kep)} lamport; nho hon cach tuyen tinh cua ma "
          f"{cham(I - kep)} lamport ({(I - kep) / I * 100:.3f}%)")

    print("\n## 4. Bai tap 2: taper 0,30 cua SIMD-0550 (cong chua bat)")
    print(f"  (a) ap dung tu t = 0 (cong thuc cua nhanh f64 sau khi doi truong taper): 0,08 x 0,70^t cham 1,5% tai "
          f"t = ln(0,015/0,08) / ln(0,70) = {t_cham_30:.4f} nam (so voi {t_cham:.4f} nam o taper 0,15)")
    r0 = H.ti_le_lam_phat(T0_GIA_DINH)
    t_neo = T0_GIA_DINH + math.log(cuoi / r0) / math.log(0.70)
    print(f"  (b) neo tai luc kich hoat (nhanh so nguyen, bank.rs:3167-3178), gia dinh kich hoat o t0 = {T0_GIA_DINH}: rate(t0) = "
          f"{r0 * 100:.4f}%; cham 1,5% tai t0 + ln(0,015/rate(t0)) / ln(0,70) = {t_neo:.4f} nam")
    print(f"      tuc som hon {t_cham - t_neo:.3f} nam so voi lich hien nay")
    print(f"  (c) theo cach (a), ngay luc kich hoat o t0 ti le nhay tu {r0 * 100:.4f}% xuong {max(0.08 * 0.70 ** T0_GIA_DINH, 0.015) * 100:.4f}%")

    with open(TEP_CSV, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["t", "rate", "rate_taper30", "rate_taper30_neo"])
        for i in range(0, 151):
            t = i / 10
            w.writerow([f"{t:.1f}", f"{H.ti_le_lam_phat(t) * 100:.5f}",
                        f"{H.ti_le_lam_phat(t, float(H.LP_TAPER_0550)) * 100:.5f}", f"{rate_neo(t) * 100:.5f}"])
    print(f"\nda ghi ket-qua/lam_phat.csv: 151 dong, t = 0..15 buoc 0,1; cot rate, rate_taper30 (cach a), rate_taper30_neo (cach b), don vi %")


if __name__ == "__main__":
    main()
