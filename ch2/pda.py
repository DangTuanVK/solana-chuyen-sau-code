"""Địa chỉ dẫn xuất từ chương trình (PDA) thuần Python, đối chiếu với solders.

Cài lại create_program_address và try_find_program_address của solana-address 2.9.0 (bản mà
Agave v4.5.0 biên dịch; trong registry của cargo: solana-address-2.9.0/src/syscalls.rs:408-439
và :299-338). Phép kiểm "nằm trên đường cong" của bản này là bytes_are_curve_point
(src/lib.rs:188-199), gọi curve25519_dalek::edwards::CompressedEdwardsY::decompress của
curve25519-dalek 4.1.3: y được rút gọn mod p (mã hóa không chính tắc y >= p vẫn được nhận),
bit dấu không dùng để loại. Hàm giai_nen(..., chinh_tac=False) của ed25519_tay.py theo đúng
quy tắc đó. Kho solana-sdk ở nhánh master đã đổi sang solana_ed25519 ... is_valid_vartime.
Chạy: python3 pda.py > ket-qua/pda.txt"""
import hashlib
from collections import Counter

from ed25519_tay import P, giai_nen

MAX_SEED_LEN = 32  # solana-address-2.9.0/src/lib.rs:58 (kho solana-sdk: address/src/lib.rs:58)
MAX_SEEDS = 16  # solana-address-2.9.0/src/lib.rs:60 (kho solana-sdk: address/src/lib.rs:60)
PDA_MARKER = b"ProgramDerivedAddress"  # solana-address-2.9.0/src/lib.rs:67,70
GIA_MOT_LAN = 1500  # create_program_address_units, agave/program-runtime/src/execution_budget.rs:234
SO_MAU = 2000


def tren_duong_cong(b):
    """32 byte giải nén được thành điểm của edwards25519 theo quy tắc của curve25519-dalek."""
    return giai_nen(b, chinh_tac=False) is not None


def bam_pda(seeds, program_id):
    """SHA-256(seed_1 || ... || seed_k || program_id || "ProgramDerivedAddress")."""
    return hashlib.sha256(b"".join(seeds) + program_id + PDA_MARKER).digest()


def create_program_address(seeds, program_id):
    """Trả về 32 byte địa chỉ; ném ValueError với tên lỗi của AddressError."""
    if len(seeds) > MAX_SEEDS:
        raise ValueError("MaxSeedLengthExceeded")
    if any(len(s) > MAX_SEED_LEN for s in seeds):
        raise ValueError("MaxSeedLengthExceeded")
    bam = bam_pda(seeds, program_id)
    if tren_duong_cong(bam):
        raise ValueError("InvalidSeeds")
    return bam


def try_find_program_address(seeds, program_id):
    """Thử bump 255, 254, ..., 1. Trả về (địa chỉ, bump, số lần thử) hoặc None."""
    if len(seeds) >= MAX_SEEDS:
        return None
    for lan, bump in enumerate(range(255, 0, -1), 1):
        try:
            return create_program_address(list(seeds) + [bytes([bump])], program_id), bump, lan
        except ValueError as loi:
            if str(loi) != "InvalidSeeds":
                break
    return None


def phan_tram(tu, mau, le=1):
    return f"{100 * tu / mau:.{le}f}".replace(".", ",") + "%"


if __name__ == "__main__":
    import base58
    from solders.pubkey import Pubkey

    SYSTEM = bytes(32)
    print("# PDA thuan Python; doi chieu solders", __import__("solders").__version__)
    print("MAX_SEEDS =", MAX_SEEDS, "; MAX_SEED_LEN =", MAX_SEED_LEN, "; PDA_MARKER =", PDA_MARKER, f"({len(PDA_MARKER)} byte)")

    print('\n== 1. seed b"vault", program_id = System Program', base58.b58encode(SYSTEM).decode())
    for bump in range(255, 0, -1):
        bam = bam_pda([b"vault", bytes([bump])], SYSTEM)
        tren = tren_duong_cong(bam)
        print(f"bump {bump}: dau vao bam = {(b'vault' + bytes([bump])).hex()} || program_id || marker")
        print(f"          SHA-256 = {bam.hex()}")
        print(f"          {'TREN duong cong -> InvalidSeeds' if tren else 'NGOAI duong cong -> nhan'}")
        if not tren:
            break
    dia_chi, bump, lan = try_find_program_address([b"vault"], SYSTEM)
    print("PDA =", base58.b58encode(dia_chi).decode(), "; bump =", bump, "; so lan thu =", lan,
          "; CU cua syscall =", lan * GIA_MOT_LAN)
    s_dia_chi, s_bump = Pubkey.find_program_address([b"vault"], Pubkey.from_bytes(SYSTEM))
    print("solders.find_program_address =", s_dia_chi, s_bump, "| khop:", bytes(s_dia_chi) == dia_chi and s_bump == bump)
    s_tao = Pubkey.create_program_address([b"vault", bytes([bump])], Pubkey.from_bytes(SYSTEM))
    print("solders.create_program_address voi bump", bump, "khop:", bytes(s_tao) == dia_chi)
    try:
        Pubkey.create_program_address([b"vault", bytes([255])], Pubkey.from_bytes(SYSTEM))
        print("solders voi bump 255: nhan")
    except BaseException as loi:  # solders báo lỗi bằng panic của Rust
        print("solders voi bump 255: loi", type(loi).__name__)

    print("\n== 2. Cac seed noi lien, khong co dau phan cach")
    k1, k2 = try_find_program_address([b"ab", b"c"], SYSTEM), try_find_program_address([b"a", b"bc"], SYSTEM)
    print('["ab","c"] ->', base58.b58encode(k1[0]).decode(), "bump", k1[1])
    print('["a","bc"] ->', base58.b58encode(k2[0]).decode(), "bump", k2[1])
    print("trung dia chi:", k1[:2] == k2[:2], "| solders:",
          Pubkey.find_program_address([b"ab", b"c"], Pubkey.from_bytes(SYSTEM))
          == Pubkey.find_program_address([b"a", b"bc"], Pubkey.from_bytes(SYSTEM)))

    print("\n== 3. Gioi han seed")
    for ten, seeds in (("16 seed rong", [b""] * 16), ("17 seed rong", [b""] * 17),
                       ("mot seed 32 byte", [bytes(32)]), ("mot seed 33 byte", [bytes(33)])):
        try:
            create_program_address(seeds, SYSTEM)
            kq = "nhan"
        except ValueError as loi:
            kq = "loi " + str(loi)
        try:
            Pubkey.create_program_address(seeds, Pubkey.from_bytes(SYSTEM))
            kq_s = "nhan"
        except BaseException as loi:
            kq_s = "loi " + type(loi).__name__
        print(f"create_program_address, {ten}: {kq} | solders: {kq_s}")
    print("try_find_program_address voi 16 seed (ban SDK ngoai chuoi):", try_find_program_address([b""] * 16, SYSTEM))
    print("syscall sol_try_find_program_address voi 16 seed (doc ma agave/syscalls/src/lib.rs:859-900, chua chay):",
          f"1 + 255 lan tru {GIA_MOT_LAN} CU = {256 * GIA_MOT_LAN} CU, tra ve 1")
    b0 = create_program_address([b"vault", bytes([0])], SYSTEM) if not tren_duong_cong(bam_pda([b"vault", bytes([0])], SYSTEM)) else None
    print('bump 0 voi seed "vault" (find khong bao gio thu):',
          "ngoai duong cong, create_program_address nhan " + base58.b58encode(b0).decode() if b0 else "tren duong cong")

    print(f"\n== 4. Ti le bam roi ngoai duong cong, {SO_MAU} mau SHA-256(b'mau-' || i)")
    mau = [hashlib.sha256(b"mau-" + str(i).encode()).digest() for i in range(SO_MAU)]
    ngoai = sum(1 for m in mau if not tren_duong_cong(m))
    lech = sum(1 for m in mau if tren_duong_cong(m) != Pubkey.from_bytes(m).is_on_curve())
    khong_ct = sum(1 for m in mau if int.from_bytes(m, "little") & (2**255 - 1) >= P)
    print(f"ngoai duong cong: {ngoai}/{SO_MAU} = {phan_tram(ngoai, SO_MAU)}")
    print(f"so mau lech voi solders.is_on_curve: {lech}; so mau co y >= p: {khong_ct}")

    print(f"\n== 5. So lan thu cua find_program_address, {SO_MAU} seed [b'vault', i (8 byte LE)], i = 0..{SO_MAU - 1}")
    dem, lech = Counter(), 0
    for i in range(SO_MAU):
        seeds = [b"vault", i.to_bytes(8, "little")]
        dc, bp, lan = try_find_program_address(seeds, SYSTEM)
        dem[lan] += 1
        if i < 200:  # đối chiếu 200 seed đầu với solders
            s_dc, s_bp = Pubkey.find_program_address(seeds, Pubkey.from_bytes(SYSTEM))
            lech += bytes(s_dc) != dc or s_bp != bp
    tong = sum(k * v for k, v in dem.items())
    print("lech voi solders (200 seed dau):", lech)
    for k in sorted(dem):
        print(f"{k:2} lan thu (bump {256 - k}): {dem[k]:4} seed = {phan_tram(dem[k], SO_MAU, 2)}")
    tb = tong / SO_MAU
    print(f"trung binh {str(round(tb, 3)).replace(".", ",")} lan thu = {tb * GIA_MOT_LAN:.0f} CU; lon nhat {max(dem)} lan = {max(dem) * GIA_MOT_LAN} CU")
    print(f"so seed can hon 5 lan thu: {sum(v for k, v in dem.items() if k > 5)}/{SO_MAU} (mo hinh xac suat 1/2: 2^-5 = {phan_tram(1, 32)})")
    dc1, bp1, lan1 = try_find_program_address([b"vault", (1).to_bytes(8, "little")], SYSTEM)
    print("bai tap 1: seed b'vault' || 1 (8 byte LE) ->", base58.b58encode(dc1).decode(), "bump", bp1, "sau", lan1, "lan thu")
