"""Đối chiếu danh sách cổng của Firedancer (feature_map.json) với danh sách cổng của Agave (FEATURE_NAMES).

ĐỌC TỪ MÃ: hai tệp cố định trong code-solana/ (firedancer v26.11.3, agave v4.5.0). Phần ghép với trạng thái mạng
chính đọc ket-qua/cong-tinh-nang.json (số đo qua RPC do cong_tinh_nang.py lưu, kèm slot và giờ); nếu tệp đó chưa có,
phần ghép được bỏ qua và chương trình ghi rõ.

So khớp theo ĐỊA CHỈ (pubkey), vì tên hai bên có thể khác: Agave đặt tên theo đường dẫn module lồng nhau
(full_inflation::devnet_and_testnet), Firedancer dùng tên phẳng.
"""
import json
import os
import sys

from cong_tinh_nang import TEP_CONG, TEP_JSON, doc_cong_agave
from hang_so import BAN_DO_CONG_FD, TEP_FM, dong_cong_fd


def main():
    agave = doc_cong_agave()                                   # (tên, địa chỉ, mô tả, dòng)
    a_theo_id = {x[1]: x for x in agave}
    fd = BAN_DO_CONG_FD
    f_theo_id = {x["pubkey"]: x for x in fd}
    assert len(f_theo_id) == len(fd), "feature_map.json co dia chi trung"
    khoa = sorted({k for x in fd for k in x})
    print("# Doi chieu cong tinh nang Firedancer v26.11.3 <-> Agave v4.5.0. DOC TU MA, khong phai so do.")
    print(f"# Firedancer: fd:{TEP_FM.split(':', 1)[1]}; Agave: agave:{TEP_CONG} (bang FEATURE_NAMES).")
    print(f"Firedancer: {len(fd)} muc; cac khoa xuat hien: {khoa}")
    for k in ("implemented", "cleaned_up", "hardcode_for_fuzzing", "old", "comment", "reverted"):
        if k == "implemented":
            print(f"  implemented: 1 -> {sum(1 for x in fd if x.get(k) == 1)} muc; 0 -> {sum(1 for x in fd if x.get(k) == 0)} muc")
        else:
            print(f"  co khoa {k}: {sum(1 for x in fd if k in x)} muc")
    print(f"Agave: {len(agave)} cong")
    chung = [i for i in a_theo_id if i in f_theo_id]
    chi_agave = [a_theo_id[i] for i in a_theo_id if i not in f_theo_id]
    chi_fd = [f_theo_id[i] for i in f_theo_id if i not in a_theo_id]
    print(f"chung dia chi: {len(chung)}; chi co o Agave: {len(chi_agave)}; chi co o Firedancer: {len(chi_fd)}")
    print()
    print("== chi co o Agave (ten | dia chi | agave dong | mo ta)")
    for ten, dia_chi, mo_ta, dong in chi_agave:
        print(f"{ten} | {dia_chi} | {dong} | {mo_ta[:90]}")
    print()
    print("== chi co o Firedancer (ten | dia chi | implemented | dong | ghi chu)")
    for x in chi_fd:
        print(f"{x['name']} | {x['pubkey']} | {x.get('implemented')} | {dong_cong_fd(x['name'])} | "
              f"{'cleaned_up ' if x.get('cleaned_up') else ''}{x.get('comment', '')}")
    print()
    # Cùng địa chỉ nhưng tên khác (so với đoạn cuối của đường dẫn module Agave)
    khac_ten = [(a_theo_id[i][0], f_theo_id[i]["name"], i) for i in chung
                if a_theo_id[i][0] != f_theo_id[i]["name"]]
    print(f"== cung dia chi, ten khac nhau: {len(khac_ten)} (ten Agave | ten Firedancer | dia chi)")
    for a, f, i in khac_ten:
        print(f"{a} | {f} | {i}")
    print()
    # Cùng tên nhưng địa chỉ khác
    a_theo_ten = {x[0].split("::")[-1]: x for x in agave}
    lech = [(x["name"], x["pubkey"], a_theo_ten[x["name"]][1]) for x in fd
            if x["name"] in a_theo_ten and a_theo_ten[x["name"]][1] != x["pubkey"] and x["pubkey"] not in a_theo_id]
    print(f"== cung ten, dia chi khac nhau (ID lech): {len(lech)} (ten | Firedancer | Agave)")
    for t in lech:
        print(" | ".join(t))
    print()
    cu = [x for x in fd if "old" in x]
    print(f"== muc Firedancer co khoa old (dia chi cu cua cong da doi ID): {len(cu)} (ten | dia chi | old | old co trong Agave?)")
    for x in cu:
        print(f"{x['name']} | {x['pubkey']} | {x['old']} | {'co' if x['old'] in a_theo_id else 'khong'}")
    print()
    # Ghép trạng thái mạng chính
    tt, dau = {}, None
    if os.path.exists(TEP_JSON):
        kq = json.load(open(TEP_JSON, encoding="utf8"))
        tt = {c["dia_chi"]: c for c in kq["cong"]}
        dau = f"slot {kq['slot']}, epoch {kq['epoch']}, {kq['gio_utc']}"
    chua = [x for x in fd if x.get("implemented") == 0]
    print(f"== {len(chua)} muc implemented: 0 (ten | dong | co trong Agave | trang thai mang chinh | ghi chu)")
    if dau:
        print(f"   trang thai mang chinh la SO DO qua RPC: {dau}")
    else:
        print("   (chua co ket-qua/cong-tinh-nang.json: bo cot trang thai)")
    da_bat_chua_cai = []
    for x in chua:
        c = tt.get(x["pubkey"])
        trang_thai = "-" if c is None else (f"da-bat slot {c['slot']}" if c["trang_thai"] == "da-bat" else c["trang_thai"])
        if c is not None and c["trang_thai"] == "da-bat":
            da_bat_chua_cai.append(x["name"])
        print(f"{x['name']} | {dong_cong_fd(x['name'])} | {'co' if x['pubkey'] in a_theo_id else 'khong'} | {trang_thai} | "
              f"{x.get('comment', '')}")
    if dau:
        print()
        print(f"cong DA BAT tren mang chinh ma Firedancer ghi implemented: 0: {len(da_bat_chua_cai)} {da_bat_chua_cai}")
        chua_bat = [c for c in kq["cong"] if c["trang_thai"] != "da-bat"]
        print(f"== {len(chua_bat)} cong chua bat tren mang chinh, nhin tu Firedancer (ten | trang thai | Firedancer)")
        dem = {"implemented 1": 0, "implemented 0": 0, "khong co muc": 0}
        for c in chua_bat:
            x = f_theo_id.get(c["dia_chi"])
            nhan = "khong co muc" if x is None else f"implemented {x.get('implemented')}"
            dem[nhan] += 1
            print(f"{c['ten']} | {c['trang_thai']} | {nhan}{' | ' + x['comment'] if x and 'comment' in x else ''}")
        print(f"tong: {dem}")
    print()
    ghi_chu = [x for x in fd if "comment" in x]
    print(f"== {len(ghi_chu)} muc co chu thich (ten | dong | implemented | chu thich)")
    for x in ghi_chu:
        print(f"{x['name']} | {dong_cong_fd(x['name'])} | {x.get('implemented')} | {x['comment']}")


if __name__ == "__main__":
    sys.exit(main())
