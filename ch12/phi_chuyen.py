"""Phí chuyển của Token-2022 (TransferFeeConfig): cài lại của sách theo calculate_fee và phép nghịch.

Nguồn quy tắc: t22:interface/src/extension/transfer_fee/mod.rs:50-55 (ceil_div), :58-70 (calculate_fee),
:89-112 (calculate_pre_fee_amount), :124-127 (calculate_inverse_fee), :152-158 (get_epoch_fee: phí mới có hiệu lực từ
epoch ghi trong newer_transfer_fee). Phí = min(ceil(amount x bps / 10.000), maximum_fee); người nhận được amount - phí,
phí cộng vào withheld_amount của tài khoản đích (t22:program/src/processor.rs:574-586).
Chạy riêng tệp này in phần "Phí chuyển" của ket-qua/quy_uoc.txt. Không gọi mạng."""
import hang_so as H
import kich_ban as K

MOT = H.MAX_FEE_BPS
U64_MAX = (1 << 64) - 1


def chia_tran(tu, mau):
    return (tu + mau - 1) // mau


def tinh_phi(so_luong, bps, phi_toi_da):
    if bps == 0 or so_luong == 0:                       # mod.rs:60-61
        return 0
    return min(chia_tran(so_luong * bps, MOT), phi_toi_da)   # mod.rs:63-68


def truoc_phi(sau_phi, bps, phi_toi_da):
    """calculate_pre_fee_amount: số nhỏ nhất gửi đi để người nhận được sau_phi; None nếu tràn u64."""
    if bps == 0:
        return sau_phi
    if sau_phi == 0:
        return 0
    if bps == MOT:
        kq = phi_toi_da + sau_phi
        return kq if kq <= U64_MAX else None
    tho = chia_tran(sau_phi * MOT, MOT - bps)
    kq = sau_phi + phi_toi_da if tho - sau_phi >= phi_toi_da else tho
    return kq if kq <= U64_MAX else None


def phi_nguoc(sau_phi, bps, phi_toi_da):
    t = truoc_phi(sau_phi, bps, phi_toi_da)
    return None if t is None else tinh_phi(t, bps, phi_toi_da)


def in_ket_qua():
    bps, tran = K.BPS, K.PHI_TOI_DA
    dong = ["## Phi chuyen Token-2022 (tinh tay kiem bang Python; cai lai cua sach theo calculate_fee)",
            "# nguon: t22:interface/src/extension/transfer_fee/mod.rs:58-70, 89-112",
            f"# tham so cua vi du: transfer_fee_basis_points = {bps} (2,5%), maximum_fee = {H.cham(tran)}",
            "# amount | amount x bps | ceil(/10.000) | phi = min(.., maximum_fee) | nguoi nhan duoc"]
    for a in (0, 1, 39, 40, 41, 100, 1_000, 1_001, 199_999, 200_000, 200_001, 1_000_001, U64_MAX):
        tho = chia_tran(a * bps, MOT)
        p = tinh_phi(a, bps, tran)
        dong.append(f"{H.cham(a)} | {H.cham(a * bps)} | {H.cham(tho)} | {H.cham(p)} | {H.cham(a - p)}")
    if tinh_phi(1_001, bps, tran) != 26 or tinh_phi(1_000_001, bps, tran) != 5_000:
        raise SystemExit("LECH: phi cua 1.001 va 1.000.001 khac 26 va 5.000")
    nguong = tran * MOT // bps
    dong.append(f"nguong cham tran: amount x {bps} / 10.000 >= {H.cham(tran)} khi amount >= {H.cham(nguong)}; "
                f"phi({H.cham(nguong)}) = {H.cham(tinh_phi(nguong, bps, tran))}, phi({H.cham(nguong - 40)}) = "
                f"{H.cham(tinh_phi(nguong - 40, bps, tran))}")
    dong.append("lam tron len: so luong nho nhat co phi 1 la 1 (ceil(250/10.000) = 1), nen khong co giao dich mien phi tru amount = 0")
    dong.append("# phep nghich: sau_phi | truoc_phi nho nhat | phi cua truoc_phi | kiem truoc - phi = sau")
    for s in (975, 976, 1_000, 195_000, 195_001, 1_000_000):
        t = truoc_phi(s, bps, tran)
        p = tinh_phi(t, bps, tran)
        dong.append(f"{H.cham(s)} | {H.cham(t)} | {H.cham(p)} | {'dung' if t - p == s else f'lech: {t - p}'}")
    dong.append("phep nghich khong luon khop tung don vi (chu thich mod.rs:114-123): calculate_fee(x) >= "
                "calculate_inverse_fee(x - calculate_fee(x)); kiem voi x = 1..100.000: "
                + ("dung" if all(tinh_phi(x, bps, tran) >= phi_nguoc(x - tinh_phi(x, bps, tran), bps, tran)
                                 for x in range(1, 100_001)) else "SAI"))
    dong.append(f"bps = 10.000 (100%): phi(1.000) = {tinh_phi(1_000, MOT, tran)}; phi(10.000) = {H.cham(tinh_phi(10_000, MOT, tran))} (bi chan boi maximum_fee)")
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
