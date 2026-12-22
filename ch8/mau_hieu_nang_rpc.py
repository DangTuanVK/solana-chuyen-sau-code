"""Mẫu hiệu năng gần đây của mạng chính, lấy qua RPC công khai (chỉ đọc): getEpochInfo và
getRecentPerformanceSamples (tối đa 720 mẫu, mỗi mẫu 60 giây).

Mỗi mẫu ghi số slot, số giao dịch và số giao dịch không phải phiếu trong một khoảng 60 giây. Trước chuyển đổi, phiếu
TowerBFT là giao dịch nên numTransactions lớn hơn numNonVoteTransactions; chương trình đo hai số đó trên mạng hiện nay.

Cách dùng:
  python3 mau_hieu_nang_rpc.py            gọi RPC (2 lời gọi), ghi ket-qua/mau_hieu_nang.json và in bản tóm tắt
  python3 mau_hieu_nang_rpc.py --doc-lai  không gọi mạng, đọc ket-qua/mau_hieu_nang.json đã lưu và in lại

Số liệu là ảnh chụp tại slot ghi ở dòng đầu; chạy lại ở thời điểm khác sẽ cho số khác."""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "mau_hieu_nang.json")
SO_MAU_TOI_DA = 720


def lay():
    ei = rpc("getEpochInfo")
    ngay = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    time.sleep(1.5)
    mau = rpc("getRecentPerformanceSamples", [SO_MAU_TOI_DA])
    return {"nguon": URL, "slot": ei["absoluteSlot"], "epoch": ei["epoch"], "lay_luc": ngay, "mau": mau}


def phan_vi(day, p):
    day = sorted(day)
    return day[min(len(day) - 1, int(p * len(day)))]


def in_tom_tat(d):
    mau = d["mau"]
    print(f"# nguon: {d['nguon']}; slot {d['slot']}; epoch {d['epoch']}; lay luc {d['lay_luc']}")
    print(f"# getRecentPerformanceSamples({SO_MAU_TOI_DA}): {len(mau)} mau")
    if not mau:
        print("KET QUA: khong co mau nao")
        return
    chu_ky = sorted({m["samplePeriodSecs"] for m in mau})
    print(f"chu ky moi mau: {chu_ky} giay; slot cua mau moi nhat {cham(mau[0]['slot'])}, cu nhat {cham(mau[-1]['slot'])}; "
          f"tong thoi gian {sum(m['samplePeriodSecs'] for m in mau) / 3600:.1f} gio")
    so_slot = [m["numSlots"] for m in mau]
    gd = [m["numTransactions"] for m in mau]
    khong_phieu = [m.get("numNonVoteTransactions") for m in mau]
    thieu = sum(1 for k in khong_phieu if k is None)
    print(f"so slot moi mau: nho nhat {min(so_slot)}, trung vi {phan_vi(so_slot, 0.5)}, lon nhat {max(so_slot)}, "
          f"trung binh {sum(so_slot) / len(so_slot):.1f}")
    tg = sum(m["samplePeriodSecs"] for m in mau)
    print(f"thoi gian slot trung binh = {tg} giay / {cham(sum(so_slot))} slot = {tg / sum(so_slot) * 1000:.1f} ms "
          f"(muc tieu 200 ms -> {60 / 0.2:.0f} slot moi 60 giay)")
    print(f"so mau co it hon 285 slot (cham hon 5%): {sum(1 for x in so_slot if x < 285)}; it hon 150 slot: "
          f"{sum(1 for x in so_slot if x < 150)}")
    print(f"giao dich moi mau: trung vi {cham(phan_vi(gd, 0.5))}, trung binh {cham(round(sum(gd) / len(gd)))} "
          f"= {cham(round(sum(gd) / tg))} giao dich/giay")
    if thieu:
        print(f"{thieu} mau khong co truong numNonVoteTransactions")
    cap = [(m["numTransactions"], m["numNonVoteTransactions"]) for m in mau if m.get("numNonVoteTransactions") is not None]
    bang = sum(1 for a, b in cap if a == b)
    print(f"so mau co numTransactions == numNonVoteTransactions: {bang}/{len(cap)}")
    hieu = sum(a - b for a, b in cap)
    print(f"tong numTransactions - numNonVoteTransactions tren moi mau = {cham(hieu)} tren {cham(sum(a for a, _ in cap))} giao dich")
    if hieu:
        lech = [(m["slot"], m["numTransactions"] - m["numNonVoteTransactions"]) for m in mau
                if m.get("numNonVoteTransactions") is not None and m["numTransactions"] != m["numNonVoteTransactions"]]
        print(f"  mau lech (slot, hieu), toi da 8: {lech[:8]}")
    print("ba mau moi nhat (slot, numSlots, numTransactions, numNonVoteTransactions):")
    for m in mau[:3]:
        print(f"  {cham(m['slot'])}  {m['numSlots']}  {cham(m['numTransactions'])}  "
              f"{cham(m['numNonVoteTransactions']) if m.get('numNonVoteTransactions') is not None else '-'}")


if __name__ == "__main__":
    if "--doc-lai" in sys.argv:
        du_lieu = json.load(open(TEP))
    else:
        du_lieu = lay()
        with open(TEP, "w") as f:
            json.dump(du_lieu, f)
    in_tom_tat(du_lieu)
