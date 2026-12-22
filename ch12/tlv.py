"""Duyệt các mục TLV của Token-2022: cài lại của sách theo get_extension_indices.

Nguồn quy tắc: token-2022 interface/src/extension/mod.rs:152-188 (get_extension_indices), :116-124 (get_tlv_indices),
:316-334 (type_and_tlv_indices: mint được đệm 0 từ byte 82 tới 164, byte AccountType ở offset 165, TLV từ 166),
:275-281 (độ dài 355 bị cấm). Mỗi mục: loại u16 LE (2 byte), độ dài u16 LE (2 byte), giá trị.
Chạy riêng tệp này in phần "TLV" của ket-qua/quy_uoc.txt (tính tay kiểm bằng Python, không gọi mạng)."""
import hang_so as H

LOAI = {i: t for i, t in enumerate(H.PHAN_MO_RONG)}
SO = {t: i for i, t in LOAI.items()}


class LoiTlv(Exception):
    pass


def tim_phan_mo_rong(tlv, loai, khoi_tao=False):
    """get_extension_indices: trả về (type_start, length_start, value_start) của mục có số loại `loai`,
    hoặc ném LoiTlv với tên lỗi mà mã trả về. Ghi lại các bước vào danh sách thứ hai."""
    buoc, bat_dau = [], 0
    while bat_dau < len(tlv):                                         # mod.rs:157
        ts, ls, vs = bat_dau, bat_dau + 2, bat_dau + 4                 # get_tlv_indices, mod.rs:116-124
        if len(tlv) < vs:                                              # mod.rs:159
            raise LoiTlv("ProgramError::InvalidAccountData", buoc)
        t = int.from_bytes(tlv[ts:ls], "little")                       # mod.rs:162-166
        if t == loai:                                                  # mod.rs:167
            buoc.append((bat_dau, t, None, "tim thay"))
            return (ts, ls, vs), buoc
        if t == 0:                                                     # mod.rs:172 (Uninitialized)
            buoc.append((bat_dau, t, None, "cho trong"))
            if khoi_tao:
                return (ts, ls, vs), buoc
            raise LoiTlv("TokenError::ExtensionNotFound (Custom 48)", buoc)
        dai = int.from_bytes(tlv[ls:vs], "little")                     # mod.rs:179-182
        buoc.append((bat_dau, t, dai, "bo qua"))
        bat_dau = vs + dai                                             # mod.rs:183-184
    raise LoiTlv("ProgramError::InvalidAccountData", buoc)             # mod.rs:187


def liet_ke_muc(tlv):
    """Mọi mục TLV theo thứ tự: [(số loại, tên, offset của mục, độ dài, giá trị)]; dừng ở loại 0 hoặc hết dữ liệu."""
    kq, bat_dau = [], 0
    while bat_dau + 4 <= len(tlv):
        t = int.from_bytes(tlv[bat_dau:bat_dau + 2], "little")
        if t == 0:
            break
        dai = int.from_bytes(tlv[bat_dau + 2:bat_dau + 4], "little")
        kq.append((t, LOAI.get(t, f"khong ro ({t})"), bat_dau, dai, tlv[bat_dau + 4:bat_dau + 4 + dai]))
        bat_dau += 4 + dai
    return kq


def tach(du_lieu):
    """Tách dữ liệu một tài khoản của Token-2022: (loại tài khoản 'Mint'/'Account'/None, phần gốc, vùng TLV).
    Theo type_and_tlv_indices (mod.rs:316-334) và check_min_len_and_not_multisig (mod.rs:275-281)."""
    n = len(du_lieu)
    if n == H.MULTISIG_LEN:
        return "Multisig", du_lieu, b""
    if n == H.MINT_LEN:
        return "Mint", du_lieu, b""
    if n == H.ACCOUNT_LEN:
        return "Account", du_lieu, b""
    if n <= H.ACCOUNT_LEN:
        raise LoiTlv("ProgramError::InvalidAccountData", [])
    loai = {1: "Mint", 2: "Account"}.get(du_lieu[H.ACCOUNT_LEN])
    if loai == "Mint":
        if any(du_lieu[H.MINT_LEN:H.ACCOUNT_LEN]):                     # mod.rs:328 (đệm phải toàn 0)
            raise LoiTlv("ProgramError::InvalidAccountData", [])
        return loai, du_lieu[:H.MINT_LEN], du_lieu[H.ACCOUNT_LEN + 1:]
    return loai, du_lieu[:H.ACCOUNT_LEN], du_lieu[H.ACCOUNT_LEN + 1:]


def do_dai_tai_khoan(cac_loai):
    """ExtensionType::try_calculate_account_len: 165 + 1 + tổng (4 + giá trị); nếu ra đúng 355 thì cộng 2
    (adjust_len_for_multisig, mod.rs:128-134). Không có phần mở rộng: độ dài gốc không đổi."""
    tong = H.ACCOUNT_LEN + 1 + sum(H.TLV_DAU + H.KT_MO_RONG[t] for t in cac_loai)
    return tong + 2 if tong == H.MULTISIG_LEN else tong


# Dãy mẫu của chương: tài khoản token có ImmutableOwner (0 byte) và TransferFeeAmount (8 byte, withheld = 26)
MAU = bytes([2]) + bytes([7, 0, 0, 0]) + bytes([2, 0, 8, 0]) + (26).to_bytes(8, "little")


def in_ket_qua():
    dong = ["## TLV cua Token-2022 (tinh tay kiem bang Python; cai lai cua sach theo get_extension_indices)",
            "# nguon: t22:interface/src/extension/mod.rs:152-188; muc = loai u16 LE + do dai u16 LE + gia tri",
            f"day mau (sau 165 byte goc): {MAU.hex(' ')}",
            f"  byte dau {MAU[0]} = AccountType::Account; vung TLV dai {len(MAU) - 1} byte, offset tinh tu dau vung TLV"]
    tlv = MAU[1:]
    for ten in ("TransferFeeAmount", "ImmutableOwner", "CpiGuard"):
        try:
            (ts, ls, vs), buoc = tim_phan_mo_rong(tlv, SO[ten])
            kq = f"type_start {ts}, length_start {ls}, value_start {vs}"
        except LoiTlv as e:
            kq, buoc = f"loi {e.args[0]}", e.args[1]
        dong.append(f"tim {ten} (loai {SO[ten]}): " + "; ".join(
            f"offset {o}: loai {t}" + (f", dai {d} -> offset {o + 4 + d}" if d is not None else f" ({g})")
            for o, t, d, g in buoc) + f" => {kq}")
    dem = tlv + bytes(4)
    try:
        tim_phan_mo_rong(dem, SO["CpiGuard"])
    except LoiTlv as e:
        dong.append(f"tim CpiGuard khi sau day mau con 4 byte 0: loi {e.args[0]} (gap loai 0 o offset {e.args[1][-1][0]})")
    (ts, ls, vs), _ = tim_phan_mo_rong(dem, SO["CpiGuard"], khoi_tao=True)
    dong.append(f"khoi tao CpiGuard tren cung day (init = true): ghi muc moi tai type_start {ts}")
    dong.append("cac muc cua day mau: " + "; ".join(f"{ten} (loai {t}) offset {o} dai {d}" for t, ten, o, d, _ in liet_ke_muc(tlv)))
    dong.append("do dai tai khoan = 165 + 1 + tong (4 + gia tri); dung 355 thi cong 2:")
    for cac_loai in (["TransferFeeConfig"], ["TransferFeeAmount"], ["ImmutableOwner", "TransferFeeAmount"],
                     ["ImmutableOwner", "TransferFeeAmount", "TransferHookAccount"],
                     ["TransferFeeConfig", "MintCloseAuthority", "PermanentDelegate", "DefaultAccountState"],):
        tong = H.ACCOUNT_LEN + 1 + sum(H.TLV_DAU + H.KT_MO_RONG[t] for t in cac_loai)
        dong.append(f"  {' + '.join(cac_loai)}: 165 + 1 + " + " + ".join(f"(4 + {H.KT_MO_RONG[t]})" for t in cac_loai)
                    + f" = {tong}" + (f" -> {do_dai_tai_khoan(cac_loai)} (tranh 355)" if tong == 355 else ""))
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
