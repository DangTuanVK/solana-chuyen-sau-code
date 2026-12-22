"""Tìm một giao dịch chuyển SOL có thật trong một khối đã chốt của mạng chính và tra trạng thái.

Chọn giao dịch thành công đầu tiên chỉ có đúng một lệnh, là lệnh Transfer của System Program.
Chạy: python3 trang_thai_chot.py > ket-qua/chot.txt"""
import base64
import datetime
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc

import base58

SYSTEM = "11111111111111111111111111111111"


def tim(slot):
    khoi = rpc("getBlock", [slot, {"encoding": "json", "maxSupportedTransactionVersion": 1,  # khối có cả giao dịch V1
                                   "transactionDetails": "full", "rewards": False}])
    for gd in khoi["transactions"]:
        tb, meta = gd["transaction"]["message"], gd["meta"]
        if meta["err"] is not None or len(tb["instructions"]) != 1:
            continue
        lenh = tb["instructions"][0]
        du_lieu = base58.b58decode(lenh["data"])
        if tb["accountKeys"][lenh["programIdIndex"]] == SYSTEM and len(du_lieu) == 12 and du_lieu[:4] == b"\x02\0\0\0":
            return khoi, gd, struct.unpack("<Q", du_lieu[4:])[0]
    return khoi, None, None


if __name__ == "__main__":
    print(dau_trang()[0])
    slot = rpc("getSlot", [{"commitment": "finalized"}])
    for _ in range(40):
        try:
            khoi, gd, lamport = tim(slot)
        except RuntimeError as loi:
            if "skipped" not in str(loi):  # chỉ lùi khi slot bị bỏ qua
                raise
            slot -= 1
            continue
        if gd:
            break
        slot -= 1
    else:
        sys.exit("khong tim thay giao dich chuyen SOL don gian")
    chu_ky = gd["transaction"]["signatures"][0]
    meta = gd["meta"]
    gio = datetime.datetime.fromtimestamp(khoi["blockTime"], datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
    print(f"khoi: slot {cham(slot)}, khoi cha o slot {cham(khoi['parentSlot'])}, {len(khoi['transactions'])} giao dich, blockTime {gio}")
    print("blockhash:", khoi["blockhash"])
    print("ma giao dich:", chu_ky)
    print(f"phien ban: {gd.get('version')}; so chu ky: {len(gd['transaction']['signatures'])}; so tai khoan: {len(gd['transaction']['message']['accountKeys'])}")
    print(f"chuyen {cham(lamport)} lamport; phi {cham(meta['fee'])} lamport; don vi tinh toan da dung: {meta.get('computeUnitsConsumed')}")
    print(f"so du nguoi gui: {cham(meta['preBalances'][0])} -> {cham(meta['postBalances'][0])} lamport")
    tt = rpc("getSignatureStatuses", [[chu_ky], {"searchTransactionHistory": True}])["value"][0]
    print("getSignatureStatuses:", tt)
