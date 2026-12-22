"""Phân bố cổ phần và số nút của mạng chính, lấy qua RPC công khai (chỉ đọc): getEpochInfo, getVoteAccounts,
getClusterNodes. Kết quả là đầu vào cho turbine_cay.py.

Cách dùng:
  python3 co_phan_rpc.py            gọi RPC, ghi ket-qua/co_phan.json và in bản tóm tắt
  python3 co_phan_rpc.py --doc-lai  không gọi mạng, đọc ket-qua/co_phan.json đã lưu và in lại bản tóm tắt

Cổ phần gộp theo danh tính nút (nodePubkey): cây Turbine xếp nút theo danh tính, một nút có thể có nhiều tài khoản
bỏ phiếu. Số liệu là ảnh chụp tại slot ghi ở dòng đầu; chạy lại ở thời điểm khác sẽ cho số khác."""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "co_phan.json")
LAMPORT_MOI_SOL = 1_000_000_000


def lay():
    ei = rpc("getEpochInfo")
    va = rpc("getVoteAccounts")
    cn = rpc("getClusterNodes")
    ngay = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    co_phan = {}
    for nhom in ("current", "delinquent"):
        for tk in va[nhom]:
            if tk["activatedStake"] > 0:
                co_phan[tk["nodePubkey"]] = co_phan.get(tk["nodePubkey"], 0) + tk["activatedStake"]
    return {
        "nguon": URL, "slot": ei["absoluteSlot"], "epoch": ei["epoch"], "slot_trong_epoch": ei["slotIndex"],
        "slot_moi_epoch": ei["slotsInEpoch"], "lay_luc": ngay,
        "so_tai_khoan_current": len(va["current"]), "so_tai_khoan_delinquent": len(va["delinquent"]),
        "co_phan_current": sum(t["activatedStake"] for t in va["current"]),
        "co_phan_delinquent": sum(t["activatedStake"] for t in va["delinquent"]),
        "co_phan_theo_nut": sorted(co_phan.items(), key=lambda kv: (-kv[1], kv[0])),
        "so_nut_gossip": len(cn),
        "so_nut_co_tvu": sum(1 for n in cn if n.get("tvu")),
        "so_nut_co_gossip": sum(1 for n in cn if n.get("gossip")),
        "so_nut_co_rpc": sum(1 for n in cn if n.get("rpc")),
        "so_ip_tvu_khac_nhau": len({n["tvu"].rsplit(":", 1)[0] for n in cn if n.get("tvu")}),
        "so_nut_co_phan_co_tvu": sum(1 for n in cn if n.get("tvu") and n["pubkey"] in co_phan),
        "shred_version": sorted({n.get("shredVersion") for n in cn if n.get("shredVersion") is not None}),
        "phien_ban": _dem([n.get("version") or "?" for n in cn]),
    }


def _dem(day):
    kq = {}
    for x in day:
        kq[x] = kq.get(x, 0) + 1
    return sorted(kq.items(), key=lambda kv: -kv[1])[:8]


def rut_gon(dia_chi):
    return dia_chi[:4] + ".." + dia_chi[-4:]


def tom_tat(d):
    cp = [c for _nut, c in d["co_phan_theo_nut"]]
    tong = sum(cp)
    print(f"# nguon: {d['nguon']}; slot {d['slot']}; epoch {d['epoch']} (slot thu {cham(d['slot_trong_epoch'])} "
          f"trong {cham(d['slot_moi_epoch'])}); lay luc {d['lay_luc']}")
    print("# Tai khoan bo phieu (getVoteAccounts)")
    print(f"tai khoan dang hoat dong (current): {cham(d['so_tai_khoan_current'])}, co phan "
          f"{cham(d['co_phan_current'] // LAMPORT_MOI_SOL)} SOL")
    print(f"tai khoan cham tre (delinquent):    {cham(d['so_tai_khoan_delinquent'])}, co phan "
          f"{cham(d['co_phan_delinquent'] // LAMPORT_MOI_SOL)} SOL "
          f"({d['co_phan_delinquent'] / (d['co_phan_current'] + d['co_phan_delinquent']):.2%} tong)")
    print(f"so nut (danh tinh) co co phan > 0: {cham(len(cp))}; tong co phan {cham(tong // LAMPORT_MOI_SOL)} SOL")
    print("\n# 10 nut co co phan lon nhat (dia chi rut gon)")
    luy_ke = 0
    for i, (nut, c) in enumerate(d["co_phan_theo_nut"][:10], start=1):
        luy_ke += c
        print(f"  {i:2}. {rut_gon(nut)}  {cham(c // LAMPORT_MOI_SOL):>12} SOL  {c / tong:6.2%}  luy ke {luy_ke / tong:6.2%}")
    print("\n# Phan bo")
    for nguong in (1 / 3, 1 / 2, 2 / 3, 0.8, 0.9, 0.99):
        luy_ke, so = 0, 0
        for c in cp:
            luy_ke += c
            so += 1
            if luy_ke > nguong * tong:
                break
        print(f"so nut lon nhat gop lai vuot {nguong:6.2%} co phan: {so}")
    print(f"co phan trung vi cua mot nut: {cham(sorted(cp)[len(cp) // 2] // LAMPORT_MOI_SOL)} SOL; "
          f"nho nhat {cp[-1] / LAMPORT_MOI_SOL:.2f} SOL")
    print(f"so nut co phan >= 1/200 tong (ky vong lam goc it nhat 1 lan moi 200 shred): {sum(1 for c in cp if c * 200 >= tong)}")
    print("\n# Nut trong gossip (getClusterNodes cua mot diem RPC: la goc nhin cua nut do)")
    print(f"so nut: {cham(d['so_nut_gossip'])}; co dia chi tvu: {cham(d['so_nut_co_tvu'])}; "
          f"so IP tvu khac nhau: {cham(d['so_ip_tvu_khac_nhau'])}; co dia chi rpc: {cham(d['so_nut_co_rpc'])}")
    print(f"so nut co co phan va co dia chi tvu: {cham(d['so_nut_co_phan_co_tvu'])} / {cham(len(cp))}")
    print(f"shred version cac nut cong bo: {d['shred_version']}")
    print("phien ban phan mem pho bien nhat: " + ", ".join(f"{v} ({n})" for v, n in d["phien_ban"][:5]))


if __name__ == "__main__":
    if "--doc-lai" in sys.argv:
        du_lieu = json.load(open(TEP, encoding="utf8"))
    else:
        du_lieu = lay()
        with open(TEP, "w", encoding="utf8") as f:
            json.dump(du_lieu, f, indent=0)
    tom_tat(du_lieu)
