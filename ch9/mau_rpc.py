"""Số đo từ RPC công khai của mạng chính (chỉ đọc), phục vụ mục thực nghiệm của chương 9. Đây là SỐ ĐO tại một điểm
RPC, không phải mô phỏng; chạy lại ở thời điểm khác sẽ cho số khác.

Lấy:
  1. getSlot ở ba mức commitment (processed, confirmed, finalized), nhiều lần, mỗi lần trong một yêu cầu JSON-RPC gộp
     (ba lời gọi trong một lần POST) để ba giá trị gần cùng thời điểm; tính khoảng cách slot giữa các mức.
     Theo agave:core/src/commitment_service.rs:184-205, dưới Alpenglow confirmed và finalized cùng được đặt khi
     ReplayStage áp gốc; processed là slot nút vừa notarize.
  2. getEpochInfo và getBlockProduction của epoch hiện tại: số slot lãnh đạo, số khối, tỉ lệ slot không có khối.
  3. getBlock của vài khối đã finalized gần nhất (maxSupportedTransactionVersion = 1): các khóa mà RPC trả về (để biết
     có chân khối hay chứng chỉ không), số giao dịch và số giao dịch có lệnh cấp cao gọi chương trình Vote.
  4. getRecentPerformanceSamples (60 mẫu): numTransactions so với numNonVoteTransactions.

Cách dùng:
  python3 mau_rpc.py            gọi RPC, ghi ket-qua/mau_rpc.json và in bản tóm tắt
  python3 mau_rpc.py --doc-lai  không gọi mạng, đọc ket-qua/mau_rpc.json đã lưu và in lại
Đổi điểm RPC bằng biến môi trường SOLANA_RPC. Không gửi thông tin nào ngoài các lời gọi chỉ đọc nêu trên."""
import datetime
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "mau_rpc.json")
VOTE = "Vote111111111111111111111111111111111111111"
SO_LAN_DO = 20
NGHI_GIAY = 3.0
SO_KHOI = 3
SO_MAU = 60


def gio():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")


def gop(cac_loi_goi):
    """Một lần POST chứa nhiều lời gọi JSON-RPC; trả danh sách kết quả theo đúng thứ tự, None nếu điểm RPC từ chối."""
    than = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(cac_loi_goi)])
    yc = urllib.request.Request(URL, than.encode(), {"content-type": "application/json"})
    try:
        tra = json.load(urllib.request.urlopen(yc, timeout=60))
    except Exception:
        return None
    if not isinstance(tra, list) or any("result" not in x for x in tra):
        return None
    tra.sort(key=lambda x: x["id"])
    return [x["result"] for x in tra]


def do_commitment():
    muc = ["processed", "confirmed", "finalized"]
    kq, cach = [], "gop"
    for lan in range(SO_LAN_DO):
        t0 = time.time()
        r = gop([("getSlot", [{"commitment": m}]) for m in muc]) if cach == "gop" else None
        if r is None:
            cach = "lan-luot"
            r = [rpc("getSlot", [{"commitment": m}]) for m in muc]
        kq.append({"lan": lan + 1, "gio": gio(), "thoi_gian_goi_ms": round((time.time() - t0) * 1000),
                   "processed": r[0], "confirmed": r[1], "finalized": r[2]})
        time.sleep(NGHI_GIAY)
    return {"cach_goi": cach, "mau": kq}


def tom_tat_khoi(slot):
    try:
        k = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": True,
                                    "maxSupportedTransactionVersion": 1, "commitment": "finalized"}], thu_lai=2)
    except Exception as loi:
        return {"slot": slot, "loi": str(loi)[:200]}
    if k is None:
        return {"slot": slot, "loi": "RPC tra null"}
    gd = k.get("transactions") or []
    so_vote = 0
    for g in gd:
        tn = g["transaction"]["message"]
        khoa = list(tn["accountKeys"])
        nap = (g.get("meta") or {}).get("loadedAddresses") or {}
        khoa += nap.get("writable", []) + nap.get("readonly", [])
        if any(khoa[lenh["programIdIndex"]] == VOTE for lenh in tn["instructions"] if lenh["programIdIndex"] < len(khoa)):
            so_vote += 1
    thuong = {}
    for r in k.get("rewards") or []:
        thuong[r.get("rewardType")] = thuong.get(r.get("rewardType"), 0) + 1
    phien_ban = {}
    for g in gd:
        phien_ban[str(g.get("version"))] = phien_ban.get(str(g.get("version")), 0) + 1
    khoa_gd = sorted(gd[0].keys()) if gd else []
    khoa_meta = sorted((gd[0].get("meta") or {}).keys()) if gd else []
    return {"slot": slot, "parentSlot": k.get("parentSlot"), "blockHeight": k.get("blockHeight"),
            "blockTime": k.get("blockTime"), "khoa_cap_cao": sorted(k.keys()), "so_giao_dich": len(gd),
            "so_giao_dich_goi_vote": so_vote, "giao_dich_theo_phien_ban": phien_ban,
            "phan_thuong_theo_loai": thuong, "khoa_giao_dich": khoa_gd,
            "khoa_meta": khoa_meta, "kich_thuoc_json_byte": len(json.dumps(k))}


def lay():
    d = {"nguon": URL, "bat_dau": gio()}
    ei = rpc("getEpochInfo")
    d["epoch_info"] = ei
    d["phien_ban_rpc"] = rpc("getVersion")
    time.sleep(1.0)
    d["commitment"] = do_commitment()
    time.sleep(1.0)
    bp = rpc("getBlockProduction")
    theo_nut = bp["value"]["byIdentity"]
    d["san_xuat_khoi"] = {
        "context_slot": bp["context"]["slot"], "range": bp["value"]["range"], "so_lanh_dao": len(theo_nut),
        "slot_lanh_dao": sum(v[0] for v in theo_nut.values()), "khoi": sum(v[1] for v in theo_nut.values()),
        "so_lanh_dao_khong_co_khoi": sum(1 for v in theo_nut.values() if v[1] == 0),
        "so_lanh_dao_du_khoi": sum(1 for v in theo_nut.values() if v[0] == v[1]),
        "thieu_nhieu_nhat": sorted(((v[0] - v[1], v[0]) for v in theo_nut.values()), reverse=True)[:5]}
    time.sleep(1.0)
    chot = rpc("getSlot", [{"commitment": "finalized"}])
    ds = rpc("getBlocks", [chot - 40, chot, {"commitment": "finalized"}])
    d["khoang_getBlocks"] = {"tu": chot - 40, "den": chot, "so_slot": 41, "so_khoi": len(ds),
                             "slot_khong_co_khoi": sorted(set(range(chot - 40, chot + 1)) - set(ds))}
    d["khoi"] = []
    for slot in ds[-SO_KHOI:]:
        time.sleep(1.5)
        d["khoi"].append(tom_tat_khoi(slot))
    time.sleep(1.5)
    d["mau_hieu_nang"] = rpc("getRecentPerformanceSamples", [SO_MAU])
    d["ket_thuc"] = gio()
    return d


def trung_vi(day):
    day = sorted(day)
    return day[len(day) // 2]


def in_tom_tat(d):
    ei = d["epoch_info"]
    print("# SO DO tu RPC cong khai cua mang chinh (chi doc), khong phai mo phong. Mot diem do, mot thoi diem.")
    print(f"# nguon: {d['nguon']}; slot {ei['absoluteSlot']}; epoch {ei['epoch']} (slot thu {cham(ei['slotIndex'])} trong "
          f"{cham(ei['slotsInEpoch'])}); lay tu {d['bat_dau']} den {d['ket_thuc']}")
    print(f"# phien ban nut RPC: {d['phien_ban_rpc'].get('solana-core')}; quy tac commitment: "
          f"agave:core/src/commitment_service.rs:184-205; dieu kien lam goc: agave:votor/src/event_handler.rs:993-996")

    c = d["commitment"]
    mau = c["mau"]
    print(f"\n## 1. getSlot o ba muc commitment: {len(mau)} lan do, cach nhau {NGHI_GIAY:.0f} giay, cach goi: "
          + ("ba loi goi trong mot yeu cau gop" if c["cach_goi"] == "gop" else "ba loi goi lan luot"))
    print("lan  gio (UTC)   processed    confirmed    finalized   proc-conf  proc-final  conf-final  goi (ms)")
    for m in mau:
        print(f"{m['lan']:3}  {m['gio'][11:19]}  {m['processed']:>10}  {m['confirmed']:>10}  {m['finalized']:>10}  "
              f"{m['processed'] - m['confirmed']:>9}  {m['processed'] - m['finalized']:>10}  "
              f"{m['confirmed'] - m['finalized']:>10}  {m['thoi_gian_goi_ms']:>8}")
    for ten, f in (("processed - confirmed", lambda m: m["processed"] - m["confirmed"]),
                   ("processed - finalized", lambda m: m["processed"] - m["finalized"]),
                   ("confirmed - finalized", lambda m: m["confirmed"] - m["finalized"])):
        v = [f(m) for m in mau]
        print(f"{ten}: nho nhat {min(v)}, trung vi {trung_vi(v)}, lon nhat {max(v)} slot "
              f"(x 200 ms = {min(v) * 0.2:.1f} / {trung_vi(v) * 0.2:.1f} / {max(v) * 0.2:.1f} giay)")
    tien = mau[-1]["finalized"] - mau[0]["finalized"]
    print(f"finalized tien {tien} slot giua lan do dau va cuoi ({(len(mau) - 1)} khoang do)")

    s = d["san_xuat_khoi"]
    r = s["range"]
    so_slot = r["lastSlot"] - r["firstSlot"] + 1
    print(f"\n## 2. getBlockProduction cua epoch hien tai (slot {cham(r['firstSlot'])} den {cham(r['lastSlot'])}: "
          f"{cham(so_slot)} slot; context slot {cham(s['context_slot'])})")
    print(f"so danh tinh co slot lanh dao: {cham(s['so_lanh_dao'])}; slot lanh dao: {cham(s['slot_lanh_dao'])}; "
          f"khoi da san xuat: {cham(s['khoi'])}")
    bo = s["slot_lanh_dao"] - s["khoi"]
    print(f"slot khong co khoi: {cham(bo)} = {100 * bo / s['slot_lanh_dao']:.3f}% so slot lanh dao")
    print(f"lanh dao san xuat du moi slot: {s['so_lanh_dao_du_khoi']}; lanh dao khong co khoi nao: "
          f"{s['so_lanh_dao_khong_co_khoi']}; nam truong hop thieu nhieu nhat (so slot thieu, so slot duoc giao): "
          f"{[tuple(x) for x in s['thieu_nhieu_nhat']]}")

    g = d["khoang_getBlocks"]
    print(f"\n## 3. getBlocks {cham(g['tu'])}..{cham(g['den'])} (finalized): {g['so_khoi']} khoi tren {g['so_slot']} slot; "
          f"slot khong co khoi: {g['slot_khong_co_khoi'] or 'khong co'}")
    for k in d["khoi"]:
        if "loi" in k:
            print(f"getBlock({k['slot']}): LOI {k['loi']}")
            continue
        print(f"getBlock({k['slot']}): parentSlot {k['parentSlot']}, blockHeight {cham(k['blockHeight'])}, "
              f"{cham(k['so_giao_dich'])} giao dich, trong do goi chuong trinh Vote: {k['so_giao_dich_goi_vote']}; "
              f"theo phien ban giao dich: {k.get('giao_dich_theo_phien_ban')}; phan thuong theo loai: "
              f"{k['phan_thuong_theo_loai'] or 'khong co'}; JSON {cham(k['kich_thuoc_json_byte'])} byte")
    kc = [k for k in d["khoi"] if "loi" not in k]
    if kc:
        print(f"cac khoa cap cao RPC tra ve: {kc[0]['khoa_cap_cao']}")
        print(f"cac khoa cua mot giao dich: {kc[0]['khoa_giao_dich']}; khoa cua meta: {kc[0]['khoa_meta']}")
        co = [x for x in kc[0]["khoa_cap_cao"] if any(t in x.lower() for t in ("footer", "cert", "final", "marker", "bank"))]
        print("truong lien quan chan khoi / chung chi trong ket qua getBlock: " + (str(co) if co else
              "KHONG CO (getBlock khong tra chan khoi, block_final_cert hay chung chi thuong)"))

    mau = d["mau_hieu_nang"]
    if mau:
        tg = sum(m["samplePeriodSecs"] for m in mau)
        so_slot = sum(m["numSlots"] for m in mau)
        gd = sum(m["numTransactions"] for m in mau)
        kp = sum(m.get("numNonVoteTransactions") or 0 for m in mau)
        print(f"\n## 4. getRecentPerformanceSamples({SO_MAU}): {len(mau)} mau, {tg} giay, {cham(so_slot)} slot -> "
              f"{tg / so_slot * 1000:.1f} ms moi slot")
        print(f"numTransactions = {cham(gd)}; numNonVoteTransactions = {cham(kp)}; hieu (giao dich phieu) = {cham(gd - kp)}")


if __name__ == "__main__":
    if "--doc-lai" in sys.argv:
        du_lieu = json.load(open(TEP))
    else:
        du_lieu = lay()
        json.dump(du_lieu, open(TEP, "w"), indent=1)
    in_tom_tat(du_lieu)
