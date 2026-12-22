"""Slot, epoch và băm genesis của mạng chính.

Cài lại EpochSchedule::get_epoch_and_slot_index (solana-sdk/epoch-schedule/src/lib.rs:171)
và đối chiếu với RPC. Chạy: python3 epoch.py > ket-qua/epoch.txt"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc

MINIMUM_SLOTS_PER_EPOCH = 32


def epoch_va_chi_so(slot, lich):
    """Trả về (epoch, chỉ số slot trong epoch) theo lịch epoch `lich` (kết quả getEpochSchedule)."""
    if slot < lich["firstNormalSlot"]:  # giai đoạn khởi động: epoch k dài 32 * 2^k slot
        k = (slot + MINIMUM_SLOTS_PER_EPOCH + 1 - 1).bit_length()  # số mũ của lũy thừa hai kế tiếp
        epoch = k - 5 - 1
        dai = 2 ** (epoch + 5)
        return epoch, slot - (dai - MINIMUM_SLOTS_PER_EPOCH)
    chi_so = slot - lich["firstNormalSlot"]
    return lich["firstNormalEpoch"] + chi_so // lich["slotsPerEpoch"], chi_so % lich["slotsPerEpoch"]


if __name__ == "__main__":
    dau, ei = dau_trang()
    print(dau)
    lich = rpc("getEpochSchedule")
    print("getEpochSchedule:", lich)
    print("getGenesisHash:", rpc("getGenesisHash"))
    for slot in (ei["absoluteSlot"], 484_308_550, 459_648_000, 454_464_000):
        e, i = epoch_va_chi_so(slot, lich)
        print(f"slot {cham(slot)} -> epoch {e}, chi so {cham(i)}")
    e, i = epoch_va_chi_so(ei["absoluteSlot"], lich)
    assert (e, i) == (ei["epoch"], ei["slotIndex"]), "lệch với getEpochInfo"
    print("khop getEpochInfo: epoch", ei["epoch"], "slotIndex", cham(ei["slotIndex"]))
    # Lịch mặc định của thư viện (có giai đoạn khởi động), dùng cho bài tập của chương.
    mac_dinh = {"firstNormalSlot": 524_256, "firstNormalEpoch": 14, "slotsPerEpoch": 432_000}
    for slot in (0, 31, 32, 95, 96, 524_255, 524_256):
        print(f"lich co khoi dong: slot {cham(slot)} -> {epoch_va_chi_so(slot, mac_dinh)}")
