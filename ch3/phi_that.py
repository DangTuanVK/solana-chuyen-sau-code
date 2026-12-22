"""Phí của giao dịch thật: lấy một khối đã chốt của mạng chính, tự giải mã từng giao dịch và tính lại phí.

Việc làm:
  1. getBlock (encoding base64, maxSupportedTransactionVersion 1) cho một slot đã chốt gần đây;
  2. tự phân tích byte của từng giao dịch (legacy, V0, V1) để lấy phiên bản, kích thước, số chữ ký, lệnh;
  3. tính lại phí của MỌI giao dịch theo quy tắc ở phi.py và so với meta.fee do nút RPC trả;
  4. in chi tiết một giao dịch legacy/V0 có SetComputeUnitLimit và SetComputeUnitPrice, và một giao dịch V1;
  5. cộng phí cả khối, áp quy tắc đốt 50% phí cơ bản, so với phần thưởng loại "Fee" của khối;
  6. tóm tắt getRecentPrioritizationFees.
Chỉ đọc; địa chỉ in ra đều lấy từ khối công khai. Chọn slot khác: python3 phi_that.py <slot>.

Chạy: python3 phi_that.py > ket-qua/phi_that.txt"""
import base64
import datetime
import os
import statistics
import struct
import sys

import base58

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc  # noqa: E402

from compact_u16 import giai_ma as doc_cu16  # noqa: E402
from phi import (CU_TOI_DA, LAMPORT_MOI_CHU_KY, chia_phi, gia_hieu_dung, gioi_han_cu, phi_uu_tien)  # noqa: E402


def khoa(ten):
    return base58.b58decode(ten)


SYSTEM = bytes(32)
COMPUTE_BUDGET = khoa("ComputeBudget111111111111111111111111111111")
PRECOMPILE = {khoa("Ed25519SigVerify111111111111111111111111111"): "Ed25519",
              khoa("KeccakSecp256k11111111111111111111111111111"): "Secp256k1",
              khoa("Secp256r1SigVerify1111111111111111111111111"): "Secp256r1"}
TEN_CT = {SYSTEM: "System", COMPUTE_BUDGET: "ComputeBudget",
          khoa("Vote111111111111111111111111111111111111111"): "Vote",
          khoa("BPFLoaderUpgradeab1e11111111111111111111111"): "BPFLoaderUpgradeable",
          khoa("BPFLoader2111111111111111111111111111111111"): "BPFLoader2",
          khoa("BPFLoader1111111111111111111111111111111111"): "BPFLoaderDeprecated",
          khoa("LoaderV411111111111111111111111111111111111"): "LoaderV4",
          **PRECOMPILE}
TEN_LENH_CB = {1: "RequestHeapFrame", 2: "SetComputeUnitLimit", 3: "SetComputeUnitPrice",
               4: "SetLoadedAccountsDataSizeLimit"}


def phan_tich(b):
    """Tách một giao dịch trên dây thành các trường. Trả dict; ném lỗi nếu còn byte thừa."""
    gd = {"kich_thuoc": len(b)}
    o = 0
    if b[0] & 0x80:                                   # V1: byte phiên bản đứng đầu, chữ ký ở cuối
        gd["phien_ban"] = b[0] & 0x7F
        assert gd["phien_ban"] == 1, "chi biet phien ban 1"
        header = b[1:4]
        mat_na = struct.unpack_from("<I", b, 4)[0]
        gd["blockhash"] = b[8:40]
        so_lenh, so_khoa = b[40], b[41]
        o = 42
        gd["khoa"] = [b[o + 32 * i:o + 32 * i + 32] for i in range(so_khoa)]
        o += 32 * so_khoa
        cau_hinh = {}
        if mat_na & 0b11:
            assert mat_na & 0b11 == 0b11
            cau_hinh["phi_uu_tien"] = struct.unpack_from("<Q", b, o)[0]
            o += 8
        for bit, ten in ((2, "gioi_han_cu"), (3, "kich_thuoc_nap"), (4, "heap")):
            if mat_na >> bit & 1:
                cau_hinh[ten] = struct.unpack_from("<I", b, o)[0]
                o += 4
        assert mat_na >> 5 == 0, "mat na co bit la"
        tieu_de = []
        for _ in range(so_lenh):
            ct, so_tk, dai = struct.unpack_from("<BBH", b, o)
            tieu_de.append((ct, so_tk, dai))
            o += 4
        lenh = []
        for ct, so_tk, dai in tieu_de:
            lenh.append((ct, b[o:o + so_tk], b[o + so_tk:o + so_tk + dai]))
            o += so_tk + dai
        gd["dai_message"] = o
        so_ck = header[0]
        gd["chu_ky"] = [b[o + 64 * i:o + 64 * i + 64] for i in range(so_ck)]
        o += 64 * so_ck
        gd.update(header=tuple(header), mat_na=mat_na, cau_hinh=cau_hinh, lenh=lenh, so_bang_tra=0)
    else:                                             # legacy hoặc V0: chữ ký đứng đầu
        so_ck, n = doc_cu16(b[o:o + 3])
        o += n
        gd["chu_ky"] = [b[o + 64 * i:o + 64 * i + 64] for i in range(so_ck)]
        o += 64 * so_ck
        dau_msg = o
        if b[o] & 0x80:
            gd["phien_ban"] = b[o] & 0x7F
            assert gd["phien_ban"] == 0
            o += 1
        else:
            gd["phien_ban"] = "legacy"
        header = b[o:o + 3]
        o += 3
        so_khoa, n = doc_cu16(b[o:o + 3])
        o += n
        gd["khoa"] = [b[o + 32 * i:o + 32 * i + 32] for i in range(so_khoa)]
        o += 32 * so_khoa
        gd["blockhash"] = b[o:o + 32]
        o += 32
        so_lenh, n = doc_cu16(b[o:o + 3])
        o += n
        lenh = []
        for _ in range(so_lenh):
            ct = b[o]
            o += 1
            so_tk, n = doc_cu16(b[o:o + 3])
            o += n
            tk = b[o:o + so_tk]
            o += so_tk
            dai, n = doc_cu16(b[o:o + 3])
            o += n
            lenh.append((ct, tk, b[o:o + dai]))
            o += dai
        so_bang = 0
        if gd["phien_ban"] == 0:
            so_bang, n = doc_cu16(b[o:o + 3])
            o += n
            for _ in range(so_bang):
                o += 32
                for _ in range(2):
                    dai, n = doc_cu16(b[o:o + 3])
                    o += n + dai
        gd["dai_message"] = o - dau_msg
        gd.update(header=tuple(header), mat_na=None, cau_hinh=None, lenh=lenh, so_bang_tra=so_bang)
    assert o == len(b), "con byte thua sau giao dich"
    assert len(gd["chu_ky"]) == gd["header"][0]
    return gd


def lenh_cb(gd):
    """Các lệnh ComputeBudget đã giải mã: danh sách (tên, giá trị)."""
    kq = []
    for ct, _, dl in gd["lenh"]:
        if gd["khoa"][ct] != COMPUTE_BUDGET or not dl:
            continue
        the = dl[0]
        if the in (1, 2, 4) and len(dl) >= 5:
            kq.append((TEN_LENH_CB[the], struct.unpack_from("<I", dl, 1)[0]))
        elif the == 3 and len(dl) >= 9:
            kq.append((TEN_LENH_CB[the], struct.unpack_from("<Q", dl, 1)[0]))
        else:
            kq.append((f"khong giai ma duoc (the {the})", None))
    return kq


def tinh_phi(gd):
    """Trả (phí cơ bản, phí ưu tiên, giới hạn CU, giá hoặc None) theo quy tắc của Agave v4.5.0."""
    so_ck_precompile = sum(dl[0] if dl else 0 for ct, _, dl in gd["lenh"] if gd["khoa"][ct] in PRECOMPILE)
    co_ban = (len(gd["chu_ky"]) + so_ck_precompile) * LAMPORT_MOI_CHU_KY
    if gd["phien_ban"] == 1:                           # cấu hình nội tuyến; lệnh ComputeBudget không được đọc
        ch = gd["cau_hinh"]
        return co_ban, ch.get("phi_uu_tien", 0), min(ch.get("gioi_han_cu", 0), CU_TOI_DA), None
    cb = dict(lenh_cb(gd))
    ten_lenh = [TEN_CT.get(gd["khoa"][ct], "Thuong") for ct, _, _ in gd["lenh"]]
    cu = gioi_han_cu(ten_lenh, cb.get("SetComputeUnitLimit"))
    gia = cb.get("SetComputeUnitPrice", 0)
    return co_ban, phi_uu_tien(gia, cu), cu, gia


def in_chi_tiet(tieu_de, gd, meta):
    co_ban, uu_tien, cu, gia = tinh_phi(gd)
    print(f"-- {tieu_de}")
    print(f"   ma giao dich: {base58.b58encode(gd['chu_ky'][0]).decode()}")
    print(f"   phien ban {gd['phien_ban']}; {gd['kich_thuoc']} byte (message {gd['dai_message']} byte); "
          f"{len(gd['chu_ky'])} chu ky; header {gd['header']}; {len(gd['khoa'])} khoa tinh; "
          f"{gd['so_bang_tra']} bang tra; {len(gd['lenh'])} lenh")
    dem = {}
    for ct, _, _ in gd["lenh"]:
        ten = TEN_CT.get(gd["khoa"][ct], "chuong trinh khac")
        dem[ten] = dem.get(ten, 0) + 1
    print("   lenh theo chuong trinh: " + ", ".join(f"{t} x{n}" for t, n in dem.items()))
    if gd["phien_ban"] == 1:
        print(f"   mat na cau hinh {gd['mat_na']:#04x}: " + ", ".join(f"{k} = {cham(v)}" for k, v in gd["cau_hinh"].items()))
        print(f"   phi co ban = 5.000 x {co_ban // LAMPORT_MOI_CHU_KY} = {cham(co_ban)}; phi uu tien (so tuyet doi) = {cham(uu_tien)}")
        if cu:
            print(f"   gia hieu dung = {cham(uu_tien)} x 10^6 // {cham(cu)} = {cham(gia_hieu_dung(uu_tien, cu))} micro-lamport/CU")
    else:
        for ten, gt in lenh_cb(gd):
            print(f"   lenh ComputeBudget: {ten}({cham(gt) if gt is not None else ''})")
        print(f"   phi co ban = 5.000 x {co_ban // LAMPORT_MOI_CHU_KY} = {cham(co_ban)}; "
              f"phi uu tien = ceil({cham(gia)} x {cham(cu)} / 10^6) = {cham(uu_tien)}")
    print(f"   phi tinh lai = {cham(co_ban + uu_tien)}; meta.fee = {cham(meta['fee'])}; khop: {co_ban + uu_tien == meta['fee']}")
    dung = meta.get("computeUnitsConsumed")
    if dung is not None and cu:
        print(f"   computeUnitsConsumed = {cham(dung)} tren gioi han {cham(cu)} CU ({dung / cu * 100:.1f}%); "
              f"ket qua: {'thanh cong' if meta['err'] is None else 'loi ' + str(meta['err'])}")
        if gd["phien_ban"] != 1 and dung:
            print(f"   phi uu tien neu dat gioi han dung bang CU da dung: {cham(phi_uu_tien(gia, dung))} lamport")


def lay_khoi(slot_chon):
    tham_so = {"encoding": "base64", "transactionDetails": "full", "rewards": True,
               "maxSupportedTransactionVersion": 1, "commitment": "finalized"}
    if slot_chon is not None:
        return slot_chon, rpc("getBlock", [slot_chon, tham_so])
    moi_nhat = rpc("getSlot", [{"commitment": "finalized"}])
    for slot in range(moi_nhat - 5, moi_nhat - 25, -1):   # slot bị bỏ không có khối: thử slot trước đó
        try:
            return slot, rpc("getBlock", [slot, tham_so], thu_lai=2)
        except Exception:
            continue
    raise SystemExit("khong lay duoc khoi nao")


def chinh():
    dau, _ = dau_trang()
    print(dau)
    slot, khoi = lay_khoi(int(sys.argv[1]) if len(sys.argv) > 1 else None)
    gio = datetime.datetime.fromtimestamp(khoi["blockTime"], datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
    ds = khoi["transactions"]
    print(f"khoi o slot {cham(slot)} (finalized), khoi cha o slot {cham(khoi['parentSlot'])}, blockTime {gio}, "
          f"blockhash {khoi['blockhash']}, {len(ds)} giao dich")
    print()

    cac = []
    for t in ds:
        byte = base64.b64decode(t["transaction"][0])
        gd = phan_tich(byte)
        assert str(gd["phien_ban"]) == str(t["version"]), "phien ban tu doc phai trung truong version cua RPC"
        cac.append((gd, t["meta"]))

    print("== 1. Thong ke theo phien ban (kich thuoc la so byte cua giao dich tren day)")
    print(f"{'phien ban':<10} {'so gd':>6} {'ti le':>7} {'loi':>5} {'nho nhat':>9} {'trung vi':>9} {'lon nhat':>9} "
          f"{'> 1232':>7} {'tong byte':>10} {'co bang tra':>12} {'co lenh CB':>11}")
    for pb in ("legacy", 0, 1):
        nhom = [(g, m) for g, m in cac if g["phien_ban"] == pb]
        if not nhom:
            print(f"{str(pb):<10} {0:>6}")
            continue
        kt = [g["kich_thuoc"] for g, _ in nhom]
        print(f"{str(pb):<10} {len(nhom):>6} {len(nhom) / len(cac) * 100:>6.1f}% {sum(1 for _, m in nhom if m['err']):>5} "
              f"{min(kt):>9} {int(statistics.median(kt)):>9} {max(kt):>9} {sum(1 for k in kt if k > 1232):>7} "
              f"{cham(sum(kt)):>10} {sum(1 for g, _ in nhom if g['so_bang_tra']):>12} "
              f"{sum(1 for g, _ in nhom if lenh_cb(g)):>11}")
    kt = [g["kich_thuoc"] for g, _ in cac]
    print(f"{'ca khoi':<10} {len(cac):>6} {100.0:>6.1f}% {sum(1 for _, m in cac if m['err']):>5} {min(kt):>9} "
          f"{int(statistics.median(kt)):>9} {max(kt):>9} {sum(1 for k in kt if k > 1232):>7} {cham(sum(kt)):>10}")
    v1 = [g for g, _ in cac if g["phien_ban"] == 1]
    if v1:
        print(f"V1: so dia chi lon nhat {max(len(g['khoa']) for g in v1)}; so chu ky lon nhat {max(len(g['chu_ky']) for g in v1)}; "
              f"co bit phi uu tien {sum(1 for g in v1 if 'phi_uu_tien' in g['cau_hinh'])}, bit gioi han CU "
              f"{sum(1 for g in v1 if 'gioi_han_cu' in g['cau_hinh'])}, bit loaded size "
              f"{sum(1 for g in v1 if 'kich_thuoc_nap' in g['cau_hinh'])}, bit heap {sum(1 for g in v1 if 'heap' in g['cau_hinh'])} "
              f"tren {len(v1)} giao dich")
    print()

    print("== 2. Tinh lai phi cua moi giao dich trong khoi")
    khop = lech = 0
    tong_cb = tong_ut = 0
    for gd, meta in cac:
        co_ban, uu_tien, _, _ = tinh_phi(gd)
        tong_cb += co_ban
        tong_ut += uu_tien
        if co_ban + uu_tien == meta["fee"]:
            khop += 1
        else:
            lech += 1
            if lech <= 5:
                print(f"   LECH: {base58.b58encode(gd['chu_ky'][0]).decode()[:16]}.. tinh {co_ban + uu_tien}, meta.fee {meta['fee']}")
    tong_meta = sum(m["fee"] for _, m in cac)
    print(f"phi tinh lai trung meta.fee: {khop}/{len(cac)} giao dich; lech: {lech}")
    print(f"tong phi co ban {cham(tong_cb)}; tong phi uu tien {cham(tong_ut)}; tong {cham(tong_cb + tong_ut)}; "
          f"tong meta.fee {cham(tong_meta)}")
    print(f"phi uu tien chiem {tong_ut / (tong_cb + tong_ut) * 100:.1f}% tong phi cua khoi")
    loi = [(g, m) for g, m in cac if m["err"]]
    print(f"giao dich loi van tra phi: {len(loi)} giao dich, tong phi {cham(sum(m['fee'] for _, m in loi))} lamport")
    print()

    print("== 3. Chia phi cua khoi: dot 50% phi co ban, con lai ve nguoi nhan")
    dot, nhan = chia_phi(tong_cb, tong_ut)
    print(f"dot = {cham(tong_cb)} x 50 // 100 = {cham(dot)}; nguoi nhan = {cham(tong_ut)} + {cham(tong_cb - dot)} = {cham(nhan)}")
    thuong = [r for r in khoi.get("rewards") or [] if r.get("rewardType") == "Fee"]
    for r in thuong:
        print(f"phan thuong loai Fee trong khoi: {cham(r['lamports'])} lamport cho {r['pubkey']}; "
              f"trung voi so tinh lai: {r['lamports'] == nhan}")
    if not thuong:
        print("khoi khong co phan thuong loai Fee")
    print()

    print("== 4. Hai giao dich mau")
    mau = None
    for gd, meta in cac:
        ten = [t for t, _ in lenh_cb(gd)]
        if (gd["phien_ban"] != 1 and meta["err"] is None and "SetComputeUnitLimit" in ten
                and "SetComputeUnitPrice" in ten and dict(lenh_cb(gd))["SetComputeUnitPrice"] > 0):
            mau = (gd, meta)
            break
    if mau:
        in_chi_tiet("giao dich thanh cong dau tien co SetComputeUnitLimit va SetComputeUnitPrice (gia > 0)", *mau)
    else:
        print("-- khoi khong co giao dich legacy/V0 thanh cong nao co du hai lenh ComputeBudget")
    mau_v1 = None
    for gd, meta in cac:
        if gd["phien_ban"] == 1 and meta["err"] is None and gd["cau_hinh"].get("phi_uu_tien"):
            mau_v1 = (gd, meta)
            break
    if mau_v1 is None:
        mau_v1 = next(((g, m) for g, m in cac if g["phien_ban"] == 1), None)
    if mau_v1:
        in_chi_tiet("giao dich V1 thanh cong dau tien co phi uu tien", *mau_v1)
        so_cb = sum(1 for g in v1 if lenh_cb(g))
        print(f"   so giao dich V1 cua khoi van mang lenh ComputeBudget (khong duoc doc de cau hinh): {so_cb}")
    else:
        print("-- khoi khong co giao dich V1")
    print()

    print("== 5. Gioi han CU so voi CU da dung (giao dich thanh cong co gioi han > 0)")
    ti_le = []
    for gd, meta in cac:
        _, _, cu, _ = tinh_phi(gd)
        if meta["err"] is None and cu and meta.get("computeUnitsConsumed") is not None:
            ti_le.append(meta["computeUnitsConsumed"] / cu)
    if ti_le:
        print(f"{len(ti_le)} giao dich: ti le CU da dung / gioi han: nho nhat {min(ti_le) * 100:.1f}%, "
              f"trung vi {statistics.median(ti_le) * 100:.1f}%, lon nhat {max(ti_le) * 100:.1f}%")
    tong_dung = sum(m.get("computeUnitsConsumed") or 0 for _, m in cac)
    tong_gh = sum(tinh_phi(g)[2] for g, _ in cac)
    print(f"tong CU da dung cua khoi {cham(tong_dung)}; tong gioi han CU da khai {cham(tong_gh)}")
    print()

    print("== 6. getRecentPrioritizationFees (khong loc theo tai khoan)")
    gan_day = rpc("getRecentPrioritizationFees", [[]])
    gia = sorted(x["prioritizationFee"] for x in gan_day)
    slot_gd = [x["slot"] for x in gan_day]
    print(f"{len(gan_day)} slot, tu {cham(min(slot_gd))} den {cham(max(slot_gd))}; gia tri la gia thap nhat (micro-lamport/CU) "
          f"cua giao dich da vao khoi o moi slot")
    print(f"nho nhat {cham(gia[0])}; trung vi {cham(int(statistics.median(gia)))}; lon nhat {cham(gia[-1])}; "
          f"so slot co gia 0: {sum(1 for g in gia if g == 0)}")


if __name__ == "__main__":
    chinh()
