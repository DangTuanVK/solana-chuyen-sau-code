"""Kích thước dữ liệu nạp của một giao dịch (SIMD-0186), tính tay theo đúng thứ tự cộng trong mã.

Quy tắc đọc từ agave:svm/src/account_loader.rs (Agave v4.5.0):
  1. load_transaction_accounts (dòng 540): trước tiên cộng số bảng tra địa chỉ x 8.248 (dòng 553-558);
  2. mỗi tài khoản của giao dịch, theo thứ tự khóa, cộng loaded_size = 64 + độ dài dữ liệu
     (LoadedTransactionAccount::new, dòng 150-155); tài khoản chưa tồn tại cộng 0 (dòng 677-684);
     sysvar Instructions do SVM dựng, cộng 0 (dòng 665-671);
  3. ngay sau khi cộng một tài khoản do loader v3 sở hữu và có trạng thái Program { programdata_address }:
     nếu programdata không nằm trong khóa của giao dịch và chưa được cộng, thì cộng
     64 + max(độ dài programdata, 45) (dòng 582-616; nhánh loaderv3_programdata_size_floor, cổng đã bật ở
     epoch 1079). Tài khoản programdata chưa tồn tại vẫn bị tính 64 + 45;
  4. sau MỖI lần cộng, tổng > giới hạn yêu cầu thì trả MaxLoadedAccountsDataSizeExceeded (dòng 506-529);
     phép so là lớn hơn nghiêm ngặt, nên tổng bằng đúng giới hạn vẫn được nhận;
  5. con số ghi vào kết quả là min(tổng, giới hạn) (dòng 532-538).
Lỗi ở các bước này cho kết cục chỉ-thu-phí (FeesOnly, dòng 481-486).

Chạy: python3 kich_thuoc_nap.py > ket-qua/kich_thuoc_nap_tinh_tay.txt"""
import hang_so as hs
from hang_so import cham

KIB = 1024
MIB = 1024 * 1024


class VuotGioiHan(Exception):
    pass


def kich_thuoc_nap(so_bang_tra, tai_khoan, gioi_han=hs.GIOI_HAN_NAP_MAC_DINH, in_ra=True):
    """tai_khoan: danh sách (tên, độ dài dữ liệu | None nếu chưa tồn tại | "instructions", programdata).
    programdata là None, hoặc (tên, độ dài | None nếu chưa tồn tại, có_trong_khóa_giao_dịch).
    Trả (tổng theo quy tắc, lỗi hay không, con số ghi vào kết quả)."""
    tong = 0
    da_cong = set()
    loi = None

    def cong(nhan, luong):
        nonlocal tong, loi
        tong += luong
        if in_ra:
            print(f"    + {cham(luong):>10}  {nhan:58} tong = {cham(tong)}")
        if tong > gioi_han:
            loi = "MaxLoadedAccountsDataSizeExceeded"
            raise VuotGioiHan()

    try:
        cong(f"{so_bang_tra} bang tra dia chi x {cham(hs.CO_SO_BANG_TRA)}", so_bang_tra * hs.CO_SO_BANG_TRA)
        for ten, do_dai, programdata in tai_khoan:
            if do_dai == "instructions":
                cong(f"{ten}: sysvar Instructions, SVM tu dung", 0)
            elif do_dai is None:
                cong(f"{ten}: chua ton tai, tai khoan mac dinh", 0)
            else:
                cong(f"{ten}: {hs.CO_SO_TAI_KHOAN} + {cham(do_dai)}", hs.CO_SO_TAI_KHOAN + do_dai)
            if programdata is not None:
                ten_pd, do_dai_pd, trong_khoa = programdata
                if trong_khoa:
                    if in_ra:
                        print(f"      ({ten_pd} co trong khoa cua giao dich: tinh o luot cua chinh no)")
                elif ten_pd in da_cong:
                    if in_ra:
                        print(f"      ({ten_pd} da duoc cong: khong cong lan hai)")
                else:
                    thuc = 0 if do_dai_pd is None else do_dai_pd
                    tinh = max(thuc, hs.CO_PROGRAMDATA_METADATA)
                    cong(f"{ten_pd}: {hs.CO_SO_TAI_KHOAN} + max({cham(thuc)}, {hs.CO_PROGRAMDATA_METADATA})",
                         hs.CO_SO_TAI_KHOAN + tinh)
                    da_cong.add(ten_pd)
    except VuotGioiHan:
        pass
    ghi = min(tong, gioi_han)
    if in_ra:
        if loi:
            print(f"    => {loi} (tong {cham(tong)} > gioi han {cham(gioi_han)}); ket cuc chi-thu-phi; "
                  f"loaded_accounts_data_size ghi lai = {cham(ghi)}")
        else:
            print(f"    => nap duoc; kich thuoc du lieu nap = {cham(tong)} byte (gioi han {cham(gioi_han)})")
    return tong, loi, ghi


def vi_du_dan_y(n, gioi_han, in_ra=True):
    """Một bảng tra, người trả phí (0 byte), tài khoản token 165 byte, chương trình loader v3 (36 byte)
    có programdata n byte không nằm trong khóa của giao dịch."""
    return kich_thuoc_nap(1, [("nguoi tra phi", 0, None), ("tai khoan token", 165, None),
                              ("chuong trinh loader v3", hs.CO_TAI_KHOAN_PROGRAM, ("programdata", n, False))],
                          gioi_han, in_ra)


if __name__ == "__main__":
    print("# Kich thuoc du lieu nap (SIMD-0186), tinh tay theo agave:svm/src/account_loader.rs (Agave v4.5.0)")
    print("hang so doc lai tu ma:")
    for ten, y in (("CO_SO_TAI_KHOAN", "byte co so moi tai khoan nap"),
                   ("CO_SO_BANG_TRA", "byte moi bang tra dia chi (8.192 + 56)"),
                   ("CO_PROGRAMDATA_METADATA", "san cua do dai programdata (size_of_programdata_metadata)"),
                   ("CO_TAI_KHOAN_PROGRAM", "do dai tai khoan chuong trinh loader v3 (size_of_program)"),
                   ("GIOI_HAN_NAP_MAC_DINH", "gioi han mac dinh, 64 MiB"),
                   ("CO_TAI_KHOAN_TOI_DA", "do dai toi da cua mot tai khoan, 10 MiB")):
        print(f"  {ten:24} = {cham(getattr(hs, ten)):>11}  {y}; {hs.nguon(ten)}")

    print("\n== 1. Vi du cua chuong: 1 bang tra + nguoi tra phi + token 165 byte + chuong trinh loader v3 + programdata N byte")
    co_dinh = hs.CO_SO_BANG_TRA + hs.CO_SO_TAI_KHOAN + (hs.CO_SO_TAI_KHOAN + 165) \
        + (hs.CO_SO_TAI_KHOAN + hs.CO_TAI_KHOAN_PROGRAM) + hs.CO_SO_TAI_KHOAN
    print(f"phan co dinh = {cham(hs.CO_SO_BANG_TRA)} + {hs.CO_SO_TAI_KHOAN} + ({hs.CO_SO_TAI_KHOAN} + 165) + "
          f"({hs.CO_SO_TAI_KHOAN} + {hs.CO_TAI_KHOAN_PROGRAM}) + {hs.CO_SO_TAI_KHOAN} = {cham(co_dinh)} byte; "
          f"S(T) = {cham(co_dinh)} + N (N >= {hs.CO_PROGRAMDATA_METADATA})")
    for ten, gh in (("64 MiB (mac dinh)", hs.GIOI_HAN_NAP_MAC_DINH), ("32 KiB", 32 * KIB)):
        n_max = gh - co_dinh
        print(f"gioi han {ten} = {cham(gh)}: N lon nhat = {cham(gh)} - {cham(co_dinh)} = {cham(n_max)} byte")
        t1, l1, _ = vi_du_dan_y(n_max, gh, in_ra=False)
        t2, l2, _ = vi_du_dan_y(n_max + 1, gh, in_ra=False)
        print(f"  kiem bang ham: N = {cham(n_max)} -> tong {cham(t1)}, loi {l1}; N = {cham(n_max + 1)} -> tong {cham(t2)}, loi {l2}")
    n64 = hs.GIOI_HAN_NAP_MAC_DINH - co_dinh
    print(f"so voi tran mot tai khoan: {cham(n64)} > {cham(hs.CO_TAI_KHOAN_TOI_DA)} (10 MiB), nen voi giao dich nay "
          f"gioi han mac dinh khong rang buoc; tong lon nhat co the = {cham(co_dinh + hs.CO_TAI_KHOAN_TOI_DA)} byte")
    cb = hs.CO_SO_TAI_KHOAN + 22
    print(f"luu y: giao dich legacy/V0 ha gioi han bang lenh SetLoadedAccountsDataSizeLimit; lenh do dua tai khoan "
          f"ComputeBudget ({hs.CO_SO_TAI_KHOAN} + 22 = {cb} byte) vao phep cong, nen voi 32 KiB: "
          f"N lon nhat = {cham(32 * KIB)} - {cham(co_dinh)} - {cb} = {cham(32 * KIB - co_dinh - cb)} "
          f"(khop code/ch5/ket-qua/kich_thuoc_nap.txt, muc 4)")
    print("chay tung buoc voi N = 20.000 va gioi han 32 KiB:")
    vi_du_dan_y(20_000, 32 * KIB)
    print("chay tung buoc voi N = 30.000 va gioi han 32 KiB:")
    vi_du_dan_y(30_000, 32 * KIB)

    print("\n== 2. Bai tap 1: nhu tren, programdata 300.000 byte")
    tong, _, _ = vi_du_dan_y(300_000, hs.GIOI_HAN_NAP_MAC_DINH)
    trang = -(-tong // (32 * KIB))
    print(f"gioi han nho nhat phai khai bao (SetLoadedAccountsDataSizeLimit, don vi byte) = {cham(tong)}")
    print(f"neu lam tron len boi cua 32 KiB: {trang} trang = {cham(trang * 32 * KIB)} byte "
          f"(mo hinh chi phi cua chuong 4 tinh theo trang 32 KiB)")
    t, l, g = vi_du_dan_y(300_000, tong - 1, in_ra=False)
    print(f"khai bao {cham(tong - 1)}: loi {l}, loaded_accounts_data_size ghi lai = {cham(g)}")

    print("\n== 3. Ba truong hop bien cua programdata")
    print("a) programdata cung nam trong khoa cua giao dich (vi du lenh nang cap): chi tinh mot lan")
    kich_thuoc_nap(0, [("nguoi tra phi", 0, None),
                       ("chuong trinh loader v3", 36, ("programdata", 300_000, True)),
                       ("programdata", 300_000, None)])
    print("b) hai chuong trinh cung tro toi mot programdata: cong mot lan")
    kich_thuoc_nap(0, [("nguoi tra phi", 0, None),
                       ("chuong trinh P1", 36, ("programdata", 1_000, False)),
                       ("chuong trinh P2", 36, ("programdata", 1_000, False))])
    print("c) programdata chua ton tai (da dong): van tinh 64 + 45")
    kich_thuoc_nap(0, [("nguoi tra phi", 0, None),
                       ("chuong trinh loader v3", 36, ("programdata", None, False))])

    print("\n== 4. Doi chieu ba con so tai_khoan_nap cua svm-thu (code/svm-thu/ket-qua/chuyen_sol.txt)")
    print("svm-thu dat du lieu tai khoan builtin la ten builtin (code/svm-thu/src/lib.rs, ham dang ky builtin;"
          " cung ten voi agave:builtins/src/lib.rs:34, 84):")
    ten_system, ten_cb = "solana_system_program", "compute_budget_program"
    print(f'  System Program: "{ten_system}" = {len(ten_system)} byte; ComputeBudget: "{ten_cb}" = {len(ten_cb)} byte')
    print("G1 (A chuyen cho B, B chua ton tai): ky vong 149")
    t1, _, _ = kich_thuoc_nap(0, [("A (nguoi tra phi)", 0, None), ("B", None, None), ("System Program", len(ten_system), None)])
    print("G2 (them hai lenh ComputeBudget, B da ton tai): ky vong 299")
    t2, _, _ = kich_thuoc_nap(0, [("A (nguoi tra phi)", 0, None), ("B", 0, None), ("System Program", len(ten_system), None),
                                  ("ComputeBudget", len(ten_cb), None)])
    print("G3 (chuyen qua so du, B da ton tai): ky vong 213")
    t3, _, _ = kich_thuoc_nap(0, [("A (nguoi tra phi)", 0, None), ("B", 0, None), ("System Program", len(ten_system), None)])
    print("khop svm-thu (149, 299, 213):", (t1, t2, t3) == (149, 299, 213))
