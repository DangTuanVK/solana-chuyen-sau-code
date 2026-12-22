"""Bảng giá CU của các syscall mật mã trong Agave v4.5.0 và trạng thái cổng trên mạng chính.

Hằng số chép từ SVMTransactionExecutionCost::default
(agave/program-runtime/src/execution_budget.rs:230-293); khi chạy, chương trình mở lại tệp đó
và kiểm từng hằng nằm đúng dòng đã ghi. Công thức lấy từ chỗ dùng trong
agave/syscalls/src/lib.rs (số dòng ghi ở từng hàm). Trạng thái cổng đọc từ
phan-tich/cong-tinh-nang.txt (lấy qua RPC ngày 22/12/2026).
Chạy: python3 gia_cu.py > ket-qua/gia_cu.txt"""
import os
import re

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
TEP_GIA = os.path.join(GOC, "code-solana", "agave", "program-runtime", "src", "execution_budget.rs")
TEP_CONG = os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt")

# tên trường: (giá trị, dòng trong execution_budget.rs)
GIA = {
    "create_program_address_units": (1500, 234),
    "sha256_base_cost": (85, 236),
    "sha256_byte_cost": (1, 237),
    "secp256k1_recover_cost": (25_000, 241),
    "syscall_base_cost": (100, 242),
    "curve25519_edwards_validate_point_cost": (159, 243),
    "curve25519_edwards_add_cost": (473, 244),
    "curve25519_edwards_subtract_cost": (475, 245),
    "curve25519_edwards_multiply_cost": (2_177, 246),
    "curve25519_edwards_msm_base_cost": (2_273, 247),
    "curve25519_edwards_msm_incremental_cost": (758, 248),
    "curve25519_ristretto_validate_point_cost": (169, 249),
    "curve25519_ristretto_add_cost": (521, 250),
    "curve25519_ristretto_subtract_cost": (519, 251),
    "curve25519_ristretto_multiply_cost": (2_208, 252),
    "curve25519_ristretto_msm_base_cost": (2303, 253),
    "curve25519_ristretto_msm_incremental_cost": (788, 254),
    "mem_op_base_cost": (10, 256),
    "alt_bn128_g1_addition_cost": (334, 257),
    "alt_bn128_g2_addition_cost": (535, 258),
    "alt_bn128_g1_multiplication_cost": (3_840, 259),
    "alt_bn128_g2_multiplication_cost": (15_670, 260),
    "alt_bn128_pairing_one_pair_cost_first": (36_364, 261),
    "alt_bn128_pairing_one_pair_cost_other": (12_121, 262),
    "big_modular_exponentiation_base_cost": (50, 263),
    "poseidon_cost_coefficient_a": (61, 265),
    "poseidon_cost_coefficient_c": (542, 266),
    "alt_bn128_g1_compress": (30, 268),
    "alt_bn128_g1_decompress": (398, 269),
    "alt_bn128_g2_compress": (86, 270),
    "alt_bn128_g2_decompress": (13610, 271),
    "bls12_381_g1_add_cost": (128, 272),
    "bls12_381_g2_add_cost": (203, 273),
    "bls12_381_g1_subtract_cost": (129, 274),
    "bls12_381_g2_subtract_cost": (204, 275),
    "bls12_381_g1_multiply_cost": (4_627, 276),
    "bls12_381_g2_multiply_cost": (8_255, 277),
    "bls12_381_g1_decompress_cost": (2_100, 278),
    "bls12_381_g2_decompress_cost": (3_050, 279),
    "bls12_381_g1_validate_cost": (1_565, 280),
    "bls12_381_g2_validate_cost": (1_968, 281),
    "bls12_381_one_pair_cost": (25_445, 282),
    "bls12_381_additional_pair_cost": (13_023, 283),
    "secp256r1_add_cost": (520, 284),
    "secp256r1_subtract_cost": (520, 285),
    "secp256r1_multiply_cost": (9_000, 286),
    "secp256r1_msm_base_cost": (9_000, 287),
    "secp256r1_msm_incremental_cost": (3_800, 288),
    "secp256r1_validate_cost": (20, 289),
    "secp256r1_decompress_cost": (610, 290),
}
MAX_COMPUTE_UNIT_LIMIT = 1_400_000  # execution_budget.rs:26
ALT_BN128_PAIRING_ELEMENT_SIZE = 192  # solana-bn254 3.2.1, src/pairing.rs:20 (G1 64 byte + G2 128 byte)
ALT_BN128_PAIRING_OUTPUT_SIZE = 32  # solana-bn254 3.2.1, src/pairing.rs:22
BLS12_381_MAX_PAIRING_LENGTH = 8  # solana-bls12-381-syscall 0.1.1, src/pairing.rs:13,29
POSEIDON_MAX_INPUTS = 12  # agave/syscalls/src/lib.rs:2577
MSM_MAX_POINTS = 512  # agave/syscalls/src/lib.rs:1858


def g(ten):
    return GIA[ten][0]


def kiem_hang_so():
    """Mở execution_budget.rs, xác nhận mỗi hằng đúng giá trị ở đúng dòng. Trả về số hằng đã kiểm."""
    dong = open(TEP_GIA, encoding="utf-8").read().split("\n")
    for ten, (gia_tri, so_dong) in GIA.items():
        m = re.match(rf"\s+{ten}: ([0-9_]+),", dong[so_dong - 1])
        assert m and int(m.group(1).replace("_", "")) == gia_tri, (ten, dong[so_dong - 1])
    assert "MAX_COMPUTE_UNIT_LIMIT: u32 = 1_400_000" in dong[25]
    return len(GIA)


def doc_cong():
    """Đọc cong-tinh-nang.txt: tên cổng -> (slot, epoch) nếu đã bật, None nếu chưa."""
    cong, dau = {}, ""
    for d in open(TEP_CONG, encoding="utf-8"):
        if d.startswith("lay luc"):
            dau = d.strip()
        m = re.match(r"^(\d+) ep (\d+) (\S+) \|", d)
        if m:
            cong[m.group(3)] = (int(m.group(1)), int(m.group(2)))
        m = re.match(r"^(None|khong-phai-feature) (\S+) \|", d)
        if m:
            cong[m.group(2)] = None
    return cong, dau


# --- Công thức, theo chỗ dùng trong agave/syscalls/src/lib.rs ---

def gia_bam(*do_dai_lat):
    """SyscallHash::rust, lib.rs:2853 (giá gốc) và 2871-2881: mỗi lát max(10, byte_cost * len // 2).
    Dùng chung cho sol_sha256, sol_keccak256, sol_blake3, sol_sha512 (lib.rs:207-292)."""
    return g("sha256_base_cost") + sum(max(g("mem_op_base_cost"), g("sha256_byte_cost") * (n // 2)) for n in do_dai_lat)


def gia_try_find(so_lan_thu):
    """SyscallTryFindProgramAddress::rust, lib.rs:859-862 (lần đầu) và 895-898 (sau mỗi lần trượt)."""
    return g("create_program_address_units") * so_lan_thu


def gia_msm(nhom, n):
    """sol_curve_multiscalar_mul, lib.rs:1871-1880, 1911-1920, 1953-1962: gốc + thêm * (n - 1)."""
    return g(f"{nhom}_msm_base_cost") + g(f"{nhom}_msm_incremental_cost") * max(n - 1, 0)


def gia_cap_bls(k):
    """sol_curve_pairing_map với BLS12-381, lib.rs:2051-2057."""
    return g("bls12_381_one_pair_cost") + g("bls12_381_additional_pair_cost") * max(k - 1, 0)


def gia_cap_bn254(k):
    """sol_alt_bn128_group_op, phép ghép cặp, lib.rs:2392-2406: đầu vào 192 * k byte."""
    dau_vao = ALT_BN128_PAIRING_ELEMENT_SIZE * k
    return (g("alt_bn128_pairing_one_pair_cost_first") + g("alt_bn128_pairing_one_pair_cost_other") * max(k - 1, 0)
            + g("sha256_base_cost") + dau_vao + ALT_BN128_PAIRING_OUTPUT_SIZE)


def gia_nen_bn254(ten):
    """sol_alt_bn128_compression, lib.rs:2689-2713: syscall_base_cost cộng giá của phép."""
    return g("syscall_base_cost") + g(ten)


def gia_poseidon(n):
    """poseidon_cost, execution_budget.rs:315-323; gọi ở lib.rs:2587."""
    return g("poseidon_cost_coefficient_a") * n * n + g("poseidon_cost_coefficient_c")


def cham(n):
    return f"{n:,}".replace(",", ".")


if __name__ == "__main__":
    so_hang = kiem_hang_so()
    cong, dau = doc_cong()
    print("# Gia CU cua syscall mat ma, Agave v4.5.0;", so_hang, "hang so da doi chieu voi execution_budget.rs")
    print("# Trang thai cong: phan-tich/cong-tinh-nang.txt,", dau, "(22/12/2026)")

    def trang_thai(ten_cong):
        if ten_cong is None:
            return "co (khong qua cong)"
        tt = cong[ten_cong]
        return f"co ({ten_cong}, epoch {tt[1]}, slot {cham(tt[0])})" if tt else f"CHUA ({ten_cong} chua dang ky)"

    def hang(syscall, cong_thuc, vi_du, ten_cong):
        print(f"{syscall:44} | {cong_thuc:52} | {vi_du:58} | {trang_thai(ten_cong)}")

    print(f"\n{'syscall':44} | {'cong thuc CU':52} | {'vi du':58} | da bat tren mang chinh")
    bam = "85 + tong max(10, len div 2) tren tung lat"
    vd_bam = "; ".join(f"{n} byte: {gia_bam(n)}" for n in (32, 64, 200, 1000))
    hang("sol_sha256", bam, vd_bam, None)
    hang("sol_keccak256", bam, "nhu sol_sha256", None)
    hang("sol_sha512", bam, "nhu sol_sha256", "enable_sha512_syscall")
    hang("sol_blake3", bam, "nhu sol_sha256", "blake3_syscall_enabled")
    hang("sol_create_program_address", "1.500", cham(g("create_program_address_units")), None)
    hang("sol_try_find_program_address", "1.500 * so lan thu",
         "; ".join(f"{k} lan: {cham(gia_try_find(k))}" for k in (1, 2, 13)) + f"; het 255 bump: {cham(gia_try_find(256))}", None)
    hang("sol_secp256k1_recover", "25.000", cham(g("secp256k1_recover_cost")), None)
    for nhom, ten in (("curve25519_edwards", "Edwards"), ("curve25519_ristretto", "Ristretto")):
        hang(f"sol_curve_validate_point {ten}", "hang so", cham(g(f"{nhom}_validate_point_cost")), "curve25519_syscall_enabled")
        hang(f"sol_curve_group_op {ten} cong/tru/nhan", "hang so",
             " / ".join(cham(g(f"{nhom}_{p}_cost")) for p in ("add", "subtract", "multiply")), "curve25519_syscall_enabled")
        hang(f"sol_curve_multiscalar_mul {ten}",
             f"{cham(g(nhom + '_msm_base_cost'))} + {g(nhom + '_msm_incremental_cost')} * (n - 1), n <= {MSM_MAX_POINTS}",
             "; ".join(f"n={n}: {cham(gia_msm(nhom, n))}" for n in (1, 2, 10, MSM_MAX_POINTS)), "curve25519_syscall_enabled")
    for nh in ("g1", "g2"):
        hang(f"sol_curve_group_op BLS12-381 {nh.upper()} cong/tru/nhan", "hang so",
             " / ".join(cham(g(f"bls12_381_{nh}_{p}_cost")) for p in ("add", "subtract", "multiply")), "enable_bls12_381_syscall")
        hang(f"sol_curve_decompress BLS12-381 {nh.upper()}", "hang so", cham(g(f"bls12_381_{nh}_decompress_cost")), "enable_bls12_381_syscall")
        hang(f"sol_curve_validate_point BLS12-381 {nh.upper()}", "hang so", cham(g(f"bls12_381_{nh}_validate_cost")), "enable_bls12_381_syscall")
    hang("sol_curve_pairing_map BLS12-381",
         f"{cham(g('bls12_381_one_pair_cost'))} + {cham(g('bls12_381_additional_pair_cost'))} * (k - 1), k <= {BLS12_381_MAX_PAIRING_LENGTH}",
         "; ".join(f"{k} cap: {cham(gia_cap_bls(k))}" for k in (1, 2, 8)), "enable_bls12_381_syscall")
    hang("sol_curve_group_op secp256r1 cong/tru/nhan", "hang so",
         " / ".join(cham(g(f"secp256r1_{p}_cost")) for p in ("add", "subtract", "multiply")), "secp256r1_syscall_enabled")
    hang("sol_curve_multiscalar_mul secp256r1",
         f"{cham(g('secp256r1_msm_base_cost'))} + {cham(g('secp256r1_msm_incremental_cost'))} * (n - 1)",
         "; ".join(f"n={n}: {cham(gia_msm('secp256r1', n))}" for n in (1, 2)), "secp256r1_syscall_enabled")
    hang("sol_curve_validate_point/decompress secp256r1", "hang so",
         f"{g('secp256r1_validate_cost')} / {g('secp256r1_decompress_cost')}", "secp256r1_syscall_enabled")
    hang("sol_alt_bn128_group_op G1 cong/nhan", "hang so",
         f"{g('alt_bn128_g1_addition_cost')} / {cham(g('alt_bn128_g1_multiplication_cost'))}", "enable_alt_bn128_syscall")
    hang("sol_alt_bn128_group_op G2 cong/nhan", "hang so",
         f"{g('alt_bn128_g2_addition_cost')} / {cham(g('alt_bn128_g2_multiplication_cost'))}", "enable_alt_bn128_g2_syscalls")
    hang("sol_alt_bn128_group_op ghep cap",
         "36.364 + 12.121 * (k - 1) + 85 + 192 * k + 32",
         "; ".join(f"{k} cap: {cham(gia_cap_bn254(k))}" for k in (1, 2, 4)), "enable_alt_bn128_syscall")
    hang("sol_alt_bn128_group_op ma little-endian", "nhu ma big-endian", "", "alt_bn128_little_endian")
    hang("sol_alt_bn128_compression G1 nen/giai nen", "100 + hang so",
         f"{gia_nen_bn254('alt_bn128_g1_compress')} / {gia_nen_bn254('alt_bn128_g1_decompress')}", "enable_alt_bn128_compression_syscall")
    hang("sol_alt_bn128_compression G2 nen/giai nen", "100 + hang so",
         f"{gia_nen_bn254('alt_bn128_g2_compress')} / {cham(gia_nen_bn254('alt_bn128_g2_decompress'))}", "enable_alt_bn128_compression_syscall")
    hang("sol_poseidon", f"61 * n^2 + 542, n <= {POSEIDON_MAX_INPUTS}",
         "; ".join(f"n={n}: {cham(gia_poseidon(n))}" for n in (1, 2, 3, 12)), "enable_poseidon_syscall")
    hang("sol_big_mod_exp", "50 + chi phi theo do dai (de chuong 13)", "", "enable_big_mod_exp_syscall")

    print("\n== Vi du bam nhieu lat")
    print("SHA-256 khong lat nao:", gia_bam(), "; mot lat 0 byte:", gia_bam(0), "; mot lat 19 byte:", gia_bam(19),
          "; mot lat 20 byte:", gia_bam(20), "; mot lat 22 byte:", gia_bam(22))
    print("SHA-256 hai lat 32 byte:", gia_bam(32, 32), "; mot lat 64 byte:", gia_bam(64))
    print("SHA-256 bon lat cua mot PDA (5 + 1 + 32 + 21 byte, tinh bang sol_sha256):", gia_bam(5, 1, 32, 21),
          "; so voi sol_create_program_address:", g("create_program_address_units"))

    print("\n== Bai toan: so cap BN254 toi da trong", cham(MAX_COMPUTE_UNIT_LIMIT), "CU (mot loi goi, chua ke chi phi lenh)")
    k = 1
    while gia_cap_bn254(k + 1) <= MAX_COMPUTE_UNIT_LIMIT:
        k += 1
    print(f"k = {k}: {cham(gia_cap_bn254(k))} CU; k = {k + 1}: {cham(gia_cap_bn254(k + 1))} CU")
    print(f"gia moi cap them: {cham(gia_cap_bn254(2) - gia_cap_bn254(1))} CU (12.121 + 192)")
    print(f"BLS12-381: toi da {BLS12_381_MAX_PAIRING_LENGTH} cap moi loi goi = {cham(gia_cap_bls(BLS12_381_MAX_PAIRING_LENGTH))} CU;",
          f"so loi goi 8 cap trong {cham(MAX_COMPUTE_UNIT_LIMIT)} CU: {MAX_COMPUTE_UNIT_LIMIT // gia_cap_bls(8)}")
    print("kiem chu ky BLS (2 cap) bang syscall:", cham(gia_cap_bls(2)), "CU; Groth16 tren BN254 (4 cap):", cham(gia_cap_bn254(4)), "CU")
