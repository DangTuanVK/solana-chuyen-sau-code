"""Khối thật của mạng chính: mức dùng so với giới hạn khối và giới hạn mỗi tài khoản ghi, và cửa sổ lãnh đạo.

Việc làm (chỉ đọc, qua RPC công khai):
  1. chọn SO_SLOT slot liên tiếp đã chốt, bắt đầu ở slot chia hết cho 4 (đầu một cửa sổ lãnh đạo);
  2. getBlocks cho biết slot nào có khối; slot vắng mặt là slot bị bỏ qua;
  3. getSlotLeaders cho lãnh đạo của từng slot trong khoảng (kể cả slot bị bỏ qua);
  4. getBlock (encoding json, transactionDetails full, maxSupportedTransactionVersion 1) cho từng khối; với
     mỗi giao dịch đọc meta.computeUnitsConsumed (CU đã dùng) và meta.costUnits (chi phí theo mô hình chi
     phí sau khi sửa về số thật, tức con số CostTracker cộng vào khối);
  5. tự tính lại chi phí theo công thức của chi_phi_uu_tien.py (trừ phần nạp, RPC không trả kích thước nạp)
     và kiểm (costUnits - phần còn lại) là bội không âm của 8 CU: số trang nạp suy ra;
  6. cộng costUnits và computeUnitsConsumed theo từng tài khoản được khai báo ghi, so với giới hạn mỗi tài khoản;
  7. tóm tắt getRecentPrioritizationFees của toàn mạng và của tài khoản ghi dùng nhiều nhất.

HAI CON SỐ KHÁC NHAU: computeUnitsConsumed chỉ là CU thực thi; costUnits còn gồm chữ ký, khóa ghi, byte dữ
liệu lệnh và trang nạp. Giới hạn 50.000.000 và 20.000.000 áp cho costUnits.

Tài khoản ghi của một giao dịch ở đây = khóa tĩnh ghi theo header cộng meta.loadedAddresses.writable, bỏ khóa
được gọi làm chương trình khi giao dịch không có BPFLoaderUpgradeab1e (quy tắc hạ quyền của is_writable,
solana-message-6.0.0/src/lib.rs:170-177 và chương 3) và bỏ địa chỉ builtin, sysvar. Danh sách khóa dành
riêng đầy đủ của Agave không được chép lại: đây là xấp xỉ, chỉ ảnh hưởng tới các tài khoản không ai ghi được.

Chọn lại đúng khoảng slot: SLOT_DAU=<slot đầu> python3 khoi_that.py (điểm RPC công khai chỉ giữ khối cũ
trong một thời gian). Đổi số slot: SO_SLOT=<n>. Đổi điểm RPC: SOLANA_RPC.

Chạy: python3 khoi_that.py > ket-qua/khoi_that.txt   (ghi thêm ket-qua/khoi_that.json, ket-qua/khoi_that.csv)"""
import collections
import datetime
import json
import os
import statistics
import sys
import time

import base58

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "chung"))
from rpc import cham, dau_trang, rpc  # noqa: E402

import hang_so as hs  # noqa: E402

SO_SLOT = int(os.environ.get("SO_SLOT", "20"))
NGHI = 1.5                                  # giây nghỉ giữa hai lần gọi getBlock
PRECOMPILE = {"Ed25519SigVerify111111111111111111111111111": hs.CP_ED25519,
              "KeccakSecp256k11111111111111111111111111111": hs.CP_SECP256K1,
              "Secp256r1SigVerify1111111111111111111111111": hs.CP_SECP256R1}
LOADER_V3 = "BPFLoaderUpgradeab1e11111111111111111111111"


def khong_ghi_duoc(dia_chi):
    """Địa chỉ builtin và sysvar: bị hạ xuống chỉ đọc dù giao dịch khai báo ghi (xấp xỉ theo dạng địa chỉ)."""
    return dia_chi.endswith("1111111111111111111111") or dia_chi.startswith("Sysvar")


def phan_tich(gd):
    """Trả dict các số đo của một giao dịch trong kết quả getBlock."""
    meta, msg = gd["meta"], gd["transaction"]["message"]
    h = msg["header"]
    khoa = msg["accountKeys"]
    nap = meta.get("loadedAddresses") or {"writable": [], "readonly": []}
    so_ghi_tinh = len(khoa) - h["numReadonlySignedAccounts"] - h["numReadonlyUnsignedAccounts"]
    so_ky = h["numRequiredSignatures"]
    # khóa tĩnh ghi: các khóa ký không thuộc phần chỉ đọc, sau đó các khóa không ký không thuộc phần chỉ đọc
    ghi = [k for i, k in enumerate(khoa)
           if (i < so_ky - h["numReadonlySignedAccounts"])
           or (so_ky <= i < len(khoa) - h["numReadonlyUnsignedAccounts"])]
    assert len(ghi) == so_ghi_tinh
    ghi += nap["writable"]
    so_khoa_ghi = len(ghi)                       # num_write_locks: đếm theo khai báo, chưa hạ quyền
    moi_khoa = khoa + nap["writable"] + nap["readonly"]
    byte_dl, cp_precompile, goi = 0, 0, set()
    for lenh in msg["instructions"]:
        dl = base58.b58decode(lenh["data"]) if lenh["data"] else b""
        byte_dl += len(dl)
        ct = moi_khoa[lenh["programIdIndex"]]
        goi.add(ct)
        if ct in PRECOMPILE and dl:
            cp_precompile += PRECOMPILE[ct] * dl[0]      # byte đầu của dữ liệu lệnh: số chữ ký cần kiểm
    co_loader = LOADER_V3 in moi_khoa
    ghi_that = [k for k in ghi if not khong_ghi_duoc(k) and (co_loader or k not in goi)]
    cu = meta.get("computeUnitsConsumed") or 0
    khong_nap = (so_ky * hs.CP_CHU_KY + cp_precompile + so_khoa_ghi * hs.CP_KHOA_GHI
                 + byte_dl // hs.BYTE_MOI_CU + cu)
    chi_phi = meta.get("costUnits")
    return {"phien_ban": str(gd.get("version")), "cu": cu, "chi_phi": chi_phi, "khong_nap": khong_nap,
            "ghi": ghi_that, "loi": meta["err"] is not None, "phi": meta["fee"], "so_ky": so_ky,
            "nguoi_tra": khoa[0]}


def lay_khoi(slot):
    return rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full", "rewards": True,
                                   "maxSupportedTransactionVersion": 1, "commitment": "finalized"}], thu_lai=6)


def rut(dia_chi):
    return dia_chi if len(dia_chi) <= 12 else dia_chi[:5] + ".." + dia_chi[-4:]


def chinh():
    dong_dau, ei = dau_trang()
    print(dong_dau)
    gh_tk, gh_khoi, _ = hs.gioi_han(200, True)
    if os.environ.get("SLOT_DAU"):
        dau = int(os.environ["SLOT_DAU"])
    else:
        chot = rpc("getSlot", [{"commitment": "finalized"}])
        dau = (chot - SO_SLOT - 8) // hs.SLOT_MOI_CUA_SO * hs.SLOT_MOI_CUA_SO
    cuoi = dau + SO_SLOT - 1
    co_khoi = rpc("getBlocks", [dau, cuoi, {"commitment": "finalized"}])
    time.sleep(NGHI)
    lanh_dao = rpc("getSlotLeaders", [dau, SO_SLOT])
    print(f"khoang slot {dau}..{cuoi} ({SO_SLOT} slot, bat dau o slot chia het cho {hs.SLOT_MOI_CUA_SO}); "
          f"{len(co_khoi)} slot co khoi, {SO_SLOT - len(co_khoi)} slot bi bo qua")
    print(f"gioi han (agave/runtime/src/slot_params.rs:94-119, 171-181): khoi {cham(gh_khoi)} don vi chi phi; "
          f"moi tai khoan ghi {cham(gh_tk)}")
    print()

    khoi_kq, truong_khoi, truong_meta = [], collections.Counter(), collections.Counter()
    tong_tk = collections.Counter()
    so_gd_kiem, so_gd_lech, trang = 0, 0, collections.Counter()
    phien_ban = collections.Counter()
    for slot in range(dau, cuoi + 1):
        if slot not in co_khoi:
            khoi_kq.append({"slot": slot, "lanh_dao": lanh_dao[slot - dau], "bo_qua": True})
            continue
        time.sleep(NGHI)
        k = lay_khoi(slot)
        truong_khoi.update(k.keys())
        cp_tk, cu_tk, gd_tk = collections.Counter(), collections.Counter(), collections.Counter()
        tong_cu = tong_cp = so_loi = tong_phi = 0
        for gd in k["transactions"]:
            truong_meta.update(gd["meta"].keys())
            p = phan_tich(gd)
            phien_ban[p["phien_ban"]] += 1
            tong_cu += p["cu"]
            tong_cp += p["chi_phi"] or 0
            tong_phi += p["phi"]
            so_loi += p["loi"]
            if p["chi_phi"] is not None:
                so_gd_kiem += 1
                du = p["chi_phi"] - p["khong_nap"]
                if du < 0 or du % hs.CU_MOI_TRANG:
                    so_gd_lech += 1
                else:
                    trang[du // hs.CU_MOI_TRANG] += 1
            for tk in set(p["ghi"]):
                cp_tk[tk] += p["chi_phi"] or 0
                cu_tk[tk] += p["cu"]
                gd_tk[tk] += 1
        tong_tk.update(cp_tk)
        hang = sorted(cp_tk.items(), key=lambda x: (-x[1], x[0]))[:5]      # hòa thì xếp theo địa chỉ
        thuong = [r for r in (k.get("rewards") or []) if r.get("rewardType") == "Fee"]
        khoi_kq.append({
            "slot": slot, "lanh_dao": lanh_dao[slot - dau], "bo_qua": False, "cha": k["parentSlot"],
            "blockTime": k.get("blockTime"), "so_gd": len(k["transactions"]), "so_loi": so_loi,
            "cu_da_dung": tong_cu, "chi_phi": tong_cp, "tong_phi": tong_phi,
            "thuong_phi": thuong[0]["lamports"] if thuong else None,
            "nguoi_nhan_thuong": thuong[0]["pubkey"] if thuong else None,
            "tk_nong": [{"tk": tk, "chi_phi": cp, "cu": cu_tk[tk], "so_gd": gd_tk[tk]} for tk, cp in hang],
        })

    print("== 1. Tung slot")
    print(f"{'slot':>10} {'s%4':>3} {'lanh dao':<11} {'gd':>5} {'loi':>4} {'CU da dung':>11} {'chi phi':>11} {'% khoi':>7} "
          f"{'tk ghi nhieu nhat':<11} {'gd':>4} {'chi phi tk':>11} {'% tk':>6}")
    for k in khoi_kq:
        if k["bo_qua"]:
            print(f"{k['slot']:>10} {k['slot'] % 4:>3} {rut(k['lanh_dao']):<11} (bi bo qua: khong co khoi)")
            continue
        n = k["tk_nong"][0]
        print(f"{k['slot']:>10} {k['slot'] % 4:>3} {rut(k['lanh_dao']):<11} {k['so_gd']:>5} {k['so_loi']:>4} "
              f"{cham(k['cu_da_dung']):>11} {cham(k['chi_phi']):>11} {100 * k['chi_phi'] / gh_khoi:>6.1f}% "
              f"{rut(n['tk']):<11} {n['so_gd']:>4} {cham(n['chi_phi']):>11} {100 * n['chi_phi'] / gh_tk:>5.1f}%")
    print()

    co = [k for k in khoi_kq if not k["bo_qua"]]
    print("== 2. Tong hop")
    cp = [k["chi_phi"] for k in co]
    cu = [k["cu_da_dung"] for k in co]
    gd = [k["so_gd"] for k in co]
    print(f"so khoi {len(co)}; giao dich moi khoi: nho nhat {min(gd)}, trung vi {statistics.median(gd):.0f}, lon nhat {max(gd)}; "
          f"tong {sum(gd)} giao dich, {sum(k['so_loi'] for k in co)} giao dich loi van nam trong khoi")
    print(f"chi phi moi khoi (tong costUnits): nho nhat {cham(min(cp))}, trung vi {cham(int(statistics.median(cp)))}, "
          f"lon nhat {cham(max(cp))} = {100 * max(cp) / gh_khoi:.1f}% gioi han khoi")
    print(f"CU da dung moi khoi (tong computeUnitsConsumed): nho nhat {cham(min(cu))}, trung vi {cham(int(statistics.median(cu)))}, "
          f"lon nhat {cham(max(cu))}")
    print(f"ti le CU da dung / chi phi tren ca khoang: {100 * sum(cu) / sum(cp):.1f}%")
    nong = max((k["tk_nong"][0] for k in co), key=lambda n: n["chi_phi"])
    print(f"tai khoan ghi co chi phi lon nhat trong mot khoi: {nong['tk']} voi {cham(nong['chi_phi'])} "
          f"= {100 * nong['chi_phi'] / gh_tk:.1f}% gioi han moi tai khoan ({nong['so_gd']} giao dich)")
    tg = [k["blockTime"] for k in co if k["blockTime"]]
    if len(tg) > 1:
        print(f"blockTime (giay nguyen) tu {tg[0]} den {tg[-1]}: {tg[-1] - tg[0]} giay cho {co[-1]['slot'] - co[0]['slot']} slot")
    print(f"phien ban giao dich: " + ", ".join(f"{pb}: {n}" for pb, n in sorted(phien_ban.items())))
    print(f"kiem cong thuc chi phi: {so_gd_kiem} giao dich co costUnits; {so_gd_kiem - so_gd_lech} giao dich co "
          f"(costUnits - chu ky - khoa ghi - du lieu - CU da dung) la boi khong am cua {hs.CU_MOI_TRANG}; {so_gd_lech} giao dich lech")
    tong_trang = sum(trang.values())
    if tong_trang:
        print("so trang nap suy ra (32 KiB moi trang): "
              + ", ".join(f"{t} trang: {100 * n / tong_trang:.1f}%" for t, n in sorted(trang.items())[:6])
              + f"; lon nhat {max(trang)} trang")
    print()

    print("== 3. Cua so lanh dao (moi cua so 4 slot lien tiep, bat dau o slot chia het cho 4)")
    for i in range(0, SO_SLOT, hs.SLOT_MOI_CUA_SO):
        nhom = khoi_kq[i:i + hs.SLOT_MOI_CUA_SO]
        ld = {k["lanh_dao"] for k in nhom}
        co_n = [k for k in nhom if not k["bo_qua"]]
        nhan = {k["nguoi_nhan_thuong"] for k in co_n}
        print(f"slot {nhom[0]['slot']}..{nhom[-1]['slot']}: lanh dao {', '.join(sorted(ld))}; "
              f"{len(co_n)}/{len(nhom)} slot co khoi; "
              f"{'mot lanh dao cho ca cua so' if len(ld) == 1 else 'NHIEU lanh dao trong cua so'}; "
              f"nguoi nhan thuong Fee {'trung lanh dao' if nhan == ld else 'la ' + ', '.join(sorted(str(x) for x in nhan))}")
    print(f"so lanh dao khac nhau trong khoang: {len({k['lanh_dao'] for k in khoi_kq})}")
    print()

    print("== 4. 10 tai khoan ghi co tong chi phi lon nhat tren ca khoang")
    for tk, tong in sorted(tong_tk.items(), key=lambda x: (-x[1], x[0]))[:10]:
        print(f"{tk:<45} {cham(tong):>12}  trung binh moi khoi {cham(tong // len(co)):>10} = {100 * tong / len(co) / gh_tk:.1f}% gioi han")
    print()

    print("== 5. Truong ma getBlock tra ve")
    print("khoi: " + ", ".join(sorted(truong_khoi)))
    print("meta cua giao dich: " + ", ".join(sorted(truong_meta)))
    print("khong co truong nao ve chan khoi (block footer), chung chi hay marker; rewards chi co loai: "
          + ", ".join(sorted({"Fee" if k["thuong_phi"] is not None else "(khong)" for k in co})))
    lech_thuong = [k for k in co if k["thuong_phi"] is not None]
    if lech_thuong:
        k = lech_thuong[0]
        lech = k["tong_phi"] - k["thuong_phi"]
        print(f"vi du slot {k['slot']}: tong meta.fee = {cham(k['tong_phi'])} lamport; thuong Fee = {cham(k['thuong_phi'])} lamport; "
              f"chenh lech {cham(lech)} = 2.500 x {cham(lech // 2500)} (du {lech % 2500}): nua phi co ban cua {cham(lech // 2500)} chu ky bi dot")
    print()

    print("== 6. getRecentPrioritizationFees (gia CU toi thieu de vao khoi, micro-lamport/CU, 150 slot gan nhat)")
    time.sleep(NGHI)
    chung = rpc("getRecentPrioritizationFees", [[]])
    time.sleep(NGHI)
    rieng = rpc("getRecentPrioritizationFees", [[nong["tk"]]])
    for ten, ds in (("toan mang", chung), (f"tai khoan {rut(nong['tk'])}", rieng)):
        gia = sorted(x["prioritizationFee"] for x in ds)
        if not gia:
            print(f"{ten}: khong co du lieu")
            continue
        print(f"{ten}: {len(gia)} slot ({min(x['slot'] for x in ds)}..{max(x['slot'] for x in ds)}); nho nhat {cham(gia[0])}, "
              f"trung vi {cham(int(statistics.median(gia)))}, phan vi 90 {cham(gia[int(0.9 * (len(gia) - 1))])}, lon nhat {cham(gia[-1])}; "
              f"so slot co gia khac 0: {sum(1 for g in gia if g)}")

    ngay = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    with open(os.path.join(DAY, "ket-qua", "khoi_that.json"), "w", encoding="utf8") as f:
        json.dump({"nguon": dong_dau, "lay_luc": ngay, "slot_dau": dau, "so_slot": SO_SLOT,
                   "gioi_han_khoi": gh_khoi, "gioi_han_tai_khoan": gh_tk, "khoi": khoi_kq}, f, indent=1)
    with open(os.path.join(DAY, "ket-qua", "khoi_that.csv"), "w", encoding="utf8") as f:
        f.write("# " + dong_dau.lstrip("# ") + "\n")
        f.write("thu_tu,slot,co_khoi,so_gd,cu_da_dung,chi_phi,chi_phi_tk_nong\n")
        for i, k in enumerate(khoi_kq):
            if k["bo_qua"]:
                f.write(f"{i},{k['slot']},0,0,0,0,0\n")
            else:
                f.write(f"{i},{k['slot']},1,{k['so_gd']},{k['cu_da_dung']},{k['chi_phi']},{k['tk_nong'][0]['chi_phi']}\n")


if __name__ == "__main__":
    chinh()
