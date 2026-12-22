"""Giao dịch lỗi trong khối thật của mạng chính: tỉ lệ, phí đã trả, phân bố mã lỗi, CU đã dùng.

Việc làm (chỉ đọc, qua RPC công khai):
  1. chọn SO_SLOT slot liên tiếp đã chốt (finalized), bắt đầu ở slot chia hết cho 4;
  2. getBlocks cho biết slot nào có khối;
  3. getBlock (encoding json, transactionDetails full, maxSupportedTransactionVersion 1, rewards false) cho
     từng khối; với mỗi giao dịch đọc meta.err, meta.fee, meta.computeUnitsConsumed, meta.logMessages;
  4. gom: số giao dịch, số có err, tổng phí các giao dịch lỗi đã trả, phân bố mã lỗi, trung vị CU.

Mọi giao dịch có mặt trong khối đều đã trả phí: giao dịch bị loại (kết quả Err của SVM) không vào khối.
Một giao dịch có err trong khối thuộc một trong hai kết cục của chương 5:
  - thực thi lỗi (ProcessedTransaction::Executed với status = Err): err thường là InstructionError;
  - chỉ-thu-phí (ProcessedTransaction::FeesOnly): lỗi nạp tài khoản. executed_units của kết cục này bằng 0
    (agave:svm/src/transaction_processing_result.rs:111) và không có nhật ký (agave:runtime/src/bank.rs:4754).
RPC không ghi kết cục, nên chương trình chỉ nêu ỨNG VIÊN chỉ-thu-phí: giao dịch có err và
computeUnitsConsumed = 0. Trong đó, ba lỗi do load_transaction_accounts trả (ProgramAccountNotFound,
InvalidProgramForExecution, MaxLoadedAccountsDataSizeExceeded; agave:svm/src/account_loader.rs:506-529,
638-652) chắc chắn là chỉ-thu-phí; InstructionError với 0 CU là giao dịch đã thực thi nhưng lệnh đầu thất bại
trước khi tiêu CU (ví dụ precompile, hoặc lỗi ở bước đẩy khung).

Chọn lại đúng khoảng slot: SLOT_DAU=<slot đầu> python3 giao_dich_loi.py (điểm RPC công khai chỉ giữ khối cũ
trong một thời gian). Đổi số slot: SO_SLOT=<n>. Đổi điểm RPC: SOLANA_RPC. Đổi tên tệp JSON: TEN_TEP=<tên>
(mặc định giao_dich_loi), dùng khi chạy thêm một khoảng dài hơn mà không ghi đè kết quả chính.

Chạy: python3 giao_dich_loi.py > ket-qua/giao_dich_loi.txt   (ghi thêm ket-qua/giao_dich_loi.json)"""
import collections
import datetime
import json
import os
import statistics
import sys
import time

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "chung"))
from rpc import cham, dau_trang, rpc  # noqa: E402

SO_SLOT = int(os.environ.get("SO_SLOT", "20"))
NGHI = 1.5                                  # giây nghỉ giữa hai lần gọi getBlock
LOI_NAP = {"ProgramAccountNotFound", "InvalidProgramForExecution", "MaxLoadedAccountsDataSizeExceeded"}
VOTE = "Vote111111111111111111111111111111111111111"


def ten_loi(err):
    """Trả (loại cấp giao dịch, chuỗi chi tiết). InstructionError tách theo loại lỗi lệnh; Custom kèm mã."""
    if isinstance(err, str):
        return err, err
    (loai, gia_tri), = err.items()
    if loai != "InstructionError":
        return loai, f"{loai}({json.dumps(gia_tri)})"
    _chi_so, loi_lenh = gia_tri
    if isinstance(loi_lenh, str):
        return loai, f"InstructionError/{loi_lenh}"
    (ten, ma), = loi_lenh.items()
    if ten == "Custom":
        return loai, f"InstructionError/Custom({ma} = 0x{ma:x})"
    return loai, f"InstructionError/{ten}({json.dumps(ma)})"


def phan_tram(tu, mau):
    return (f"{100 * tu / mau:.1f}".replace(".", ",") + "%") if mau else "-"


def trung_vi(day):
    return cham(int(statistics.median(day))) if day else "-"


def la_bo_phieu(gd):
    msg = gd["transaction"]["message"]
    khoa = msg["accountKeys"]
    return any(khoa[lenh["programIdIndex"]] == VOTE for lenh in msg["instructions"]
               if lenh["programIdIndex"] < len(khoa))


if __name__ == "__main__":
    dau, ei = dau_trang()
    print(dau)
    if os.environ.get("SLOT_DAU"):
        slot_dau = int(os.environ["SLOT_DAU"])
    else:
        chot = rpc("getSlot", [{"commitment": "finalized"}])
        slot_dau = (chot - SO_SLOT - 8) // 4 * 4
    assert slot_dau % 4 == 0, "SLOT_DAU phai chia het cho 4"
    slot_cuoi = slot_dau + SO_SLOT - 1
    co_khoi = rpc("getBlocks", [slot_dau, slot_cuoi, {"commitment": "finalized"}])
    print(f"khoang slot {slot_dau}..{slot_cuoi} ({SO_SLOT} slot, bat dau o slot chia het cho 4); "
          f"{len(co_khoi)} slot co khoi, {SO_SLOT - len(co_khoi)} slot bi bo qua")

    tung_slot = []
    dem_loi = collections.Counter()          # chi tiết lỗi -> số giao dịch
    dem_loai = collections.Counter()         # loại cấp giao dịch -> số giao dịch
    phi_theo_loi = collections.Counter()
    cu_loi, cu_ok = [], []
    ung_vien = []                            # giao dịch có err và computeUnitsConsumed = 0
    khong_cu = 0
    gio_dau = gio_cuoi = None
    for slot in co_khoi:
        time.sleep(NGHI)
        khoi = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": False,
                                       "maxSupportedTransactionVersion": 1, "commitment": "finalized"}])
        gio = khoi.get("blockTime")
        gio_dau = gio_dau or gio
        gio_cuoi = gio or gio_cuoi
        dong = {"slot": slot, "blockTime": gio, "so_gd": 0, "so_loi": 0, "so_phieu": 0, "phi": 0, "phi_loi": 0,
                "cu": 0, "cu_loi": 0, "ung_vien": 0}
        for gd in khoi["transactions"]:
            meta = gd["meta"]
            cu = meta.get("computeUnitsConsumed")
            if cu is None:
                khong_cu += 1
                cu = 0
            dong["so_gd"] += 1
            dong["phi"] += meta["fee"]
            dong["cu"] += cu
            dong["so_phieu"] += la_bo_phieu(gd)
            if meta["err"] is None:
                cu_ok.append(cu)
                continue
            loai, chi_tiet = ten_loi(meta["err"])
            dong["so_loi"] += 1
            dong["phi_loi"] += meta["fee"]
            dong["cu_loi"] += cu
            dem_loi[chi_tiet] += 1
            dem_loai[loai] += 1
            phi_theo_loi[chi_tiet] += meta["fee"]
            cu_loi.append(cu)
            if cu == 0:
                dong["ung_vien"] += 1
                ung_vien.append({"slot": slot, "chu_ky": gd["transaction"]["signatures"][0], "loi": chi_tiet,
                                 "loai": loai, "phi": meta["fee"], "so_dong_nhat_ky": len(meta.get("logMessages") or []),
                                 "so_lenh": len(gd["transaction"]["message"]["instructions"])})
        tung_slot.append(dong)

    def utc(t):
        return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC") if t else "?"
    print(f"blockTime cua khoi dau va khoi cuoi: {utc(gio_dau)} .. {utc(gio_cuoi)}; epoch luc lay {ei['epoch']}")

    print("\n== 1. Tung slot")
    print(f"{'slot':>10} {'gd':>5} {'phieu':>5} {'loi':>5} {'% loi':>6} {'phi (lamport)':>14} {'phi gd loi':>12} "
          f"{'CU da dung':>12} {'CU gd loi':>11} {'0 CU':>5}")
    for d in tung_slot:
        print(f"{d['slot']:>10} {d['so_gd']:>5} {d['so_phieu']:>5} {d['so_loi']:>5} {phan_tram(d['so_loi'], d['so_gd']):>6} "
              f"{cham(d['phi']):>14} {cham(d['phi_loi']):>12} {cham(d['cu']):>12} {cham(d['cu_loi']):>11} {d['ung_vien']:>5}")

    tong_gd = sum(d["so_gd"] for d in tung_slot)
    tong_loi = sum(d["so_loi"] for d in tung_slot)
    tong_phieu = sum(d["so_phieu"] for d in tung_slot)
    tong_phi = sum(d["phi"] for d in tung_slot)
    tong_phi_loi = sum(d["phi_loi"] for d in tung_slot)
    tong_cu = sum(d["cu"] for d in tung_slot)
    tong_cu_loi = sum(d["cu_loi"] for d in tung_slot)
    print("\n== 2. Tong hop")
    print(f"so khoi: {len(tung_slot)}; so giao dich: {cham(tong_gd)} (trong do {cham(tong_phieu)} giao dich co lenh cua Vote Program)")
    print(f"giao dich co err: {cham(tong_loi)} = {phan_tram(tong_loi, tong_gd)} so giao dich")
    print(f"tong phi cua moi giao dich: {cham(tong_phi)} lamport; cua giao dich co err: {cham(tong_phi_loi)} lamport "
          f"= {phan_tram(tong_phi_loi, tong_phi)} tong phi ({str(round(tong_phi_loi / 1e9, 6)).replace('.', ',')} SOL)")
    if tong_loi:
        print(f"phi trung binh mot giao dich co err: {cham(tong_phi_loi // tong_loi)} lamport; "
              f"mot giao dich thanh cong: {cham((tong_phi - tong_phi_loi) // max(1, tong_gd - tong_loi))} lamport")
    print(f"CU da dung: tong {cham(tong_cu)}; cua giao dich co err {cham(tong_cu_loi)} = {phan_tram(tong_cu_loi, tong_cu)}")
    print(f"trung vi CU da dung: giao dich co err {trung_vi(cu_loi)}; giao dich thanh cong {trung_vi(cu_ok)}")
    if khong_cu:
        print(f"luu y: {khong_cu} giao dich khong co truong computeUnitsConsumed (tinh la 0)")

    print("\n== 3. Phan bo loi cap giao dich")
    for loai, n in dem_loai.most_common():
        print(f"{loai:40} {n:>6}  {phan_tram(n, tong_loi):>6}")
    print("\n== 4. Muoi ma loi nhieu nhat (InstructionError tach theo loai; Custom tach theo ma)")
    print(f"{'ma loi':60} {'so gd':>6} {'% gd loi':>8} {'phi (lamport)':>14}")
    for chi_tiet, n in dem_loi.most_common(10):
        print(f"{chi_tiet:60} {n:>6} {phan_tram(n, tong_loi):>8} {cham(phi_theo_loi[chi_tiet]):>14}")
    print(f"(tong so ma loi khac nhau: {len(dem_loi)})")

    print("\n== 5. Giao dich co err va computeUnitsConsumed = 0 (ung vien ket cuc chi-thu-phi)")
    chac = [u for u in ung_vien if u["loai"] in LOI_NAP]
    print(f"so giao dich: {len(ung_vien)} = {phan_tram(len(ung_vien), tong_loi)} so giao dich co err; "
          f"phi da tra: {cham(sum(u['phi'] for u in ung_vien))} lamport")
    print(f"trong do loi nap tai khoan (chac chan chi-thu-phi): {len(chac)}; phi da tra: {cham(sum(u['phi'] for u in chac))} lamport")
    nhom = collections.Counter((u["loi"], u["so_dong_nhat_ky"] == 0) for u in ung_vien)
    print(f"{'ma loi':60} {'nhat ky':>10} {'so gd':>6}")
    for (loi, rong), n in nhom.most_common():
        print(f"{loi:60} {'rong' if rong else 'co':>10} {n:>6}")
    for u in ung_vien[:5]:
        print(f"  vi du: slot {u['slot']} chu ky {u['chu_ky']} loi {u['loi']} phi {cham(u['phi'])} so lenh {u['so_lenh']}")

    with open(os.path.join(DAY, "ket-qua", os.environ.get("TEN_TEP", "giao_dich_loi") + ".json"), "w", encoding="utf8") as f:
        json.dump({"nguon": dau, "slot_dau": slot_dau, "slot_cuoi": slot_cuoi, "slot_co_khoi": co_khoi,
                   "blockTime_dau": gio_dau, "blockTime_cuoi": gio_cuoi, "tung_slot": tung_slot,
                   "tong": {"so_gd": tong_gd, "so_loi": tong_loi, "so_phieu": tong_phieu, "phi": tong_phi,
                            "phi_loi": tong_phi_loi, "cu": tong_cu, "cu_loi": tong_cu_loi,
                            "trung_vi_cu_loi": statistics.median(cu_loi) if cu_loi else None,
                            "trung_vi_cu_thanh_cong": statistics.median(cu_ok) if cu_ok else None},
                   "loi_cap_giao_dich": dict(dem_loai.most_common()),
                   "ma_loi": [{"ma": k, "so_gd": v, "phi": phi_theo_loi[k]} for k, v in dem_loi.most_common()],
                   "ung_vien_chi_thu_phi": ung_vien}, f, ensure_ascii=False, indent=1)
