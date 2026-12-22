"""Phí cơ bản, phí ưu tiên, giới hạn CU mặc định, loaded accounts data size và quy tắc chia phí.

Mỗi hàm dưới đây chép lại một quy tắc của Agave v4.5.0; hằng số được đọc lại từ tệp mã để đối chiếu.
  phí cơ bản        agave/fee/src/lib.rs:42-56 (calculate_signature_fee); 5.000 lamport mỗi chữ ký ở
                    solana-fee-structure-4.1.0/src/lib.rs:125
  phí ưu tiên       agave/compute-budget/src/compute_budget_limits.rs:61-69 (get_prioritization_fee)
  giới hạn CU       agave/compute-budget-instruction/src/compute_budget_instruction_details.rs:54-99 (đếm lệnh),
                    :122-128 (nếu có SetComputeUnitLimit, lấy giá trị đó; đều chặn trên 1.400.000),
                    :196-219 (mặc định); danh sách builtin ở agave/builtins-default-costs/src/lib.rs:94-120
  V1                agave/runtime-transaction/src/transaction_meta.rs:157-164, 191-211, 93-99
  loaded size       agave/svm/src/account_loader.rs:41, 53, 149-155, 506-529, 553-558, 598-605, 678-683
  chia phí          agave/runtime/src/bank/fee_distribution.rs:118-127; cộng dồn ở agave/runtime/src/bank.rs:316-323

Không dùng mạng. Chạy: python3 phi.py > ket-qua/phi.txt"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
AGAVE = os.path.join(GOC, "code-solana", "agave")

# ---------- hằng số, kèm chỗ đọc lại trong mã ----------
LAMPORT_MOI_CHU_KY = 5_000
MICRO = 1_000_000
CU_LENH_THUONG = 200_000
CU_LENH_BUILTIN = 3_000
CU_TOI_DA = 1_400_000
NAP_TOI_DA = 64 * 1024 * 1024
NAP_MOI_TAI_KHOAN = 64
NAP_MOI_BANG_TRA = 8_248
PHAN_TRAM_DOT = 50
U64_MAX = 2**64 - 1
U32_MAX = 2**32 - 1

DOI_CHIEU = [
    ("MICRO_LAMPORTS_PER_LAMPORT", MICRO, "compute-budget/src/compute_budget_limits.rs",
     r"const MICRO_LAMPORTS_PER_LAMPORT: u64 = ([\d_]+);"),
    ("DEFAULT_INSTRUCTION_COMPUTE_UNIT_LIMIT", CU_LENH_THUONG, "program-runtime/src/execution_budget.rs",
     r"pub const DEFAULT_INSTRUCTION_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);"),
    ("MAX_BUILTIN_ALLOCATION_COMPUTE_UNIT_LIMIT", CU_LENH_BUILTIN, "program-runtime/src/execution_budget.rs",
     r"pub const MAX_BUILTIN_ALLOCATION_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);"),
    ("MAX_COMPUTE_UNIT_LIMIT", CU_TOI_DA, "program-runtime/src/execution_budget.rs",
     r"pub const MAX_COMPUTE_UNIT_LIMIT: u32 = ([\d_]+);"),
    ("TRANSACTION_ACCOUNT_BASE_SIZE", NAP_MOI_TAI_KHOAN, "svm/src/account_loader.rs",
     r"const TRANSACTION_ACCOUNT_BASE_SIZE: usize = ([\d_]+);"),
    ("ADDRESS_LOOKUP_TABLE_BASE_SIZE", NAP_MOI_BANG_TRA, "svm/src/account_loader.rs",
     r"const ADDRESS_LOOKUP_TABLE_BASE_SIZE: usize = ([\d_]+);"),
]

# Chương trình tính 3.000 CU mỗi lệnh khi giao dịch không có SetComputeUnitLimit
# (NON_MIGRATING_BUILTINS_COSTS, builtins-default-costs/src/lib.rs:108-120).
BUILTIN = {"System", "ComputeBudget", "BPFLoaderUpgradeable", "BPFLoaderDeprecated", "BPFLoader2",
           "LoaderV4", "Secp256k1", "Ed25519"}
# Vote nằm ở MIGRATING_BUILTINS_COSTS (:94-106) với cổng bls_pubkey_management_in_vote_account:
# cổng đã bật trên mạng chính (epoch 999, phan-tich/cong-tinh-nang.txt) nên lệnh Vote tính 200.000.
BUILTIN_DANG_CHUYEN = {"Vote": True}             # True: cổng đã bật


def doc_hang_so():
    for ten, gia_tri, tep, mau in DOI_CHIEU:
        duong = os.path.join(AGAVE, tep)
        for so_dong, dong in enumerate(open(duong, encoding="utf8"), start=1):
            m = re.search(mau, dong)
            if m:
                doc = int(m.group(1).replace("_", ""))
                assert doc == gia_tri, (ten, doc, gia_tri)
                yield ten, gia_tri, f"agave/{tep}:{so_dong}"
                break
        else:
            raise SystemExit(f"khong tim thay {ten} trong {tep}")


def phi_co_ban(chu_ky_giao_dich, ed25519=0, secp256k1=0, secp256r1=0):
    """calculate_signature_fee: mọi chữ ký, kể cả chữ ký do precompile kiểm, nhân 5.000."""
    return (chu_ky_giao_dich + ed25519 + secp256k1 + secp256r1) * LAMPORT_MOI_CHU_KY


def phi_uu_tien(gia, gioi_han_cu):
    """get_prioritization_fee: ceil(giá x giới hạn / 10^6) tính bằng u128, bão hòa khi vượt u64."""
    micro = gia * gioi_han_cu                              # u128, không tràn với hai số u64
    phi = (micro + MICRO - 1) // MICRO
    return min(phi, U64_MAX)


def gioi_han_cu(lenh, dat_gioi_han=None):
    """lenh: danh sách tên chương trình của từng lệnh, kể cả lệnh ComputeBudget.

    Có SetComputeUnitLimit: lấy giá trị yêu cầu. Không có: mỗi lệnh builtin 3.000, mỗi lệnh khác 200.000;
    lệnh ComputeBudget (SetComputeUnitPrice, RequestHeapFrame...) cũng là lệnh builtin và được đếm.
    Cả hai trường hợp đều chặn trên 1.400.000."""
    if dat_gioi_han is not None:
        return min(dat_gioi_han, CU_TOI_DA)
    so_builtin = sum(1 for c in lenh if c in BUILTIN or (c in BUILTIN_DANG_CHUYEN and not BUILTIN_DANG_CHUYEN[c]))
    so_thuong = len(lenh) - so_builtin
    return min(so_builtin * CU_LENH_BUILTIN + so_thuong * CU_LENH_THUONG, CU_TOI_DA)


def gia_hieu_dung(phi_lamport, cu):
    """compute_unit_price_in_microlamports: giá suy ngược từ phí đã trả, dùng để xếp ưu tiên."""
    return 0 if cu == 0 else min(phi_lamport * MICRO // cu, U64_MAX)


def kich_thuoc_nap(tai_khoan, so_bang_tra=0, programdata=()):
    """tai_khoan: độ dài dữ liệu của từng tài khoản của giao dịch, None nếu tài khoản không tồn tại.

    Mỗi tài khoản tồn tại tính 64 + len(data); tài khoản không tồn tại tính 0 (account_loader.rs:678-683);
    mỗi bảng tra 8.248; mỗi ProgramData của chương trình LoaderV3 chưa có trong danh sách khóa tính
    64 + max(len, 45) (account_loader.rs:598-605)."""
    tong = so_bang_tra * NAP_MOI_BANG_TRA
    tong += sum(NAP_MOI_TAI_KHOAN + n for n in tai_khoan if n is not None)
    tong += sum(NAP_MOI_TAI_KHOAN + max(n, 45) for n in programdata)
    return tong


def chia_phi(tong_co_ban, tong_uu_tien):
    """calculate_reward_and_burn_fee_details trên tổng của cả slot: phép chia nguyên."""
    dot = tong_co_ban * PHAN_TRAM_DOT // 100
    nhan = tong_uu_tien + (tong_co_ban - dot)
    return dot, nhan


def chinh():
    print("== 0. Hang so doc lai tu ma Agave v4.5.0")
    for ten, gia_tri, cho in doc_hang_so():
        print(f"{ten:<42} = {cham(gia_tri):>9}   {cho}")
    print(f"{'lamports_per_signature':<42} = {cham(LAMPORT_MOI_CHU_KY):>9}   solana-fee-structure-4.1.0/src/lib.rs:125")
    print(f"{'MAX_LOADED_ACCOUNTS_DATA_SIZE_BYTES':<42} = {cham(NAP_TOI_DA)} = 64 x 1024 x 1024   agave/program-runtime/src/execution_budget.rs:40-41")
    print(f"{'DEFAULT_BURN_PERCENT':<42} = {PHAN_TRAM_DOT:>9}   solana-fee-calculator-3.4.0/src/lib.rs:74")
    print()

    print("== 1. Phi co ban = 5.000 x (chu ky giao dich + chu ky kiem bang precompile)")
    for mo_ta, tham_so in [("1 chu ky", (1,)), ("2 chu ky", (2,)), ("1 chu ky + 1 lenh Ed25519 kiem 1 chu ky", (1, 1)),
                           ("1 chu ky + Ed25519 kiem 3 chu ky + secp256k1 kiem 2 chu ky", (1, 3, 2)),
                           ("12 chu ky (toi da cua V1)", (12,))]:
        print(f"{mo_ta:<60} -> {cham(phi_co_ban(*tham_so)):>7} lamport")
    print()

    print("== 2. Phi uu tien legacy/V0 = ceil(gia x gioi han CU / 10^6)")
    print(f"{'gia (micro-lamport/CU)':>24} {'gioi han CU':>12} {'gia x CU (micro-lamport)':>26} {'phi (lamport)':>14}  chia het")
    for gia, cu in [(200, 100_000), (1, 1), (1_500, 300_000), (12_345, 1_400_000), (3, 333_333),
                    (2_000_000, 1_000), (1, 200_000), (10_000, 203_000), (0, 1_400_000), (1, 1_000_000), (1, 1_000_001)]:
        tich = gia * cu
        print(f"{cham(gia):>24} {cham(cu):>12} {cham(tich):>26} {cham(phi_uu_tien(gia, cu)):>14}  {'co' if tich % MICRO == 0 else 'khong, lam tron len'}")
    print("doi chieu kiem thu test_new_with_compute_unit_price (compute_budget_limits.rs:83-106):")
    kiem_thu = [(MICRO - 1, 1, 1), (MICRO, 1, 1), (MICRO + 1, 1, 2), (200, 100_000, 20), (MICRO, U64_MAX, U64_MAX),
                (U64_MAX, U64_MAX, U64_MAX)]
    for gia, cu, mong_doi in kiem_thu:
        assert phi_uu_tien(gia, cu) == mong_doi
        print(f"  get_prioritization_fee({gia}, {cu}) = {phi_uu_tien(gia, cu)}")
    print(f"  {len(kiem_thu)} gia tri deu khop")
    print()

    print("== 3. Gioi han CU cua giao dich legacy/V0")
    vi_du = [
        ("1 lenh System (chuyen SOL)", ["System"], None),
        ("SetComputeUnitPrice + 1 lenh System", ["ComputeBudget", "System"], None),
        ("1 lenh System + 1 lenh chuong trinh thuong", ["System", "Thuong"], None),
        ("SetComputeUnitPrice + 2 lenh chuong trinh thuong", ["Thuong", "ComputeBudget", "Thuong"], None),
        ("1 lenh chuong trinh thuong", ["Thuong"], None),
        ("1 lenh Vote (cong SIMD-0387 da bat)", ["Vote"], None),
        ("1 lenh Stake (da chuyen sang BPF, khong con trong danh sach builtin)", ["Thuong"], None),
        ("7 lenh chuong trinh thuong", ["Thuong"] * 7, None),
        ("8 lenh chuong trinh thuong (1.600.000 bi chan)", ["Thuong"] * 8, None),
        ("SetComputeUnitLimit(1.000) + SetComputeUnitPrice + System", ["ComputeBudget", "ComputeBudget", "System"], 1_000),
        ("SetComputeUnitLimit(300.000) + 1 lenh thuong", ["ComputeBudget", "Thuong"], 300_000),
        ("SetComputeUnitLimit(2.000.000) + 1 lenh thuong", ["ComputeBudget", "Thuong"], 2_000_000),
        ("SetComputeUnitLimit(0) + 1 lenh thuong", ["ComputeBudget", "Thuong"], 0),
    ]
    for mo_ta, lenh, dat in vi_du:
        nguon = "theo lenh SetComputeUnitLimit" if dat is not None else "mac dinh"
        print(f"{mo_ta:<70} -> {cham(gioi_han_cu(lenh, dat)):>9} CU ({nguon})")
    # kiểm thử test_try_from_compute_unit_price (:313-331): 2 lệnh thường + SetComputeUnitPrice
    # cho num_non_migratable_builtin_instructions = 1, num_non_builtin_instructions = 2
    assert gioi_han_cu(["Thuong", "ComputeBudget", "Thuong"]) == 403_000
    bai_tap = gioi_han_cu(["System", "Thuong"])
    print(f"bai tap 4: gioi han mac dinh {cham(bai_tap)} CU, gia 10.000 -> phi uu tien {cham(phi_uu_tien(10_000, bai_tap))} lamport")
    print("vi du cua sach: chuyen SOL co SetComputeUnitLimit(1.000) va SetComputeUnitPrice(2.000.000): "
          f"phi uu tien {cham(phi_uu_tien(2_000_000, gioi_han_cu([], 1_000)))} lamport")
    print("neu bo SetComputeUnitLimit, giu SetComputeUnitPrice(2.000.000): gioi han "
          f"{cham(gioi_han_cu(['ComputeBudget', 'System']))} CU, phi uu tien "
          f"{cham(phi_uu_tien(2_000_000, gioi_han_cu(['ComputeBudget', 'System'])))} lamport")
    print()

    print("== 4. Bai toan co loi giai 1: giao dich legacy 2 chu ky, 1 lenh chuong trinh thuong")
    cb = phi_co_ban(2)
    cu0 = gioi_han_cu(["Thuong"])
    ut0 = phi_uu_tien(0, cu0)
    dot0, nhan0 = chia_phi(cb, ut0)
    print(f"khong co lenh ComputeBudget: phi co ban {cham(cb)}; gioi han CU {cham(cu0)}; phi uu tien {ut0}; "
          f"tong {cham(cb + ut0)}; dot {cham(dot0)}; nguoi nhan {cham(nhan0)}")
    cu1 = gioi_han_cu(["ComputeBudget", "ComputeBudget", "Thuong"], 300_000)
    ut1 = phi_uu_tien(1_500, cu1)
    dot1, nhan1 = chia_phi(cb, ut1)
    print(f"them SetComputeUnitPrice(1.500), SetComputeUnitLimit(300.000): gioi han CU {cham(cu1)}; phi uu tien {cham(ut1)}; "
          f"tong {cham(cb + ut1)}; dot {cham(dot1)}; nguoi nhan {cham(nhan1)}")
    print()

    print("== 5. V1: phi uu tien la so lamport tuyet doi trong cau hinh")
    print("khong co bit trong mat na: phi uu tien 0, gioi han CU 0, loaded accounts data size 0, heap 32.768 byte")
    for phi, cu in [(2_000, 1_000), (2_000, 200_000), (1, 1_400_000), (5_000, 0)]:
        cu_ap = min(cu, CU_TOI_DA)
        print(f"cau hinh phi uu tien {cham(phi)} lamport, gioi han CU {cham(cu)} -> thu {cham(phi)} lamport; "
              f"gia hieu dung de xep hang = {cham(phi)} x 10^6 // {cham(cu_ap)} = {cham(gia_hieu_dung(phi, cu_ap))} micro-lamport/CU")
    for gia, cu in [(3, 333_333), (1, 1)]:
        phi = phi_uu_tien(gia, cu)
        print(f"legacy gia {gia}, gioi han {cham(cu)}: phi {phi} lamport -> gia hieu dung {cham(gia_hieu_dung(phi, cu))} "
              f"(cao hon gia ghi trong lenh vi lam tron len)")
    print()

    print("== 6. Loaded accounts data size (SIMD-0186)")
    ten_system, ten_cb = "solana_system_program", "compute_budget_program"     # agave/builtins/src/lib.rs:34, 84
    print(f"du lieu cua tai khoan builtin la ten chuong trinh (agave/runtime/src/bank.rs:6757): "
          f"'{ten_system}' {len(ten_system)} byte, '{ten_cb}' {len(ten_cb)} byte")
    ba_lan = [
        ("chuyen SOL, B chua ton tai", [0, None, len(ten_system)]),
        ("chuyen SOL + 2 lenh ComputeBudget, B da ton tai", [0, 0, len(ten_system), len(ten_cb)]),
        ("chuyen SOL, B da ton tai", [0, 0, len(ten_system)]),
    ]
    tinh = []
    for mo_ta, tk in ba_lan:
        kq = kich_thuoc_nap(tk)
        tinh.append(kq)
        chi_tiet = " + ".join("0" if n is None else f"(64 + {n})" for n in tk)
        print(f"{mo_ta:<48}: {chi_tiet} = {kq} byte")
    tep_svm = os.path.join(GOC, "code", "svm-thu", "ket-qua", "chuyen_sol.txt")
    if os.path.exists(tep_svm):
        do_duoc = [int(x) for x in re.findall(r"tai_khoan_nap=(\d+) byte", open(tep_svm, encoding="utf8").read())]
        print(f"gia tri do bang svm-thu (code/svm-thu/ket-qua/chuyen_sol.txt): {do_duoc}; tinh tay: {tinh}; khop: {do_duoc == tinh}")
    print(f"bai toan co loi giai 2: 1 bang tra + 5 tai khoan tong 1.000 byte du lieu = "
          f"{cham(NAP_MOI_BANG_TRA)} + 5 x {NAP_MOI_TAI_KHOAN} + 1.000 = {cham(kich_thuoc_nap([200] * 5, so_bang_tra=1))} byte")
    print(f"8.248 = 56 byte phan dau bang + 256 dia chi x 32 byte = {56 + 256 * 32}")
    vd = kich_thuoc_nap([0, 165, 36], programdata=[100_000])
    print(f"goi mot chuong trinh LoaderV3: nguoi tra phi (0 byte) + tai khoan token (165) + tai khoan chuong trinh (36) "
          f"+ ProgramData 100.000 byte = (64 + 0) + (64 + 165) + (64 + 36) + (64 + 100.000) = {cham(vd)} byte")
    print(f"gioi han: mac dinh va toi da {cham(NAP_TOI_DA)} byte (64 MiB) voi legacy/V0; V1 mac dinh 0: "
          f"tai khoan dau tien (nguoi tra phi, 64 byte) da vuot -> MaxLoadedAccountsDataSizeExceeded")
    print()

    print("== 7. Chia phi cua mot slot: dot 50% tong phi co ban, phi uu tien ve nguoi nhan")
    slot = [
        ("chuyen SOL, 1 chu ky", phi_co_ban(1), 0, "thanh cong"),
        ("chuyen SOL co ngan sach (vi du cua sach)", phi_co_ban(1), phi_uu_tien(2_000_000, 1_000), "thanh cong"),
        ("2 chu ky, gia 1.500, gioi han 300.000", phi_co_ban(2), phi_uu_tien(1_500, 300_000), "thuc thi loi, van thu phi"),
        ("1 chu ky + Ed25519 kiem 1 chu ky, gia 3, gioi han 333.333", phi_co_ban(1, 1), phi_uu_tien(3, 333_333), "thanh cong"),
        ("giao dich V1, phi uu tien 777 lamport", phi_co_ban(1), 777, "FeesOnly (loi nap tai khoan), van thu phi"),
    ]
    print(f"{'giao dich':<58} {'co ban':>8} {'uu tien':>8} {'tong':>8}  ket cuc")
    for mo_ta, co_ban, uu_tien, ket_cuc in slot:
        print(f"{mo_ta:<58} {cham(co_ban):>8} {cham(uu_tien):>8} {cham(co_ban + uu_tien):>8}  {ket_cuc}")
    tong_cb = sum(s[1] for s in slot)
    tong_ut = sum(s[2] for s in slot)
    dot, nhan = chia_phi(tong_cb, tong_ut)
    print(f"{'tong cua slot':<58} {cham(tong_cb):>8} {cham(tong_ut):>8} {cham(tong_cb + tong_ut):>8}")
    print(f"dot = {cham(tong_cb)} x 50 // 100 = {cham(dot)}; nguoi nhan = {cham(tong_ut)} + ({cham(tong_cb)} - {cham(dot)}) = {cham(nhan)}; "
          f"dot + nguoi nhan = {cham(dot + nhan)}")
    assert dot + nhan == tong_cb + tong_ut
    print(f"ti le nguoi nhan / tong phi = {nhan / (tong_cb + tong_ut) * 100:.2f}%")
    print("phi co ban la boi cua 5.000 nen 50% luon la so nguyen: chia theo slot va chia theo tung giao dich cho cung ket qua.")
    tung_gd = sum(chia_phi(s[1], 0)[0] for s in slot)
    print(f"  dot tinh theo tung giao dich roi cong: {cham(tung_gd)}; tinh tren tong: {cham(dot)}; bang nhau: {tung_gd == dot}")
    gia_dinh = [5_001, 5_001, 5_001]
    print(f"vi du gia dinh (phi moi chu ky le, khong co tren mang chinh): ba giao dich phi co ban {gia_dinh}: "
          f"dot theo slot {chia_phi(sum(gia_dinh), 0)[0]}, dot theo tung giao dich {sum(chia_phi(x, 0)[0] for x in gia_dinh)}")


if __name__ == "__main__":
    chinh()
