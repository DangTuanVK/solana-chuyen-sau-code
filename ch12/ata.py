"""Địa chỉ tài khoản token liên kết (ATA) và PDA của ví dụ ký quỹ: dẫn xuất bằng solders và bằng Python thuần, so với
tài khoản thật trên mạng chính.

Nguồn quy tắc: hạt giống của ATA theo thứ tự (ví, chương trình token, mint), chương trình dẫn xuất là
ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL: token:clients/js/src/generated/pdas/associatedToken.ts:35-42 (client sinh
tự động) và crate spl-associated-token-account-interface 2.0.0, src/address.rs:62-69 (đọc trong bộ đệm cargo; mã chương
trình ATA không có trong code-solana/). Phép dẫn xuất PDA: Chương 2 của sách, sdk:address/src/syscalls.rs.
Đây là quy ước của hệ sinh thái: chương trình Token không biết tới ATA.

Phần so với mạng chính đọc ket-qua/giai_ma_token.json (do giai_ma_token.py ghi): hai tài khoản token thật có trường
owner và mint; địa chỉ dẫn xuất từ hai trường đó phải bằng địa chỉ của chính tài khoản. Không tự gọi mạng."""
import hashlib
import json
import os

import base58
from solders.pubkey import Pubkey

import hang_so as H
import kich_ban as K
from giai_ma_token import TEP_JSON, doc_json, giai_ma_account

P = 2 ** 255 - 19
D = -121665 * pow(121666, -1, P) % P


def tren_duong_cong(b):
    """32 byte có phải một điểm Ed25519 hợp lệ không (giải nén tọa độ y, kiểm x^2 là thặng dư bậc hai)."""
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= P:
        return False
    x2 = (y * y - 1) * pow(D * y * y + 1, -1, P) % P
    if x2 == 0:
        return (b[31] >> 7) == 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = x * pow(2, (P - 1) // 4, P) % P
    return (x * x - x2) % P == 0


def tim_pda(hat_giong, chuong_trinh):
    """find_program_address bằng Python thuần: thử bump 255, 254, ... tới khi SHA-256 không là điểm trên đường cong."""
    for bump in range(255, -1, -1):
        h = hashlib.sha256(b"".join(hat_giong) + bytes([bump]) + chuong_trinh + b"ProgramDerivedAddress").digest()
        if not tren_duong_cong(h):
            return h, bump, 256 - bump
    raise ValueError("khong tim duoc bump")


def tim_pda_solders(hat_giong, chuong_trinh):
    dc, bump = Pubkey.find_program_address(list(hat_giong), Pubkey.from_bytes(chuong_trinh))
    return bytes(dc), bump


def ata(vi, mint, chuong_trinh_token=K.TOKEN):
    return tim_pda([vi, chuong_trinh_token, mint], K.ATA)


def in_ket_qua():
    dong = ["# Dia chi tai khoan token lien ket (ATA) va PDA: TINH TAY bang hashlib, doi chieu solders 0.29.0 va tai khoan that.",
            "# nguon: token:clients/js/src/generated/pdas/associatedToken.ts:35-42; hat giong = (vi, chuong trinh token, mint);",
            "#        chuong trinh dan xuat ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL. Quy uoc cua he sinh thai.",
            "## 1. Vi du cua sach (dia chi minh hoa cua kich_ban.py)",
            "# vi | chuong trinh token | mint | ATA | bump | so lan thu"]
    for vi, ct, mint in [(K.NGUOI_BAN, K.TOKEN, K.MINT_X), (K.NGUOI_BAN, K.TOKEN, K.MINT_Y), (K.NGUOI_MUA, K.TOKEN, K.MINT_X),
                         (K.NGUOI_MUA, K.TOKEN, K.MINT_Y), (K.NGUOI_BAN, K.TOKEN_2022, K.MINT_X)]:
        dc, bump, lan = ata(vi, mint, ct)
        if (dc, bump) != tim_pda_solders([vi, ct, mint], K.ATA):
            raise SystemExit("LECH: Python thuan khac solders")
        dong.append(f"{K.ten(vi)} | {K.ten(ct)} | {K.ten(mint)} | {K.b58(dc)} | {bump} | {lan}")
    dong.append("cung vi va mint nhung khac chuong trinh token cho dia chi khac: hat giong thu hai phan biet Token va Token-2022.")
    dong.append("## 2. PDA cua chuong trinh ky quy (DE XUAT cua phan Python: chuong trinh KY_QUY = 32 byte 0x4B; phan Rust co the doi)")
    dong.append("# hat giong | PDA | bump | so lan thu")
    tt, b_tt, l_tt = tim_pda([b"ky-quy", K.NGUOI_BAN], K.KY_QUY)
    kho, b_kho, l_kho = tim_pda([b"kho", tt], K.KY_QUY)
    for nhan, (dc, bump, lan), hg in [('["ky-quy", NGUOI_BAN] (tai khoan trang thai)', (tt, b_tt, l_tt), [b"ky-quy", K.NGUOI_BAN]),
                                      ('["kho", trang thai] (kho giu 100 X)', (kho, b_kho, l_kho), [b"kho", tt])]:
        if (dc, bump) != tim_pda_solders(hg, K.KY_QUY):
            raise SystemExit("LECH: Python thuan khac solders")
        dong.append(f"{nhan} | {K.b58(dc)} | {bump} | {lan}")
    # bump khác bump chuẩn cho cùng hạt giống: dùng ở mục lỗi "bump không chuẩn"
    khac = []
    for bump in range(b_tt - 1, -1, -1):
        h = hashlib.sha256(b"ky-quy" + K.NGUOI_BAN + bytes([bump]) + K.KY_QUY + b"ProgramDerivedAddress").digest()
        if not tren_duong_cong(h):
            khac.append((bump, h))
        if len(khac) == 2:
            break
    dong.append(f"cung hat giong [\"ky-quy\", NGUOI_BAN], bump chuan {b_tt}; hai bump hop le ke tiep cho DIA CHI KHAC: "
                + "; ".join(f"bump {b} -> {K.b58(h)}" for b, h in khac))
    hop_le = sum(1 for bump in range(256) if not tren_duong_cong(hashlib.sha256(
        b"ky-quy" + K.NGUOI_BAN + bytes([bump]) + K.KY_QUY + b"ProgramDerivedAddress").digest()))
    dong.append(f"trong 256 gia tri bump cua bo hat giong nay co {hop_le} gia tri cho dia chi ngoai duong cong (moi gia tri mot PDA khac nhau).")
    dong.append("## 3. Doi chieu voi tai khoan that tren mang chinh (du lieu cua giai_ma_token.json)")
    if not os.path.exists(TEP_JSON):
        dong.append("khong co ket-qua/giai_ma_token.json: bo qua phan nay (chay giai_ma_token.py truoc)")
        return dong
    kq = doc_json()
    dong.append(kq["_dau"])
    dong.append("# tai khoan | owner trong du lieu | mint | chuong trinh so huu | ATA dan xuat | bump | ket qua")
    for dc, tk in kq["tai_khoan"].items():
        if len(tk["data"]) < H.ACCOUNT_LEN or tk["ten"].startswith("mint"):
            continue
        a = giai_ma_account(tk["data"][:H.ACCOUNT_LEN])
        ct = base58.b58decode(tk["owner"])
        dx, bump, _ = ata(a["owner"], a["mint"], ct)
        dong.append(f"{dc} | {K.b58(a['owner'])} | {K.b58(a['mint'])} | {tk['owner']} | {K.b58(dx)} | {bump} | "
                    + ("TRUNG dia chi tai khoan" if K.b58(dx) == dc else "KHAC (khong phai ATA)"))
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
