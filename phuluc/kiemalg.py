#!/usr/bin/env python3
"""Kiểm mỗi dòng \\nguonalg{kho}{tệp}{chữ ký hàm}{dòng} trỏ đúng dòng khai báo hàm
(dòng đó phải chứa chữ ký; hàm của Rust thường thụt lề trong khối impl).

Chạy từ gốc sách:  python3 code/phuluc/kiemalg.py
In các chỗ lệch và tổng số giả mã; mã thoát 1 nếu có chỗ lệch.
"""
import glob
import re
import sys

import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kho import ROOTS

KHO = {k: v + "/" for k, v in ROOTS.items()}
MAU = re.compile(r"\\nguonalg\{(\w+)\}\{([^}]*)\}\{([^}]*)\}\{(\d+)\}")

tong = lech = 0
for tep in sorted(glob.glob("chapters/ch*/main.tex")):
    for m in MAU.finditer(open(tep, encoding="utf-8").read()):
        kho, duong, chuky, dong = m.groups()
        tong += 1
        cac_dong = open(KHO[kho] + duong, encoding="utf-8").read().split("\n")
        thuc = cac_dong[int(dong) - 1] if int(dong) <= len(cac_dong) else ""
        if chuky.replace("\\_", "_") not in thuc:
            lech += 1
            dung = [i + 1 for i, l in enumerate(cac_dong) if chuky.replace("\\_", "_") in l]
            print(f"LỆCH {tep}: {duong}:{dong} -> hàm ở dòng {dung or 'không thấy'}")
print(f"{tong} giả mã, {lech} chỗ lệch")
sys.exit(1 if lech else 0)
