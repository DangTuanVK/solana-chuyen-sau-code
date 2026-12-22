"""MÔ PHỎNG CỦA SÁCH: các phép kiểm của p-token khi chuyển token, kiểm chữ ký, xử lý Batch và đóng tài khoản.

Đây là bản chép thuật toán sang Python để chạy tay ví dụ của chương, KHÔNG phải mã của p-token và không đo CU. Thứ tự
phép kiểm và mã lỗi chép theo:
  - process_transfer    token:pinocchio/program/src/processor/shared/transfer.rs:15-192
  - validate_owner      token:pinocchio/program/src/processor/mod.rs:109-152
  - check_account_owner token:pinocchio/program/src/processor/mod.rs:91-97
  - load, load_unchecked token:pinocchio/interface/src/state/mod.rs:49-80
  - process_batch       token:pinocchio/program/src/processor/batch.rs:15-110
  - process_close_account token:pinocchio/program/src/processor/close_account.rs:15-62
  - phân nhánh lệnh     token:pinocchio/program/src/entrypoint.rs:243-259, 286-381
Hai phần KHÔNG thuộc p-token được mô hình hóa tối thiểu: (1) runtime từ chối lệnh nếu dữ liệu của một tài khoản không do
chương trình sở hữu bị sửa (InstructionError::ExternalAccountDataModified, Chương 5; mô hình kiểm sau khi lệnh chạy xong,
còn Agave v4.5.0 với ánh xạ trực tiếp báo lỗi ngay tại lệnh ghi); (2) một lệnh lỗi thì mọi thay đổi của lệnh bị hủy. Hai AccountInfo "trỏ cùng tài khoản" được mô hình bằng cùng một đối tượng Python.
Mã lỗi in kèm số theo hang_so.py (đọc lại từ mã). Số liệu là kịch bản minh họa của kich_ban.py. Không gọi mạng."""
import copy

import hang_so as H
import kich_ban as K
from du_lieu_lenh import batch, close_account, transfer, transfer_checked
from giai_ma_token import giai_ma_account, ma_hoa_account, ma_hoa_mint, ma_hoa_multisig


class Loi(Exception):
    """Lỗi do chương trình trả về; args[0] là tên biến thể."""


class LoiRuntime(Exception):
    """Lỗi do runtime trả về sau khi chương trình chạy xong."""


class TK:
    def __init__(self, khoa, chu, du_lieu=b"", lamports=0, ky=False, ghi=True):
        self.khoa, self.chu, self.du_lieu, self.lamports = khoa, chu, bytearray(du_lieu), lamports
        self.ky, self.ghi = ky, ghi

    def nhu_ky(self, ky=True):
        """Bản sao nông cùng tài khoản nhưng khác cờ is_signer (cờ thuộc về lệnh, không thuộc tài khoản)."""
        t = copy.copy(self)
        t.ky = ky
        return t


def _trang_thai(b):
    if b[108] > 2:                                   # AccountState::try_from, account_state.rs:24-28
        raise Loi("InvalidAccountData")
    return b[108]


def load_account(tk):
    """load::<Account>: độ dài đúng 165 (state/mod.rs:76-78), sau đó đã khởi tạo (:52-56)."""
    if len(tk.du_lieu) != H.ACCOUNT_LEN:
        raise Loi("InvalidAccountData")
    if _trang_thai(tk.du_lieu) == 0:
        raise Loi("UninitializedAccount")
    return tk.du_lieu


def load_khac(tk, dai, vi_tri_khoi_tao):
    """load::<Mint> hoặc load::<Multisig>: is_initialized là 0 (chưa), 1 (rồi), giá trị khác là dữ liệu hỏng."""
    if len(tk.du_lieu) != dai:
        raise Loi("InvalidAccountData")
    if tk.du_lieu[vi_tri_khoi_tao] > 1:
        raise Loi("InvalidAccountData")
    if tk.du_lieu[vi_tri_khoi_tao] == 0:
        raise Loi("UninitializedAccount")
    return tk.du_lieu


def u64(b, o):
    return int.from_bytes(b[o:o + 8], "little")


def dat_u64(b, o, n):
    b[o:o + 8] = n.to_bytes(8, "little")


def check_account_owner(tk):                         # processor/mod.rs:91-97
    if tk.chu != K.TOKEN:
        raise Loi("IncorrectProgramId")


def validate_owner(chu_mong_doi, tk_quyen, cac_tk_ky, vet=None):
    """processor/mod.rs:109-152. vet (nếu có) nhận từng bước của vòng lặp multisig để in chạy tay."""
    if chu_mong_doi != tk_quyen.khoa:                                            # :114
        raise Loi("OwnerMismatch")
    if len(tk_quyen.du_lieu) == H.MULTISIG_LEN and tk_quyen.chu in (K.TOKEN, K.TOKEN_2022):   # :118-121
        ms = load_khac(tk_quyen, H.MULTISIG_LEN, 2)                              # :128
        m, n = ms[0], ms[1]
        so_ky, khop = 0, [False] * H.MAX_SIGNERS                                  # :130-131
        for i, tk_ky in enumerate(cac_tk_ky):                                    # :133
            for vt in range(n):                                                  # :134
                khoa = bytes(ms[3 + 32 * vt:35 + 32 * vt])
                if khoa == tk_ky.khoa and not khop[vt]:                          # :135
                    if not tk_ky.ky:                                             # :136
                        if vet is not None:
                            vet.append(f"tai khoan {i + 1} ({K.ten(tk_ky.khoa)}) khop vi tri {vt}, KHONG ky -> loi ngay")
                        raise Loi("MissingRequiredSignature")                    # :137
                    khop[vt] = True                                              # :139
                    so_ky += 1                                                   # :140
                    if vet is not None:
                        vet.append(f"tai khoan {i + 1} ({K.ten(tk_ky.khoa)}) khop vi tri {vt}, co ky -> matched = "
                                   f"{[int(x) for x in khop[:n]]}, num_signers = {so_ky}")
                elif khoa == tk_ky.khoa and vet is not None:
                    vet.append(f"tai khoan {i + 1} ({K.ten(tk_ky.khoa)}) khop vi tri {vt} nhung vi tri da tinh -> bo qua")
            if vet is not None and all(bytes(ms[3 + 32 * vt:35 + 32 * vt]) != tk_ky.khoa for vt in range(n)):
                vet.append(f"tai khoan {i + 1} ({K.ten(tk_ky.khoa)}) khong thuoc {n} khoa -> bo qua")
        if so_ky < m:                                                            # :144
            if vet is not None:
                vet.append(f"num_signers = {so_ky} < m = {m} -> loi")
            raise Loi("MissingRequiredSignature")                                # :145
    elif not tk_quyen.ky:                                                        # :147
        raise Loi("MissingRequiredSignature")                                    # :148


def process_transfer(cac_tk, so_luong, thap_phan=None, vet=None):
    """shared/transfer.rs:15-192; thap_phan khác None là TransferChecked. Trả về None; ném Loi khi một phép kiểm trượt."""
    def b(n, mo_ta):
        if vet is not None:
            vet.append(f"buoc {n}: {mo_ta}")
    # Bước 1: đủ tài khoản (:23-55)
    can_co = 4 if thap_phan is not None else 3
    if len(cac_tk) < can_co:
        raise Loi("NotEnoughAccountKeys")
    if thap_phan is not None:
        nguon, tk_mint, dich, quyen, con_lai = cac_tk[0], cac_tk[1], cac_tk[2], cac_tk[3], cac_tk[4:]
    else:
        nguon, tk_mint, dich, quyen, con_lai = cac_tk[0], None, cac_tk[1], cac_tk[2], cac_tk[3:]
    b(1, f"{len(cac_tk)} tai khoan, can {can_co}")
    # Bước 2: nạp tài khoản nguồn (:61-62)
    s = load_account(nguon)
    b(2, f"nguon dai 165 byte, state = {s[108]}, amount = {u64(s, 64)}")
    # Bước 3: tự chuyển? (:67, so con trỏ)
    tu_chuyen = nguon is dich
    b(3, f"self_transfer = {tu_chuyen}")
    # Bước 4: đóng băng, số dư, mint (:82-112)
    if tu_chuyen:
        if s[108] == 2:
            raise Loi("AccountFrozen")                                           # :83-85
        if u64(s, 64) < so_luong:
            raise Loi("InsufficientFunds")                                       # :87-90
        con = u64(s, 64) - so_luong
        b("4a", f"tu chuyen: nguon khong dong bang, so du du; remaining_amount = {con}")
    else:
        d = load_account(dich)                                                   # :95-96
        if s[108] == 2 or d[108] == 2:
            raise Loi("AccountFrozen")                                           # :98-100
        if u64(s, 64) < so_luong:
            raise Loi("InsufficientFunds")                                       # :102-105
        con = u64(s, 64) - so_luong
        if s[0:32] != d[0:32]:
            raise Loi("MintMismatch")                                            # :107-109
        b("4b", f"dich da khoi tao, hai tai khoan khong dong bang, {u64(s, 64)} - {so_luong} = {con}, cung mint")
    # Bước 5: mint và số chữ số thập phân (:116-128)
    if tk_mint is not None:
        if tk_mint.khoa != bytes(s[0:32]):
            raise Loi("MintMismatch")                                            # :117-119
        mint = load_khac(tk_mint, H.MINT_LEN, 45)                                # :123
        if thap_phan != mint[44]:
            raise Loi("MintDecimalsMismatch")                                    # :125-127
        b(5, f"khoa mint khop, decimals = {mint[44]}")
    else:
        b(5, "Transfer khong kem mint: bo qua")
    # Bước 6: quyền (:132-151)
    delegate = bytes(s[76:108]) if s[72] == 1 else None
    if delegate is not None and delegate == quyen.khoa:                          # :132
        validate_owner(quyen.khoa, quyen, con_lai)                               # :134
        if u64(s, 121) < so_luong:
            raise Loi("InsufficientFunds")                                       # :136-139
        han_muc = u64(s, 121) - so_luong
        if not tu_chuyen:                                                        # :141
            dat_u64(s, 121, han_muc)                                             # :142
            if han_muc == 0:
                s[72] = 0                                                        # :144-146 clear_delegate: chỉ xóa byte thẻ
        b("6a", f"quyen la delegate, da ky; delegated_amount con {han_muc}"
          + ("; khong ghi vi tu chuyen" if tu_chuyen else ("; xoa delegate" if han_muc == 0 else "")))
    else:
        validate_owner(bytes(s[32:64]), quyen, con_lai)                          # :150
        b("6b", "quyen la owner cua tai khoan nguon, da ky")
    # Bước 7: không ghi thì tự kiểm chủ sở hữu, có ghi thì ghi (:153-173)
    if tu_chuyen or so_luong == 0:
        check_account_owner(nguon)                                               # :156
        check_account_owner(dich)                                                # :157
        b("7a", "khong ghi so du (tu chuyen hoac so luong 0): hai tai khoan deu do chuong trinh Token so huu")
    else:
        dat_u64(s, 64, con)                                                      # :161
        d = dich.du_lieu                                                         # :167-169 (load_mut_unchecked)
        dat_u64(d, 64, u64(d, 64) + so_luong)                                    # :172
        b("7b", f"ghi so du: nguon = {con}, dich = {u64(d, 64)}")
        # Bước 8: SOL bọc (:174-188)
        if s[109] == 1:
            nguon.lamports -= so_luong                                           # :179
            dich.lamports += so_luong                                            # :187
            b(8, f"nguon la SOL boc: chuyen {so_luong} lamport")
        else:
            b(8, "khong phai SOL boc: khong chuyen lamport")


def process_close_account(cac_tk):
    """close_account.rs:15-62."""
    if len(cac_tk) < 3:
        raise Loi("NotEnoughAccountKeys")                                        # :16-19
    nguon, dich, quyen, con_lai = cac_tk[0], cac_tk[1], cac_tk[2], cac_tk[3:]
    if nguon is dich:
        raise Loi("InvalidAccountData")                                          # :24-25
    s = load_account(nguon)                                                      # :29-30
    if s[109] != 1 and u64(s, 64) != 0:
        raise Loi("NonNativeHasBalance")                                         # :32-34
    co_quyen = bytes(s[133:165]) if s[129] == 1 else bytes(s[32:64])             # :36-38
    if bytes(s[32:64]) not in (K.HE_THONG, K.INCINERATOR):                       # :40
        validate_owner(co_quyen, quyen, con_lai)                                 # :42
    elif dich.khoa != K.INCINERATOR:
        raise Loi("InvalidAccountData")                                          # :43-45
    dich.lamports += nguon.lamports                                              # :56
    nguon.lamports, nguon.chu, nguon.du_lieu = 0, K.HE_THONG, bytearray()        # :58 close_unchecked: xóa 48 byte
    # (owner, lamports, data_len) đứng ngay trước dữ liệu; pinocchio 0.9.3 src/account_info.rs:633-642


def inner_process_instruction(cac_tk, du_lieu):
    """entrypoint.rs:286-381 và 389-502, chỉ các lệnh mô phỏng này cài: 3, 9, 12. Lệnh khác có trong p-token được báo
    là ngoài phạm vi; số lệnh không tồn tại (kể cả 255) trả InvalidInstruction."""
    if len(du_lieu) == 0:
        raise Loi("InvalidInstruction")                                          # :290-292
    so, than = du_lieu[0], du_lieu[1:]
    if so == 3:
        if len(than) < 8:
            raise Loi("InvalidInstruction")                                      # unpack_amount, mod.rs:212-220
        return process_transfer(cac_tk, int.from_bytes(than[:8], "little"))
    if so == 12:
        if len(than) < 9:
            raise Loi("InvalidInstruction")                                      # mod.rs:224-236
        return process_transfer(cac_tk, int.from_bytes(than[:8], "little"), than[8])
    if so == 9:
        return process_close_account(cac_tk)
    if so in H.LENH.values() and so != 255:
        raise NotImplementedError(f"lenh {so} co trong p-token nhung ngoai pham vi mo phong")
    raise Loi("InvalidInstruction")                                              # :500


def process_batch(cac_tk, du_lieu, vet=None):
    """batch.rs:15-110; du_lieu là phần sau byte 255."""
    i = 0
    while True:
        i += 1
        if len(du_lieu) < H.IX_HEADER_SIZE:
            raise Loi("InvalidInstruction")                                      # :19-22
        so_tk, het = du_lieu[0], H.IX_HEADER_SIZE + du_lieu[1]                   # :27-28
        if len(du_lieu) < het or het == H.IX_HEADER_SIZE:
            raise Loi("InvalidInstruction")                                      # :30-32
        if len(cac_tk) < so_tk:
            raise Loi("NotEnoughAccountKeys")                                    # :34-36
        tk_con, dl_con = cac_tk[:so_tk], du_lieu[H.IX_HEADER_SIZE:het]           # :42-47
        so = dl_con[0]                                                           # :56
        kiem = []
        if so in (3, 7, 8, 14, 15):                                              # :63-69
            kiem = [0, 1]
        elif so == 12:                                                           # :71-77
            kiem = [0, 2]
        elif 4 <= so <= 13 or so in (22, 38, 45):                                # :88-93
            kiem = [0]
        if kiem and len(tk_con) <= max(kiem):
            raise Loi("NotEnoughAccountKeys")                                    # :64-66, 72-74, 89-91
        for k in kiem:
            check_account_owner(tk_con[k])
        if vet is not None:
            vet.append(f"lenh con {i}: {so_tk} tai khoan [{', '.join(K.ten(t.khoa) for t in tk_con)}], du lieu "
                       f"{bytes(dl_con).hex(' ')}; kiem chu so huu tai khoan o vi tri {kiem}")
        inner_process_instruction(tk_con, dl_con)                                # :98
        if het == len(du_lieu):
            return                                                               # :100-103
        cac_tk, du_lieu = cac_tk[so_tk:], du_lieu[het:]                          # :105-106


def process_instruction(cac_tk, du_lieu, vet=None):
    """entrypoint.rs:243-259."""
    if len(du_lieu) == 0:
        raise Loi("InvalidInstruction")
    if du_lieu[0] == 255:
        return process_batch(cac_tk, du_lieu[1:], vet)
    return inner_process_instruction(cac_tk, du_lieu)


def thuc_thi(cac_tk, du_lieu, vet=None):
    """Một lệnh cấp giao dịch gửi tới chương trình Token trong mô hình: chạy process_instruction, sau đó áp hai quy tắc
    của runtime. Trả về chuỗi kết quả; khi lỗi, trạng thái mọi tài khoản được khôi phục."""
    doc_nhat = {id(t): t for t in cac_tk}.values()
    truoc = {id(t): (bytes(t.du_lieu), t.lamports, t.chu) for t in doc_nhat}
    try:
        process_instruction(cac_tk, du_lieu, vet)
        for t in doc_nhat:
            du_lieu_cu, lamport_cu, chu_cu = truoc[id(t)]
            if chu_cu != K.TOKEN and bytes(t.du_lieu) != du_lieu_cu:
                raise LoiRuntime("ExternalAccountDataModified")
        if sum(t.lamports for t in doc_nhat) != sum(v[1] for v in truoc.values()):
            raise LoiRuntime("UnbalancedInstruction")
        return "thanh cong"
    except (Loi, LoiRuntime) as e:
        for t in doc_nhat:
            t.du_lieu, t.lamports, t.chu = bytearray(truoc[id(t)][0]), truoc[id(t)][1], truoc[id(t)][2]
        if isinstance(e, LoiRuntime):
            return (f"runtime tu choi: InstructionError::{e.args[0]} (chuong trinh khong tra loi; voi anh xa truc tiep du "
                    "lieu tai khoan, loi phat sinh ngay tai lenh ghi)")
        return "loi " + H.ma_loi(e.args[0])


def kich_ban():
    """Bộ tài khoản của ví dụ: mỗi lần gọi dựng mới."""
    t = {
        "A": TK(K.TK_A, K.TOKEN, ma_hoa_account(K.MINT_X, K.NGUOI_BAN, K.SO_DU_A, K.UY_QUYEN_D, delegated_amount=K.HAN_MUC_D), K.LAMPORT_TK),
        "B": TK(K.TK_B, K.TOKEN, ma_hoa_account(K.MINT_X, K.NGUOI_MUA, K.SO_DU_B), K.LAMPORT_TK),
        "YM": TK(K.TK_Y_MUA, K.TOKEN, ma_hoa_account(K.MINT_Y, K.NGUOI_MUA, K.SO_Y), K.LAMPORT_TK),
        "YB": TK(K.TK_Y_BAN, K.TOKEN, ma_hoa_account(K.MINT_Y, K.NGUOI_BAN, 0), K.LAMPORT_TK),
        "X": TK(K.MINT_X, K.TOKEN, ma_hoa_mint(K.NGUOI_BAN, 1_000, K.THAP_PHAN), K.LAMPORT_MINT, ghi=False),
        "D": TK(K.UY_QUYEN_D, K.HE_THONG, b"", 1_000_000, ky=True, ghi=False),
        "ban": TK(K.NGUOI_BAN, K.HE_THONG, b"", 1_000_000, ky=True, ghi=False),
        "mua": TK(K.NGUOI_MUA, K.HE_THONG, b"", 1_000_000, ky=True, ghi=False),
        "la": TK(K.NGUOI_LA, K.HE_THONG, b"", 1_000_000, ky=True, ghi=False),
        "DK": TK(K.DA_KY, K.TOKEN, ma_hoa_multisig(K.M_DA_KY, [K.KY_1, K.KY_2, K.KY_3]), 3_361_680, ghi=False),
        "k1": TK(K.KY_1, K.HE_THONG, ky=True, ghi=False), "k2": TK(K.KY_2, K.HE_THONG, ky=True, ghi=False),
        "k3": TK(K.KY_3, K.HE_THONG, ky=True, ghi=False),
    }
    return t


def tom_tat(tk):
    if len(tk.du_lieu) != H.ACCOUNT_LEN:
        return f"{K.ten(tk.khoa)}: {len(tk.du_lieu)} byte, chu {K.ten(tk.chu)}, {H.cham(tk.lamports)} lamport"
    a = giai_ma_account(bytes(tk.du_lieu))
    return (f"{K.ten(tk.khoa)}: amount {a['amount']}, delegate {K.ten(a['delegate']) if a['delegate'] else 'None'}, "
            f"delegated_amount {a['delegated_amount']}, state {a['state']}")


def in_ket_qua():
    dong = ["# MO PHONG CUA SACH (Python) cac phep kiem cua p-token; khong phai ma cua p-token, khong do CU.",
            "# nguon thu tu phep kiem va ma loi: token:pinocchio/program/src/processor/shared/transfer.rs:15-192; processor/mod.rs:91-152;",
            "#   processor/batch.rs:15-110; processor/close_account.rs:15-62; entrypoint.rs:243-381. So lieu: kich_ban.py (minh hoa).",
            "# Ma loi: TokenError::X (Custom n) la ProgramError::Custom(n); ProgramError::Y (dung san n) la bien the dung san.",
            "## 1. Chay tay: D (delegate, han muc 30) chuyen 30 tu A (100 X) sang B (5 X)"]
    t = kich_ban()
    dong.append("truoc: " + tom_tat(t["A"]) + " | " + tom_tat(t["B"]))
    vet = []
    process_transfer([t["A"], t["B"], t["D"]], K.SO_CHUYEN, vet=vet)
    dong += ["  " + v for v in vet]
    dong.append("sau:   " + tom_tat(t["A"]) + " | " + tom_tat(t["B"]))
    a = giai_ma_account(bytes(t["A"].du_lieu))
    if (a["amount"], a["delegated_amount"], a["delegate"]) != (70, 0, None) or u64(t["B"].du_lieu, 64) != 35:
        raise SystemExit("LECH: ket qua vi du A/D khac 70 / 0 / None")
    dong.append(f"byte 72-107 cua A sau khi xoa delegate: the = {bytes(t['A'].du_lieu[72:76]).hex(' ')}, 32 byte khoa van la "
                f"{K.ten(bytes(t['A'].du_lieu[76:108]))} (clear_delegate chi dat byte the ve 0, account.rs:79-81)")

    dong.append("## 2. Cac nhanh loi cua process_transfer (moi dong dung lai kich ban ban dau)")
    dong.append("# truong hop | ket qua | buoc")

    def thu(mo_ta, lam, buoc):
        t = kich_ban()
        cac_tk, dl = lam(t)
        dong.append(f"{mo_ta} | {thuc_thi(cac_tk, dl)} | {buoc}")
        return t
    thu("Transfer chi co 2 tai khoan", lambda t: ([t["A"], t["B"]], transfer(30)), 1)

    def cat_ngan(t):
        t["A"].du_lieu = t["A"].du_lieu[:164]
        return [t["A"], t["B"], t["D"]], transfer(30)
    thu("A dai 164 byte", cat_ngan, 2)

    def chua_khoi_tao(t):
        t["A"].du_lieu[108] = 0
        return [t["A"], t["B"], t["D"]], transfer(30)
    thu("A co state = 0", chua_khoi_tao, 2)

    def dong_bang(t):
        t["B"].du_lieu[108] = 2
        return [t["A"], t["B"], t["D"]], transfer(1_000)
    thu("B bi dong bang va so luong 1.000 > so du (loi nao truoc)", dong_bang, "4b")
    thu("D chuyen 101 (vuot so du 100)", lambda t: ([t["A"], t["B"], t["D"]], transfer(101)), "4b")
    thu("dich la tai khoan cua mint Y", lambda t: ([t["A"], t["YB"], t["D"]], transfer(30)), "4b")
    thu("TransferChecked voi tai khoan mint la MINT_Y (khoa sai)",
        lambda t: ([t["A"], TK(K.MINT_Y, K.TOKEN, t["X"].du_lieu), t["B"], t["D"]], transfer_checked(30, 6)), 5)
    thu("TransferChecked voi decimals = 9 (mint ghi 6)", lambda t: ([t["A"], t["X"], t["B"], t["D"]], transfer_checked(30, 9)), 5)
    thu("TransferChecked dung (decimals = 6)", lambda t: ([t["A"], t["X"], t["B"], t["D"]], transfer_checked(30, 6)), "-")
    thu("D co mat nhung khong ky", lambda t: ([t["A"], t["B"], t["D"].nhu_ky(False)], transfer(30)), "6a")
    thu("D chuyen 31 (vuot han muc 30, khong vuot so du)", lambda t: ([t["A"], t["B"], t["D"]], transfer(31)), "6a")
    thu("NGUOI_LA ky (khong phai delegate, khong phai owner)", lambda t: ([t["A"], t["B"], t["la"]], transfer(30)), "6b")
    thu("NGUOI_BAN (owner) co mat nhung khong ky", lambda t: ([t["A"], t["B"], t["ban"].nhu_ky(False)], transfer(30)), "6b")
    thu("NGUOI_BAN (owner) ky, chuyen 100", lambda t: ([t["A"], t["B"], t["ban"]], transfer(100)), "-")
    t = thu("D tu chuyen 30 tu A sang A", lambda t: ([t["A"], t["A"], t["D"]], transfer(30)), "-")
    dong.append("  sau tu chuyen: " + tom_tat(t["A"]) + " (han muc KHONG bi tru: transfer.rs:141)")
    thu("D tu chuyen 31 tu A sang A (vuot han muc)", lambda t: ([t["A"], t["A"], t["D"]], transfer(31)), "6a")

    def gia(t, so_luong, dich_gia=False):
        gia_a = TK(K.NGUOI_LA, K.KY_QUY, ma_hoa_account(K.MINT_X, K.NGUOI_LA, 1_000_000), K.LAMPORT_TK)
        return [gia_a, t["B"], t["la"]], transfer(so_luong)
    thu("nguon GIA (165 byte, do chuong trinh khac so huu, amount 1.000.000), chuyen 0", lambda t: gia(t, 0), "7a")
    thu("nguon GIA, chuyen 30 (co ghi)", lambda t: gia(t, 30), "7b roi runtime")
    thu("nguon GIA tu chuyen 30", lambda t: (lambda g: ([g, g, t["la"]], transfer(30)))(
        TK(K.NGUOI_LA, K.KY_QUY, ma_hoa_account(K.MINT_X, K.NGUOI_LA, 1_000_000), K.LAMPORT_TK)), "7a")
    dong.append("thu tu phep kiem quyet dinh ma loi: dong bang (17) truoc so du (1); so du (1) truoc mint (3); mint/decimals truoc quyen.")

    dong.append("## 3. validate_owner voi multisig 2-trong-3 (DA_KY: m = 2, n = 3, khoa KY_1, KY_2, KY_3; 99 byte dung trong 355)")
    t0 = kich_ban()
    dong.append(f"du lieu multisig: 3 byte dau {bytes(t0['DK'].du_lieu[:3]).hex(' ')} (m, n, is_initialized); "
                f"3 + 3 x 32 = 99 byte co nghia, {355 - 99} byte con lai bang 0: {not any(t0['DK'].du_lieu[99:])}")
    ket = []
    for nhan, chon in [
            ("(a) KY_1 va KY_2 cung ky", lambda t: [t["k1"], t["k2"]]),
            ("(b) KY_1 xuat hien hai lan (deu ky)", lambda t: [t["k1"], t["k1"]]),
            ("(c) KY_1 ky, KY_2 co mat nhung khong ky", lambda t: [t["k1"], t["k2"].nhu_ky(False)]),
            ("(d) KY_1 ky va NGUOI_LA ky", lambda t: [t["k1"], t["la"]]),
            ("(e) ca ba khoa ky", lambda t: [t["k1"], t["k2"], t["k3"]]),
            ("(f) KY_2 khong ky dung truoc, KY_1 va KY_3 ky", lambda t: [t["k2"].nhu_ky(False), t["k1"], t["k3"]]),
            ("(g) khong kem tai khoan ky nao", lambda t: [])]:
        t = kich_ban()
        vet = []
        try:
            validate_owner(K.DA_KY, t["DK"], chon(t), vet)
            kq = "dat"
        except Loi as e:
            kq = "loi " + H.ma_loi(e.args[0])
        ket.append(kq)
        dong.append(f"{nhan}: {kq}")
        dong += ["    " + v for v in vet]
    if not (ket[0] == "dat" and "MissingRequiredSignature" in ket[1] and "MissingRequiredSignature" in ket[2]):
        raise SystemExit("LECH: ba truong hop multisig cua dan y")
    for nhan, sua in [("multisig do Token-2022 so huu, KY_1 va KY_2 ky", lambda tk: setattr(tk, "chu", K.TOKEN_2022)),
                      ("tai khoan 355 byte do chuong trinh khac (KY_QUY) so huu, KY_1 va KY_2 ky", lambda tk: setattr(tk, "chu", K.KY_QUY)),
                      ("multisig co is_initialized = 0", lambda tk: tk.du_lieu.__setitem__(2, 0)),
                      ("khoa mong doi la NGUOI_BAN nhung tai khoan quyen la DA_KY", None)]:
        t = kich_ban()
        try:
            if sua:
                sua(t["DK"])
                validate_owner(K.DA_KY, t["DK"], [t["k1"], t["k2"]])
            else:
                validate_owner(K.NGUOI_BAN, t["DK"], [t["k1"], t["k2"]])
            kq = "dat"
        except Loi as e:
            kq = "loi " + H.ma_loi(e.args[0])
        dong.append(f"{nhan}: {kq}")
    dong.append("tai khoan 355 byte khong do Token/Token-2022 so huu bi coi la khoa don: phai tu ky, ma multisig khong ky duoc.")

    dong.append("## 4. Batch: hai Transfer trong mot lenh, 6 tai khoan")
    t = kich_ban()
    dl = batch([(3, transfer(10)), (3, transfer(K.SO_Y))])
    cac_tk = [t["A"], t["B"], t["ban"], t["YM"], t["YB"], t["mua"]]
    dong.append(f"du lieu lenh ({len(dl)} byte): {dl.hex(' ')}")
    vet = []
    dong.append("ket qua: " + thuc_thi(cac_tk, dl, vet))
    dong += ["  " + v for v in vet]
    dong.append("  sau: " + " | ".join(tom_tat(t[k]) for k in ("A", "B", "YM", "YB")))
    if [u64(t[k].du_lieu, 64) for k in ("A", "B", "YM", "YB")] != [90, 15, 0, 30]:
        raise SystemExit("LECH: so du sau Batch")
    dong.append("# truong hop loi cua Batch | ket qua | dong ma")
    for nhan, lam, vi_tri in [
            ("Batch long Batch: lenh con co so lenh 255", lambda t: ([t["A"], t["B"], t["ban"]], batch([(3, bytes([255, 3, 9]) + transfer(1))])), "entrypoint.rs:500"),
            ("lenh con co do dai du lieu 0", lambda t: ([t["A"], t["B"], t["ban"]], bytes([255, 3, 0])), "batch.rs:30-32"),
            ("du lieu bi cat (thieu 4 byte cuoi)", lambda t: ([t["A"], t["B"], t["ban"]], batch([(3, transfer(10))])[:-4]), "batch.rs:30-32"),
            ("chi con 1 byte sau lenh con dau", lambda t: ([t["A"], t["B"], t["ban"]], batch([(3, transfer(10))]) + bytes([3])), "batch.rs:19-22"),
            ("lenh con thu hai doi 3 tai khoan nhung chi con 2", lambda t: ([t["A"], t["B"], t["ban"], t["YM"], t["YB"]], batch([(3, transfer(10)), (3, transfer(30))])), "batch.rs:34-36"),
            ("lenh con thu hai loi (chuyen 31 Y, so du 30)", lambda t: ([t["A"], t["B"], t["ban"], t["YM"], t["YB"], t["mua"]], batch([(3, transfer(10)), (3, transfer(31))])), "transfer.rs:102-105"),
            ("lenh con thu hai dung nguon GIA do chuong trinh khac so huu",
             lambda t: ([t["A"], t["B"], t["ban"], TK(K.NGUOI_LA, K.KY_QUY, ma_hoa_account(K.MINT_X, K.NGUOI_LA, 1_000_000), K.LAMPORT_TK), t["B"], t["la"]],
                        batch([(3, transfer(10)), (3, transfer(30))])), "batch.rs:67"),
    ]:
        t = kich_ban()
        cac_tk, dl = lam(t)
        kq = thuc_thi(cac_tk, dl)
        dong.append(f"{nhan} | {kq} | {vi_tri}")
        if nhan.startswith("lenh con thu hai loi"):
            dong.append(f"  A sau lenh loi: amount {u64(t['A'].du_lieu, 64)} (lenh con thu nhat da tru 10 nhung ca lenh bi huy)")
    dong.append("ly do ghi trong ma (batch.rs:49-51): runtime chi kiem quyen so huu khi ca lenh Batch ket thuc, nen truoc moi lenh con "
                "co ghi, process_batch tu goi check_account_owner (batch.rs:56-95).")

    dong.append("## 5. Dong tai khoan (CloseAccount) va tai khoan sau khi dong")
    t = kich_ban()
    dong.append("A con 100 X, NGUOI_BAN dong ve vi cua minh: " + thuc_thi([t["A"], t["ban"], t["ban"]], close_account()))
    t = kich_ban()
    dong.append("YB (0 Y) dong vao chinh YB: " + thuc_thi([t["YB"], t["YB"], t["ban"]], close_account()))
    dong.append("YB (0 Y), NGUOI_LA ky: " + thuc_thi([t["YB"], t["la"], t["la"]], close_account()))
    lam_truoc = t["ban"].lamports
    dong.append("YB (0 Y), NGUOI_BAN ky, lamport ve vi NGUOI_BAN: " + thuc_thi([t["YB"], t["ban"], t["ban"]], close_account()))
    dong.append(f"  sau: {tom_tat(t['YB'])}; vi NGUOI_BAN {H.cham(lam_truoc)} -> {H.cham(t['ban'].lamports)} lamport")
    dong.append("  cung giao dich, mot lenh sau nap lai 2.039.280 lamport cho YB (tai khoan 'hoi sinh'): tai khoan thuoc System Program, "
                "du lieu 0 byte")
    t["YB"].lamports = K.LAMPORT_TK
    dong.append("  Transfer 0 tu YB hoi sinh: " + thuc_thi([t["YB"], t["YM"], t["ban"]], transfer(0))
                + " (load kiem do dai 165 truoc moi phep kiem khac)")
    t = kich_ban()
    t["YB"].du_lieu[32:64] = K.HE_THONG
    dong.append("tai khoan token co owner = System Program (token gui nham), ai cung dong duoc nhung dich phai la incinerator: "
                + thuc_thi([t["YB"], t["la"], t["la"]], close_account()))
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
