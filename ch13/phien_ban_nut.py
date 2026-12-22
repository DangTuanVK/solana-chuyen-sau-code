"""Phân bố phần mềm của các nút mạng chính theo những gì một điểm RPC công khai trả về (tùy chọn).

SỐ ĐO qua RPC (chỉ đọc): getClusterNodes (mỗi nút: pubkey, version, featureSet, clientId do nút tự khai qua gossip),
getVoteAccounts (cổ phần đang hoạt động theo nodePubkey), getEpochInfo. In kèm slot và giờ UTC.

GIỚI HẠN (ghi lại ở đầu tệp kết quả):
  - version, featureSet và clientId là giá trị nút TỰ KHAI trong gossip; không ai kiểm chứng.
  - clientId là số 16 bit trong thông tin phiên bản gossip, được điểm RPC (một nút Agave) đổi thành tên theo bảng
    agave:version/src/client_ids.rs:4-18 (5 = Firedancer, 9 = HarmonicFiredancer, 12 = FireBAM, 2 = Frankendancer).
  - Danh sách là góc nhìn của MỘT điểm RPC tại một thời điểm; nút không có trong bảng gossip của điểm đó bị thiếu.
  - Ghép cổ phần theo nodePubkey: tài khoản phiếu mà nút không có mặt trong getClusterNodes được xếp vào dòng
    "khong co trong gossip".
Chương trình chỉ lưu SỐ TỔNG HỢP (không lưu địa chỉ IP hay khóa của từng nút) vào ket-qua/phien_ban_nut.json;
--doc-lai đọc lại tệp đó, không gọi mạng.
"""
import datetime
import json
import os
import sys

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

TEP_JSON = os.path.join(DAY, "ket-qua", "phien_ban_nut.json")
LAMPORT_MOI_SOL = 1_000_000_000
NHOM_FIREDANCER = ("Firedancer", "HarmonicFiredancer", "FireBAM")     # clientId 5, 9, 12 của bảng ClientId
NHOM_FRANKEN = ("Frankendancer", "HarmonicFrankendancer")             # clientId 2, 11


def lay_tu_mang():
    ei = rpc("getEpochInfo")
    gio = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    nut = rpc("getClusterNodes")
    phieu = rpc("getVoteAccounts")
    co_phan, so_tk = {}, {}
    for loai in ("current", "delinquent"):
        for tk in phieu[loai]:
            co_phan[tk["nodePubkey"]] = co_phan.get(tk["nodePubkey"], 0) + tk["activatedStake"]
            so_tk[tk["nodePubkey"]] = so_tk.get(tk["nodePubkey"], 0) + 1
    hang = {}
    co_mat = set()
    for x in nut:
        khoa = (x.get("clientId") or "(khong co)", x.get("version") or "(khong co)", str(x.get("featureSet")))
        h = hang.setdefault(khoa, [0, 0, 0])
        h[0] += 1
        co_mat.add(x["pubkey"])
        if x["pubkey"] in co_phan:
            h[1] += 1
            h[2] += co_phan[x["pubkey"]]
    vang = [k for k in co_phan if k not in co_mat]
    kq = dict(nguon=URL, slot=ei["absoluteSlot"], epoch=ei["epoch"], gio_utc=gio,
              so_nut=len(nut), so_tk_phieu_current=len(phieu["current"]), so_tk_phieu_delinquent=len(phieu["delinquent"]),
              co_phan_current=sum(t["activatedStake"] for t in phieu["current"]),
              co_phan_delinquent=sum(t["activatedStake"] for t in phieu["delinquent"]),
              so_nut_co_phieu_vang_gossip=len(vang), co_phan_vang_gossip=sum(co_phan[k] for k in vang),
              hang=[dict(client=k[0], version=k[1], feature_set=k[2], so_nut=v[0], so_nut_co_phieu=v[1], co_phan=v[2])
                    for k, v in sorted(hang.items())])
    json.dump(kq, open(TEP_JSON, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    return kq


def gop(hang, khoa):
    kq = {}
    for h in hang:
        k = khoa(h)
        g = kq.setdefault(k, [0, 0, 0])
        g[0] += h["so_nut"]
        g[1] += h["so_nut_co_phieu"]
        g[2] += h["co_phan"]
    return kq


def in_bang(ten, bang, tong, toi_da=None):
    print(f"== {ten} (gia tri | so nut | so nut co tai khoan phieu | co phan SOL | % co phan)")
    ds = sorted(bang.items(), key=lambda kv: (-kv[1][2], -kv[1][0], kv[0]))
    for k, (n, np_, cp) in ds[:toi_da]:
        print(f"{k} | {cham(n)} | {cham(np_)} | {cham(cp // LAMPORT_MOI_SOL)} | " + f"{100 * cp / tong:.2f}".replace(".", ","))
    if toi_da and len(ds) > toi_da:
        n, np_, cp = (sum(v[i] for _, v in ds[toi_da:]) for i in range(3))
        print(f"({len(ds) - toi_da} gia tri con lai) | {cham(n)} | {cham(np_)} | {cham(cp // LAMPORT_MOI_SOL)} | "
              + f"{100 * cp / tong:.2f}".replace(".", ","))
    print()


def main():
    try:
        kq = json.load(open(TEP_JSON, encoding="utf8")) if "--doc-lai" in sys.argv else lay_tu_mang()
    except Exception as loi:  # điểm RPC công khai có thể từ chối getClusterNodes hoặc getVoteAccounts
        print(f"# KHONG LAY DUOC: {type(loi).__name__}: {loi}")
        return 0
    tong = kq["co_phan_current"] + kq["co_phan_delinquent"]
    pt = lambda x: f"{100 * x / tong:.2f}".replace(".", ",")  # noqa: E731
    print("# Phan mem cua cac nut mang chinh theo mot diem RPC cong khai. SO DO qua RPC (chi doc): getClusterNodes, getVoteAccounts.")
    print(f"# nguon: {kq['nguon']}; slot {kq['slot']}; epoch {kq['epoch']}; lay luc {kq['gio_utc']}")
    print("# GIOI HAN: version, featureSet, clientId la gia tri nut TU KHAI qua gossip (khong duoc kiem chung); ten clientId do")
    print("# diem RPC doi tu so 16 bit theo agave:version/src/client_ids.rs:4-18; day la goc nhin cua MOT diem RPC tai mot thoi")
    print("# diem; co phan ghep theo nodePubkey cua getVoteAccounts (current + delinquent). Khong phai so lieu chinh thuc.")
    print(f"so nut trong getClusterNodes: {cham(kq['so_nut'])}")
    print(f"tai khoan phieu: {kq['so_tk_phieu_current']} current + {kq['so_tk_phieu_delinquent']} delinquent; "
          f"co phan: {cham(kq['co_phan_current'] // LAMPORT_MOI_SOL)} + {cham(kq['co_phan_delinquent'] // LAMPORT_MOI_SOL)} "
          f"= {cham(tong // LAMPORT_MOI_SOL)} SOL (delinquent {pt(kq['co_phan_delinquent'])}%)")
    print(f"nut co tai khoan phieu nhung khong co trong gossip cua diem RPC: {kq['so_nut_co_phieu_vang_gossip']} nut, "
          f"{cham(kq['co_phan_vang_gossip'] // LAMPORT_MOI_SOL)} SOL ({pt(kq['co_phan_vang_gossip'])}%)")
    print()
    hang = kq["hang"]
    in_bang("theo clientId", gop(hang, lambda h: h["client"]), tong)
    in_bang("theo chuoi phien ban (15 gia tri co nhieu co phan nhat)", gop(hang, lambda h: h["version"]), tong, 15)
    in_bang("theo featureSet (10 gia tri co nhieu co phan nhat)", gop(hang, lambda h: h["feature_set"]), tong, 10)
    in_bang("clientId x phien ban, rieng nhom Firedancer (clientId Firedancer, HarmonicFiredancer, FireBAM)",
            gop([h for h in hang if h["client"] in NHOM_FIREDANCER], lambda h: h["client"] + " " + h["version"]), tong)
    nhom = gop(hang, lambda h: "nhom Firedancer" if h["client"] in NHOM_FIREDANCER else
               "nhom Frankendancer" if h["client"] in NHOM_FRANKEN else "con lai")
    in_bang("gop nhom theo clientId", nhom, tong)
    fd = nhom.get("nhom Firedancer", [0, 0, 0])
    print(f"tom tat: {cham(fd[0])} nut tu khai clientId thuoc nhom Firedancer, trong do {cham(fd[1])} nut co tai khoan phieu, "
          f"giu {pt(fd[2])}% co phan dang hoat dong tai slot {kq['slot']} (theo gossip tu khai, xem GIOI HAN).")
    dang = gop([h for h in hang if h["client"] in NHOM_FIREDANCER], lambda h: h["version"].split(".")[0])
    print("   dang chuoi phien ban cua nhom Firedancer (phan truoc dau cham dau tien | so nut):",
          ", ".join(f"{k}: {v[0]}" for k, v in sorted(dang.items())))
    khac = gop([h for h in hang if h["client"] not in NHOM_FIREDANCER and h["version"].split(".")[0] in dang
                and h["version"].split(".")[0] not in ("0", "1", "2", "3", "4", "5")], lambda h: h["client"])
    print("   nut co chuoi phien ban dang YY.MM.PATCH (so dau >= 6) nhung clientId ngoai nhom Firedancer:",
          ", ".join(f"{k}: {v[0]}" for k, v in sorted(khac.items())) or "khong co")
    return 0


if __name__ == "__main__":
    sys.exit(main())
