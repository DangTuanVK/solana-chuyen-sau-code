"""Kích hoạt và ngừng dần cổ phần với hạn mức 9% mỗi epoch (SIMD-0391): mô phỏng của sách bằng số nguyên.

Chép lại hai hàm của kho stake (commit b24552c6):
  han_muc           <-> calculate_stake_change_allowance, stake:interface/src/warmup_cooldown_allowance.rs:55-93
  trang_thai        <-> Delegation::stake_activating_and_deactivating_v2 (state.rs:828-917) và stake_and_activating_v2
                        (state.rs:920-1009)
Lịch sử cổ phần của mạng thu nhỏ được dựng như Stakes::calculate_activated_stake của Agave
(agave:runtime/src/stakes.rs:443-484): mục của epoch e là TỔNG trạng thái của mọi ủy quyền tại e.

Đây là mô phỏng của sách (Python), chưa phải kết quả chạy mã Rust; phần đối chiếu với crate solana-stake-interface nằm ở
dự án Rust của chương (kinh-te-thu/). Mọi số của mạng thu nhỏ là số minh họa."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
from hang_so import BPS, TOC_DO_BPS, TOC_DO_CU_BPS, LAMPORT_MOI_SOL, SLOT_MOI_EPOCH, han_muc, nguon  # noqa: E402

U64_MAX = 2**64 - 1


class UyQuyen:
    """Delegation (stake:interface/src/state.rs:570): stake, activation_epoch, deactivation_epoch."""

    def __init__(self, stake, kich_hoat, ngung=U64_MAX):
        self.stake, self.kich_hoat, self.ngung = stake, kich_hoat, ngung


def co_phan_va_dang_kich_hoat(u, dich, lich_su, bps=TOC_DO_BPS):
    """stake_and_activating_v2: trả (effective, activating) và danh sách các bước (epoch, còn lại, hạn mức, đã kích hoạt)."""
    buoc = []
    if u.kich_hoat == U64_MAX:                       # cổ phần khởi nguyên
        return u.stake, 0, buoc
    if u.kich_hoat == u.ngung:                       # ủy quyền và ngừng trong cùng epoch
        return 0, 0, buoc
    if dich == u.kich_hoat:
        return 0, u.stake, buoc
    if dich < u.kich_hoat:
        return 0, 0, buoc
    if u.kich_hoat not in lich_su:                   # rơi khỏi 512 mục: coi như đã kích hoạt đủ
        return u.stake, 0, buoc
    truoc, mang = u.kich_hoat, lich_su[u.kich_hoat]
    da = 0
    while True:
        nay = truoc + 1
        if mang[1] == 0:                             # prev_cluster_stake.activating == 0
            break
        con_lai = u.stake - da
        moi = han_muc(con_lai, mang[1], mang[0], bps)
        da += max(moi, 1)                            # mỗi epoch tiến ít nhất 1 lamport
        buoc.append((nay, con_lai, moi, min(da, u.stake)))
        if da >= u.stake:
            da = u.stake
            break
        if nay >= dich or nay >= u.ngung:
            break
        if nay not in lich_su:
            break
        truoc, mang = nay, lich_su[nay]
    return da, u.stake - da, buoc


def trang_thai(u, dich, lich_su, bps=TOC_DO_BPS):
    """stake_activating_and_deactivating_v2: trả (effective, activating, deactivating)."""
    hieu_dung, dang_kh, _ = co_phan_va_dang_kich_hoat(u, dich, lich_su, bps)
    if dich < u.ngung:
        return hieu_dung, dang_kh, 0
    if dich == u.ngung:
        return hieu_dung, 0, hieu_dung               # with_deactivating(effective)
    if u.ngung not in lich_su:
        return 0, 0, 0
    truoc, mang = u.ngung, lich_su[u.ngung]
    con = hieu_dung
    while True:
        nay = truoc + 1
        if mang[2] == 0:                             # prev_cluster_stake.deactivating == 0
            break
        moi = han_muc(con, mang[2], mang[0], bps)
        con = max(con - max(moi, 1), 0)              # saturating_sub
        if con == 0:
            break
        if nay >= dich:
            break
        if nay not in lich_su:
            break
        truoc, mang = nay, lich_su[nay]
    return con, 0, con


def dung_lich_su(nen, cac_uy_quyen, so_epoch):
    """Lịch sử của mạng thu nhỏ: mục e = (nen, 0, 0) + tổng trạng thái của các ủy quyền tại e, tính lần lượt e = 0, 1, ..."""
    lich_su = {}
    for e in range(so_epoch):
        tong = [nen, 0, 0]
        for u in cac_uy_quyen:
            for i, x in enumerate(trang_thai(u, e, lich_su)):
                tong[i] += x
        lich_su[e] = tuple(tong)
    return lich_su


def main():
    print("# Kich hoat va ngung dan co phan: MO PHONG CUA SACH bang so nguyen (Python), so cua mang thu nho la so minh hoa.")
    print(f"# quy tac: {nguon('TOWER_WARMUP_COOLDOWN_RATE_BPS')} (toc do {TOC_DO_BPS} bps), "
          "stake:interface/src/warmup_cooldown_allowance.rs:55-93, stake:interface/src/state.rs:828-917 va :920-1009")
    print("# cong thuc: han muc = min(floor(a x e x r / (c x 10000)), a); a = phan cua tai khoan, c = phan cua mang, "
          "e = co phan hieu dung cua mang, r = 900")

    print("\n## 1. Mot lan tinh han muc")
    print(f"a = 1000, c = 5000, e = 10000: floor(1000 x 10000 x 900 / (5000 x 10000)) = {han_muc(1000, 5000, 10000)}")
    print(f"cung so lieu voi toc do cu {TOC_DO_CU_BPS} bps: {han_muc(1000, 5000, 10000, TOC_DO_CU_BPS)}")
    a, c, e = 100 * LAMPORT_MOI_SOL, 20_000_000 * LAMPORT_MOI_SOL, 400_000_000 * LAMPORT_MOI_SOL
    tho = a * e * TOC_DO_BPS // (c * BPS)
    print(f"cham tran: a = 100 SOL, c = 20 trieu SOL, e = 400 trieu SOL: thuong = {tho / LAMPORT_MOI_SOL:.0f} SOL > a, "
          f"min tra {han_muc(a, c, e) / LAMPORT_MOI_SOL:.0f} SOL (kich hoat tron trong mot epoch)")
    print(f"dieu kien kich hoat tron trong mot epoch: c <= e x 9% (c / e <= 0,09)")
    print(f"tien it nhat 1 lamport: a = 1, c = 1.000.000, e = 1000: han muc = {han_muc(1, 10**6, 1000)}, ma cong max(han muc, 1) = 1")
    print(f"nhan bao hoa: a = e = 2^64 - 1, c = 1: tu so bao hoa o 2^128 - 1, han muc = {cham(han_muc(U64_MAX, 1, U64_MAX))} (= a, khong vuot)")

    print("\n## 2. Vi du xuyen suot voi lich su cho truoc cua dan y: effective 1000, activating 200; tai khoan 50 uy quyen o epoch 0")
    ls = {0: (1000, 200, 0), 1: (1090, 110, 0), 2: (1188, 12, 0), 3: (1200, 0, 0)}
    u = UyQuyen(50, 0)
    print(f"{'epoch dich':>10}{'effective':>11}{'activating':>12}   buoc cuoi: (epoch, con lai, han muc, da kich hoat)")
    for dich in range(0, 5):
        hd, kh, buoc = co_phan_va_dang_kich_hoat(u, dich, ls)
        print(f"{dich:>10}{hd:>11}{kh:>12}   {buoc[-1] if buoc else '-'}")
    _, _, buoc = co_phan_va_dang_kich_hoat(u, 4, ls)
    print("day so nhan moi epoch: " + ", ".join(str(max(b[2], 1)) if b[3] < 50 else str(b[1]) for b in buoc))
    for nay, con_lai, moi, da in buoc:
        m = ls[nay - 1]
        print(f"  epoch {nay}: floor({con_lai} x {m[0]} x 900 / ({m[1]} x 10000)) = {con_lai * m[0] * 900 // (m[1] * 10000)}; "
              f"min voi {con_lai} = {moi}; tong {da}")

    print("\n## 3. Cung vi du, lich su TU DUNG theo cach cua Agave (tong trang thai cua moi uy quyen)")
    print("mang thu nho: 1000 don vi da hieu dung tu truoc; hai uy quyen moi o epoch 0: X = 50 (tai khoan cua vi du) va Y = 150")
    x, y = UyQuyen(50, 0), UyQuyen(150, 0)
    ls2 = dung_lich_su(1000, [x, y], 5)
    print(f"{'epoch':>6}{'effective':>11}{'activating':>12}{'X hieu dung':>13}{'Y hieu dung':>13}{'X nhan':>8}{'Y nhan':>8}")
    tx = ty = 0
    for e_ in range(5):
        hx, hy = trang_thai(x, e_, ls2)[0], trang_thai(y, e_, ls2)[0]
        print(f"{e_:>6}{ls2[e_][0]:>11}{ls2[e_][1]:>12}{hx:>13}{hy:>13}{hx - tx:>8}{hy - ty:>8}")
        tx, ty = hx, hy
    print("=> X van nhan 22, 24, 4; nhung muc lich su la (1089, 111) va (1186, 14), khong phai (1090, 110) va (1188, 12):")
    print("   moi tai khoan lam tron xuong rieng (22 + 67 = 89 < 90), nen tong cua mang nho hon 9% x 1000.")

    print("\n## 4. Ngung dan (bai tap 1): tai khoan 1000 SOL ngung khi effective = 400 trieu SOL, deactivating = 50 trieu SOL (khong doi)")
    con = 1000 * LAMPORT_MOI_SOL
    e, c = 400_000_000 * LAMPORT_MOI_SOL, 50_000_000 * LAMPORT_MOI_SOL
    print(f"ti le moi epoch = e x 900 / (c x 10000) = {e * 900 / (c * 10000)}")
    for k in range(1, 6):
        moi = han_muc(con, c, e)
        con -= max(moi, 1)
        print(f"  sau {k} epoch: ngung them {cham(moi)} lamport, con hieu luc {cham(con)} lamport = {con / LAMPORT_MOI_SOL:.9f} SOL")
    print("kiem bang ham trang_thai (lich su co dinh):")
    ls3 = {k: (e, 0, c) for k in range(0, 8)}
    u3 = UyQuyen(1000 * LAMPORT_MOI_SOL, U64_MAX, 0)
    print("  " + ", ".join(f"epoch {k}: {trang_thai(u3, k, ls3)[0] / LAMPORT_MOI_SOL:.9f} SOL" for k in range(0, 4)))

    print("\n## 5. Thoi gian thuc")
    print(f"mot epoch = {cham(SLOT_MOI_EPOCH)} slot x 0,2 s = {SLOT_MOI_EPOCH * 0.2 / 3600:.0f} gio; thoi slot 400 ms la "
          f"{SLOT_MOI_EPOCH * 0.4 / 3600:.0f} gio: han muc 9% moi epoch nay nhanh gap doi theo thoi gian thuc")


if __name__ == "__main__":
    main()
