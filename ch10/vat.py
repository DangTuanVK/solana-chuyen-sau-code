"""Vé vào cửa (VAT) và giới hạn 2.000 tài khoản vote: mô phỏng của sách (Python) của hai hàm

  VoteAccounts::clone_and_filter_for_vat        agave:vote/src/vote_account.rs:212-279
  Bank::maybe_burn_vat_from_staked_accounts     agave:runtime/src/bank.rs:2797-2856
  Bank::minimum_vote_account_balance_for_vat    agave:runtime/src/bank.rs:6786-6796

Ví dụ thu nhỏ: A-E (cổ phần 30, 25, 20, 15, 10) thêm F có cổ phần bằng C, giữ tối đa 3. Bài tập 3: 2.003 tài khoản đủ
điều kiện, vị trí 1.999 đến 2.003 (xếp giảm dần) có cổ phần bằng nhau. Mọi số của ví dụ là số minh họa."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
import hang_so as H  # noqa: E402

SO_DU_TOI_THIEU = H.tien_giu_cho(H.KICH_THUOC_VOTE) + H.VAT     # khi cổng alpenglow đã bật


def loc_vat(tai_khoan, toi_da, so_du_toi_thieu):
    """tai_khoan: danh sách dict(ten, co_phan, so_du, bls). Trả (danh sách giữ lại, số qua ba điều kiện, ngưỡng cắt hoặc None)."""
    hop_le = [t for t in tai_khoan if t["bls"] and t["co_phan"] != 0 and t["so_du"] >= so_du_toi_thieu]
    nguong = None
    giu = hop_le
    if len(hop_le) > toi_da:
        # select_nth_unstable_by(toi_da, giảm dần): phần tử ở chỉ số toi_da (tính từ 0) là phần tử thứ toi_da + 1
        nguong = sorted((t["co_phan"] for t in hop_le), reverse=True)[toi_da]
        giu = [t for t in hop_le if t["co_phan"] > nguong]
    return giu, len(hop_le), nguong


def dot_vat(giu, vat):
    """Trừ VAT khỏi từng tài khoản giữ lại; trả (các mục thưởng âm loại VATDebit, tổng chuyển vào incinerator)."""
    muc, tong = [], 0
    for t in giu:
        assert t["so_du"] >= vat
        t["so_du"] -= vat
        tong += vat
        muc.append((t["ten"], "VATDebit", -vat, t["so_du"]))
    return muc, tong


def main():
    print("# VAT va gioi han so tai khoan vote: MO PHONG CUA SACH (Python); so cua vi du la so minh hoa.")
    print(f"# quy tac: agave:vote/src/vote_account.rs:212-279, agave:runtime/src/bank.rs:2797-2856, :6786-6796; {H.nguon('MAX_ALPENGLOW_VOTE_ACCOUNTS')}; "
          f"{H.nguon('vat_to_burn_per_epoch_200')}")
    print(f"# so du toi thieu = tien giu cho cua {H.KICH_THUOC_VOTE} byte + VAT = {cham(H.tien_giu_cho(H.KICH_THUOC_VOTE))} + {cham(H.VAT)} = "
          f"{cham(SO_DU_TOI_THIEU)} lamport (gia thue {cham(H.LAMPORT_MOI_BYTE)} lamport/byte)")

    print("\n## 1. Vi du thu nho: giu toi da 3; A-E va F (co phan bang C); G khong co khoa BLS, H thieu so du, K co phan 0")
    du = 5 * H.LAMPORT_MOI_SOL
    tk = [dict(ten=t, co_phan=s, so_du=du, bls=True) for t, s in zip("ABCDEF", (30, 25, 20, 15, 10, 20))]
    tk += [dict(ten="G", co_phan=40, so_du=du, bls=False), dict(ten="H", co_phan=35, so_du=SO_DU_TOI_THIEU - 1, bls=True),
           dict(ten="K", co_phan=0, so_du=du, bls=True)]
    giu, hop_le, nguong = loc_vat(tk, 3, SO_DU_TOI_THIEU)
    print(f"buoc 1 (ba dieu kien): con {hop_le} tai khoan: " + ", ".join(f"{t['ten']}={t['co_phan']}" for t in tk if t["bls"] and t["co_phan"] and t["so_du"] >= SO_DU_TOI_THIEU))
    print(f"buoc 2: {hop_le} > 3 nen lay co phan cua phan tu thu 4 khi xep giam dan (30, 25, 20, 20, 15, 10): floor_stake = {nguong}")
    print(f"buoc 3: giu cac tai khoan co co phan > {nguong}: " + ", ".join(f"{t['ten']}={t['co_phan']}" for t in giu) + f" -> con {len(giu)} tai khoan (it hon 3)")
    print("        C va F cung bi loai du mot trong hai co the dung vi tri thu 3: ma khong phan xu hoa (vote_account.rs:205-208)")
    muc, tong = dot_vat(giu, H.VAT)
    for m in muc:
        print(f"buoc 4: RewardInfo(pubkey={m[0]}, reward_type={m[1]}, lamports={cham(m[2])}, post_balance={cham(m[3])})")
    print(f"        incinerator nhan {cham(tong)} lamport; Bank::freeze tru so nay khoi capitalization")
    print("khong co hoa: giu toi da 3 trong A-E -> " + ", ".join(t["ten"] for t in loc_vat(tk[:5], 3, SO_DU_TOI_THIEU)[0]))
    print("so tai khoan hop le <= gioi han thi khong cat: giu toi da 6 trong A-F -> "
          + ", ".join(t["ten"] for t in loc_vat(tk[:6], 6, SO_DU_TOI_THIEU)[0]))

    print("\n## 2. Bai tap 3: 2003 tai khoan du dieu kien, vi tri 1999..2003 (xep giam dan) co co phan bang nhau")
    cp = [10_000 - i for i in range(1998)] + [500] * 5          # vị trí 1..1998 đôi một khác nhau và lớn hơn 500
    tk3 = [dict(ten=str(i + 1), co_phan=s, so_du=du, bls=True) for i, s in enumerate(cp)]
    giu, hop_le, nguong = loc_vat(tk3, H.SO_VOTE_TOI_DA, SO_DU_TOI_THIEU)
    print(f"{hop_le} > {H.SO_VOTE_TOI_DA}: floor_stake = co phan cua vi tri 2001 = {nguong}; giu co phan > {nguong}: con {len(giu)} tai khoan")
    print("ca nam vi tri 1999..2003 bi loai (ke ca 1999 va 2000 von nam trong 2000 vi tri dau): ket qua 1998 < 2000")
    cp4 = [10_000 - i for i in range(2000)] + [500] * 3
    giu4, _, ng4 = loc_vat([dict(ten="", co_phan=s, so_du=du, bls=True) for s in cp4], H.SO_VOTE_TOI_DA, SO_DU_TOI_THIEU)
    print(f"doi chung: hoa chi nam o vi tri 2001..2003 -> floor_stake = {ng4}, con {len(giu4)} tai khoan")
    giu5, _, _ = loc_vat([dict(ten="", co_phan=7, so_du=du, bls=True) for _ in range(2001)], H.SO_VOTE_TOI_DA, SO_DU_TOI_THIEU)
    print(f"truong hop bien: 2001 tai khoan cung co phan -> con {len(giu5)} tai khoan (ma chi ghi log loi, vote_account.rs:261-267)")

    print("\n## 3. VAT theo do dai slot va tong moi epoch")
    for ms in (400, 350, 300, 250, 200):
        v = H.THAM_SO_SLOT[ms]["vat"]
        ngay = H.SLOT_MOI_EPOCH * ms / 1000 / 86400
        print(f"  slot {ms} ms: VAT = {v / 1e9} SOL moi epoch ({ngay:.2f} ngay) = {v / 1e9 / ngay:.2f} SOL moi ngay; toi da {H.SO_VOTE_TOI_DA} x {v / 1e9} = {H.SO_VOTE_TOI_DA * v / 1e9:.0f} SOL moi epoch")
    print(f"  mot trinh xac thuc trong mot nam (365,2422 epoch 200 ms): {H.VAT / 1e9 * 365.2422:.1f} SOL")


if __name__ == "__main__":
    main()
