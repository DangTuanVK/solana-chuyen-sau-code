"""Ngưỡng cổ phần của TowerBFT, của giai đoạn chuyển đổi và của Alpenglow trên ví dụ năm trình xác thực
A, B, C, D, E với cổ phần 30, 25, 20, 15, 10 (tổng 100). Tính tay, kiểm bằng fractions.Fraction; các ngưỡng f64 được
so đúng kiểu so sánh của mã (ngưỡng và kiểu so sánh đọc từ hang_so.py, tệp:dòng in ở đầu ra).

Không gọi mạng, không dùng số ngẫu nhiên."""
from fractions import Fraction
from itertools import combinations

from hang_so import (NGUONG_BO_PHIEU, NGUONG_CHUNG_CHI, NGUONG_DOI_NHANH, NGUONG_GENESIS, NGUONG_GIAN_DOI, NGUONG_TRUNG,
                     nguon, tim)

CO_PHAN = {"A": 30, "B": 25, "C": 20, "D": 15, "E": 10}
TONG = sum(CO_PHAN.values())


def tap_con():
    for k in range(1, len(CO_PHAN) + 1):
        for tap in combinations(CO_PHAN, k):
            yield "".join(tap), sum(CO_PHAN[x] for x in tap)


def vuot_f64(co_phan, tong, nguong):
    """`stake as f64 / total as f64 > nguong`: kiểu so sánh của ngưỡng độ sâu 8 và ngưỡng đổi nhánh."""
    return co_phan / tong > nguong


def xac_nhan_lac_quan(co_phan, tong):
    """VoteStakeTracker::add_vote_pubkey: ngưỡng được vượt khi cổ phần > floor(tổng × ngưỡng f64)."""
    return co_phan > int(tong * NGUONG_BO_PHIEU)


def dat_phan_so(co_phan, tong, nguong):
    """`Fraction::new(stake, total) >= nguong`: so sánh số nguyên bằng nhân chéo."""
    return Fraction(co_phan, tong) >= nguong


if __name__ == "__main__":
    cs = "agave:core/src/consensus.rs"
    print("# Nguong co phan tren vi du A-E (co phan 30, 25, 20, 15, 10; tong 100)")
    print("nguong va kieu so sanh:")
    print(f"  bo phieu o do sau 8 : co_phan/tong > 2/3 (f64 {NGUONG_BO_PHIEU!r})   {nguon('NGUONG_BO_PHIEU')}; "
          f"so sanh tai {cs}:{tim(cs, r'\) \|\| lockout > threshold_size')[1]}")
    print(f"  doi nhanh           : co_phan/tong > 0.38 (f64)   {nguon('NGUONG_DOI_NHANH')}; so sanh tai {cs}:"
          f"{tim(cs, r'> SWITCH_FORK_THRESHOLD \{')[1]}")
    print(f"  duplicate-confirmed : co_phan > floor(tong x {NGUONG_TRUNG!r})   {nguon('NGUONG_TRUNG')}")
    print(f"  xac nhan lac quan   : co_phan > floor(tong x 2/3)   agave:core/src/consensus/vote_stake_tracker.rs:"
          f"{tim('agave:core/src/consensus/vote_stake_tracker.rs', r'old_stake <= threshold_stake && threshold_stake < new_stake')[1]}")
    print(f"  chung chi 60%, 80%  : Fraction >= 60/100, 80/100   {nguon('NGUONG_Notarize')}, {nguon('NGUONG_FinalizeFast')}")
    print(f"  super-OC, Genesis   : Fraction >= 82/100   {nguon('NGUONG_GENESIS')}; so sanh tai {cs}:"
          f"{tim(cs, r'>= GENESIS_VOTE_THRESHOLD;')[1]}")

    print("\n## 1. Moi tap con")
    print("tap    co phan  >38%  >52%  >2/3  OC   >=60% >=80% >=82%")
    bang = []
    for tap, cp in sorted(tap_con(), key=lambda x: (-x[1], x[0])):
        hang = (vuot_f64(cp, TONG, NGUONG_DOI_NHANH), cp > int(TONG * NGUONG_TRUNG), vuot_f64(cp, TONG, NGUONG_BO_PHIEU),
                xac_nhan_lac_quan(cp, TONG), dat_phan_so(cp, TONG, NGUONG_CHUNG_CHI["Notarize"]),
                dat_phan_so(cp, TONG, NGUONG_CHUNG_CHI["FinalizeFast"]), dat_phan_so(cp, TONG, NGUONG_GENESIS))
        bang.append((tap, cp, hang))
        print(f"{tap:6} {cp:>6}%  " + "  ".join(f"{'co' if x else '-':4}" for x in hang))
    tra = {tap: (cp, hang) for tap, cp, hang in bang}
    assert tra["ABC"][1] == (True, True, True, True, True, False, False)       # 75%
    assert tra["AB"][1] == (True, True, False, False, False, False, False)     # 55%
    assert tra["AE"][1][0] and not tra["BE"][1][0]                             # 40% > 38%; 35% khong
    assert tra["ABCD"][1][6] and tra["ABCE"][1][6] and not tra["ABDE"][1][6]   # 90, 85 dat 82%; 80 khong

    print("\n## 2. So tap dat tung nguong va tap nho nhat")
    ten_cot = [">38%", ">52%", ">2/3", "OC", ">=60%", ">=80%", ">=82%"]
    for i, ten in enumerate(ten_cot):
        dat = [(tap, cp) for tap, cp, hang in bang if hang[i]]
        nho = min(cp for _, cp in dat)
        print(f"{ten:6}: {len(dat):>2}/31 tap; co phan nho nhat dat nguong = {nho}% ({', '.join(t for t, c in dat if c == nho)})")

    print("\n## 3. Truong hop bien cua so sanh f64 va so sanh phan so")
    print(f"co phan 2/3 dung (2 tren 3): 2.0/3.0 > 2f64/3f64 = {vuot_f64(2, 3, NGUONG_BO_PHIEU)} -> chua dat nguong bo phieu")
    print(f"co phan 38 tren 100: 38.0/100.0 > 0.38 = {vuot_f64(38, 100, NGUONG_DOI_NHANH)}; 39 tren 100: {vuot_f64(39, 100, NGUONG_DOI_NHANH)}")
    print(f"co phan 67 tren 100: > 2/3 = {vuot_f64(67, 100, NGUONG_BO_PHIEU)}; 66 tren 100: {vuot_f64(66, 100, NGUONG_BO_PHIEU)}; "
          f"OC can co phan > floor(100 x 2/3) = {int(100 * NGUONG_BO_PHIEU)}")
    print(f"co phan 82 tren 100: >= 82/100 = {dat_phan_so(82, 100, NGUONG_GENESIS)}; 81 tren 100: {dat_phan_so(81, 100, NGUONG_GENESIS)}")
    print(f"co phan 60 tren 100: >= 60/100 = {dat_phan_so(60, 100, NGUONG_CHUNG_CHI['Notarize'])}; "
          f"80 tren 100: >= 80/100 = {dat_phan_so(80, 100, NGUONG_CHUNG_CHI['FinalizeFast'])} (tap ABDE = 80% dat chot nhanh)")
    lamport = 413_632_236_000_000_000
    print(f"voi tong {lamport} lamport: nguong 82% = {Fraction(lamport) * NGUONG_GENESIS} lamport (so nguyen, khong lam tron)")

    print("\n## 4. Bai tap 3: cac tap >= 82% va giao nho nhat cua hai tap")
    dat = [(tap, cp) for tap, cp, hang in bang if hang[6]]
    for tap, cp in dat:
        print(f"  {tap:6} {cp}%")
    assert sorted(t for t, _ in dat) == ["ABCD", "ABCDE", "ABCE"]
    giao_nho = None
    for (t1, _), (t2, _) in combinations(dat, 2):
        giao = "".join(x for x in t1 if x in t2)
        cp = sum(CO_PHAN[x] for x in giao)
        print(f"  {t1} giao {t2} = {giao} ({cp}%)")
        if giao_nho is None or cp < giao_nho[1]:
            giao_nho = (giao, cp)
    print(f"giao nho nhat: {giao_nho[0]} = {giao_nho[1]}% >= 64%")
    assert giao_nho == ("ABC", 75)

    print("\n## 5. Bai toan 2: hai chung chi Genesis cho hai khoi khac nhau")
    g = NGUONG_GENESIS
    giao = g + g - 1
    print(f"|X| >= {g}, |Y| >= {g}, |X hop Y| <= 1  =>  |X giao Y| >= {g} + {g} - 1 = {giao} = {float(giao) * 100:.0f}% co phan ky hai lan")
    print(f"gian doi duoi 20%: can {float(giao) * 100:.0f}% ky hai lan > 20% -> khong the co hai chung chi Genesis")
    doi = Fraction(38, 100)
    print(f"lui mot khoi super-OC: can > {doi} co phan khoa tren nhanh khac (nguong doi nhanh); co phan chua bo phieu cho khoi <= 1 - {g} = {1 - g}")
    print(f"  phan con thieu phai la co phan da bo phieu cho khoi va sau do bo phieu nguoc: {doi} - {1 - g} = {doi - (1 - g)} = MIGRATION_MALICIOUS_THRESHOLD "
          f"({NGUONG_GIAN_DOI})   {nguon('NGUONG_GIAN_DOI')}")
    assert doi - (1 - g) == NGUONG_GIAN_DOI
    print("tren vi du A-E: khoi super-OC nho tap ABCE (85%); co phan con lai D = 15%; doi nhanh can > 38% nen can them > 23% tu ABCE,")
    print("  vi du A (30%) bo phieu nguoc; A + D = 45% > 38%. Voi tap ABCD (90%): con lai E = 10%, can them > 28%")

    print("\n## 6. Mo hinh 20 + 20 tren vi du A-E")
    for tap, cp in sorted(tap_con(), key=lambda x: (x[1], x[0])):
        if cp < 20:
            print(f"  Byzantine {tap:3} ({cp}%) < 20%: dung Gia dinh 1; phan dung con {TONG - cp}% "
                  f"({'>= 80%: chot mot vong duoc khi moi nut dung deu bo phieu' if TONG - cp >= 80 else '< 80%'})")
    print("  Byzantine D (15%) va C ngung chay (20%): con A + B + E = 65% >= 60% -> chot hai vong; 65% < 80% -> khong chot mot vong")
    print("  Byzantine C (20%) khong thoa Gia dinh 1 (can nho hon 20% chat)")
