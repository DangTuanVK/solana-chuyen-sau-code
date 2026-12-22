"""Các mốc đổi thời gian slot trên mạng chính (SIMD-0525), tính từ slot kích hoạt của bốn cổng.

Không gọi mạng. Slot kích hoạt lấy từ ket-qua/cong.txt. Chạy: python3 moc_slot.py > ket-qua/moc_slot.txt"""
S_E = 432_000  # số slot mỗi epoch
KICH_HOAT = {350: 440_208_000, 300: 441_936_000, 250: 447_552_000, 200: 454_464_000}  # ms -> slot


def cham(n):
    return f"{n:,}".replace(",", ".")


def hieu_luc(slot_kich_hoat):
    """feature_effective_slot: slot đầu của epoch sau epoch chứa slot kích hoạt."""
    return (slot_kich_hoat // S_E + 1) * S_E


MOC = sorted((hieu_luc(s), ms) for ms, s in KICH_HOAT.items())


def thoi_gian_slot(slot):
    """Thời gian slot danh nghĩa (ms) tại một slot."""
    ms = 400
    for moc, gia_tri in MOC:
        if slot >= moc:
            ms = gia_tri
    return ms


if __name__ == "__main__":
    print("nac_ms  slot_kich_hoat (epoch)   slot_hieu_luc (epoch)   bam_moi_tick   epoch_danh_nghia_gio")
    for ms in (400, 350, 300, 250, 200):
        kh = KICH_HOAT.get(ms)
        bam = ms * 10_000_000 // 1000 // 64  # 10^7 băm mỗi giây, 64 tick mỗi slot, cắt phần lẻ
        gio = S_E * ms / 1000 / 3600
        if kh is None:
            print(f"{ms:4d}    {'-':24} {'-':23} {cham(bam):>8}       {gio:g}")
        else:
            hl = hieu_luc(kh)
            print(f"{ms:4d}    {cham(kh):>11} ({kh // S_E})       {cham(hl):>11} ({hl // S_E})      {cham(bam):>8}       {gio:g}")
    tong = 0
    for (dau, ms), (cuoi, _) in zip(MOC, MOC[1:]):
        giay = (cuoi - dau) * ms // 1000
        tong += giay
        print(f"nac {ms} ms: {(cuoi - dau) // S_E} epoch, {cham(cuoi - dau)} slot, {cham(giay)} giay")
    print(f"tong tu slot {cham(MOC[0][0])} den het slot {cham(MOC[-1][0] - 1)}: {cham(tong)} giay = {tong / 86400:g} ngay")
    alpenglow = 459_648_000
    print(f"so epoch chay slot 200 ms truoc Alpenglow: {(alpenglow - MOC[-1][0]) // S_E} (epoch {MOC[-1][0] // S_E} den {alpenglow // S_E - 1})")
    for slot in (440_639_999, 440_640_000, 450_000_000, 484_308_550):
        print(f"thoi gian slot tai {cham(slot)}: {thoi_gian_slot(slot)} ms")
    print(f"cua so lanh dao 4 slot: {4 * 200 / 1000:g} giay; tuoi blockhash toi da 150 slot: {150 * 200 // 1000} giay")
