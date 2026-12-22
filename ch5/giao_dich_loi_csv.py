"""Ghi bang tung slot cua ket-qua/giao_dich_loi.json thanh CSV cho hinh cua chuong 5.

Khong goi mang: chi doc tep JSON do giao_dich_loi.py da ghi."""
import json
import os

GOC = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(GOC, "ket-qua", "giao_dich_loi.json")))
print("thu_tu,slot,so_gd,so_loi,ti_le_loi,phi,phi_loi,ti_le_phi_loi")
for i, s in enumerate(d["tung_slot"]):
    print(f"{i},{s['slot']},{s['so_gd']},{s['so_loi']},{100 * s['so_loi'] / s['so_gd']:.1f},"
          f"{s['phi']},{s['phi_loi']},{100 * s['phi_loi'] / s['phi']:.1f}")
