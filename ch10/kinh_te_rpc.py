"""Số liệu kinh tế của mạng chính qua RPC công khai (chỉ đọc) cho mục thực nghiệm của chương 10. Đây là SỐ ĐO tại một
điểm RPC và một thời điểm, không phải mô phỏng.

Lấy và tính:
  1. getInflationGovernor, getInflationRate: tham số và tỉ lệ lạm phát hiện hành; so với giá trị tính lại từ mã
     (hang_so.nam_lam_phat, hang_so.ti_le_lam_phat: mốc bắt đầu là slot đầu của epoch liền trước epoch kích hoạt cổng
     full_inflation, thời gian tính theo số slot của từng chế độ độ dài slot; agave:runtime/src/bank.rs:3037-3122).
  2. getSupply: cung; tính lại ngân sách epoch I theo Bank::calculate_epoch_inflation_rewards (bank.rs:3187-3214) và so
     với giá trị ghi trong tài khoản PDA ["vote_reward_account"]. Mã dùng cung ở cuối epoch trước cộng thưởng sắp đúc
     (epoch_inflation_account_state.rs:49-63), RPC chỉ cho cung hiện tại, nên hai số chỉ khớp gần đúng; chương trình
     in cả cung suy ngược từ I.
  3. getVoteAccounts: số tài khoản vote, tổng cổ phần, phân bố (số nút nhỏ nhất nắm quá 1/3, 20%, 40%, 60%, 80% cổ phần),
     phân bố hoa hồng.
  4. getLeaderSchedule (lọc theo identity, 10 lời gọi nhỏ) của epoch hiện tại cho 10 nút lớn nhất: tỉ lệ slot lãnh đạo
     so với tỉ lệ cổ phần. Trọng số của lịch epoch E là ảnh chụp ở đầu epoch E - 1; chương trình dùng cổ phần của epoch
     E - 1 đọc từ tài khoản PDA ["reward_epoch_delegated_stakes"] (lệch cỡ 10^-5 so với ảnh chụp, xem
     thuong_epoch_rpc.py mục 7).
  5. getBlockProduction của epoch hiện tại: tỉ lệ slot lãnh đạo không có khối.
  6. Bài toán có lời giải 2, phần mạng chính: mức cổ phần hòa vốn với VAT.

Cách dùng:
  python3 kinh_te_rpc.py            gọi RPC (khoảng 20 lời gọi, có nghỉ), ghi ket-qua/kinh_te_rpc.json, in bản tóm tắt
  python3 kinh_te_rpc.py --doc-lai  không gọi mạng, đọc tệp JSON đã lưu và in lại
Đổi điểm RPC bằng biến môi trường SOLANA_RPC."""
import base64
import collections
import datetime
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402
import hang_so as H  # noqa: E402
import giai_ma_stake as G  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "kinh_te_rpc.json")
NGHI = 1.5
SO_NUT = 10


def gio():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")


def goi(phuong_thuc, tham_so=None):
    kq = rpc(phuong_thuc, tham_so)
    time.sleep(NGHI)
    return kq


def thu_thap():
    D = {"rpc": URL, "gio_bat_dau": gio()}
    ei = goi("getEpochInfo", [{"commitment": "finalized"}])
    D["epoch_info"] = ei
    E = ei["epoch"]
    D["phien_ban"] = goi("getVersion")["solana-core"]
    D["inflation_governor"] = goi("getInflationGovernor", [{"commitment": "finalized"}])
    D["inflation_rate"] = goi("getInflationRate")
    s = goi("getSupply", [{"commitment": "finalized", "excludeNonCirculatingAccountsList": True}])
    D["supply"] = {"slot": s["context"]["slot"], "total": s["value"]["total"], "circulating": s["value"]["circulating"],
                   "nonCirculating": s["value"]["nonCirculating"]}
    dc_thuong, _ = G.pda([H.HAT_PDA_THUONG], H.CONG_ALPENGLOW)
    dc_co_phan, _ = G.pda([H.HAT_PDA_CO_PHAN], H.CONG_ALPENGLOW)
    kq = goi("getMultipleAccounts", [[dc_thuong, dc_co_phan], {"encoding": "base64", "commitment": "finalized"}])
    D["tk_thuong"] = G.giai_ma_tk_thuong(base64.b64decode(kq["value"][0]["data"][0]))
    ep, cp = G.giai_ma_tk_co_phan(base64.b64decode(kq["value"][1]["data"][0]))
    D["co_phan_epoch"], D["co_phan"] = ep, cp
    va = goi("getVoteAccounts", [{"commitment": "finalized"}])
    D["vote"] = [{"vote": v["votePubkey"], "node": v["nodePubkey"], "activatedStake": v["activatedStake"],
                  "bps": v.get("inflationRewardsCommissionBps", v["commission"] * 100), "delinquent": i >= len(va["current"])}
                 for i, v in enumerate(va["current"] + va["delinquent"])]
    # 10 nút lớn nhất theo cổ phần của epoch E - 1 (cộng các tài khoản vote cùng identity)
    theo_nut = collections.Counter()
    nut_cua = {v["vote"]: v["node"] for v in D["vote"]}
    for vote, st in cp.items():
        if vote in nut_cua:
            theo_nut[nut_cua[vote]] += st
    D["lich"] = []
    for nut, st in theo_nut.most_common(SO_NUT):
        ls = goi("getLeaderSchedule", [None, {"identity": nut, "commitment": "finalized"}])
        D["lich"].append({"node": nut, "co_phan": st, "so_slot": len(ls.get(nut, [])) if ls else 0})
    bp = goi("getBlockProduction", [{"commitment": "finalized"}])
    D["san_xuat"] = {"range": bp["value"]["range"],
                     "lanh_dao": sum(v[0] for v in bp["value"]["byIdentity"].values()),
                     "khoi": sum(v[1] for v in bp["value"]["byIdentity"].values()),
                     "so_nut": len(bp["value"]["byIdentity"]),
                     "nut_lon": {x["node"]: bp["value"]["byIdentity"].get(x["node"], [0, 0]) for x in D["lich"]}}
    D["gio_ket_thuc"] = gio()
    D["dau_trang"] = (f"nguon: {URL}; slot {ei['absoluteSlot']}; epoch {E} (slot thu {cham(ei['slotIndex'])} trong "
                      f"{cham(ei['slotsInEpoch'])}); lay tu {D['gio_bat_dau']} den {D['gio_ket_thuc']}")
    return D


def in_ra(D):
    ei = D["epoch_info"]
    E = ei["epoch"]
    print("# SO DO tu RPC cong khai cua mang chinh (chi doc), khong phai mo phong. Mot diem RPC, mot thoi diem.")
    print(f"# {D['dau_trang']}")
    print(f"# phien ban nut RPC: {D['phien_ban']}; quy tac lam phat: agave:runtime/src/bank.rs:3037-3122, :3187-3214; sdk:inflation/src/lib.rs:81-107")

    g, r = D["inflation_governor"], D["inflation_rate"]
    print("\n## 1. Lam phat")
    print(f"  getInflationGovernor: {g}")
    print(f"  getInflationRate: {r}")
    t = H.nam_lam_phat(r["epoch"])
    tl = H.ti_le_lam_phat(t)
    print(f"  moc bat dau lam phat (tinh tu ma va slot kich hoat cong full_inflation {cham(H.MC_SLOT_FULL_INFLATION)}): slot "
          f"{cham(H.slot_bat_dau_lam_phat())} (slot dau epoch {H.slot_bat_dau_lam_phat() // H.SLOT_MOI_EPOCH})")
    dau = H.slot_bat_dau_lam_phat()
    moc = H.cac_moc_slot() + [(r["epoch"] * H.SLOT_MOI_EPOCH, None)]
    for (s0, ms), (s1, _) in zip(moc, moc[1:]):
        a = max(s0, dau)
        print(f"    doan slot {ms} ms: [{cham(a)}; {cham(s1)}) = {cham(s1 - a)} slot = {(s1 - a) / float(H.THAM_SO_SLOT[ms]['slot_nam']):.6f} nam")
    print(f"  t (nam ke tu moc, tinh theo so slot) o dau epoch {r['epoch']} = {t!r}")
    print(f"  ti le tinh lai = 0,08 x 0,85^t = {tl!r}; RPC tra {r['total']!r}: "
          f"{'TRUNG tung bit' if tl == r['total'] else 'lech ' + format(tl - r['total'], '.3e')}")
    print(f"  t khi ti le cham 1,5%: ln(0,015/0,08)/ln(0,85) = {math.log(0.015 / 0.08) / math.log(0.85):.4f} nam; con "
          f"{math.log(0.015 / 0.08) / math.log(0.85) - t:.3f} nam tinh theo slot (~ {(math.log(0.015 / 0.08) / math.log(0.85) - t) * 365.2422:.0f} epoch 200 ms)")

    s = D["supply"]
    cur = D["tk_thuong"]["current"]
    I = cur["max_possible_validator_reward"]
    d = H.SLOT_MOI_EPOCH / float(H.SLOT_MOI_NAM)
    print(f"\n## 2. Cung va ngan sach epoch")
    print(f"  getSupply (slot {cham(s['slot'])}): total {cham(s['total'])} lamport (= {s['total'] / 1e9:,.0f} SOL); circulating "
          f"{s['circulating'] / 1e9:,.0f} SOL; nonCirculating {s['nonCirculating'] / 1e9:,.0f} SOL")
    print(f"  I cua epoch {cur['epoch']} ghi tren chuoi (vote_reward_account.current): {cham(I)} lamport (= {I / 1e9:,.3f} SOL)")
    tinh = H.ngan_sach_epoch(s["total"], cur["epoch"])
    print(f"  I tinh lai tu cung HIEN TAI: floor({tl!r} x {s['total']} x {d!r}) = {cham(tinh)} lamport; lech {cham(tinh - I)} lamport "
          f"({(tinh - I) / I * 1e6:+.2f} phan trieu)")
    cung_nguoc = I / (tl * d)
    print(f"  cung suy nguoc tu I: {cung_nguoc / 1e9:,.3f} SOL; cung hien tai - cung suy nguoc = {(s['total'] - cung_nguoc) / 1e9:+,.3f} SOL "
          f"(ma dung cung cuoi epoch truoc cong thuong sap duc; tu dau epoch den nay cung giam do VAT va phi bi dot)")
    print(f"  I / cung = {I / s['total'] * 100:.6f}% moi epoch; x {1 / d:.4f} epoch moi nam = {I / s['total'] / d * 100:.4f}% moi nam")
    if D["tk_thuong"]["prev"]:
        p = D["tk_thuong"]["prev"]
        print(f"  I cua epoch {p['epoch']}: {cham(p['max_possible_validator_reward'])} lamport; I giam {cham(p['max_possible_validator_reward'] - I)} lamport sau mot epoch")

    cp = D["co_phan"]
    W = sum(cp.values())
    hien = [v for v in D["vote"] if not v["delinquent"]]
    tre = [v for v in D["vote"] if v["delinquent"]]
    tong_hien = sum(v["activatedStake"] for v in hien)
    tong_tre = sum(v["activatedStake"] for v in tre)
    print(f"\n## 3. Tai khoan vote va co phan")
    print(f"  getVoteAccounts: {len(hien)} current, {len(tre)} delinquent; activatedStake (co phan hieu dung cua epoch {E}): current "
          f"{tong_hien / 1e9:,.0f} SOL, delinquent {tong_tre / 1e9:,.0f} SOL")
    print(f"  tai khoan PDA co phan cua epoch {D['co_phan_epoch']}: {len(cp)} tai khoan vote qua loc VAT, tong W = {W / 1e9:,.0f} SOL "
          f"= {W / s['total'] * 100:.2f}% cung")
    xep = sorted(cp.values(), reverse=True)
    for nguong, ten in ((1 / 3, "1/3"), (0.2, "20%"), (0.4, "40%"), (0.6, "60%"), (0.8, "80%")):
        tich, n = 0, 0
        for x in xep:
            tich += x
            n += 1
            if tich > nguong * W:
                break
        print(f"    so tai khoan vote lon nhat nam qua {ten} co phan: {n}")
    print(f"    lon nhat {xep[0] / W * 100:.3f}%; trung vi {xep[len(xep) // 2] / 1e9:,.0f} SOL; nho nhat khac 0 {min(x for x in xep if x) / 1e9:,.3f} SOL")
    bps = collections.Counter()
    bps_cp = collections.Counter()
    theo_vote = {v["vote"]: v for v in D["vote"]}
    for vote, st in cp.items():
        b = theo_vote.get(vote, {}).get("bps")
        nhom = "khong ro" if b is None else "0" if b == 0 else "1-500" if b <= 500 else "501-1000" if b <= 1000 else "1001-9999" if b < 10000 else "10000"
        bps[nhom] += 1
        bps_cp[nhom] += st
    print("  hoa hong lam phat (bps) cua cac tai khoan vote trong PDA: " + "; ".join(
        f"{k}: {bps[k]} tk, {bps_cp[k] / W * 100:.1f}% co phan" for k in ("0", "1-500", "501-1000", "1001-9999", "10000", "khong ro") if bps[k]))
    tb = sum(theo_vote[v]["bps"] * st for v, st in cp.items() if v in theo_vote) / W
    print(f"  hoa hong trung binh theo co phan: {tb:.1f} bps")

    print(f"\n## 4. Ti le slot lanh dao so voi ti le co phan, {len(D['lich'])} nut lon nhat, epoch {E}")
    print(f"  co phan: epoch {D['co_phan_epoch']} (PDA), cong theo identity; so slot: getLeaderSchedule loc theo identity")
    print(f"  {'identity':<12}{'co phan %':>10}{'slot':>8}{'slot %':>9}{'ky vong':>10}{'lech/sigma':>11}")
    n_mau = H.SLOT_MOI_EPOCH // H.SO_SLOT_MOI_CUA_SO
    for x in D["lich"]:
        p = x["co_phan"] / W
        kv = H.SLOT_MOI_EPOCH * p
        sig = H.SO_SLOT_MOI_CUA_SO * math.sqrt(n_mau * p * (1 - p))
        print(f"  {x['node'][:10]:<12}{p * 100:>10.3f}{x['so_slot']:>8}{x['so_slot'] / H.SLOT_MOI_EPOCH * 100:>9.3f}{kv:>10.0f}{(x['so_slot'] - kv) / sig:>11.2f}")
    print(f"  moi so slot chia het cho {H.SO_SLOT_MOI_CUA_SO}: {all(x['so_slot'] % H.SO_SLOT_MOI_CUA_SO == 0 for x in D['lich'])}; "
          f"do lech chuan cua so slot = 4 x sqrt(108000 p (1 - p))")

    sx = D["san_xuat"]
    print(f"\n## 5. San xuat khoi trong epoch {E} (getBlockProduction, slot {cham(sx['range']['firstSlot'])}..{cham(sx['range']['lastSlot'])})")
    print(f"  {sx['so_nut']} identity co slot lanh dao; {cham(sx['lanh_dao'])} slot lanh dao, {cham(sx['khoi'])} khoi; slot khong co khoi: "
          f"{cham(sx['lanh_dao'] - sx['khoi'])} ({(sx['lanh_dao'] - sx['khoi']) / sx['lanh_dao'] * 100:.3f}%)")

    print(f"\n## 6. Bai toan 2, phan mang chinh: muc co phan hoa von voi VAT (I = {I / 1e9:,.3f} SOL, W = {W / 1e9:,.0f} SOL, VAT = {H.VAT / 1e9} SOL)")
    print("  thu nhap ky vong cua mot tai khoan vote co co phan sigma, bo phieu du va lam lanh dao dung ti le (moi chung chi thuong day du):")
    print("     earned ~ I x sigma / W moi epoch (mot nua tu phieu, mot nua tu phan lanh dao); trinh xac thuc giu c x earned (hoa hong c)")
    print("     hoa von khi c x I x sigma / W = VAT  =>  sigma = VAT x W / (c x I)")
    for c in (10000, 1000, 700, 500):
        sg = H.VAT * W * 10000 // (c * I)
        print(f"     c = {c:>5} bps: sigma hoa von = {sg / 1e9:>12,.0f} SOL ({sg / W * 100:.5f}% co phan)")
    du = sum(1 for x in cp.values() if x * I // W < H.VAT)
    print(f"  so tai khoan vote trong PDA co I x sigma / W < VAT (khong hoa von ngay ca khi giu toan bo thuong): {du}/{len(cp)}")
    print(f"  VAT cua {len(cp)} tai khoan moi epoch: {len(cp) * H.VAT / 1e9:,.1f} SOL = {len(cp) * H.VAT / I * 100:.3f}% ngan sach I")


def main():
    if "--doc-lai" in sys.argv:
        D = json.load(open(TEP, encoding="utf8"))
    else:
        D = thu_thap()
        json.dump(D, open(TEP, "w", encoding="utf8"), separators=(",", ":"))
    in_ra(D)


if __name__ == "__main__":
    main()
