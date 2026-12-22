"""Giới hạn CU mặc định của một giao dịch và phí CU của một lời gọi chéo (CPI), tính theo mã Agave v4.5.0.

1. Giới hạn CU khi giao dịch KHÔNG có lệnh SetComputeUnitLimit
   (agave:compute-budget-instruction/src/compute_budget_instruction_details.rs):
     - try_from (dòng 54-99): nếu không có SetComputeUnitLimit, duyệt lại MỌI lệnh của giao dịch, kể cả các
       lệnh ComputeBudget khác, và xếp từng lệnh vào ba loại theo program id (dòng 74-94);
     - calculate_default_compute_unit_limit (dòng 196-219):
           (số lệnh builtin + số lệnh builtin đang di trú mà cổng chưa bật) x 3.000
         + (số lệnh không builtin + số lệnh builtin đang di trú mà cổng đã bật) x 200.000;
     - phép chặn 1.400.000 nằm ở sanitize_and_convert_to_compute_budget_limits (dòng 122-128), áp cho cả giá
       trị mặc định lẫn giá trị người dùng khai báo.
   "Builtin" ở đây là bảng trong agave:builtins-default-costs/src/lib.rs, không phải danh sách BUILTINS dùng
   để nạp chương trình: bảng có hai precompile (secp256k1, ed25519) và loader v4, không có
   zk-elgamal-proof, không có secp256r1. Vote nằm ở nhóm di trú với cổng
   bls_pubkey_management_in_vote_account (SIMD-0387), đã bật trên mạng chính ở epoch 999, nên một lệnh Vote
   được cấp 200.000 CU.

2. Phí CU của một CPI, theo thứ tự trừ trong agave:program-runtime/src/cpi.rs:
     a. 946 CU (cpi_common, dòng 994-995);
     b. floor(độ dài dữ liệu lệnh / 250) + floor(số AccountMeta x 34 / 250), trừ một lần
        (translate_instruction_common, dòng 804-818);
     c. floor(số AccountInfo x 80 / 250) (translate_account_infos, dòng 1130-1135);
     d. với mỗi tài khoản không trùng của lệnh được gọi: floor(độ dài dữ liệu / 250); tài khoản executable lấy
        độ dài thật (dòng 1203-1208), tài khoản khác lấy độ dài ghi trong AccountInfo (dòng 1241-1244).
   Mỗi số hạng làm tròn xuống riêng. Chi phí của chương trình được gọi (ví dụ 150 CU của System) tính thêm.

Chạy: python3 cu_mac_dinh.py > ket-qua/cu_mac_dinh.txt"""
import hang_so as hs
from hang_so import cham

KHONG_DI_TRU, DI_TRU, DONG_DAU, DONG_CUOI = hs.bang_builtin_cap_phat()
# Trạng thái cổng trên mạng chính theo phan-tich/cong-tinh-nang.txt (lấy ngày 22/12/2026, slot 484.308.550).
CONG_DA_BAT = {"bls_pubkey_management_in_vote_account": "da bat, slot 431.568.000, epoch 999"}

TEN = {"system": "system_program", "compute_budget": "compute_budget", "vote": "vote",
       "loader_v3": "bpf_loader_upgradeable", "loader_v2": "bpf_loader", "loader_v1": "bpf_loader_deprecated",
       "loader_v4": "loader_v4", "secp256k1": "secp256k1_program", "ed25519": "ed25519_program"}


def loai(chuong_trinh, cong_da_bat=CONG_DA_BAT):
    """Trả 'builtin' (3.000 CU) hoặc 'thuong' (200.000 CU) cho một lệnh gọi chương trình đã cho."""
    ten = TEN.get(chuong_trinh, chuong_trinh)
    if ten in KHONG_DI_TRU:
        return "builtin"
    for ct, cong in DI_TRU:
        if ct == ten:
            return "thuong" if cong in cong_da_bat else "builtin"
    return "thuong"


def cu_mac_dinh(cac_lenh, cong_da_bat=CONG_DA_BAT):
    """cac_lenh: danh sách tên chương trình, mỗi phần tử một lệnh. Trả (số builtin, số thường, tổng, sau khi chặn)."""
    nb = sum(1 for c in cac_lenh if loai(c, cong_da_bat) == "builtin")
    nt = len(cac_lenh) - nb
    tong = nb * hs.CU_LENH_BUILTIN + nt * hs.CU_LENH_THUONG
    return nb, nt, tong, min(tong, hs.CU_TOI_DA)


def phi_cpi(do_dai_du_lieu_lenh, so_account_meta, so_account_info, do_dai_tai_khoan, in_ra=False):
    """do_dai_tai_khoan: độ dài dữ liệu của từng tài khoản không trùng trong lệnh được gọi. Trả tổng CU của riêng CPI."""
    b = do_dai_du_lieu_lenh // hs.BYTE_MOI_CU + so_account_meta * hs.CO_ACCOUNT_META // hs.BYTE_MOI_CU
    c = so_account_info * hs.CO_ACCOUNT_INFO // hs.BYTE_MOI_CU
    d = [n // hs.BYTE_MOI_CU for n in do_dai_tai_khoan]
    tong = hs.CU_GOI_CHEO + b + c + sum(d)
    if in_ra:
        print(f"    {hs.CU_GOI_CHEO} + (floor({cham(do_dai_du_lieu_lenh)}/250) + floor({so_account_meta}x34/250) = {b})"
              f" + (floor({so_account_info}x80/250) = {c})"
              f" + ({' + '.join(f'floor({cham(n)}/250)' for n in do_dai_tai_khoan) or '0'} = {cham(sum(d))}) = {cham(tong)} CU")
    return tong


if __name__ == "__main__":
    print("# CU mac dinh va phi CU cua CPI, tinh theo ma Agave v4.5.0")
    for ten in ("CU_LENH_BUILTIN", "CU_LENH_THUONG", "CU_TOI_DA", "CU_GOI_CHEO", "BYTE_MOI_CU", "CO_ACCOUNT_META",
                "CO_ACCOUNT_INFO", "CU_DAN_XUAT_PDA", "CU_SYSTEM", "CU_COMPUTE_BUDGET", "CU_VOTE", "CU_LOADER_V3",
                "CU_LOADER_V2", "CU_LOADER_V1"):
        print(f"  {ten:18} = {cham(getattr(hs, ten)):>9}  {hs.nguon(ten)}")

    print(f"\n== 1. Bang chuong trinh duoc cap 3.000 CU moi lenh (agave:builtins-default-costs/src/lib.rs:{DONG_DAU}-{DONG_CUOI})")
    print(f"khong di tru ({len(KHONG_DI_TRU)}): " + ", ".join(KHONG_DI_TRU))
    for ct, cong in DI_TRU:
        print(f"di tru: {ct}, cong {cong}: {CONG_DA_BAT.get(cong, 'chua bat')} -> mot lenh {ct} duoc cap "
              f"{cham(hs.CU_LENH_THUONG if cong in CONG_DA_BAT else hs.CU_LENH_BUILTIN)} CU")
    print("khong co trong bang (duoc cap 200.000 CU): zk_elgamal_proof_program, secp256r1_program, moi chuong trinh SBF")
    print("CU tieu thu thuc te khi chay: system 150, compute_budget 150, vote 2.100, loader v3 2.370, "
          "loader v2 570, loader v1 1.140; precompile khong tru CU (process_precompile, invoke_context.rs:614-627)")

    print("\n== 2. Gioi han CU mac dinh (khong co SetComputeUnitLimit) = min(3.000 x n_builtin + 200.000 x n_thuong, 1.400.000)")
    cac_vi_du = [
        ("G1: 1 lenh System", ["system"]),
        ("1 lenh System + 1 lenh SBF", ["system", "sbf"]),
        ("SetComputeUnitPrice + 2 lenh SBF", ["compute_budget", "sbf", "sbf"]),
        ("SetComputeUnitPrice + SetLoadedAccountsDataSizeLimit + 1 lenh System", ["compute_budget", "compute_budget", "system"]),
        ("bai toan 2: 2 lenh ComputeBudget + 1 lenh System + 2 lenh SBF", ["compute_budget", "compute_budget", "system", "sbf", "sbf"]),
        ("1 lenh Vote (cong SIMD-0387 da bat)", ["vote"]),
        ("1 lenh zk-elgamal-proof", ["zk_elgamal_proof_program"]),
        ("1 lenh ed25519 + 1 lenh SBF", ["ed25519", "sbf"]),
        ("1 lenh secp256r1 + 1 lenh SBF", ["secp256r1_program", "sbf"]),
        ("7 lenh SBF", ["sbf"] * 7),
        ("8 lenh SBF", ["sbf"] * 8),
        ("64 lenh System", ["system"] * 64),
    ]
    for ten, lenh in cac_vi_du:
        nb, nt, tong, chan = cu_mac_dinh(lenh)
        ghi = "" if chan == tong else f" -> chan {cham(chan)}"
        print(f"{ten:70} {nb} x 3.000 + {nt} x 200.000 = {cham(tong):>9}{ghi}")
    nb, nt, tong, _ = cu_mac_dinh(["vote"], cong_da_bat={})
    print(f"doi chieu: 1 lenh Vote khi cong SIMD-0387 chua bat = {cham(tong)}")
    print("G2 cua vi du xuyen suot (2 lenh ComputeBudget + 1 lenh System):")
    print(f"  neu mot trong hai lenh la SetComputeUnitLimit(L): gioi han = min(L, {cham(hs.CU_TOI_DA)}), khong dung cong thuc mac dinh")
    print(f"  neu khong lenh nao la SetComputeUnitLimit: gioi han = {cham(cu_mac_dinh(['compute_budget'] * 2 + ['system'])[3])}")
    print(f"  CU tieu thu: 2 x {hs.CU_COMPUTE_BUDGET} + {hs.CU_SYSTEM} = {2 * hs.CU_COMPUTE_BUDGET + hs.CU_SYSTEM} (khop 450 CU cua svm-thu)")

    print("\n== 3. Phi CU cua rieng mot CPI")
    print("bai toan 2: CPI toi System Program (lenh Transfer: 12 byte du lieu, 2 AccountMeta), 3 AccountInfo, hai tai khoan 165 va 82 byte:")
    co_ban = phi_cpi(12, 2, 3, [165, 82], in_ra=True)
    print(f"    cong {hs.CU_SYSTEM} CU cua System Program: {cham(co_ban + hs.CU_SYSTEM)} CU cho ca loi goi")
    print("nhu tren, mot tai khoan dai 10.000 byte:")
    lon = phi_cpi(12, 2, 3, [10_000, 82], in_ra=True)
    print(f"    them {lon - co_ban} CU so voi truong hop truoc")
    print("cac nguong lam tron:")
    for mo_ta, tham_so in (("4 AccountInfo (320 byte)", (0, 0, 4, [])), ("7 AccountMeta (238 byte)", (0, 7, 0, [])),
                           ("8 AccountMeta (272 byte)", (0, 8, 0, [])), ("du lieu lenh 249 byte", (249, 0, 0, [])),
                           ("du lieu lenh 250 byte", (250, 0, 0, [])),
                           ("du lieu lenh 10.240 byte (toi da)", (hs.DU_LIEU_LENH_TOI_DA, 0, 0, [])),
                           ("255 AccountMeta + 255 AccountInfo", (0, 255, 255, [])),
                           ("mot tai khoan 10 MiB", (0, 1, 1, [hs.CO_TAI_KHOAN_TOI_DA]))):
        print(f"  {mo_ta}:")
        phi_cpi(*tham_so, in_ra=True)
    print("bang theo do dai du lieu tai khoan (1 tai khoan, 1 AccountMeta, 1 AccountInfo, du lieu lenh 8 byte):")
    for n in (0, 165, 249, 250, 1_000, 10_000, 100_000, 1_048_576, hs.CO_TAI_KHOAN_TOI_DA):
        print(f"  {cham(n):>10} byte -> {cham(phi_cpi(8, 1, 1, [n])):>6} CU")

    print("\n== 4. Dan xuat PDA trong chuong trinh")
    print(f"sol_create_program_address: {cham(hs.CU_DAN_XUAT_PDA)} CU moi lan goi (agave:syscalls/src/lib.rs:819-822)")
    print(f"sol_try_find_program_address: {cham(hs.CU_DAN_XUAT_PDA)} CU moi bump thu (agave:syscalls/src/lib.rs:859-862 va vong lap sau do); "
          f"bump tim thay sau k lan thu ton k x {cham(hs.CU_DAN_XUAT_PDA)} CU")
    print("ky thay qua invoke_signed khong tru 1.500 CU: translate_signers goi Pubkey::create_program_address phia may chu "
          "(cpi.rs:770), khong qua syscall")
