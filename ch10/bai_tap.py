"""Lời giải hai bài toán có lời giải và bốn bài tập của chương 10, gom từ các chương trình khác của chương, kèm kiểm chéo.

Mỗi lời giải ghi rõ loại số: mô phỏng của sách, tính tay, hay số đo mạng chính (đọc lại từ tệp JSON đã lưu, không gọi mạng).
Kiểm chéo: cùng một đại lượng tính ở hai chương trình phải trùng; lệch thì chương trình dừng."""
import base64
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
import hang_so as H  # noqa: E402
import giai_ma_stake as G  # noqa: E402
import kich_hoat as K  # noqa: E402
import lich_lanh_dao as L  # noqa: E402
import thuong_slot as T  # noqa: E402
import vat as V  # noqa: E402
import phan_vung as P  # noqa: E402

KQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua")


def doc(ten):
    tep = os.path.join(KQ, ten)
    return json.load(open(tep, encoding="utf8")) if os.path.exists(tep) else None


def main():
    print("# Loi giai hai bai toan co loi giai va bon bai tap cua chuong 10; kiem cheo giua cac chuong trinh.")
    print("# loai so ghi o tung muc; so do mang chinh doc lai tu ket-qua/thuong_epoch_rpc.json va ket-qua/kinh_te_rpc.json (khong goi mang).")
    D, Kt = doc("thuong_epoch_rpc.json"), doc("kinh_te_rpc.json")

    print("\n## Bai toan 1 (SO DO mang chinh): tinh lai thuong epoch E cua mot tai khoan stake")
    if D:
        E, cp = D["E"], D["tk_co_phan"]["co_phan"]
        x = D["tai_khoan_chinh"]
        s = G.giai_ma_stake(base64.b64decode(x["stake_du_lieu"]))
        v = G.giai_ma_vote(base64.b64decode(x["vote_du_lieu"]))
        muc = [e for e in v["epoch_credits"] if e[0] == E and tuple(e) != H.MOC_CHUYEN_DOI][-1]
        rpc_muc = [e for e in D["vote"][x["vote"]]["epochCredits"] if e[0] == E][0]
        assert list(muc) == rpc_muc, "epoch_credits giai ma tu tai khoan khac getVoteAccounts"
        earned = muc[1] - muc[2]
        amount = x["inflation_reward"]["amount"]
        stake_E = s["stake.delegation.stake"] - amount
        total = cp[x["vote"]]
        thuong = earned * stake_E // total
        voter, staker = H.chia_hoa_hong(thuong, v["inflation_rewards_commission_bps"])
        print(f"  {D['dau_trang']}")
        print(f"  E = {E}; stake {x['stake']}; vote {x['vote']}")
        print(f"  buoc 1: muc epoch_credits cua E trong tai khoan vote (giai ma 3.762 byte, trung voi getVoteAccounts): ({muc[0]}, {cham(muc[1])}, {cham(muc[2])})")
        print(f"          earned = {cham(earned)} lamport")
        print(f"  buoc 2: credits_observed cua tai khoan stake = {cham(s['stake.credits_observed'])} "
              f"({'bang tong cuoi cua E: thuong E da duoc nhan' if s['stake.credits_observed'] == muc[1] else 'khac tong cuoi cua E'}); "
              f"truoc khi nhan, credits_observed <= tong dau cua E nen earned tinh tron epoch")
        print(f"  buoc 3: stake_E = delegation.stake hien tai - thuong E = {cham(s['stake.delegation.stake'])} - {cham(amount)} = {cham(stake_E)}")
        print(f"  buoc 4: total = co phan cua tai khoan vote trong reward_epoch_delegated_stakes = {cham(total)}")
        print(f"  buoc 5: thuong = floor({cham(earned)} x {cham(stake_E)} / {cham(total)}) = {cham(thuong)}")
        print(f"  buoc 6: hoa hong {v['inflation_rewards_commission_bps']} bps: staker = floor({cham(thuong)} x {10000 - v['inflation_rewards_commission_bps']} / 10000) "
              f"= {cham(staker)}; voter = {cham(voter)}")
        print(f"  getInflationReward.amount = {cham(amount)}  =>  lech {staker - amount} lamport")
        assert staker == amount, "bai toan 1 khong khop"
        print(f"  phan nguyen nhan khop: buoc 3 dung chinh amount de lui delegation.stake, nhung earned, total va bps doc lap voi amount; "
              f"dung delegation.stake hien tai thi lech {cham(earned * s['stake.delegation.stake'] // total - thuong)} lamport")
        print(f"  cung cach tinh cho {len(D['tai_khoan'])} tai khoan cua {len(set(t['vote'] for t in D['tai_khoan']))} tai khoan vote khac nhau: xem thuong_epoch_rpc.txt muc 5")
    else:
        print("  chua co ket-qua/thuong_epoch_rpc.json")

    print("\n## Bai toan 2 (tinh tay tren so minh hoa; phan mang chinh la SO DO)")
    rw = {t: H.thuong_slot(T.I, T.W * p // 100, T.W) for t, p in zip(T.TEN, T.PHAN_TRAM)}
    tong_ld = sum(x[1] for x in rw.values())
    phieu, lanh_dao = rw["E"][0] * T.N, tong_ld * (T.N // 10)
    print(f"  I = {cham(T.I)} lamport (minh hoa), W = 400 trieu SOL, E giu 10%:")
    print(f"  phan bo phieu {cham(phieu)} + phan lanh dao {cham(lanh_dao)} = {cham(phieu + lanh_dao)} lamport = {(phieu + lanh_dao) / 1e9:,.3f} SOL moi epoch")
    print(f"  tru VAT {H.VAT / 1e9} SOL: {(phieu + lanh_dao - H.VAT) / 1e9:,.3f} SOL neu giu toan bo (hoa hong 100% hoac tu uy quyen)")
    for bps in (10000, 750):
        print(f"  muc co phan hoa von (minh hoa), c = {bps} bps: {H.VAT * T.W * 10000 // (bps * T.I) / 1e9:,.0f} SOL")
    if Kt:
        I = Kt["tk_thuong"]["current"]["max_possible_validator_reward"]
        W = sum(Kt["co_phan"].values())
        print(f"  mang chinh ({Kt['dau_trang']}):")
        print(f"    I = {cham(I)} lamport, W = {cham(W)} lamport; hoa von c = 10000 bps: {H.VAT * W // I / 1e9:,.0f} SOL; c = 500 bps: {H.VAT * W * 20 // I / 1e9:,.0f} SOL")
        if D:
            assert D["tk_thuong"]["noi_dung"]["current"]["epoch"] != Kt["tk_thuong"]["current"]["epoch"] or \
                D["tk_thuong"]["noi_dung"]["current"]["max_possible_validator_reward"] == I, "I khac nhau giua hai tep RPC"

    print("\n## Bai tap 1 (mo phong cua sach, so nguyen): ngung 1000 SOL khi effective = 400 trieu SOL, deactivating = 50 trieu SOL")
    e, c = 400_000_000 * H.LAMPORT_MOI_SOL, 50_000_000 * H.LAMPORT_MOI_SOL
    ls = {k: (e, 0, c) for k in range(8)}
    u = K.UyQuyen(1000 * H.LAMPORT_MOI_SOL, K.U64_MAX, 0)
    kq = [K.trang_thai(u, k, ls)[0] for k in range(1, 4)]
    print("  moi epoch ngung floor(con lai x e x 900 / (c x 10000)) = 72% phan con lai: con hieu luc "
          + ", ".join(f"{x / 1e9:.3f} SOL" for x in kq) + " sau 1, 2, 3 epoch")
    assert kq == [280 * 10**9, 78_400_000_000, 21_952_000_000]

    print("\n## Bai tap 2 (tinh tay): taper 0,30 cua SIMD-0550")
    t15 = math.log(0.015 / 0.08) / math.log(0.85)
    t30 = math.log(0.015 / 0.08) / math.log(0.70)
    print(f"  0,08 x 0,70^t = 0,015  =>  t = {t30:.4f} nam; lich hien nay (taper 0,15): t = {t15:.4f} nam")
    print("  luu y: SIMD-0550 doi taper tu luc kich hoat; neu kich hoat o t0 thi moc cham la t0 + ln(0,015 / rate(t0)) / ln(0,70) (xem lam_phat.txt muc 4)")

    print("\n## Bai tap 3 (mo phong cua sach): 2003 tai khoan, vi tri 1999..2003 hoa nhau")
    du = 5 * H.LAMPORT_MOI_SOL
    cp3 = [10_000 - i for i in range(1998)] + [500] * 5
    giu, _, nguong = V.loc_vat([dict(ten="", co_phan=s, so_du=du, bls=True) for s in cp3], H.SO_VOTE_TOI_DA, V.SO_DU_TOI_THIEU)
    print(f"  floor_stake = co phan cua vi tri 2001 = co phan cua nhom hoa; giu co phan > floor_stake: con {len(giu)} tai khoan")
    assert len(giu) == 1998

    print("\n## Bai tap 4 (doc tu ma): doi hoa hong tu 500 len 1000 bps o epoch E")
    print("  thuong cua epoch R duoc tinh o khoi dau epoch R + 1 voi hoa hong lay tu epoch_stakes[R], anh chup luu o khoi dau epoch R - 1")
    print("  (agave:runtime/src/bank.rs:1816-1818; calculation.rs, ham tinh hoa hong theo thu tu snapshot -> rewarded -> distribution).")
    print("  lenh doi o epoch E nam trong anh chup luu o khoi dau epoch E + 1, tuc epoch_stakes[E + 2]: epoch duoc thuong dau tien dung muc moi la R = E + 2,")
    print("  tra o dau epoch E + 3. Thuong cua E va E + 1 van dung 500 bps.")

    print("\n## Kiem cheo")
    assert H.han_muc(1000, 5000, 10000) == 180
    _, _, buoc = K.co_phan_va_dang_kich_hoat(K.UyQuyen(50, 0), 4, {0: (1000, 200, 0), 1: (1090, 110, 0), 2: (1188, 12, 0)})
    assert [b[2] for b in buoc] == [22, 24, 4]
    print("  kich hoat: 180; 22, 24, 4 (kich_hoat.py va hang_so.han_muc)")
    assert T.I == 50_376_959_280_913
    assert H.thuong_slot(T.I, T.W // 100, T.W) == (583_066, 583_067)
    assert H.chia_hoa_hong(1_000_003, 750) == (75_001, 925_002) and H.chia_hoa_hong_tower(1_000_003, 750) == (75_000, 925_002)
    print("  thuong slot: I = 50.376.959.280.913; 1% -> (583.066, 583.067); hoa hong 750 bps tren 1.000.003 -> (75.001, 925.002)")
    assert H.so_khoi_chia(1_000_000) == 489 and H.so_khoi_chia(2049) == 2 and H.so_khoi_chia(10**9) == 43_200
    print("  so khoi chia: 489; 2; tran 43.200")
    dc = [ch.encode() + bytes(31) for ch in L.TEN]
    lich = "".join(L.TEN[dc.index(a)] for a in L.lich_lanh_dao(list(zip(dc, L.CO_PHAN)), 1, 16))
    assert lich == "CBBC"
    print("  lich 16 slot cua epoch 1: CCCC BBBB BBBB CCCC (lich_lanh_dao.py; thuong_slot.py dung lich nay)")
    if D and Kt:
        tl = H.ti_le_lam_phat(H.nam_lam_phat(Kt["inflation_rate"]["epoch"]))
        assert tl == Kt["inflation_rate"]["total"], "ti le lam phat tinh lai khac RPC"
        print(f"  ti le lam phat tinh lai tu ma = getInflationRate = {tl!r} (trung tung bit)")
        er = D["epoch_rewards"]
        assert H.so_khoi_chia((er["num_partitions"] - 1) * H.GHI_MOI_KHOI + 1) == er["num_partitions"]
        bh = G.b58_giai(er["parent_blockhash"]).rjust(32, b"\0")
        for k in D["phan_vung"]:
            assert all(P.phan_vung_dia_chi(bh, G.b58_giai(a).rjust(32, b"\0"), er["num_partitions"]) == k["blockHeight"] - er["distribution_starting_block_height"] for a in k["dia_chi"])
        print(f"  phan vung: {sum(len(k['dia_chi']) for k in D['phan_vung'])} dia chi mang chinh roi dung phan vung (phan_vung.py)")
        n_vat = D["khoi_dau"]["dem"].get("VATDebit", 0)
        assert -D["khoi_dau"]["tong"]["VATDebit"] == n_vat * H.VAT
        print(f"  VAT: {n_vat} muc x {cham(H.VAT)} lamport = tong VATDebit cua khoi dau epoch")
    print("moi kiem cheo deu dat")


if __name__ == "__main__":
    main()
