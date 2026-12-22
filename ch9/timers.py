"""Thời gian chờ cục bộ của Votor: công thức tính tay, kiểm bằng Python (không phải số đo, không chạy mã Agave).

Quy tắc đọc từ agave:votor/src/timer_manager/timers.rs:
  calculate_timeout_multiplier (dòng 19-32):  hệ số = 1,05^w, w = (slot đầu cửa sổ - standstill_slot) div 4
  TimeoutConfig::scaled (dòng 42-53):         delta_timeout = min(DELTA_TIMEOUT x hệ số, MAX_TIMEOUT); chỉ thành phần này
                                              được nhân; delta_first_fec_set và delta_block giữ nguyên
  TimerState::new / progress (dòng 88-160):   TimeoutCrashedLeader(slot đầu) tại T + delta_timeout + delta_first_fec_set;
                                              Timeout(slot thứ i) tại T + delta_timeout + (i + 1) x delta_block
với T là lúc vòng sự kiện xử lý ParentReady đầu tiên của cửa sổ (event_handler.rs:258) và
delta_first_fec_set = delta_block = ns_per_slot = 200 ms (event_handler.rs:256-257).

Ghi ket-qua/timers.csv (cột: w, he_so, delta_timeout_ms, timeout_slot_0..3_ms) cho hình fig:ch9-gian-timeout.
Đối chiếu: ba kiểm thử của chính tệp timers.rs (đọc số từ mã) và bảng cửa sổ của votor_nut.py (bài toán 2)."""
import math
import os
import re

from hang_so import (DELTA_BLOCK_MS, DELTA_STANDSTILL_MS, DELTA_TIMEOUT_MS, HE_SO_GIAN, SACH_TRANG, SO_SLOT_MOI_CUA_SO,
                     TRAN_TIMEOUT_S, doc_dong, han_lanh_dao_ms, nguon)

TEP_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "timers.csv")
TEP_RS = "agave:votor/src/timer_manager/timers.rs"
TRAN_MS = TRAN_TIMEOUT_S * 1000.0


def he_so(slot, standstill_slot):
    """calculate_timeout_multiplier: 1.0 khi không đứng yên; 1,05^w khi đứng yên (f64, như 1.05_f64.powi)."""
    if standstill_slot is None:
        return 1.0
    return float(HE_SO_GIAN) ** (max(slot - standstill_slot, 0) // SO_SLOT_MOI_CUA_SO)


def delta_timeout_ms(w, goc_ms=DELTA_TIMEOUT_MS):
    return min(goc_ms * float(HE_SO_GIAN) ** w, TRAN_MS)


def cac_moc(w, delta_block=DELTA_BLOCK_MS, delta_ffs=None, goc_ms=DELTA_TIMEOUT_MS):
    """(TimeoutCrashedLeader, [Timeout của 4 slot]) tính bằng ms kể từ ParentReady."""
    dt = delta_timeout_ms(w, goc_ms)
    ffs = delta_block if delta_ffs is None else delta_ffs
    return dt + ffs, [dt + (i + 1) * delta_block for i in range(SO_SLOT_MOI_CUA_SO)]


def kiem_thu_rust():
    """Chạy lại ba kiểm thử của timers.rs với số đọc từ mã: (tên, dòng, mô tả, đạt)."""
    kq = []
    # timer_state_with_multiplier, dòng 402-448
    dong = doc_dong(TEP_RS, 402, 448)
    assert dong[1].strip() == "fn timer_state_with_multiplier() {", dong[1]
    ms = [int(x) for x in re.findall(r"Duration::from_millis\((\d+)\)", "\n".join(dong))]
    dt, ffs, db, mong_1, mong_2 = ms[0], ms[1], ms[2], ms[3], ms[4]
    assert (dt, ffs, db, mong_1, mong_2) == (100, 10, 50, 105, 155), ms
    assert "scaled(NUM_CONSECUTIVE_LEADER_SLOTS.get() as Slot, Some(0))" in dong[15]
    hs = he_so(SO_SLOT_MOI_CUA_SO, 0)
    lan_1 = dt * hs + ffs                       # TimerState::new, dòng 95-99
    lan_2 = lan_1 + db - ffs                    # progress, dòng 127-131
    dat = abs(lan_1 - (mong_1 + ffs)) <= 0.1 and abs(lan_2 - mong_2) <= 0.1      # kiểm thử cho phép lệch 100 micro giây
    kq.append(("timer_state_with_multiplier", "402-448",
               f"delta_timeout {dt} ms, first_fec_set {ffs} ms, delta_block {db} ms, w = 1: TimeoutCrashedLeader tai "
               f"{lan_1:.3f} ms (mong doi {mong_1} + {ffs}), Timeout(slot dau) tai {lan_2:.3f} ms (mong doi {mong_2})", dat))
    # test_calculate_timeout_multiplier, dòng 450-475
    dong = doc_dong(TEP_RS, 450, 475)
    assert dong[1].strip() == "fn test_calculate_timeout_multiplier() {", dong[1]
    van = "\n".join(dong)
    truong_hop = [(int(a), None if b == "None" else int(re.search(r"\d+", b).group()))
                  for a, b in re.findall(r"calculate_timeout_multiplier\((\d+), (None|Some\(\d+\))\)", van)]
    assert truong_hop == [(100, None), (0, 0), (4, 0), (8, 0), (40, 0), (28, 20)], truong_hop
    mong = [1.0, 1.0, 1.05, 1.1025, 1.05 ** 10, 1.1025]
    dat = all(abs(he_so(s, ss) - m) < 0.001 for (s, ss), m in zip(truong_hop, mong))
    kq.append(("test_calculate_timeout_multiplier", "450-475",
               "; ".join(f"({s}, {ss}) -> {he_so(s, ss):.6f}" for s, ss in truong_hop), dat))
    # timer_state_caps_at_max_timeout, dòng 477-507
    dong = doc_dong(TEP_RS, 477, 507)
    assert dong[1].strip() == "fn timer_state_caps_at_max_timeout() {", dong[1]
    assert ".scaled(1000, Some(0));" in "\n".join(dong)
    w = 1000 // SO_SLOT_MOI_CUA_SO
    dt = delta_timeout_ms(w)
    kq.append(("timer_state_caps_at_max_timeout", "477-507",
               f"slot 1000, standstill_slot 0: w = {w}, 400 x 1,05^{w} = {DELTA_TIMEOUT_MS * float(HE_SO_GIAN) ** w:.3e} ms "
               f"-> cat ve {dt / 1000:.0f} s; TimeoutCrashedLeader tai MAX_TIMEOUT + delta_first_fec_set", dt == TRAN_MS))
    return kq


if __name__ == "__main__":
    print("# Thoi gian cho cua Votor: TINH TAY, kiem bang Python (khong phai so do, khong chay ma Agave).")
    print(f"# Nguon: DELTA_TIMEOUT {nguon('DELTA_TIMEOUT_MS')}; delta_block {nguon('NS_MOI_SLOT_200')};")
    print(f"#   he so {nguon('HE_SO_GIAN')}; tran {nguon('MAX_TIMEOUT_S')}; DELTA_STANDSTILL {nguon('DELTA_STANDSTILL_MS')};")
    print("#   cong thuc: agave:votor/src/timer_manager/timers.rs:42-53, 88-160; sach trang Dinh nghia 17 (dong 1113-1117).")

    print("\n## 1. Khong dung yen (w = 0), ms ke tu ParentReady cua cua so 8-11")
    tcl, t = cac_moc(0)
    print(f"mang chinh / Agave: delta_timeout = {DELTA_TIMEOUT_MS} ms, delta_block = {DELTA_BLOCK_MS} ms")
    print(f"  TimeoutCrashedLeader(8) = {DELTA_TIMEOUT_MS} + {DELTA_BLOCK_MS} = {tcl:.0f} ms")
    print("  Timeout(8), Timeout(9), Timeout(10), Timeout(11) = " + ", ".join(f"{x:.0f}" for x in t) + " ms")
    han = [han_lanh_dao_ms(i) for i in range(SO_SLOT_MOI_CUA_SO)]
    print(f"  han hoan thanh khoi cua lanh dao (tu block_timer): {', '.join(map(str, han))} ms; khoang du toi Timeout: "
          + ", ".join(f"{x - h:.0f}" for x, h in zip(t, han)) + " ms")
    assert [round(x) for x in t] == [600, 800, 1000, 1200] and han == [144, 344, 544, 744]
    st_block = SACH_TRANG["delta_block_ms"]
    st_delta = 400
    _, t_st = cac_moc(0, delta_block=st_block, goc_ms=3 * st_delta)
    print(f"sach trang (tham so mo phong; Bang 10 dong 2159: delta_block = {st_block} ms; dong 462: Delta ~ {st_delta} ms; "
          f"dong 1110-1112: delta_timeout co the dat 1 Delta + 2 Delta = {3 * st_delta} ms):")
    print("  Timeout cua bon slot = " + ", ".join(f"{x:.0f}" for x in t_st) + " ms (cong thuc Dinh nghia 17; sach trang khong co TimeoutCrashedLeader)")

    print("\n## 2. Dung yen: delta_timeout = min(400 x 1,05^w, 3.600.000) ms")
    print("  w     he so    delta_timeout (ms)   Timeout slot 0..3 (ms ke tu ParentReady)")
    for w in (0, 1, 2, 3, 4, 5, 10, 15, 16, 20, 21, 50, 100, 150, 186, 187, 200):
        _, t = cac_moc(w)
        print(f"{w:4}  {float(HE_SO_GIAN) ** w:9.4f}  {delta_timeout_ms(w):18.3f}   " + ", ".join(f"{x:.1f}" for x in t))
    w20 = delta_timeout_ms(20)
    print(f"400 x 1,05^20 = {w20:.3f} ms (xap xi 1.061 ms)")
    assert abs(w20 - 1061.319) < 0.001
    w_tran = math.ceil(math.log(TRAN_MS / DELTA_TIMEOUT_MS) / math.log(float(HE_SO_GIAN)))
    assert delta_timeout_ms(w_tran) == TRAN_MS and delta_timeout_ms(w_tran - 1) < TRAN_MS
    print(f"cham tran: 1,05^w >= 3.600.000 / 400 = {TRAN_MS / DELTA_TIMEOUT_MS:.0f}  <=>  w >= ln(9000) / ln(1,05) = "
          f"{math.log(TRAN_MS / DELTA_TIMEOUT_MS) / math.log(float(HE_SO_GIAN)):.2f}  ->  w = {w_tran} "
          f"(w = {w_tran - 1}: {delta_timeout_ms(w_tran - 1) / 1000:.1f} s; w = {w_tran}: {delta_timeout_ms(w_tran) / 1000:.0f} s)")
    print(f"w = {w_tran} tuong ung slot dau cua so cach standstill_slot tu {w_tran * SO_SLOT_MOI_CUA_SO} slot")

    # chuỗi cửa sổ thất bại liên tiếp: mỗi cửa sổ kéo dài delta_timeout + delta_block + độ trễ mạng
    tre = 50.0
    print(f"\n## 3. Chuoi cua so khong co khoi nao (moi nut Skip ca cua so tai Timeout(slot dau); do tre mang {tre:.0f} ms)")
    print("# T_1 = 0; T_(k+1) = T_k + delta_timeout_k + 200 + 50; delta_timeout_k = 400 neu T_k < 10.000 ms (chua phat hien")
    print("# dung yen), nguoc lai 400 x 1,05^w voi w = (slot dau - 7) div 4 = k - 1 (standstill_slot = 7).")
    T, bang = 0.0, []
    for k in range(1, 400):
        slot = 8 + SO_SLOT_MOI_CUA_SO * (k - 1)
        w = None if T < DELTA_STANDSTILL_MS else (slot - 7) // SO_SLOT_MOI_CUA_SO
        dt = DELTA_TIMEOUT_MS if w is None else delta_timeout_ms(w)
        bang.append((k, slot, T, w, dt))
        T += dt + DELTA_BLOCK_MS + tre
    for k, slot, T0, w, dt in bang[:3] + bang[15:24]:
        print(f"  cua so {k:3} (slot {slot:4}): ParentReady tai {T0:10.1f} ms, w = {'-' if w is None else w:>3}, "
              f"delta_timeout = {dt:9.3f} ms, Skip tai {T0 + dt + DELTA_BLOCK_MS:10.1f} ms")
    k_tran = next(x for x in bang if x[4] == TRAN_MS)
    print(f"  cua so dau tien cham tran: cua so {k_tran[0]} (w = {k_tran[3]}), bat dau sau {k_tran[2] / 3600000:.2f} gio "
          f"dung yen lien tuc")
    k_1s = next(x for x in bang if x[4] >= 1000.0)
    k_10s = next(x for x in bang if x[4] >= 10000.0)
    print(f"  delta_timeout vuot 1 s tu cua so {k_1s[0]} (w = {k_1s[3]}, sau {k_1s[2] / 1000:.1f} s); vuot 10 s tu cua so "
          f"{k_10s[0]} (w = {k_10s[3]}, sau {k_10s[2] / 1000:.1f} s)")

    print("\n## 4. Doi chieu")
    for ten, dong, mo_ta, dat in kiem_thu_rust():
        print(f"kiem thu Rust {ten} (timers.rs:{dong}): {mo_ta}  {'DAT' if dat else 'LECH'}")
        assert dat
    from votor_nut import vet_bai_toan_2
    _kq, _mp, bang_mp = vet_bai_toan_2()
    lech = [(a, b) for a, b in zip(bang, bang_mp)
            if a[1] != b[1] or abs(a[2] - b[2]) > 1e-6 or abs(a[4] - b[3]) > 1e-6]
    print(f"votor_nut.py bai-toan-2: {len(bang_mp)} cua so, ParentReady va delta_timeout trung voi cong thuc muc 3: "
          f"{'DAT' if not lech else 'LECH ' + str(lech[:2])}")
    assert not lech

    with open(TEP_CSV, "w", encoding="utf8") as f:
        f.write("w,he_so,delta_timeout_ms,timeout_slot_0_ms,timeout_slot_1_ms,timeout_slot_2_ms,timeout_slot_3_ms\n")
        for w in range(0, 201):
            _, t = cac_moc(w)
            f.write(f"{w},{float(HE_SO_GIAN) ** w:.6f},{delta_timeout_ms(w):.3f}," + ",".join(f"{x:.3f}" for x in t) + "\n")
    print("\nda ghi ket-qua/timers.csv: w = 0..200, 7 cot (w, he_so, delta_timeout_ms, timeout_slot_0..3_ms); dong dau la ten cot")
