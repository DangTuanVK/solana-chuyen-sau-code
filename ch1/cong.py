"""Đọc tài khoản của vài cổng tính năng trên mạng chính và giải mã 9 byte dữ liệu.

Tài khoản Feature: byte 0 là thẻ Option (0 = chưa bật, 1 = đã bật), 8 byte sau là slot
kích hoạt (little-endian). Chạy: python3 cong.py > ket-qua/cong.txt"""
import base64
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc

FEATURE = "Feature111111111111111111111111111111111111"
# Địa chỉ lấy từ agave/feature-set/src/lib.rs (v4.5.0).
CONG = {
    "alpenglow": "A1pengvuM6JEcyNuTnMqepBKhwHE3N6PmUrdATGawhJS",
    "reduce_slot_time_to_350ms": "iBRL5RuWhw4yqaAZu96RUULHckHTZAoe2b77qaV38JZ",
    "reduce_slot_time_to_300ms": "iBRLL3k18HST852F1Mf3Lv83waTNQmmqvKDxvYGwQFL",
    "reduce_slot_time_to_250ms": "iBRLMc81UjRa8fn8A6eE8bJTnRbgQoPTynM51akENCV",
    "reduce_slot_time_to_200ms": "iBRLjhJnkmDZgNoZRDMW11d8ZV7HvsL3vAyRjZB5npW",
    "raise_block_limits_to_100m": "P1BCUMpAC7V2GRBRiJCNUgpMyWZhoqt3LKo712ePqsz",
    "set_lamports_per_byte_to_1322": "4FHGMQnBFgEQWE9YVqPQq1gdNUNJGWUC2xkHRgaiQGx6",
    "enable_loader_v4": "LoaderV4WasAbandoned11111111111111111111111",
}

if __name__ == "__main__":
    print(dau_trang()[0])
    tk = rpc("getMultipleAccounts", [list(CONG.values()), {"encoding": "base64"}])["value"]
    for ten, t in zip(CONG, tk):
        if t is None:
            print(f"{ten}: khong co tai khoan")
            continue
        du_lieu = base64.b64decode(t["data"][0])
        dong = f"{ten}: chu={t['owner'][:11]}... lamport={cham(t['lamports'])} du_lieu={du_lieu.hex() or '(rong)'}"
        if t["owner"] != FEATURE or len(du_lieu) < 9:
            print(dong, "-> khong phai tai khoan Feature, chua dang ky")
        elif du_lieu[0] == 0:
            print(dong, "-> cho bat o ranh gioi epoch ke tiep")
        else:
            slot = struct.unpack("<Q", du_lieu[1:9])[0]
            print(dong, f"-> bat o slot {cham(slot)} = {slot // 432_000} x 432.000 + {slot % 432_000}")
