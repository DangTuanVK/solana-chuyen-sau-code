"""Vùng đầu vào của một chương trình (ABI v1) và đường nhanh trong entrypoint của p-token: tính tay kiểm bằng Python.

Nguồn quy tắc:
  - bố cục: agave:program-runtime/src/serialization.rs:510-631 (serialize_parameters_for_abiv1) và
    sdk:program-entrypoint/src/lib.rs:397-501 (deserialize_account_info, deserialize);
  - mảng con trỏ tài khoản: SIMD-0449, serialization.rs:550-557 và 603-621 (cổng bật slot 476.064.000);
  - r2: SIMD-0321, agave:program-runtime/src/vm.rs:323-324;
  - đường nhanh: token:pinocchio/program/src/entrypoint.rs:41-98 (hằng số), 116-161 (TransferChecked), 171-211 (Transfer).

Hàm tuan_tu_hoa dựng lại vùng đầu vào theo ĐỊA CHỈ ẢO mà chương trình nhận được. Từ khi hai cổng
virtual_address_space_adjustments (epoch 1096) và account_data_direct_mapping (epoch 1097) bật, dữ liệu tài khoản không
còn được chép vào bộ đệm của runtime mà được ánh xạ thẳng; địa chỉ ảo của từng trường vẫn như cũ (serialization.rs:170-205),
nên các offset ở đây đúng cho cả hai chế độ. Không gọi mạng."""
import hang_so as H
import kich_ban as K
from giai_ma_token import ma_hoa_account, ma_hoa_mint, ma_hoa_multisig

MM_INPUT_START = 0x4_0000_0000


def can(n, moc=H.BPF_ALIGN):
    return (n + moc - 1) // moc * moc


def vi_tri(cac_do_dai):
    """Offset phần đầu (88 byte) của từng tài khoản không trùng có dữ liệu dài cac_do_dai[i], và offset của
    trường độ dài dữ liệu lệnh. Công thức: sau mỗi tài khoản cộng 88 + dữ liệu + 10.240, làm tròn lên bội 8, cộng 8
    (rent_epoch)."""
    off, kq = 8, []
    for dai in cac_do_dai:
        kq.append(off)
        off = can(off + H.DAU_TK + dai + H.DU_TRU) + 8
    return kq, off


def tk(khoa, chu, du_lieu=b"", lamports=K.LAMPORT_TK, ky=False, ghi=False, thuc_thi=False):
    return {"khoa": khoa, "chu": chu, "du_lieu": bytes(du_lieu), "lamports": lamports, "ky": ky, "ghi": ghi,
            "thuc_thi": thuc_thi}


def tuan_tu_hoa(tai_khoan, du_lieu_lenh, program_id, con_tro=True):
    """tai_khoan: danh sách dict (hàm tk) hoặc số nguyên i (tài khoản trùng với tài khoản thứ i).
    Trả về (bộ đệm, offset phần đầu từng tài khoản, offset dữ liệu lệnh, offset mảng con trỏ hoặc None)."""
    b = bytearray(len(tai_khoan).to_bytes(8, "little"))
    dau = []
    for t in tai_khoan:
        if isinstance(t, int):                                   # serialization.rs:594-598
            dau.append(dau[t])
            b += bytes([t]) + bytes(7)
            continue
        dau.append(len(b))
        b += bytes([H.NON_DUP_MARKER, t["ky"], t["ghi"], t["thuc_thi"]]) + bytes(4)     # :572-577
        b += t["khoa"] + t["chu"] + t["lamports"].to_bytes(8, "little")                 # :578-580
        b += len(t["du_lieu"]).to_bytes(8, "little") + t["du_lieu"]                     # :581-582
        b += bytes(H.DU_TRU)
        b += bytes(can(len(t["du_lieu"])) - len(t["du_lieu"]))                           # đệm tới bội 8
        b += ((1 << 64) - 1).to_bytes(8, "little")                                       # rent_epoch = u64::MAX, :583-584
    b += len(du_lieu_lenh).to_bytes(8, "little")                                         # :601
    o_lenh = len(b)
    b += du_lieu_lenh + program_id                                                       # :602, :606
    o_con_tro = None
    if con_tro:                                                                          # :608-617
        b += bytes(can(len(b)) - len(b))
        o_con_tro = len(b)
        for o in dau:
            b += (MM_INPUT_START + o).to_bytes(8, "little")
    return bytes(b), dau, o_lenh, o_con_tro


def u64(b, o):
    return int.from_bytes(b[o:o + 8], "little")


def duong_nhanh(b):
    """Chép các điều kiện của entrypoint.rs:116-211. Trả về (đường, lý do, danh sách offset tài khoản, dữ liệu lệnh)."""
    D = H.DUONG_NHANH
    if (b[0] == 4 and u64(b, D["ACCOUNT1_DATA_LEN"]) == H.ACCOUNT_LEN                    # :116-122
            and b[D["ACCOUNT2_HEADER_OFFSET"]] == H.NON_DUP_MARKER and u64(b, D["ACCOUNT2_DATA_LEN"]) == H.MINT_LEN
            and b[D["IX12_ACCOUNT3_HEADER_OFFSET"]] == H.NON_DUP_MARKER
            and u64(b, D["IX12_ACCOUNT3_DATA_LEN"]) == H.ACCOUNT_LEN
            and b[D["IX12_ACCOUNT4_HEADER_OFFSET"]] == H.NON_DUP_MARKER):
        off = D["IX12_EXPECTED_INSTRUCTION_DATA_LEN_OFFSET"] + can(u64(b, D["IX12_ACCOUNT4_DATA_LEN"]))   # :125-127
        if u64(b, off) >= H.DL_TOI_THIEU_12 and b[off + 8] == H.LENH["TransferChecked"]:          # :132-136
            return ("nhanh TransferChecked", f"do dai du lieu lenh doc tai 0x{off:x}",
                    [D["ACCOUNT1_HEADER_OFFSET"], D["ACCOUNT2_HEADER_OFFSET"], D["IX12_ACCOUNT3_HEADER_OFFSET"],
                     D["IX12_ACCOUNT4_HEADER_OFFSET"]], b[off + 9:off + 18])
        return "thuong", "4 tai khoan dung dang nhung du lieu lenh ngan hon 10 byte hoac byte dau khac 12", [], b""
    if (b[0] == 3 and u64(b, D["ACCOUNT1_DATA_LEN"]) == H.ACCOUNT_LEN                    # :171-175
            and b[D["ACCOUNT2_HEADER_OFFSET"]] == H.NON_DUP_MARKER and u64(b, D["ACCOUNT2_DATA_LEN"]) == H.ACCOUNT_LEN
            and b[D["IX3_ACCOUNT3_HEADER_OFFSET"]] == H.NON_DUP_MARKER):
        off = D["IX3_INSTRUCTION_DATA_LEN_OFFSET"] + can(u64(b, D["IX3_ACCOUNT3_DATA_LEN"]))      # :178-180
        if u64(b, off) >= H.DL_TOI_THIEU_3 and b[off + 8] == H.LENH["Transfer"]:                  # :183-187
            return ("nhanh Transfer", f"do dai du lieu lenh doc tai 0x{off:x}",
                    [D["ACCOUNT1_HEADER_OFFSET"], D["ACCOUNT2_HEADER_OFFSET"], D["IX3_ACCOUNT3_HEADER_OFFSET"]],
                    b[off + 9:off + 17])
        return "thuong", "3 tai khoan dung dang nhung du lieu lenh ngan hon 9 byte hoac byte dau khac 3", [], b""
    if b[0] not in (3, 4):
        return "thuong", f"so tai khoan = {b[0]}", [], b""
    return "thuong", "do dai du lieu hoac byte danh dau cua mot tai khoan khong khop", [], b""


# Tài khoản của ví dụ (kich_ban.py)
A = tk(K.TK_A, K.TOKEN, ma_hoa_account(K.MINT_X, K.NGUOI_BAN, K.SO_DU_A, K.UY_QUYEN_D, delegated_amount=K.HAN_MUC_D), ghi=True)
B = tk(K.TK_B, K.TOKEN, ma_hoa_account(K.MINT_X, K.NGUOI_MUA, K.SO_DU_B), ghi=True)
D = tk(K.UY_QUYEN_D, K.HE_THONG, b"", lamports=1_000_000, ky=True)
X = tk(K.MINT_X, K.TOKEN, ma_hoa_mint(K.NGUOI_BAN, 1_000, K.THAP_PHAN), lamports=K.LAMPORT_MINT)
DK = tk(K.DA_KY, K.TOKEN, ma_hoa_multisig(K.M_DA_KY, [K.KY_1, K.KY_2, K.KY_3]), lamports=3_361_680)
K1 = tk(K.KY_1, K.HE_THONG, ky=True)
B22 = tk(K.TK_B, K.TOKEN, ma_hoa_account(K.MINT_X, K.NGUOI_MUA, K.SO_DU_B) + bytes(22), ghi=True)
LENH_3 = bytes([3]) + K.SO_CHUYEN.to_bytes(8, "little")
LENH_12 = bytes([12]) + K.SO_CHUYEN.to_bytes(8, "little") + bytes([K.THAP_PHAN])


def in_ket_qua():
    dong = ["# Vung dau vao (ABI v1) va duong nhanh cua p-token: TINH TAY kiem bang Python (khong goi mang, khong chay may ao).",
            "# nguon: agave:program-runtime/src/serialization.rs:510-631; sdk:program-entrypoint/src/lib.rs:397-501;",
            "#        token:pinocchio/program/src/entrypoint.rs:41-98, 116-211; SIMD-0449, SIMD-0321.",
            "## 1. Cong thuc: tai khoan ke tiep = lam tron 8 (hien tai + 88 + du lieu + 10.240) + 8"]
    D_ = H.DUONG_NHANH
    (v3, o3), (v12, o12) = vi_tri([165, 165, 0]), vi_tri([165, 82, 165, 0])
    kiem = [("ACCOUNT1_HEADER_OFFSET", v3[0], "sau 8 byte so tai khoan"),
            ("ACCOUNT1_DATA_LEN", v3[0] + 80, "phan dau thu nhat + 80"),
            ("ACCOUNT2_HEADER_OFFSET", v3[1], "8 + 88 + 165 + 10.240 = 10.501 -> 10.504 -> + 8"),
            ("ACCOUNT2_DATA_LEN", v3[1] + 80, ""),
            ("IX3_ACCOUNT3_HEADER_OFFSET", v3[2], "Transfer: hai tai khoan 165 byte dung truoc"),
            ("IX3_ACCOUNT3_DATA_LEN", v3[2] + 80, ""),
            ("IX3_INSTRUCTION_DATA_LEN_OFFSET", o3, "Transfer: tai khoan thu ba khong co du lieu"),
            ("IX12_ACCOUNT3_HEADER_OFFSET", v12[2], "TransferChecked: sau 165 va 82 byte"),
            ("IX12_ACCOUNT3_DATA_LEN", v12[2] + 80, ""),
            ("IX12_ACCOUNT4_HEADER_OFFSET", v12[3], ""),
            ("IX12_ACCOUNT4_DATA_LEN", v12[3] + 80, ""),
            ("IX12_EXPECTED_INSTRUCTION_DATA_LEN_OFFSET", o12, "TransferChecked: tai khoan thu tu khong co du lieu")]
    for ten, tinh, ghi_chu in kiem:
        if tinh != D_[ten]:
            raise SystemExit(f"LECH {ten}: cong thuc cho 0x{tinh:x}, ma ghi 0x{D_[ten]:x}")
        dong.append(f"{ten} | tinh 0x{tinh:04x} = {H.cham(tinh)} | ma 0x{D_[ten]:04x} [{H.nguon(ten)}] | khop"
                    + (f" | {ghi_chu}" if ghi_chu else ""))
    dong.append("ca 12 hang so cua entrypoint.rs:41-98 khop cong thuc. Chu y: IX12_ACCOUNT3_DATA_LEN va "
                "IX3_ACCOUNT3_HEADER_OFFSET cung bang 0x5218 (trung so, khac nghia).")
    dong.append("tung buoc cho ACCOUNT2_HEADER_OFFSET: 8 + 88 = 96 (dau du lieu); 96 + 165 = 261; 261 + 10.240 = 10.501; "
                f"lam tron len boi 8 = {can(10501)}; + 8 (rent_epoch) = {can(10501) + 8} = 0x{can(10501) + 8:x}")
    dong.append("tung buoc cho IX12_ACCOUNT3_HEADER_OFFSET: 10.512 + 88 + 82 + 10.240 = 20.922; lam tron = "
                f"{can(20922)}; + 8 = {can(20922) + 8} = 0x{can(20922) + 8:x}")

    dong.append("## 2. Dung vung dau vao cua vi du (D chuyen 30 tu A sang B) va thu dieu kien duong nhanh")
    truong_hop = [
        ("Transfer [A, B, D], du lieu 03 + u64(30)", [A, B, D], LENH_3),
        ("TransferChecked [A, mint X, B, D], du lieu 0c + u64(30) + 06", [A, X, B, D], LENH_12),
        ("Transfer [A, B, multisig 355 byte] (thieu khoa ky: chi de xem offset)", [A, B, DK], LENH_3),
        ("Transfer tu chuyen [A, A, D]: tai khoan thu hai la ban trung", [A, 0, D], LENH_3),
        ("Transfer [A, B, multisig, K1] (4 tai khoan)", [A, B, DK, K1], LENH_3),
        ("Transfer [A, B dai 187 byte, D] (dich khong phai 165 byte)", [A, B22, D], LENH_3),
        ("Approve [A, D, nguoi ban] (so lenh 4)", [A, D, tk(K.NGUOI_BAN, K.HE_THONG, ky=True)], bytes([4]) + (30).to_bytes(8, "little")),
        ("Transfer [A, B, D] voi du lieu chi 5 byte", [A, B, D], bytes([3, 30, 0, 0, 0])),
    ]
    for ten, ds, lenh in truong_hop:
        buf, dau, o_lenh, o_ct = tuan_tu_hoa(ds, lenh, K.TOKEN)
        duong, ly_do, tks, dl = duong_nhanh(buf)
        dong.append(f"{ten}:")
        dong.append(f"  vung dau vao {H.cham(len(buf))} byte; phan dau tai khoan o " + ", ".join(f"0x{o:x}" for o in dau)
                    + f"; do dai du lieu lenh o 0x{o_lenh - 8:x}; du lieu lenh o 0x{o_lenh:x} (r2 = 0x{MM_INPUT_START + o_lenh:x}); "
                    f"program_id o 0x{o_lenh + len(lenh):x}; mang con tro (SIMD-0449) o 0x{o_ct:x}")
        dong.append(f"  -> duong {duong}: {ly_do}" + (f"; du lieu trao cho ham xu ly: {dl.hex(' ')}" if dl else ""))
        if tks and tks != dau:
            raise SystemExit("LECH: offset tai khoan cua duong nhanh khac offset that")
    buf, dau, o_lenh, o_ct = tuan_tu_hoa([A, B, D], LENH_3, K.TOKEN)
    dong.append("## 3. Vai byte cua vung dau vao Transfer [A, B, D] (offset: gia tri)")
    for o, n, y in [(0, 8, "so tai khoan = 3"), (8, 4, "tai khoan 1: 0xff (khong trung), is_signer 0, is_writable 1, executable 0"),
                    (0x58, 8, "do dai du lieu tai khoan 1 = 165 (ACCOUNT1_DATA_LEN)"), (0x60 + 64, 8, "amount cua A = 100 (du lieu bat dau o 0x60)"),
                    (0x2908, 8, "rent_epoch cua tai khoan 1 = u64::MAX"), (0x2910, 4, "tai khoan 2 (B)"),
                    (0x2960, 8, "do dai du lieu tai khoan 2 = 165"), (0x5218, 4, "tai khoan 3 (D): is_signer 1"),
                    (0x5268, 8, "do dai du lieu tai khoan 3 = 0"), (0x7a78, 8, "do dai du lieu lenh = 9"),
                    (0x7a80, 9, "du lieu lenh: 03 + u64(30)"), (0x7a89, 4, "4 byte dau cua program_id (Tokenkeg...)"),
                    (o_ct, 8, "con tro tai khoan 1 = 0x400000008"), (o_ct + 8, 8, "con tro tai khoan 2 = 0x400002910"),
                    (o_ct + 16, 8, "con tro tai khoan 3 = 0x400005218")]:
        dong.append(f"  0x{o:04x}: {buf[o:o + n].hex(' ')}   {y}")
    dong.append(f"  program_id ket thuc o 0x{o_lenh + 9 + 32:x}; dem {o_ct - (o_lenh + 41)} byte toi boi 8; mang con tro o 0x{o_ct:x}; "
                f"tong {H.cham(len(buf))} byte")
    dong.append("## 4. Bai toan co loi giai 1: TransferChecked voi cac tai khoan dai 165, 82, 165 byte")
    dong.append(f"  phan dau tai khoan: " + ", ".join(f"thu {i + 1} o 0x{o:x} ({H.cham(o)})" for i, o in enumerate(v12))
                + f"; do dai du lieu lenh o 0x{o12:x} ({H.cham(o12)}) khi tai khoan thu tu khong co du lieu")
    dong.append(f"  neu tai khoan thu tu la multisig 355 byte: 0x{o12:x} + lam tron 8 (355) = 0x{o12:x} + {can(355)} = 0x{o12 + can(355):x}")
    dong.append("## 5. Kich thuoc vung dau vao theo so tai khoan token 165 byte (moi tai khoan chiem 88 + 165 + 10.240 + 3 + 8 = 10.504 byte)")
    for n in (1, 3, 4, 6, 16, 64):
        _, het = vi_tri([165] * n)
        dong.append(f"  {n} tai khoan: du lieu lenh bat dau o offset {H.cham(het + 8)}")
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
