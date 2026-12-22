"""Lời giải hai bài toán có lời giải và bốn bài tập của chương 12; kiểm chéo giữa các chương trình của chương.

Chạy sau cùng: nhập các chương trình khác và đọc ket-qua/giai_ma_token.json (số đo qua RPC, nếu có).
Bài toán 1, bài tập 1, 2, 4 là tính tay kiểm bằng Python; bài toán 2 và bài tập 3 dùng mô phỏng của sách
(mo_phong_token.py) và một mô hình Python tối giản của lệnh `nhan` trong chương trình ký quỹ. Số CU của bài tập 4 là ƯỚC
LƯỢNG từ công thức chi phí lời gọi chéo của Chương 5 và số mẫu của SIMD-0266; số đo thật do phần Rust ghi vào
ket-qua/ptoken_cu.txt."""
import itertools
import os

import discriminator as DC
import du_lieu_lenh as DL
import hang_so as H
import kich_ban as K
import mo_phong_token as M
import phi_chuyen as P
import tlv as T
import vung_dau_vao as V
from giai_ma_token import TEP_JSON, doc_json, giai_ma_account, ma_hoa_account, ma_hoa_multisig


def bai_toan_1():
    dong = ["## Bai toan co loi giai 1: offset phan dau tai khoan thu ba cua TransferChecked (165, 82, 165 byte)"]
    off = 8
    for i, dai in enumerate([165, 82], 1):
        tho = off + H.DAU_TK + dai + H.DU_TRU
        sau = V.can(tho) + 8
        dong.append(f"  tai khoan {i} o {H.cham(off)}: {H.cham(off)} + 88 + {dai} + 10.240 = {H.cham(tho)}; lam tron boi 8 = "
                    f"{H.cham(V.can(tho))}; + 8 = {H.cham(sau)} = 0x{sau:x}")
        off = sau
    ma = H.DUONG_NHANH["IX12_ACCOUNT3_HEADER_OFFSET"]
    dong.append(f"  ket qua 0x{off:x}; hang IX12_ACCOUNT3_HEADER_OFFSET trong ma = 0x{ma:x} [{H.nguon('IX12_ACCOUNT3_HEADER_OFFSET')}]: "
                + ("khop" if off == ma else "LECH"))
    if off != ma:
        raise SystemExit("LECH bai toan 1")
    return dong


def nhan_mo_hinh(kho, kiem_chu_so_huu):
    """Mô hình tối giản của lệnh `nhan`: chương trình ký quỹ đọc tài khoản kho và quyết định người mua đã được trả đủ
    100 X hay chưa. kho là đối tượng M.TK. Bản lỗi bỏ phép kiểm chủ sở hữu."""
    if kiem_chu_so_huu and kho.chu != K.TOKEN:
        return "tu choi: ProgramError::IllegalOwner (kho khong do chuong trinh Token so huu)"
    if len(kho.du_lieu) != H.ACCOUNT_LEN:
        return "tu choi: InvalidAccountData"
    a = giai_ma_account(bytes(kho.du_lieu))
    if a["mint"] != K.MINT_X or a["amount"] < K.SO_DU_A:
        return "tu choi: kho khong du 100 X"
    return f"chap nhan: kho co {a['amount']} X, nguoi mua tra {K.SO_Y} Y cho nguoi ban"


def bai_toan_2():
    dong = ["## Bai toan co loi giai 2: chuong trinh ky quy bo phep kiem chu so huu cua tai khoan kho (MO HINH Python)"]
    pda = K.lap(0x77)
    that = M.TK(K.lap(0x70), K.TOKEN, ma_hoa_account(K.MINT_X, pda, K.SO_DU_A), K.LAMPORT_TK)
    gia = M.TK(K.lap(0x71), K.NGUOI_LA, ma_hoa_account(K.MINT_X, pda, K.SO_DU_A), K.LAMPORT_TK)
    dong.append(f"  kho that: 165 byte, chu so huu {K.ten(that.chu)}, mint MINT_X, amount 100")
    dong.append(f"  kho gia : 165 byte, chu so huu la chuong trinh cua ke tan cong ({K.ten(gia.chu)}), cung 165 byte du lieu")
    dong.append(f"  hai vung du lieu giong nhau tung byte: {bytes(that.du_lieu) == bytes(gia.du_lieu)}")
    for ten, kho in (("kho that", that), ("kho gia", gia)):
        for kiem in (False, True):
            dong.append(f"  {ten}, ban {'DUNG (co kiem owner)' if kiem else 'LOI (bo kiem owner)'}: {nhan_mo_hinh(kho, kiem)}")
    dong.append("  lenh chi DOC kho gia nen runtime khong chan (chi viec ghi vao tai khoan cua chuong trinh khac moi bi tu choi).")
    dong.append("  dong can them: so sanh chu so huu cua tai khoan kho voi dia chi chuong trinh Token truoc khi doc du lieu; trong p-token "
                "phep kiem tuong ung la check_account_owner (token:pinocchio/program/src/processor/mod.rs:91-97).")
    dong.append("  p-token gap dung tinh huong nay khi khong ghi: " + M.thuc_thi([gia, gia, M.TK(K.lap(0x77), K.HE_THONG, ky=True)], DL.transfer(0)))
    return dong


def bai_tap_1():
    dong = ["## Bai tap 1: do dai mint co TransferFeeConfig"]
    kt = H.KT_MO_RONG["TransferFeeConfig"]
    dong.append(f"  gia tri TransferFeeConfig = 32 + 32 + 8 + 2 x (8 + 8 + 2) = {kt} byte; mint = 165 + 1 + (2 + 2 + {kt}) = "
                f"{T.do_dai_tai_khoan(['TransferFeeConfig'])} byte")
    dong.append(f"  tai khoan token cua mint do: 165 + 1 + (4 + 8) = {T.do_dai_tai_khoan(['TransferFeeAmount'])} byte "
                "(them ImmutableOwner 4 byte khi tao qua chuong trinh ATA: 182)")
    if os.path.exists(TEP_JSON):
        kq = doc_json()
        for dc, tk in kq["tai_khoan"].items():
            if len(tk["data"]) <= H.ACCOUNT_LEN:
                continue
            _, _, vung = T.tach(tk["data"])
            muc = T.liet_ke_muc(vung)
            tong = sum(4 + d for _, _, _, d, _ in muc)
            dong.append(f"  mang chinh, {tk['ten']} {dc} (slot {H.cham(tk['slot'])}): 165 + 1 + "
                        + " + ".join(f"(4 + {d})" for _, _, _, d, _ in muc) + f" = {166 + tong}; du lieu that {len(tk['data'])} byte: "
                        + ("khop" if 166 + tong == len(tk["data"]) else "LECH"))
            for _, ten, _, d, _ in muc:
                if H.KT_MO_RONG.get(ten) not in (None, d):
                    raise SystemExit(f"LECH kich thuoc {ten} tren mang chinh")
    else:
        dong.append("  (khong co ket-qua/giai_ma_token.json: bo qua phan doi chieu mang chinh)")
    return dong


def bai_tap_2():
    dong = ["## Bai tap 2: multisig 3-trong-5, cac danh sach tai khoan ky khien validate_owner tra loi"]
    khoa = [K.lap(0xE1 + i) for i in range(5)]
    ms = M.TK(K.DA_KY, K.TOKEN, ma_hoa_multisig(3, khoa), 3_361_680)
    dem = {}
    for trang_thai in itertools.product((0, 1, 2), repeat=5):          # 0 vắng, 1 có mặt và ký, 2 có mặt không ký
        ds = [M.TK(k, K.HE_THONG, ky=(s == 1)) for k, s in zip(khoa, trang_thai) if s]
        try:
            M.validate_owner(K.DA_KY, ms, ds)
            kq = "dat"
        except M.Loi as e:
            co_khong_ky = 2 in trang_thai
            kq = f"{e.args[0]} ({'co khoa khong ky: loi ngay o mod.rs:137' if co_khong_ky else 'thieu chu ky: mod.rs:145'})"
        dem[kq] = dem.get(kq, 0) + 1
    dong.append("  moi khoa o mot trong ba trang thai (vang, co mat va ky, co mat khong ky): 3^5 = 243 danh sach")
    for kq, n in sorted(dem.items()):
        dong.append(f"    {n} danh sach: {kq if kq == 'dat' else 'loi ' + H.ma_loi(kq.split(' ')[0]) + kq[kq.index(' '):]}")
    dong.append("  dat khi khong co khoa nao co mat ma khong ky va so khoa ky >= 3: C(5,3) + C(5,4) + C(5,5) = 16")
    dong.append("  cac loi khac khong phu thuoc danh sach ky: tai khoan quyen khac khoa mong doi -> " + H.ma_loi("OwnerMismatch")
                + "; multisig chua khoi tao -> " + H.ma_loi("UninitializedAccount") + "; is_initialized > 1 -> " + H.ma_loi("InvalidAccountData"))
    dong.append("  lap mot khoa da ky nhieu lan khong tang num_signers (mang matched); thu tu tai khoan khong doi ket qua, tru viec loi nao bao truoc.")
    if dem.get("dat") != 16:
        raise SystemExit("LECH bai tap 2")
    return dong


def bai_tap_3():
    dong = ["## Bai tap 3: dong tai khoan trang thai trong lenh huy va chong hoi sinh (MO PHONG; phan Rust viet lai tren svm-thu)"]
    t = M.kich_ban()
    dong.append("  buoc dong dung (nhu p-token close_account.rs:24-58 va Anchor lang/src/common.rs:11-27): (1) dich khac nguon; "
                "(2) chuyen het lamport; (3) dat do dai du lieu ve 0; (4) gan chu so huu ve System Program.")
    dong.append("  mo phong p-token: dong TK_Y_BAN -> " + M.thuc_thi([t["YB"], t["ban"], t["ban"]], DL.close_account())
                + f"; sau do: {M.tom_tat(t['YB'])}")
    t["YB"].lamports = K.LAMPORT_TK
    dong.append("  nap lai lamport trong cung giao dich, goi tiep mot lenh doc tai khoan: "
                + M.thuc_thi([t["YB"], t["YM"], t["ban"]], DL.transfer(0)))
    dong.append("  phep kiem chong hoi sinh o lenh doc: (a) chu so huu la chuong trinh; (b) do dai du lieu dung; (c) discriminator/co "
                "khoi tao. Tai khoan da dong dung cach truot (a) va (b). Neu chi rut lamport ma khong xoa du lieu va khong doi chu, "
                "tai khoan con nguyen du lieu toi het giao dich va lenh ke tiep van doc duoc.")
    return dong


def bai_tap_4():
    dong = ["## Bai tap 4: UOC LUONG CU tiet kiem khi goi p-token hai lan qua Batch thay cho hai loi goi cheo"]

    def cpi(b, m, q, cac_do_dai):
        return H.CPI_CO_SO + b // H.CPI_BYTE_MOI_CU + 34 * m // H.CPI_BYTE_MOI_CU + 80 * q // H.CPI_BYTE_MOI_CU \
            + sum(d // H.CPI_BYTE_MOI_CU for d in cac_do_dai)
    mot = cpi(9, 3, 3, [165, 165, 0])
    gop = cpi(len(DL.BATCH_MAU), 6, 6, [165, 165, 0, 165, 165, 0])
    dong.append("  cong thuc (Chuong 5, eq:ch5-phi-cpi): 946 + floor(b/250) + floor(34m/250) + floor(80q/250) + tong floor(|a|/250)")
    dong.append(f"  mot Transfer qua CPI: b = 9, m = 3, q = 3, du lieu 165, 165, 0 byte -> {mot} CU cho loi goi "
                f"(neu chuong trinh goi truyen them AccountInfo cua chuong trinh Token, q = 4: {cpi(9, 3, 4, [165, 165, 0])} CU)")
    dong.append(f"  mot Batch hai Transfer: b = {len(DL.BATCH_MAU)}, m = 6, q = 6 -> {H.CPI_CO_SO} + 0 + 0 + floor(480/250) + 0 = {gop} CU "
                f"(q = 7: {cpi(len(DL.BATCH_MAU), 6, 7, [165] * 4)} CU)")
    c = 76
    dong.append(f"  voi so mau cua SIMD-0266 (Transfer {c} CU, khong log): hai CPI = 2 x ({mot} + {c}) = {2 * (mot + c)} CU; "
                f"Batch = {gop} + 2 x {c} + v = {gop + 2 * c} + v CU, v la phan vong lap va giai tuan tu hoa cua duong thuong")
    dong.append(f"  tiet kiem ~ {2 * (mot + c) - gop - 2 * c} - v CU; lenh con trong Batch khong di duong nhanh cua entrypoint "
                "(batch.rs:98 goi inner_process_instruction), nen chi phi moi lenh con co the khac so mau 76. So do: ket-qua/ptoken_cu.txt (phan Rust).")
    dong.append(f"  neu dung chi phi co so 1.000 CU nhu SIMD-0266 dong 69 (truoc SIMD-0339): tiet kiem ~ 1.000 - v; gia tri dang chay la {H.CPI_CO_SO}.")
    return dong


def kiem_cheo():
    dong = ["## Kiem cheo giua cac chuong trinh"]
    # 1. vùng đầu vào: dữ liệu lệnh của du_lieu_lenh nằm đúng offset đường nhanh
    buf, dau, o_lenh, _ = V.tuan_tu_hoa([V.A, V.B, V.D], DL.transfer(K.SO_CHUYEN), K.TOKEN)
    duong, _, tks, dl = V.duong_nhanh(buf)
    ok1 = duong == "nhanh Transfer" and dl == K.SO_CHUYEN.to_bytes(8, "little") and tks == dau
    dong.append(f"  vung_dau_vao + du_lieu_lenh: Transfer [A, B, D] di duong nhanh, 8 byte so luong doc duoc = {int.from_bytes(dl, 'little')}: "
                + ("dung" if ok1 else "SAI"))
    # 2. dữ liệu tài khoản đọc từ vùng đầu vào tại offset đường nhanh cho đúng số dư của mô phỏng
    a = giai_ma_account(buf[dau[0] + 88:dau[0] + 88 + 165])
    t = M.kich_ban()
    ok2 = a["amount"] == M.u64(t["A"].du_lieu, 64) == K.SO_DU_A and bytes(t["A"].du_lieu) == buf[dau[0] + 88:dau[0] + 253]
    dong.append(f"  vung_dau_vao + mo_phong_token: 165 byte cua A trong vung dau vao trung du lieu cua mo phong, amount = {a['amount']}: "
                + ("dung" if ok2 else "SAI"))
    # 3. Batch: tách bằng du_lieu_lenh và chạy bằng mô phỏng cho cùng số lệnh con
    con = DL.tach_batch(DL.BATCH_MAU[1:])
    vet = []
    kq = M.thuc_thi([t["A"], t["B"], t["ban"], t["YM"], t["YB"], t["mua"]], DL.BATCH_MAU, vet)
    ok3 = kq == "thanh cong" and len(vet) == len(con) == 2
    dong.append(f"  du_lieu_lenh + mo_phong_token: Batch mau tach thanh {len(con)} lenh con, mo phong chay {len(vet)} lenh con: "
                + ("dung" if ok3 else "SAI"))
    # 4. TLV mẫu khớp tài khoản PYUSD thật (cùng hai mục đầu)
    ok4 = None
    if os.path.exists(TEP_JSON):
        for tk in doc_json()["tai_khoan"].values():
            if tk["ten"] == "ATA cua PYUSD":
                that = [(x[0], x[3]) for x in T.liet_ke_muc(tk["data"][166:])][:2]
                mau = [(x[0], x[3]) for x in T.liet_ke_muc(T.MAU[1:])]
                ok4 = that == mau and tk["data"][165] == T.MAU[0]
        dong.append("  tlv + giai_ma_token: hai muc dau cua tai khoan PYUSD that (ImmutableOwner dai 0, TransferFeeAmount dai 8) "
                    "trung day mau cua chuong: " + ("dung" if ok4 else "SAI"))
    # 5. phí: 1.001 -> 26, 1.000.001 -> 5.000; withheld trong dãy mẫu = 26
    ok5 = P.tinh_phi(1_001, K.BPS, K.PHI_TOI_DA) == 26 == int.from_bytes(T.MAU[9:17], "little")
    dong.append(f"  phi_chuyen + tlv: phi cua 1.001 = 26 = withheld_amount ghi trong day mau: {'dung' if ok5 else 'SAI'}")
    ok6 = DC.lenh("initialize").hex() == "afaf6d1f0d989bed"
    dong.append(f"  discriminator: global:initialize = af af 6d 1f 0d 98 9b ed: {'dung' if ok6 else 'SAI'}")
    if not all(x in (True, None) for x in (ok1, ok2, ok3, ok4, ok5, ok6)):
        raise SystemExit("kiem cheo that bai")
    return dong


if __name__ == "__main__":
    print("# Loi giai bai toan va bai tap cua chuong 12. Bai toan 1, bai tap 1, 2: TINH TAY kiem bang Python; bai toan 2, bai tap 3:")
    print("# MO PHONG cua sach; bai tap 4: UOC LUONG (so do do phan Rust ghi). Nguon quy tac ghi o tung chuong trinh duoc nhap.")
    for ham in (bai_toan_1, bai_toan_2, bai_tap_1, bai_tap_2, bai_tap_3, bai_tap_4, kiem_cheo):
        print("\n".join(ham()))
