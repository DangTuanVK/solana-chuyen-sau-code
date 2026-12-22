"""Chứng chỉ genesis của Alpenglow trên mạng chính, lấy qua RPC công khai (chỉ đọc).

Địa chỉ tài khoản dẫn xuất đúng như mã: Address::find_program_address(&[b"carlgration"], &alpenglow::id())
(agave:votor-messages/src/migration.rs:93-97). Dữ liệu tài khoản là WireBlockCertMessage tuần tự hóa bằng wincode
(agave:runtime/src/bank.rs:3662-3676; agave:votor-messages/src/wire.rs:113-150):
    slot (u64 LE, 8) | block_id (32) | chữ ký BLS gộp, điểm G2 dạng affine (192) | độ dài bitmap (u64 LE, 8) | bitmap
Bitmap theo crate solana-signer-store 0.1.0: byte phiên bản (0 = Base2), số bit (u16 LE), các bit theo thứ tự LSB trước;
bit i bật nghĩa là trình xác thực có thứ hạng i đã ký. Chương trình không kiểm chữ ký BLS.

Cách dùng:
  python3 genesis_cert_rpc.py            gọi RPC, ghi ket-qua/genesis_cert.json và in bản tóm tắt
  python3 genesis_cert_rpc.py --doc-lai  không gọi mạng, đọc ket-qua/genesis_cert.json đã lưu và in lại

Số lời gọi RPC: getEpochInfo, getAccountInfo, và getBlocks (một lần) và getBlock cho các slot quanh X, G và bốn khối đầu tiên sau G
(mỗi lời gọi cách nhau 1,5 giây). Kết quả là ảnh chụp tại slot ghi ở dòng đầu."""
import base64
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402

from hang_so import (CONG_ALPENGLOW, HAT_GIONG_TAI_KHOAN, KHOANG_CHUYEN_DOI, SLOT_MOI_EPOCH, cong_mainnet, nguon)

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "genesis_cert.json")
CHUONG_TRINH_VOTE = "Vote111111111111111111111111111111111111111"
CO_CHU_KY_BLS = 192
NGHI = 1.5
KHOANG_QUET = 3000        # số slot sau G được quét bằng getBlocks


def dia_chi_tai_khoan():
    from solders.pubkey import Pubkey
    dia_chi, bump = Pubkey.find_program_address([HAT_GIONG_TAI_KHOAN], Pubkey.from_string(CONG_ALPENGLOW))
    return str(dia_chi), bump


def giai_ma(du_lieu):
    """Giải mã WireBlockCertMessage. Trả dict hoặc ném ValueError."""
    import base58
    if len(du_lieu) < 8 + 32 + CO_CHU_KY_BLS + 8:
        raise ValueError(f"du lieu qua ngan: {len(du_lieu)} byte")
    slot = int.from_bytes(du_lieu[0:8], "little")
    block_id = du_lieu[8:40]
    chu_ky = du_lieu[40:40 + CO_CHU_KY_BLS]
    vt = 40 + CO_CHU_KY_BLS
    dai_bitmap = int.from_bytes(du_lieu[vt:vt + 8], "little")
    bitmap = du_lieu[vt + 8:]
    if dai_bitmap != len(bitmap):
        raise ValueError(f"do dai bitmap ghi {dai_bitmap}, con lai {len(bitmap)} byte")
    kq = {"slot_genesis": slot, "block_id": base58.b58encode(block_id).decode(), "block_id_hex": block_id.hex(),
          "chu_ky_bls_hex": chu_ky.hex(), "bitmap_hex": bitmap.hex(), "do_dai_bitmap": dai_bitmap}
    if len(bitmap) >= 3:
        kq["bitmap_phien_ban"] = bitmap[0]
        so_bit = int.from_bytes(bitmap[1:3], "little")
        kq["bitmap_so_bit"] = so_bit
        than = bitmap[3:]
        if bitmap[0] == 0 and len(than) == (so_bit + 7) // 8:
            bat = [i for i in range(so_bit) if than[i // 8] >> (i % 8) & 1]
            kq["so_nguoi_ky"] = len(bat)
            kq["thu_hang_ky_dau"] = bat[:10]
            kq["thu_hang_khong_ky_dau"] = [i for i in range(so_bit) if i not in set(bat)][:20]
    return kq


def khoi(slot):
    """getBlock với transactionDetails = accounts: trả tóm tắt hoặc chuỗi lỗi."""
    time.sleep(NGHI)
    try:
        b = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "accounts", "rewards": False,
                                    "maxSupportedTransactionVersion": 1, "commitment": "finalized"}], thu_lai=3)
    except Exception as e:  # noqa: BLE001
        return {"slot": slot, "loi": str(e)[:160]}
    if b is None:
        return {"slot": slot, "loi": "null"}
    so_phieu = 0
    for gd in b.get("transactions", []):
        khoa = [k["pubkey"] if isinstance(k, dict) else k for k in gd["transaction"]["accountKeys"]]
        if CHUONG_TRINH_VOTE in khoa:
            so_phieu += 1
    return {"slot": slot, "parent_slot": b.get("parentSlot"), "block_time": b.get("blockTime"),
            "block_height": b.get("blockHeight"), "blockhash": b.get("blockhash"),
            "so_giao_dich": len(b.get("transactions", [])), "so_giao_dich_vote": so_phieu}


def lay():
    ei = rpc("getEpochInfo")
    ngay = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    dia_chi, bump = dia_chi_tai_khoan()
    time.sleep(NGHI)
    tk = rpc("getAccountInfo", [dia_chi, {"encoding": "base64", "commitment": "finalized"}])
    cong, nguon_cong = cong_mainnet()
    x, ep = cong["alpenglow"]
    d = {"nguon": URL, "slot_lay": ei["absoluteSlot"], "epoch_lay": ei["epoch"], "lay_luc": ngay,
         "dia_chi": dia_chi, "bump": bump, "slot_kich_hoat": x, "epoch_kich_hoat": ep, "nguon_cong": nguon_cong,
         "migration_slot": x + KHOANG_CHUYEN_DOI, "slot_genesis": None, "tai_khoan": None, "khoi": []}
    gt = tk.get("value") if tk else None
    if gt is None:
        d["loi"] = "tai khoan khong ton tai (getAccountInfo tra value = null)"
        return d
    du_lieu = base64.b64decode(gt["data"][0])
    d["tai_khoan"] = {"owner": gt["owner"], "lamports": gt["lamports"], "so_byte": len(du_lieu),
                      "executable": gt["executable"], "slot_doc": tk["context"]["slot"]}
    d["du_lieu_base64"] = gt["data"][0]
    try:
        d.update(giai_ma(du_lieu))
    except ValueError as e:
        d["loi"] = f"khong giai ma duoc: {e}"
        return d
    g, s = d["slot_genesis"], d["migration_slot"]
    # getBlocks liệt kê các slot có khối trong sổ cái: tìm khối đứng ngay sau G (khối Alpenglow đầu tiên).
    time.sleep(NGHI)
    try:
        d["slot_co_khoi"] = rpc("getBlocks", [g - 8, g + KHOANG_QUET, {"commitment": "finalized"}], thu_lai=3)
    except Exception as e:  # noqa: BLE001
        d["slot_co_khoi"] = None
        d["loi_get_blocks"] = str(e)[:160]
    sau = [k for k in (d["slot_co_khoi"] or []) if k > g][:4]
    for slot in sorted({x - 1, x, x + 1, g - 2, g - 1, g, *sau}):
        d["khoi"].append(khoi(slot))
    return d


def gio(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")


def in_tom_tat(d):
    print(f"# nguon: {d['nguon']}; slot {d['slot_lay']}; epoch {d['epoch_lay']}; lay luc {d['lay_luc']}")
    print("# Tai khoan luu chung chi genesis cua Alpenglow")
    print(f'dia chi = find_program_address([b"carlgration"], {CONG_ALPENGLOW})   {nguon("HAT_GIONG_TAI_KHOAN")}')
    print(f"        = {d['dia_chi']} (bump {d['bump']})")
    if d["tai_khoan"] is None:
        print(f"KET QUA: {d.get('loi')}")
        return
    tk = d["tai_khoan"]
    print(f"owner = {tk['owner']}; lamports = {cham(tk['lamports'])}; du lieu {tk['so_byte']} byte; doc o slot {cham(tk['slot_doc'])}")
    if d.get("slot_genesis") is None:
        print(f"KET QUA: {d.get('loi')}; du lieu tho (base64): {d.get('du_lieu_base64', '')[:120]}...")
        return
    x, s, g = d["slot_kich_hoat"], d["migration_slot"], d["slot_genesis"]
    print(f"bo cuc: slot 8 + block_id 32 + chu ky BLS {CO_CHU_KY_BLS} + do dai bitmap 8 + bitmap {d['do_dai_bitmap']} = "
          f"{8 + 32 + CO_CHU_KY_BLS + 8 + d['do_dai_bitmap']} byte")
    print(f"slot cua khoi genesis G = {cham(g)}")
    print(f"block_id cua G = {d['block_id']}")
    print(f"chu ky BLS gop (192 byte, hex): {d['chu_ky_bls_hex'][:48]}..{d['chu_ky_bls_hex'][-16:]}")
    print(f"bitmap ({d['do_dai_bitmap']} byte, hex): {d['bitmap_hex'][:64]}{'..' if d['do_dai_bitmap'] > 32 else ''}")
    if "so_nguoi_ky" in d:
        print(f"  phien ban {d['bitmap_phien_ban']} (Base2), {d['bitmap_so_bit']} bit, {d['so_nguoi_ky']} bit bat "
              f"(so trinh xac thuc ky, tinh theo thu hang); thu hang khong ky dau tien: {d['thu_hang_khong_ky_dau']}")
    else:
        print(f"  khong giai ma duoc bitmap theo Base2: phien ban {d.get('bitmap_phien_ban')}, so bit {d.get('bitmap_so_bit')}")

    print("\n# Ba moc cua qua trinh chuyen doi")
    print(f"slot kich hoat cong alpenglow X = {cham(x)} (epoch {d['epoch_kich_hoat']}; {d['nguon_cong']})")
    print(f"migration_slot S = X + {cham(KHOANG_CHUYEN_DOI)} = {cham(s)}")
    print(f"khoi genesis G = {cham(g)}: S - G = {s - g}; G - X = {cham(g - x)}; epoch cua G = {g // SLOT_MOI_EPOCH}, "
          f"slot thu {cham(g % SLOT_MOI_EPOCH)} trong epoch")
    print(f"khoi Alpenglow dau tien co slot > G; cua so lanh dao chua G: slot {g // 4 * 4}..{g // 4 * 4 + 3}")

    ds = d.get("slot_co_khoi")
    if ds is None:
        print(f"\n# getBlocks: loi {d.get('loi_get_blocks')}")
    else:
        truoc_g = [k for k in ds if k <= g]
        sau_g = [k for k in ds if k > g]
        print(f"\n# getBlocks({cham(g - 8)}, {cham(g + KHOANG_QUET)}): {len(ds)} slot co khoi")
        print(f"cac slot co khoi <= G: {truoc_g}")
        print(f"cac slot co khoi dau tien > G: {sau_g[:12]}")
        if sau_g:
            print(f"khoi Alpenglow dau tien trong so cai: slot {cham(sau_g[0])} = G + {sau_g[0] - g}; "
                  f"so slot khong co khoi giua G va khoi do: {sau_g[0] - g - 1}")
            trong = sorted(set(range(sau_g[0], sau_g[-1] + 1)) - set(sau_g))
            print(f"trong khoang {cham(sau_g[0])}..{cham(sau_g[-1])}: {len(sau_g)} slot co khoi, {len(trong)} slot khong co khoi")

    print("\n# getBlock quanh X, G va khoi Alpenglow dau tien (transactionDetails = accounts)")
    print("         slot |     cha     | blockTime (UTC)          | giao dich | co chuong trinh Vote | ghi chu")
    tg = {}
    for k in d["khoi"]:
        nhan = {x: "X", g: "G", s: "S"}.get(k["slot"], "")
        if not nhan and k["slot"] > g:
            nhan = "Alpenglow"
        if "loi" in k:
            print(f"{cham(k['slot']):>13} | {'':11} | {'':24} | {'':9} | {'':20} | {nhan} loi: {k['loi']}")
            continue
        tg[k["slot"]] = k["block_time"]
        print(f"{cham(k['slot']):>13} | {cham(k['parent_slot']):>11} | {gio(k['block_time']) if k['block_time'] else '-':24} | "
              f"{k['so_giao_dich']:>9} | {k['so_giao_dich_vote']:>20} | {nhan}")
    co = [k for k in d["khoi"] if "loi" not in k]
    if co:
        print(f"RPC con giu {len(co)}/{len(d['khoi'])} khoi da hoi")
    if g in tg and g + 1 in tg and tg[g] and tg[g + 1]:
        print(f"blockTime(G + 1) - blockTime(G) = {tg[g + 1] - tg[g]} giay")
    sau = [k for k in co if k["slot"] > g and k["block_time"]]
    truoc = [k for k in co if k["slot"] <= g and k["block_time"]]
    if sau and truoc:
        a, b = truoc[-1], sau[0]
        print(f"khoi cuoi cua TowerBFT lay duoc: slot {cham(a['slot'])} luc {gio(a['block_time'])}; khoi Alpenglow dau tien lay duoc: "
              f"slot {cham(b['slot'])} luc {gio(b['block_time'])}; cach nhau {b['block_time'] - a['block_time']} giay")
        print(f"neu khong co chuyen doi, {b['slot'] - a['slot']} slot 200 ms dai {(b['slot'] - a['slot']) * 0.2:.1f} giay")


if __name__ == "__main__":
    if "--doc-lai" in sys.argv:
        du_lieu = json.load(open(TEP))
    else:
        du_lieu = lay()
        with open(TEP, "w") as f:
            json.dump(du_lieu, f, indent=1)
    in_tom_tat(du_lieu)
