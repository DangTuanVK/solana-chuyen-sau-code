"""Chi phí theo mô hình chi phí (cost model) và ưu tiên trong bộ lập lịch của một giao dịch.

Chương trình chép lại hai công thức của Agave v4.5.0 và áp cho giao dịch chuyển 0,01 SOL của sách
(khóa sinh từ hạt giống [1]*32 và [2]*32, blockhash [7]*32, như code/ch3/dung_giao_dich.py):

  chi phí  CostModel::calculate_cost_for_executed_transaction, agave/cost-model/src/cost_model.rs:50-72,
           gọi calculate_transaction_cost (:103-127) với các thành phần
             get_signature_cost            :130-152   720 x chữ ký giao dịch + chữ ký do precompile kiểm
             get_write_lock_cost           :155-157   300 x số khóa ghi yêu cầu
             get_instructions_data_cost    :181-183   tổng byte dữ liệu của MỌI lệnh, chia nguyên cho 4
             programs_execution_cost                  giới hạn CU của giao dịch (đặt bằng lệnh hoặc mặc định)
             calculate_loaded_accounts_data_size_cost :196-201   8 CU x số trang 32 KiB của giới hạn nạp
           TransactionCost::sum cộng năm thành phần này (transaction_cost.rs:13-19);
           allocated_accounts_data_size (byte cấp phát) là thành phần thứ sáu, tính riêng theo byte.
  ưu tiên  calculate_priority_and_cost, agave/core/src/transaction_priority.rs:31-65:
           priority = reward x 10^6 / (cost + 1), số nguyên, phép nhân và chia bão hòa;
           reward = phí ưu tiên + (phí cơ bản - 50% phí cơ bản bị đốt), fee_distribution.rs:118-127.
  dự trữ   QosService::compute_transaction_costs, agave/core/src/banking_stage/qos_service.rs:58-79:
           CostModel::calculate_cost (cùng công thức), chi phí nạp tối thiểu một trang.
  sửa lại  remove_or_update_recorded_transaction_costs, qos_service.rs:159-204: sau cam kết, phần
           (CU yêu cầu + chi phí nạp theo giới hạn) được thay bằng (CU đã dùng + chi phí nạp thật).

Giới hạn CU mặc định, phí ưu tiên và phép chia phí dùng lại các hàm đã kiểm ở code/ch3/phi.py.
solders chỉ dùng để dựng giao dịch và đếm chữ ký, khóa ghi, byte dữ liệu lệnh. Không dùng mạng.

Chạy: python3 chi_phi_uu_tien.py > ket-qua/chi_phi_uu_tien.txt"""
import os
import sys

from solders.compute_budget import (set_compute_unit_limit, set_compute_unit_price,
                                    set_loaded_accounts_data_size_limit)
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message, MessageV1, TransactionConfig
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "ch3"))
from phi import (CU_TOI_DA, LAMPORT_MOI_CHU_KY, chia_phi, gioi_han_cu, phi_uu_tien)  # noqa: E402

import hang_so as hs  # noqa: E402
from hang_so import cham  # noqa: E402

A = Keypair.from_seed(bytes([1] * 32))
B = Keypair.from_seed(bytes([2] * 32))
BLOCKHASH = Hash(bytes([7] * 32))
LAMPORT = 10_000_000
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
COMPUTE_BUDGET = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
# Chương trình thường (không phải builtin) dùng cho ví dụ 200.000 CU: địa chỉ sinh từ hạt giống [9]*32
CT_THUONG = Keypair.from_seed(bytes([9] * 32)).pubkey()
TK_NONG = Keypair.from_seed(bytes([3] * 32)).pubkey()           # tài khoản ghi dùng chung X
CU_CHUYEN_SOL = 150            # CU lệnh System::Transfer dùng thật (code/svm-thu/ket-qua/chuyen_sol.txt)
NAP_CHUYEN_SOL = 149           # byte nạp thật của giao dịch chuyển SOL (code/ch3/ket-qua/nap_tai_khoan.txt, dòng 7)


def so_trang(byte):
    """calculate_pages_for_bytes, cost_model.rs:186-190: làm tròn lên theo trang 32 KiB."""
    return (byte + hs.TRANG_NAP - 1) // hs.TRANG_NAP


def chi_phi_nap(byte):
    return so_trang(byte) * hs.CU_MOI_TRANG


def chi_phi(so_chu_ky, so_khoa_ghi, byte_du_lieu, cu, byte_nap, precompile=(0, 0, 0)):
    """Năm thành phần cộng vào giới hạn khối, theo thứ tự của TransactionCost. precompile: số chữ ký
    do lệnh secp256k1, ed25519, secp256r1 kiểm."""
    k1, ed, r1 = precompile
    tp = {
        "chu ky": so_chu_ky * hs.CP_CHU_KY + k1 * hs.CP_SECP256K1 + ed * hs.CP_ED25519 + r1 * hs.CP_SECP256R1,
        "khoa ghi": so_khoa_ghi * hs.CP_KHOA_GHI,
        "du lieu lenh": byte_du_lieu // hs.BYTE_MOI_CU,
        "thuc thi": cu,
        "nap": chi_phi_nap(byte_nap),
    }
    return tp, sum(tp.values())


def uu_tien(phan_thuong, tong_chi_phi):
    """reward.saturating_mul(10^6).saturating_div(cost.saturating_add(1)) trên u64."""
    tu = min(phan_thuong * hs.HE_SO_UU_TIEN, 2**64 - 1)
    return tu // (tong_chi_phi + 1)


def ten_ct(khoa):
    return {SYSTEM: "System", COMPUTE_BUDGET: "ComputeBudget"}.get(khoa, "Thuong")


def dem(msg):
    """(số chữ ký, số khóa ghi yêu cầu, tổng byte dữ liệu lệnh, tên chương trình của từng lệnh).

    Số khóa ghi = số khóa - số khóa chỉ đọc theo header (SanitizedMessage::num_write_locks,
    solana-message-6.0.0/src/sanitized.rs:306-310): đếm theo khai báo, chưa hạ quyền khóa dành riêng."""
    h = msg.header
    khoa = list(msg.account_keys)
    so_khoa_ghi = len(khoa) - h.num_readonly_signed_accounts - h.num_readonly_unsigned_accounts
    byte_dl = sum(len(bytes(ix.data)) for ix in msg.instructions)
    ct = [ten_ct(khoa[ix.program_id_index]) for ix in msg.instructions]
    return h.num_required_signatures, so_khoa_ghi, byte_dl, ct


def tinh_legacy(lenh, dat_cu=None, gia=0, dat_nap=None):
    """Giao dịch legacy: cấu hình lấy từ các lệnh ComputeBudget (chương 3, mục 3.2.4)."""
    msg = Message.new_with_blockhash(lenh, A.pubkey(), BLOCKHASH)
    so_ck, so_kg, byte_dl, ct = dem(msg)
    cu = gioi_han_cu(ct, dat_cu)
    byte_nap = hs.NAP_MAC_DINH if dat_nap is None else min(dat_nap, hs.NAP_MAC_DINH)
    phi_ut = phi_uu_tien(gia, cu)
    return so_ck, so_kg, byte_dl, cu, byte_nap, phi_ut


def tinh_v1(lenh, phi_ut=None, cu=None, nap=None):
    """Giao dịch V1: cấu hình nằm trong message; trường vắng mặt nhận 0
    (runtime-transaction/src/transaction_meta.rs:140-155, 191-211)."""
    msg = MessageV1.try_compile(A.pubkey(), lenh, BLOCKHASH,
                                TransactionConfig(priority_fee=phi_ut, compute_unit_limit=cu,
                                                  loaded_accounts_data_size_limit=nap))
    so_ck, so_kg, byte_dl, _ = dem(msg)
    return (so_ck, so_kg, byte_dl, min(cu or 0, CU_TOI_DA), min(nap or 0, hs.NAP_MAC_DINH), phi_ut or 0)


def bao_cao(ten, tham_so):
    so_ck, so_kg, byte_dl, cu, byte_nap, phi_ut = tham_so
    tp, tong = chi_phi(so_ck, so_kg, byte_dl, cu, byte_nap)
    co_ban = so_ck * LAMPORT_MOI_CHU_KY
    dot, nhan = chia_phi(co_ban, phi_ut)
    ut = uu_tien(nhan, tong)
    print(f"[{ten}]")
    print(f"  dau vao: {so_ck} chu ky, {so_kg} khoa ghi, {byte_dl} byte du lieu lenh, gioi han CU {cham(cu)}, "
          f"gioi han nap {cham(byte_nap)} byte = {cham(so_trang(byte_nap))} trang")
    print("  chi phi: " + " + ".join(f"{cham(v)} ({k})" for k, v in tp.items()) + f" = {cham(tong)}")
    print(f"  phi: co ban {cham(co_ban)} + uu tien {cham(phi_ut)} lamport; dot {cham(dot)}; "
          f"lanh dao nhan {cham(nhan)}")
    print(f"  uu tien = floor({cham(nhan)} x 10^6 / ({cham(tong)} + 1)) = {cham(ut)}")
    return tong, ut


def chinh():
    print("== 0. Hang so doc lai tu ma Agave v4.5.0")
    hs.in_hang_so(lambda ten: not ten.startswith(("SLOT_PARAMS_3", "SLOT_PARAMS_25", "LEGACY", "Data::", "DATA_",
                                                  "TIME_", "BLOCK_PRODUCTION", "NUM_CONS", "DEFAULT_MS",
                                                  "DEFAULT_SCHEDULER", "CHANNEL", "max_scanned", "ENTRY_")))
    print()
    print("== 1. Cong thuc")
    print("chi phi  c = 720 x chu_ky + 6.690 x ck_secp256k1 + 2.400 x ck_ed25519 + 4.800 x ck_secp256r1")
    print("             + 300 x khoa_ghi + floor(byte_du_lieu_lenh / 4) + gioi_han_CU + 8 x ceil(gioi_han_nap / 32.768)")
    print("uu tien  p = floor(phan_thuong x 10^6 / (c + 1)); phan_thuong = phi_uu_tien + phi_co_ban - floor(phi_co_ban x 50 / 100)")
    print("byte cap phat (allocated_accounts_data_size) tinh rieng, khong cong vao c")
    print()

    print("== 2. Giao dich chuyen 0,01 SOL tu A sang B (khoa tu hat giong [1]*32, [2]*32)")
    ix = transfer(TransferParams(from_pubkey=A.pubkey(), to_pubkey=B.pubkey(), lamports=LAMPORT))
    CU, GIA, NAP = 1_000, 2_000_000, 32 * 1024
    kq = {}
    kq["a"] = bao_cao("a. legacy, khong co lenh ComputeBudget", tinh_legacy([ix]))
    kq["b"] = bao_cao(f"b. legacy, SetComputeUnitLimit({cham(CU)}) + SetComputeUnitPrice({cham(GIA)})",
                      tinh_legacy([set_compute_unit_limit(CU), set_compute_unit_price(GIA), ix], CU, GIA))
    kq["c"] = bao_cao(f"c. legacy, SetLoadedAccountsDataSizeLimit({cham(NAP)})",
                      tinh_legacy([set_loaded_accounts_data_size_limit(NAP), ix], dat_nap=NAP))
    kq["d"] = bao_cao("d. legacy, ca ba lenh ComputeBudget",
                      tinh_legacy([set_compute_unit_limit(CU), set_compute_unit_price(GIA),
                                   set_loaded_accounts_data_size_limit(NAP), ix], CU, GIA, NAP))
    phi_v1 = phi_uu_tien(GIA, CU)
    kq["e"] = bao_cao(f"e. V1, cau hinh: phi uu tien {cham(phi_v1)} lamport, gioi han CU {cham(CU)}, gioi han nap {cham(NAP)}",
                      tinh_v1([ix], phi_v1, CU, NAP))
    kq["f"] = bao_cao("f. V1, cau hinh rong (gioi han CU 0: giao dich nay that bai khi thuc thi, chi de thay cong thuc)",
                      tinh_v1([ix]))
    assert kq["a"] == (20_707, 120_726) and kq["c"] == (7_332, 340_924)   # hai số dàn ý dự đoán
    print(f"ti le uu tien c/a = {kq['c'][1] / kq['a'][1]:.3f}; d/b = {kq['d'][1] / kq['b'][1]:.3f}")
    print()

    print("== 3. Chi phi du tru truoc thuc thi va chi phi sau cam ket cua giao dich a")
    tp, du_tru = chi_phi(1, 2, 12, 3_000, hs.NAP_MAC_DINH)
    tp2, sau = chi_phi(1, 2, 12, CU_CHUYEN_SOL, NAP_CHUYEN_SOL)
    print(f"du tru (CU yeu cau 3.000, gioi han nap 64 MiB): {cham(du_tru)}")
    print(f"sau cam ket (CU da dung {CU_CHUYEN_SOL}, nap that {NAP_CHUYEN_SOL} byte = {so_trang(NAP_CHUYEN_SOL)} trang): "
          + " + ".join(cham(v) for v in tp2.values()) + f" = {cham(sau)}")
    print(f"phan tra lai cho khoi sau cam ket: {cham(du_tru - sau)} = {100 * (du_tru - sau) / du_tru:.1f}% chi phi du tru")
    print()

    print("== 4. Uu tien theo gia CU va gioi han CU (1 chu ky, 2 khoa ghi; lenh chuyen SOL + SetComputeUnitLimit + SetComputeUnitPrice)")
    print(f"{'gioi han CU':>12} {'gia (micro-lamport/CU)':>24} {'phi uu tien':>12} {'phan thuong':>12} "
          f"{'chi phi (nap 64 MiB)':>21} {'uu tien':>12} {'chi phi (nap 32 KiB)':>21} {'uu tien':>12}")
    for cu in (450, 1_000, 200_000, 1_400_000):
        for gia in (0, 1_000, 100_000, 10_000_000):
            lenh = [set_compute_unit_limit(cu), set_compute_unit_price(gia), ix]
            so_ck, so_kg, byte_dl, cu2, nap, phi_ut = tinh_legacy(lenh, cu, gia)
            _, nhan = chia_phi(so_ck * LAMPORT_MOI_CHU_KY, phi_ut)
            _, c1 = chi_phi(so_ck, so_kg, byte_dl, cu2, nap)
            lenh2 = lenh[:2] + [set_loaded_accounts_data_size_limit(NAP), ix]
            so_ck, so_kg, byte_dl2, cu2, nap2, _ = tinh_legacy(lenh2, cu, gia, NAP)
            _, c2 = chi_phi(so_ck, so_kg, byte_dl2, cu2, nap2)
            print(f"{cham(cu):>12} {cham(gia):>24} {cham(phi_ut):>12} {cham(nhan):>12} {cham(c1):>21} "
                  f"{cham(uu_tien(nhan, c1)):>12} {cham(c2):>21} {cham(uu_tien(nhan, c2)):>12}")
    print("nhan xet: voi gia 0, phan thuong van la 2.500 lamport (nua phi co ban), nen uu tien khac 0 va giam khi chi phi tang")
    print()

    print("== 5. So giao dich toi da moi khoi va moi tai khoan ghi tren mang chinh (slot 200 ms, cong raise_block_limits_to_100m da bat)")
    tk, khoi, cap = hs.gioi_han(200, True)
    print(f"gioi han: khoi {cham(khoi)} CU; moi tai khoan ghi {cham(tk)} CU; cap phat {cham(cap)} byte "
          f"(SlotParams::cost_limits, agave/runtime/src/slot_params.rs:94-119)")
    ix_thuong = Instruction(CT_THUONG, bytes(16), [AccountMeta(TK_NONG, is_signer=False, is_writable=True)])
    CU200 = 200_000
    NAP256 = 256 * 1024
    vd = [
        ("chuyen SOL, khong ComputeBudget, luc du tru", tinh_legacy([ix])[:5]),
        ("chuyen SOL, sau cam ket (150 CU, 1 trang)", (1, 2, 12, CU_CHUYEN_SOL, NAP_CHUYEN_SOL)),
        ("200.000 CU, ghi X, nap mac dinh 64 MiB, luc du tru",
         tinh_legacy([set_compute_unit_limit(CU200), set_compute_unit_price(1_000), ix_thuong], CU200, 1_000)[:5]),
        ("200.000 CU, ghi X, gioi han nap 256 KiB, luc du tru",
         tinh_legacy([set_compute_unit_limit(CU200), set_compute_unit_price(1_000),
                      set_loaded_accounts_data_size_limit(NAP256), ix_thuong], CU200, 1_000, NAP256)[:5]),
        ("200.000 CU yeu cau, dung het, nap that 256 KiB, sau cam ket",
         tinh_legacy([set_compute_unit_limit(CU200), set_compute_unit_price(1_000), ix_thuong], CU200, 1_000)[:3]
         + (CU200, NAP256)),
        ("200.000 CU yeu cau, dung 60.000, nap that 256 KiB, sau cam ket",
         tinh_legacy([set_compute_unit_limit(CU200), set_compute_unit_price(1_000), ix_thuong], CU200, 1_000)[:3]
         + (60_000, NAP256)),
    ]
    print(f"{'giao dich':<64} {'chi phi':>9} {'toi da/khoi':>12} {'toi da/tai khoan':>17} {'moi giay/khoi':>14} {'moi giay/tai khoan':>19}")
    for ten, (so_ck, so_kg, byte_dl, cu, nap) in vd:
        _, c = chi_phi(so_ck, so_kg, byte_dl, cu, nap)
        print(f"{ten:<64} {cham(c):>9} {cham(khoi // c):>12} {cham(tk // c):>17} {cham(khoi // c * 5):>14} {cham(tk // c * 5):>19}")
    print("moi giay = 5 khoi (slot 200 ms). Hang 'luc du tru' la so giao dich cung luc giu cho truoc khi thuc thi;")
    print("hang 'sau cam ket' la so giao dich mot khoi chua duoc khi moi giao dich da duoc sua ve chi phi that.")
    print()

    print("== 6. Gioi han cua CostTracker theo do dai slot (bai tap 3)")
    print(f"{'slot (ms)':>9} {'cong 100M':>10} {'moi tai khoan':>14} {'khoi':>12} {'cap phat (byte)':>16} {'CU moi giay':>13}")
    for ms in (400, 350, 300, 250, 200):
        for cong in (False, True):
            tk, khoi, cap = hs.gioi_han(ms, cong)
            print(f"{ms:>9} {'bat' if cong else 'tat':>10} {cham(tk):>14} {cham(khoi):>12} {cham(cap):>16} {cham(khoi * 1000 // ms):>13}")
    print()

    print("== 7. Bai tap 1 (so doi chieu): 2 chu ky, 3 khoa ghi, 40 byte du lieu lenh chuong trinh thuong, phi uu tien 10.000 lamport")
    # legacy: SetComputeUnitLimit(50.000) 5 byte + SetComputeUnitPrice 9 byte + lệnh 40 byte
    gia = 10_000 * 10**6 // 50_000
    assert phi_uu_tien(gia, 50_000) == 10_000
    _, c = chi_phi(2, 3, 40 + 5 + 9, 50_000, hs.NAP_MAC_DINH)
    _, nhan = chia_phi(2 * LAMPORT_MOI_CHU_KY, 10_000)
    print(f"co SetComputeUnitLimit(50.000), SetComputeUnitPrice({cham(gia)}): chi phi {cham(c)}; phan thuong {cham(nhan)}; uu tien {cham(uu_tien(nhan, c))}")
    # bỏ lệnh đặt giới hạn: 1 lệnh thường 200.000 + 1 lệnh ComputeBudget 3.000; phí ưu tiên tính trên 203.000 CU
    cu = gioi_han_cu(["ComputeBudget", "Thuong"])
    phi_ut = phi_uu_tien(gia, cu)
    _, c = chi_phi(2, 3, 40 + 9, cu, hs.NAP_MAC_DINH)
    _, nhan = chia_phi(2 * LAMPORT_MOI_CHU_KY, phi_ut)
    print(f"bo SetComputeUnitLimit, giu gia {cham(gia)}: gioi han CU {cham(cu)}; phi uu tien {cham(phi_ut)}; chi phi {cham(c)}; phan thuong {cham(nhan)}; uu tien {cham(uu_tien(nhan, c))}")
    gia2 = 10_000 * 10**6 // cu
    phi_ut2 = phi_uu_tien(gia2, cu)
    _, nhan2 = chia_phi(2 * LAMPORT_MOI_CHU_KY, phi_ut2)
    print(f"bo SetComputeUnitLimit, ha gia xuong {cham(gia2)} de phi uu tien con {cham(phi_ut2)}: chi phi {cham(c)}; phan thuong {cham(nhan2)}; uu tien {cham(uu_tien(nhan2, c))}")


if __name__ == "__main__":
    chinh()
