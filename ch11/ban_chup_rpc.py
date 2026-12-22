"""Bản chụp và trạng thái tài khoản của mạng chính qua RPC công khai (chỉ đọc). Đây là SỐ ĐO tại một điểm RPC và một
thời điểm, không phải mô phỏng; chạy lại sẽ cho slot khác.

Lấy:
  1. getHighestSnapshotSlot: slot của bản chụp đầy đủ và bản tăng dần mới nhất mà nút RPC đang giữ; getBlock ở hai slot
     đó (không lấy giao dịch) để có chiều cao khối, đối chiếu quy tắc "chiều cao khối chia hết cho chu kỳ"
     (agave:runtime/src/snapshot_controller.rs:92-104) với chu kỳ mặc định 200.000 và 200
     (agave:snapshots/src/snapshot_config.rs:9-12). Nút RPC có thể đặt chu kỳ khác mặc định.
  2. getRecentPerformanceSamples: số slot mỗi phút, để quy khoảng cách slot ra thời gian.
  3. Các phương thức cho biết quy mô trạng thái: getSupply (tổng số lamport = capitalization), getProgramAccounts trên
     chương trình Feature (nhỏ) với dataSlice rỗng, getMinimumBalanceForRentExemption; và ghi lại phương thức nào điểm
     RPC công khai từ chối (getLargestAccounts, getProgramAccounts trên chương trình Token).
  4. Tính h(t) cho vài tài khoản thật đọc bằng getMultipleAccounts (cùng một slot) theo đúng công thức của
     bam_tai_khoan.py. Giá trị này KHÔNG đối chiếu được với mạng: không phương thức RPC nào trả LtHash của bank hay
     checksum; chỉ tên tệp bản chụp mang checksum, và RPC không trả tên tệp.
Cách dùng:
  python3 ban_chup_rpc.py            gọi RPC (khoảng 14 lời gọi, có nghỉ), ghi ket-qua/ban_chup_rpc.json, in bản tóm tắt
  python3 ban_chup_rpc.py --doc-lai  không gọi mạng, đọc tệp JSON đã lưu và in lại
Đổi điểm RPC bằng biến môi trường SOLANA_RPC."""
import base64
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402
import base58  # noqa: E402
import hang_so as H  # noqa: E402
import lthash as L  # noqa: E402
import bam_tai_khoan as B  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "ban_chup_rpc.json")
NGHI = 2.0
FEATURE = "Feature111111111111111111111111111111111111"
TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
# tài khoản thật để tính h(t): cổng accounts_lt_hash (9 byte), chương trình Feature, mint USDC (82 byte)
TAI_KHOAN = ["LTHasHQX6661DaDD4S6A2TFi6QBuiwXKv66fB1obfHq", FEATURE, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"]


def gio():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")


def goi(phuong_thuc, tham_so=None, thu_lai=3):
    """Trả ('ok', kết quả) hoặc ('loi', thông báo). Không dừng chương trình: việc bị từ chối cũng là số liệu."""
    try:
        kq = rpc(phuong_thuc, tham_so, thu_lai=thu_lai)
        time.sleep(NGHI)
        return ["ok", kq]
    except Exception as e:  # noqa: BLE001
        time.sleep(NGHI)
        return ["loi", str(e)[:200]]


def thu_thap():
    D = {"rpc": URL, "gio_bat_dau": gio()}
    D["phien_ban"] = goi("getVersion")
    D["epoch_info"] = goi("getEpochInfo", [{"commitment": "finalized"}])
    D["ban_chup"] = goi("getHighestSnapshotSlot")
    khong_gd = {"transactionDetails": "none", "rewards": False, "maxSupportedTransactionVersion": 0}
    if D["ban_chup"][0] == "ok":
        D["khoi_day_du"] = goi("getBlock", [D["ban_chup"][1]["full"], khong_gd])
        if D["ban_chup"][1].get("incremental"):
            D["khoi_tang_dan"] = goi("getBlock", [D["ban_chup"][1]["incremental"], khong_gd])
    D["hieu_nang"] = goi("getRecentPerformanceSamples", [5])
    D["cung"] = goi("getSupply", [{"excludeNonCirculatingAccountsList": True, "commitment": "finalized"}])
    D["thue_0"] = goi("getMinimumBalanceForRentExemption", [0])
    D["thue_165"] = goi("getMinimumBalanceForRentExemption", [165])
    gpa = goi("getProgramAccounts", [FEATURE, {"dataSlice": {"offset": 0, "length": 0}, "encoding": "base64"}])
    if gpa[0] == "ok":      # chỉ giữ số liệu gọn: số tài khoản, tổng lamport, phân bố kích thước
        tk = gpa[1]
        kich = {}
        for x in tk:
            kich[str(x["account"]["space"])] = kich.get(str(x["account"]["space"]), 0) + 1
        gpa = ["ok", {"so_tai_khoan": len(tk), "tong_lamport": sum(x["account"]["lamports"] for x in tk), "theo_kich_thuoc": kich}]
    D["gpa_feature"] = gpa
    D["gpa_token"] = goi("getProgramAccounts", [TOKEN, {"dataSlice": {"offset": 0, "length": 0}, "encoding": "base64"}], thu_lai=2)
    D["lon_nhat"] = goi("getLargestAccounts", [{"commitment": "finalized"}], thu_lai=2)
    D["tai_khoan"] = goi("getMultipleAccounts", [TAI_KHOAN, {"encoding": "base64", "commitment": "finalized"}])
    D["gio_ket_thuc"] = gio()
    json.dump(D, open(TEP, "w", encoding="utf8"), indent=1)
    return D


def in_ra(D):
    ei = D["epoch_info"][1] if D["epoch_info"][0] == "ok" else {}
    print("# SO DO tu RPC cong khai cua mang chinh (chi doc), khong phai mo phong. Mot diem RPC, mot thoi diem.")
    print(f"# nguon: {D['rpc']}; slot {ei.get('absoluteSlot')}; epoch {ei.get('epoch')}; lay tu {D['gio_bat_dau']} den {D['gio_ket_thuc']}")
    print(f"# phien ban nut RPC: {D['phien_ban'][1].get('solana-core') if D['phien_ban'][0] == 'ok' else '?'}; quy tac: "
          f"agave:runtime/src/snapshot_controller.rs:92-104; {H.nguon('DEFAULT_FULL_SNAPSHOT_ARCHIVE_INTERVAL_SLOTS')}; "
          f"{H.nguon('DEFAULT_INCREMENTAL_SNAPSHOT_ARCHIVE_INTERVAL_SLOTS')}")

    print("\n## 1. getHighestSnapshotSlot")
    if D["ban_chup"][0] != "ok":
        print("   bi tu choi:", D["ban_chup"][1])
    else:
        bc = D["ban_chup"][1]
        slot_ht = ei.get("absoluteSlot", 0)
        mau = D["hieu_nang"][1] if D["hieu_nang"][0] == "ok" else []
        ms = sum(m["samplePeriodSecs"] for m in mau) * 1000 / sum(m["numSlots"] for m in mau) if mau else None
        if ms:
            print(f"   getRecentPerformanceSamples ({len(mau)} mau): {sum(m['numSlots'] for m in mau)} slot trong "
                  f"{sum(m['samplePeriodSecs'] for m in mau)} s = {ms:.1f} ms moi slot")
        for ten, khoa, khoi, chu_ky in (("day du", "full", "khoi_day_du", H.CHU_KY_DAY_DU), ("tang dan", "incremental", "khoi_tang_dan", H.CHU_KY_TANG_DAN)):
            if not bc.get(khoa):
                print(f"   ban {ten}: nut khong co")
                continue
            s = bc[khoa]
            print(f"   ban {ten}: slot {cham(s)} (cach slot hien tai {cham(slot_ht - s)} slot"
                  + (f" ~ {(slot_ht - s) * ms / 1000 / 60:.1f} phut" if ms else "") + ")")
            if khoi in D and D[khoi][0] == "ok":
                bh = D[khoi][1]["blockHeight"]
                t = datetime.datetime.fromtimestamp(D[khoi][1]["blockTime"], datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
                print(f"      chieu cao khoi {cham(bh)}; gio khoi {t}; chieu cao mod {cham(chu_ky)} = {cham(bh % chu_ky)}"
                      + (" -> dung chu ky mac dinh" if bh % chu_ky == 0 else " -> KHONG chia het cho chu ky mac dinh"))
                if bh % chu_ky:
                    for k in (100, 50, 25, 10):
                        if bh % k == 0:
                            print(f"      chieu cao chia het cho {k}: nut RPC nay dat chu ky ban tang dan khac mac dinh (uoc cua chieu cao; "
                                  f"khong suy ra duoc gia tri chinh xac tu mot mau)")
                            break
                print(f"      slot - chieu cao = {cham(s - bh)} slot khong co khoi tu genesis; chu ky tinh theo chieu cao nen khong roi vao slot tron")
            elif khoi in D:
                print("      getBlock bi tu choi:", D[khoi][1])
        if bc.get("incremental"):
            print(f"   khoang cach ban tang dan - ban day du = {cham(bc['incremental'] - bc['full'])} slot"
                  + (f" ~ {(bc['incremental'] - bc['full']) * ms / 1000 / 3600:.2f} gio" if ms else ""))
        if ms:
            print(f"   quy doi chu ky mac dinh theo toc do do duoc: {cham(H.CHU_KY_DAY_DU)} khoi ~ {H.CHU_KY_DAY_DU * ms / 1000 / 3600:.1f} gio; "
                  f"{H.CHU_KY_TANG_DAN} khoi ~ {H.CHU_KY_TANG_DAN * ms / 1000:.0f} s (ca slot khong co khoi nen thoi gian that dai hon 200 ms x so khoi)")
        print("   RPC khong tra ten tep ban chup, bam ban chup hay kich thuoc tep.")

    print("\n## 2. Quy mo trang thai qua cac phuong thuc cong khai")
    if D["cung"][0] == "ok":
        v = D["cung"][1]["value"]
        print(f"   getSupply (slot {cham(D['cung'][1]['context']['slot'])}): total = {cham(v['total'])} lamport = {v['total'] / 1e9:,.0f} SOL "
              f"(bang capitalization ma buoc nap ban chup so lai; < 2^64 = {cham(2**64)}: {v['total'] < 2**64})".replace(",", "."))
    else:
        print("   getSupply bi tu choi:", D["cung"][1])
    for khoa, n in (("thue_0", 0), ("thue_165", 165)):
        if D[khoa][0] == "ok":
            print(f"   getMinimumBalanceForRentExemption({n}) = {cham(D[khoa][1])} lamport = {D[khoa][1] // (128 + n)} lamport x (128 + {n}) byte")
    if D["gpa_feature"][0] == "ok":
        g = D["gpa_feature"][1]
        print(f"   getProgramAccounts(chuong trinh Feature, dataSlice rong): {g['so_tai_khoan']} tai khoan, tong {cham(g['tong_lamport'])} lamport, "
              f"so tai khoan theo kich thuoc du lieu {g['theo_kich_thuoc']}")
        for kt, so in sorted(g["theo_kich_thuoc"].items(), key=lambda x: int(x[0])):
            print(f"      {so} tai khoan {kt} byte: moi ban ghi AppendVec {H.kich_thuoc_luu(int(kt))} byte, tong {cham(so * H.kich_thuoc_luu(int(kt)))} byte")
    else:
        print("   getProgramAccounts(Feature) bi tu choi:", D["gpa_feature"][1])

    print("\n## 3. Phuong thuc ma diem RPC cong khai tu choi (tai thoi diem do)")
    for ten, khoa in (("getProgramAccounts(chuong trinh Token, dataSlice rong)", "gpa_token"), ("getLargestAccounts", "lon_nhat")):
        if D[khoa][0] == "ok":
            print(f"   {ten}: tra loi duoc")
        else:
            print(f"   {ten}: {D[khoa][1]}")
    print("   khong co phuong thuc RPC nao tra so tai khoan cua toan mang, dung luong AccountsDb, LtHash cua bank hay checksum.")

    print("\n## 4. h(t) cua vai tai khoan that (tinh lai tu du lieu RPC; KHONG doi chieu duoc voi mang)")
    if D["tai_khoan"][0] == "ok":
        print(f"   getMultipleAccounts o slot {cham(D['tai_khoan'][1]['context']['slot'])}")
        for dia_chi, a in zip(TAI_KHOAN, D["tai_khoan"][1]["value"]):
            if a is None:
                print(f"   {dia_chi}: khong ton tai")
                continue
            t = {"lamports": a["lamports"], "data": base64.b64decode(a["data"][0]), "owner": base58.b58decode(a["owner"]),
                 "executable": a["executable"]}
            dv = B.dau_vao(base58.b58decode(dia_chi), t)
            h = L.lthash(dv)
            print(f"   {dia_chi}: {cham(a['lamports'])} lamport, {len(t['data'])} byte, executable {a['executable']}, owner {a['owner'][:8]}..")
            print(f"      dau vao bam {len(dv)} byte; h: 4 phan tu dau = {L.hex4(h[:4])}; ban ghi AppendVec {H.kich_thuoc_luu(len(t['data']))} byte")
    else:
        print("   getMultipleAccounts bi tu choi:", D["tai_khoan"][1])


if __name__ == "__main__":
    if "--doc-lai" in sys.argv:
        in_ra(json.load(open(TEP, encoding="utf8")))
    else:
        in_ra(thu_thap())
