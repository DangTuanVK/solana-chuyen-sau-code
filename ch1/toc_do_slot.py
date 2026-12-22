"""Tốc độ slot thực tế của mạng chính trong 30 mẫu gần nhất (mỗi mẫu 60 giây).

Chạy: python3 toc_do_slot.py > ket-qua/toc_do.txt"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc

if __name__ == "__main__":
    print(dau_trang()[0])
    mau = rpc("getRecentPerformanceSamples", [30])
    slot = [m["numSlots"] for m in mau]
    gd = [m["numTransactions"] for m in mau]
    khong_phieu = [m.get("numNonVoteTransactions", 0) for m in mau]
    giay = sum(m["samplePeriodSecs"] for m in mau)
    print(f"{len(mau)} mau, {giay} giay, slot {mau[-1]['slot']} den {mau[0]['slot']}")
    print(f"slot moi mau: nho nhat {min(slot)}, lon nhat {max(slot)}, trung binh {sum(slot) / len(slot):.1f}")
    print(f"thoi gian slot trung binh: {1000 * giay / sum(slot):.1f} ms (danh nghia 200 ms, tuc 300 slot moi 60 giay)")
    print(f"giao dich: {cham(sum(gd))} trong {giay} giay = {sum(gd) / giay:.0f} moi giay; "
          f"khong phai phieu: {cham(sum(khong_phieu))} = {sum(khong_phieu) / giay:.0f} moi giay")
