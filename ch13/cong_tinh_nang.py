"""Trạng thái các cổng tính năng (feature gate) của Agave v4.5.0 trên mạng chính.

Chép và chỉnh từ phan-tich/cong-cu/cong_tinh_nang.py của sách. Danh sách cổng đọc từ bảng FEATURE_NAMES trong
code-solana/agave/feature-set/src/lib.rs; địa chỉ đọc từ declare_id! của từng module. Trạng thái là SỐ ĐO qua RPC
công khai (chỉ đọc, phương thức getMultipleAccounts, getEpochInfo và getProgramAccounts), in kèm slot và giờ UTC.

Quy tắc phân loại theo đúng hàm đọc tài khoản cổng của Agave:
  agave:runtime/src/bank.rs:6521   compute_active_feature_set (ba nhánh)
  sdk:feature-gate-interface/src/state.rs:43   from_account trả None khi sai chủ sở hữu hoặc dữ liệu thiếu
Bốn trạng thái in ra:
  khong-co-tai-khoan   địa chỉ chưa có tài khoản (getMultipleAccounts trả null)
  chua-dang-ky         có lamport nhưng chủ sở hữu không phải chương trình Feature: from_account trả None
  cho-bat              tài khoản Feature, byte đầu 0 (activated_at = None): bật ở bank đầu tiên của epoch kế tiếp
  da-bat               tài khoản Feature, byte đầu 1, tám byte sau là slot kích hoạt (u64, byte thấp trước)

Cách dùng:  python3 cong_tinh_nang.py            gọi RPC, ghi ket-qua/cong-tinh-nang.json, in bảng
            python3 cong_tinh_nang.py --doc-lai  đọc lại tệp .json đã lưu, không gọi mạng
"""
import base64
import datetime
import json
import os
import re
import struct
import sys

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

GOC = os.path.join(DAY, "..", "..")
TEP_CONG = "feature-set/src/lib.rs"
LIB = os.path.join(GOC, "code-solana", "agave", TEP_CONG)
TEP_JSON = os.path.join(DAY, "ket-qua", "cong-tinh-nang.json")
ANH_CHUP_CU = os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt")   # ảnh chụp 22/12/2026 của sách, nếu có
FEATURE = "Feature111111111111111111111111111111111111"
SLOT_MOI_EPOCH = 432_000


def doc_cong_agave():
    """Trả về danh sách (tên, địa chỉ, mô tả, dòng khai báo declare_id!) theo thứ tự của FEATURE_NAMES."""
    s = open(LIB, encoding="utf8").read()
    bang = s[s.index("FEATURE_NAMES"):]
    mo_ta = dict((k, re.sub(r"\\\s+", "", v))
                 for k, v in re.findall(r'\(\s*([\w:]+)::id\(\),\s*"((?:[^"\\]|\\.)*)"', bang, re.S))
    kq = []
    for ten in mo_ta:
        vi_tri = 0
        # Module lồng nhau (full_inflation::mainnet::certusone::vote) phải lần theo từng cấp.
        for phan in ten.split("::"):
            m = re.compile(r"^\s*pub mod " + phan + r" \{", re.M).search(s, vi_tri)
            if not m:
                sys.exit("khong tim thay module cua cong " + ten)
            vi_tri = m.end()
        m = re.compile(r'declare_id!\(\s*"(\w+)"').search(s, vi_tri)
        kq.append((ten, m.group(1), mo_ta[ten], s.count("\n", 0, m.start()) + 1))
    assert len({x[1] for x in kq}) == len(kq), "hai cong trung dia chi"
    return kq


def phan_loai(tk):
    """Một tài khoản do getMultipleAccounts trả về (hoặc None) -> (trạng thái, slot kích hoạt, ghi chú)."""
    if tk is None:
        return "khong-co-tai-khoan", None, ""
    du_lieu = base64.b64decode(tk["data"][0])
    if tk["owner"] != FEATURE:
        return "chua-dang-ky", None, f"owner={tk['owner']} len={len(du_lieu)} lamports={tk['lamports']}"
    if len(du_lieu) >= 9 and du_lieu[0] == 1:
        return "da-bat", struct.unpack("<Q", du_lieu[1:9])[0], f"lamports={tk['lamports']}"
    return "cho-bat", None, f"len={len(du_lieu)} lamports={tk['lamports']}"


def quet_chuong_trinh_feature(dia_chi_cua_agave):
    """Mọi tài khoản thuộc chương trình Feature trên chuỗi (getProgramAccounts), kể cả địa chỉ không có trong danh sách
    của Agave v4.5.0. Điểm RPC công khai có thể từ chối phương thức này: khi đó trả về {"loi": ...}."""
    try:
        tk = rpc("getProgramAccounts", [FEATURE, {"encoding": "base64"}], thu_lai=2)
    except Exception as loi:
        return {"loi": f"{type(loi).__name__}: {loi}"}
    ngoai_da_bat, ngoai_cho = [], []
    trong = 0
    for x in tk:
        du_lieu = base64.b64decode(x["account"]["data"][0])
        if x["pubkey"] in dia_chi_cua_agave:
            trong += 1
        elif len(du_lieu) >= 9 and du_lieu[0] == 1:
            ngoai_da_bat.append((struct.unpack("<Q", du_lieu[1:9])[0], x["pubkey"]))
        else:
            ngoai_cho.append((x["pubkey"], x["account"]["lamports"], du_lieu.hex()))
    return dict(tong=len(tk), trong_danh_sach=trong, ngoai_da_bat=len(ngoai_da_bat),
                ngoai_da_bat_slot_lon_nhat=max(ngoai_da_bat)[0] if ngoai_da_bat else None,
                ngoai_cho_bat=sorted(ngoai_cho))


def lay_tu_mang():
    cong = doc_cong_agave()
    ei = rpc("getEpochInfo")
    gio = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    muc = []
    for i in range(0, len(cong), 100):
        lo = cong[i:i + 100]
        tra = rpc("getMultipleAccounts", [[x[1] for x in lo], {"encoding": "base64"}])["value"]
        for (ten, dia_chi, mo_ta, dong), tk in zip(lo, tra):
            tt, slot, ghi = phan_loai(tk)
            muc.append(dict(ten=ten, dia_chi=dia_chi, mo_ta=mo_ta, dong=dong, trang_thai=tt, slot=slot, ghi_chu=ghi))
    kq = dict(nguon=URL, slot=ei["absoluteSlot"], epoch=ei["epoch"], gio_utc=gio, cong=muc,
              moi_tai_khoan_feature=quet_chuong_trinh_feature({x[1] for x in cong}))
    json.dump(kq, open(TEP_JSON, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    return kq


def doc_lai():
    return json.load(open(TEP_JSON, encoding="utf8"))


def doc_anh_chup_cu():
    """Đọc ảnh chụp cũ của sách (dạng văn bản). Trả về (slot, {tên: trạng thái hoặc slot kích hoạt})."""
    if not os.path.exists(ANH_CHUP_CU):
        return None, {}
    slot, tt = None, {}
    doi = {"None": "khong-co-tai-khoan", "khong-phai-feature": "chua-dang-ky", "pending": "cho-bat"}
    for dong in open(ANH_CHUP_CU, encoding="utf8"):
        m = re.match(r"lay luc slot (\d+)", dong)
        if m:
            slot = int(m.group(1))
        m = re.match(r"(None|khong-phai-feature|pending) ([\w:]+) \|", dong)
        if m:
            tt[m.group(2)] = doi[m.group(1)]
        m = re.match(r"(\d+) ep \d+ ([\w:]+) \|", dong)
        if m:
            tt[m.group(2)] = int(m.group(1))
    return slot, tt


def dem(kq):
    d = {"da-bat": 0, "chua-dang-ky": 0, "khong-co-tai-khoan": 0, "cho-bat": 0}
    for c in kq["cong"]:
        d[c["trang_thai"]] += 1
    return d


def main():
    kq = doc_lai() if "--doc-lai" in sys.argv else lay_tu_mang()
    d = dem(kq)
    print("# Trang thai cong tinh nang cua Agave v4.5.0 tren mang chinh. SO DO qua RPC (chi doc).")
    print(f"# nguon: {kq['nguon']}; slot {kq['slot']}; epoch {kq['epoch']}; lay luc {kq['gio_utc']}")
    print(f"# danh sach cong: agave:{TEP_CONG} (bang FEATURE_NAMES); quy tac phan loai: agave:runtime/src/bank.rs:6521")
    print("# (compute_active_feature_set) va from_account cua crate solana-feature-gate-interface.")
    print(f"tong {len(kq['cong'])} cong: da-bat {d['da-bat']}; chua-dang-ky {d['chua-dang-ky']}; "
          f"khong-co-tai-khoan {d['khong-co-tai-khoan']}; cho-bat {d['cho-bat']}")
    lam = sorted({c["ghi_chu"] for c in kq["cong"] if c["trang_thai"] == "chua-dang-ky"})
    print(f"cac gia tri ghi chu cua nhom chua-dang-ky: {lam}")
    slot_cu, cu = doc_anh_chup_cu()
    if cu:
        doi = []
        for c in kq["cong"]:
            moi = c["slot"] if c["trang_thai"] == "da-bat" else c["trang_thai"]
            if c["ten"] not in cu:
                doi.append(f"  {c['ten']}: khong co trong anh chup cu -> {moi}")
            elif cu[c["ten"]] != moi:
                doi.append(f"  {c['ten']}: {cu[c['ten']]} -> {moi}")
        mat = sorted(set(cu) - {c["ten"] for c in kq["cong"]})
        print(f"so voi anh chup cu cua sach (phan-tich/cong-tinh-nang.txt, slot {slot_cu}): "
              f"{len(doi)} cong doi trang thai, {len(mat)} cong bien mat"
              f"; cach nhau {cham(kq['slot'] - slot_cu)} slot")
        for x in doi:
            print(x)
    else:
        print("khong co anh chup cu de so sanh")
    q = kq.get("moi_tai_khoan_feature")
    if q and "loi" not in q:
        print(f"getProgramAccounts(chuong trinh Feature): {q['tong']} tai khoan tren chuoi; {q['trong_danh_sach']} thuoc danh sach "
              f"cua Agave v4.5.0; {q['ngoai_da_bat']} ngoai danh sach, da bat (slot kich hoat lon nhat "
              f"{q['ngoai_da_bat_slot_lon_nhat']}, epoch {q['ngoai_da_bat_slot_lon_nhat'] // SLOT_MOI_EPOCH}; dia chi khong co trong FEATURE_NAMES cua v4.5.0);")
        print(f"   {len(q['ngoai_cho_bat'])} tai khoan Feature ngoai danh sach co byte dau 0 (activated_at = None). Runtime chi duyet tap")
        print("   inactive cua chinh phan mem (bank.rs:6527), nen cac tai khoan nay khong duoc bat boi Agave v4.5.0:")
        for dia_chi, lamport, du_lieu in q["ngoai_cho_bat"]:
            print(f"   {dia_chi} | lamports={lamport} | du lieu {du_lieu}")
    elif q:
        print(f"getProgramAccounts(chuong trinh Feature) bi tu choi: {q['loi']}")
    print()
    print("== chua bat (trang thai | ten | dia chi | mo ta | ghi chu)")
    for c in kq["cong"]:
        if c["trang_thai"] != "da-bat":
            print(f"{c['trang_thai']} | {c['ten']} | {c['dia_chi']} | {c['mo_ta']} | {c['ghi_chu']}")
    print()
    print("== da bat, moi nhat truoc (slot kich hoat | epoch | ten | mo ta)")
    for c in sorted((c for c in kq["cong"] if c["trang_thai"] == "da-bat"), key=lambda c: -c["slot"]):
        print(f"{c['slot']} | {c['slot'] // SLOT_MOI_EPOCH} | {c['ten']} | {c['mo_ta'][:100]}")


if __name__ == "__main__":
    main()
