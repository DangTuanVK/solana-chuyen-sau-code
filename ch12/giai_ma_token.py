"""Mã hóa và giải mã Mint (82 byte), Account (165 byte), Multisig (355 byte) của chương trình Token và phần TLV của
Token-2022; đọc bốn tài khoản thật trên mạng chính qua RPC chỉ đọc.

Bố cục lấy từ hang_so.py (đọc lại từ token:pinocchio/interface/src/state/{mint,account,multisig}.rs). Hàm ma_hoa_* và
giai_ma_* được các chương trình khác của chương nhập (nhập tệp này không gọi mạng).

Chạy riêng: gọi getAccountInfo (encoding base64) cho mint USDC, một tài khoản token liên kết (ATA) của USDC, mint PYUSD
(Token-2022, có TransferFeeConfig) và một tài khoản token PYUSD; lưu dữ liệu thô vào ket-qua/giai_ma_token.json.
Với --doc-lai: không gọi mạng, đọc lại tệp JSON đã lưu. Kết quả là SỐ ĐO trên mạng chính tại slot ghi ở đầu tệp."""
import base64
import json
import os
import sys

import base58

import hang_so as H
import tlv as T

O_M = {t: (o, k) for t, o, k in H.BO_CUC_MINT}
O_A = {t: (o, k) for t, o, k in H.BO_CUC_ACCOUNT}
TEP_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "giai_ma_token.json")
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
PYUSD = "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo"
VI_MAU = "H8sMJSCQxfKiFTCfDR3DUMLPwcRbM61LGFJ8N4dK3WjS"      # ví có ATA của USDC (địa chỉ công khai trên mạng chính)
ATA_USDC = "7dQmths1cyCQ4xaC5KcVfXz4BvVWtnHc3hcgnfnE1PBx"   # ATA(VI_MAU, Token, USDC), ata.py dẫn xuất lại
VI_MAU_22 = VI_MAU                                           # cùng ví, có ATA của PYUSD
ATA_PYUSD = "FELzjYS4MXATQJNaKtKGJYizUyHkS9a7xmiJUfzaUj53"  # ATA(VI_MAU_22, Token-2022, PYUSD)
DANH_SACH = [("mint USDC", USDC), ("ATA cua USDC", ATA_USDC), ("mint PYUSD", PYUSD), ("ATA cua PYUSD", ATA_PYUSD)]


class LoiGiaiMa(Exception):
    pass


def _coption(b):
    """COption<Pubkey> 36 byte: p-token chỉ đọc byte đầu của thẻ (state/mod.rs:13-20); 3 byte đệm được ghi lại riêng."""
    return (b[4:36] if b[0] == 1 else None), b[:4]


def _dat_coption(khoa):
    return (b"\x01\0\0\0" + khoa) if khoa else bytes(36)


def ma_hoa_mint(mint_authority, supply, decimals, freeze_authority=None, is_initialized=1):
    b = _dat_coption(mint_authority) + supply.to_bytes(8, "little") + bytes([decimals, is_initialized]) \
        + _dat_coption(freeze_authority)
    assert len(b) == H.MINT_LEN
    return b


def giai_ma_mint(b):
    if len(b) != H.MINT_LEN:
        raise LoiGiaiMa("InvalidAccountData")
    ma, the1 = _coption(b[0:36])
    fa, the2 = _coption(b[46:82])
    return {"mint_authority": ma, "supply": int.from_bytes(b[36:44], "little"), "decimals": b[44],
            "is_initialized": b[45], "freeze_authority": fa, "the": (the1, the2)}


def ma_hoa_account(mint, owner, amount, delegate=None, state=1, native_amount=None, delegated_amount=0,
                   close_authority=None):
    b = mint + owner + amount.to_bytes(8, "little") + _dat_coption(delegate) + bytes([state]) \
        + (b"\x01\0\0\0" if native_amount is not None else bytes(4)) + (native_amount or 0).to_bytes(8, "little") \
        + delegated_amount.to_bytes(8, "little") + _dat_coption(close_authority)
    assert len(b) == H.ACCOUNT_LEN
    return b


def giai_ma_account(b):
    if len(b) != H.ACCOUNT_LEN:
        raise LoiGiaiMa("InvalidAccountData")
    dg, the1 = _coption(b[72:108])
    ca, the3 = _coption(b[129:165])
    return {"mint": b[0:32], "owner": b[32:64], "amount": int.from_bytes(b[64:72], "little"), "delegate": dg,
            "state": b[108], "is_native": b[109] == 1, "native_amount": int.from_bytes(b[113:121], "little"),
            "delegated_amount": int.from_bytes(b[121:129], "little"), "close_authority": ca,
            "the": (the1, b[109:113], the3)}


def ma_hoa_multisig(m, cac_khoa, is_initialized=1):
    b = bytes([m, len(cac_khoa), is_initialized]) + b"".join(cac_khoa) + bytes(32 * (H.MAX_SIGNERS - len(cac_khoa)))
    assert len(b) == H.MULTISIG_LEN
    return b


def giai_ma_multisig(b):
    if len(b) != H.MULTISIG_LEN:
        raise LoiGiaiMa("InvalidAccountData")
    return {"m": b[0], "n": b[1], "is_initialized": b[2],
            "signers": [b[3 + 32 * i:35 + 32 * i] for i in range(H.MAX_SIGNERS)]}


def _b58(k):
    return "None" if k is None else base58.b58encode(k).decode()


def _phi(b):
    return {"epoch": int.from_bytes(b[0:8], "little"), "maximum_fee": int.from_bytes(b[8:16], "little"),
            "bps": int.from_bytes(b[16:18], "little")}


def giai_ma_phi_cau_hinh(v):
    """TransferFeeConfig 108 byte (t22:interface/src/extension/transfer_fee/mod.rs:135-149)."""
    assert len(v) == 108
    return {"transfer_fee_config_authority": v[0:32], "withdraw_withheld_authority": v[32:64],
            "withheld_amount": int.from_bytes(v[64:72], "little"), "older": _phi(v[72:90]), "newer": _phi(v[90:108])}


def mo_ta(ten, dia_chi, tk):
    """tk = {'owner', 'lamports', 'data' (bytes), 'slot'} -> các dòng mô tả."""
    d = tk["data"]
    dong = [f"## {ten}: {dia_chi}",
            f"slot doc {H.cham(tk['slot'])}; chu so huu (chuong trinh) {tk['owner']}; {H.cham(tk['lamports'])} lamport; "
            f"du lieu {len(d)} byte"]
    loai, goc, vung = T.tach(d)
    dong.append(f"phan loai theo do dai va byte AccountType: {loai}; phan goc {len(goc)} byte; vung TLV {len(vung)} byte")
    if loai == "Mint":
        m = giai_ma_mint(goc)
        dong.append(f"  byte 0-3   the COption mint_authority = {m['the'][0].hex(' ')}")
        dong.append(f"  byte 4-35  mint_authority = {_b58(m['mint_authority'])}")
        dong.append(f"  byte 36-43 supply = {H.cham(m['supply'])} ({goc[36:44].hex(' ')})")
        dong.append(f"  byte 44    decimals = {m['decimals']}")
        dong.append(f"  byte 45    is_initialized = {m['is_initialized']}")
        dong.append(f"  byte 46-49 the COption freeze_authority = {m['the'][1].hex(' ')}")
        dong.append(f"  byte 50-81 freeze_authority = {_b58(m['freeze_authority'])}")
        if len(d) > H.MINT_LEN:
            dong.append(f"  byte 82-164: {'toan 0' if not any(d[82:165]) else 'KHAC 0'} (dem toi 165); byte 165 = {d[165]} (AccountType::Mint)")
    elif loai == "Account":
        a = giai_ma_account(goc)
        dong.append(f"  byte 0-31    mint = {_b58(a['mint'])}")
        dong.append(f"  byte 32-63   owner (chu token) = {_b58(a['owner'])}")
        dong.append(f"  byte 64-71   amount = {H.cham(a['amount'])} ({goc[64:72].hex(' ')})")
        dong.append(f"  byte 72-107  delegate = {_b58(a['delegate'])} (the {a['the'][0].hex(' ')})")
        dong.append(f"  byte 108     state = {a['state']} ({ {0: 'Uninitialized', 1: 'Initialized', 2: 'Frozen'}.get(a['state'], '?') })")
        dong.append(f"  byte 109-112 is_native = {a['is_native']} (the {a['the'][1].hex(' ')})")
        dong.append(f"  byte 113-120 native_amount = {H.cham(a['native_amount'])}")
        dong.append(f"  byte 121-128 delegated_amount = {H.cham(a['delegated_amount'])}")
        dong.append(f"  byte 129-164 close_authority = {_b58(a['close_authority'])} (the {a['the'][2].hex(' ')})")
        if len(d) > H.ACCOUNT_LEN:
            dong.append(f"  byte 165 = {d[165]} (AccountType::Account)")
    if vung:
        dong.append("  muc TLV (offset trong tai khoan | loai | ten | gan vao | do dai | kich thuoc theo ma):")
        tong = 0
        for t, ten_mr, o, dai, gt in T.liet_ke_muc(vung):
            kt = H.KT_MO_RONG.get(ten_mr)
            khop = "thay doi" if kt is None else ("khop" if kt == dai else f"LECH (ma: {kt})")
            dong.append(f"    {166 + o} | {t} | {ten_mr} | {H.GAN_VAO.get(ten_mr, '?')} | {dai} | {khop}")
            tong += 4 + dai
            if ten_mr == "TransferFeeConfig":
                c = giai_ma_phi_cau_hinh(gt)
                dong.append(f"      transfer_fee_config_authority {_b58(c['transfer_fee_config_authority'])}; withdraw_withheld_authority "
                            f"{_b58(c['withdraw_withheld_authority'])}; withheld_amount {H.cham(c['withheld_amount'])}")
                for nhan in ("older", "newer"):
                    dong.append(f"      {nhan}_transfer_fee: epoch {c[nhan]['epoch']}, maximum_fee {H.cham(c[nhan]['maximum_fee'])}, "
                                f"transfer_fee_basis_points {c[nhan]['bps']}")
            if ten_mr == "TransferFeeAmount":
                dong.append(f"      withheld_amount = {H.cham(int.from_bytes(gt, 'little'))}")
            if ten_mr == "TransferHookAccount":
                dong.append(f"      transferring = {gt[0]}")
            if ten_mr == "TransferHook":
                dong.append(f"      authority {_b58(gt[:32])}; program_id {_b58(gt[32:])} (32 byte 0 = khong co)")
        dong.append(f"  tong: 165 + 1 + {tong} = {166 + tong} byte da dung; tai khoan dai {len(d)} byte"
                    + (f", con {len(d) - 166 - tong} byte 0 o cuoi" if len(d) > 166 + tong else ""))
    return dong


def lay_tu_mang():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
    import rpc
    dau, _ = rpc.dau_trang()
    kq = {"_dau": dau, "tai_khoan": {}, "tu_choi": {}}
    for ten, dc in DANH_SACH:
        r = rpc.rpc("getAccountInfo", [dc, {"encoding": "base64"}])
        v = r["value"]
        kq["tai_khoan"][dc] = {"ten": ten, "slot": r["context"]["slot"], "owner": v["owner"], "lamports": v["lamports"],
                               "data": v["data"][0]}
    # Các phương thức tìm kiếm: ghi lại điểm RPC công khai có nhận hay không
    thu = [("getTokenSupply", [USDC]), ("getTokenAccountsByOwner", [VI_MAU, {"mint": USDC}, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}]),
           ("getTokenLargestAccounts", [USDC]),
           ("getProgramAccounts", ["TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
                                   {"encoding": "base64", "dataSlice": {"offset": 0, "length": 0}, "filters": [{"dataSize": 278}]}])]
    for pt, ts in thu:
        try:
            x = rpc.rpc(pt, ts, thu_lai=2)
            gt = x.get("value", x) if isinstance(x, dict) else x
            kq["tu_choi"][pt] = "nhan" + (f" ({len(gt)} muc)" if isinstance(gt, list) else "")
        except Exception as e:  # noqa: BLE001
            kq["tu_choi"][pt] = f"tu choi: {str(e)[:80]}"
    json.dump(kq, open(TEP_JSON, "w"), indent=1)
    return kq


def doc_json():
    kq = json.load(open(TEP_JSON))
    for tk in kq["tai_khoan"].values():
        tk["data"] = base64.b64decode(tk["data"])
    return kq


if __name__ == "__main__":
    if "--doc-lai" not in sys.argv:
        lay_tu_mang()
    kq = doc_json()
    print("# Giai ma tai khoan token that tren mang chinh (SO DO qua RPC cong khai, chi doc; getAccountInfo base64).")
    print("# Bo cuc theo token:pinocchio/interface/src/state/{mint,account}.rs va t22:interface/src/extension/mod.rs:152-188.")
    print(kq["_dau"] + ("; doc lai tu ket-qua/giai_ma_token.json" if "--doc-lai" in sys.argv else ""))
    for dc, tk in kq["tai_khoan"].items():
        print("\n".join(mo_ta(tk["ten"], dc, tk)))
    print("## Phuong thuc RPC tren diem cong khai (thu luc lay so lieu)")
    print("getAccountInfo | nhan")
    for pt, kq_pt in kq["tu_choi"].items():
        print(f"{pt} | {kq_pt}")
