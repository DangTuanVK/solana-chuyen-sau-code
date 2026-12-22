"""Dẫn xuất PDA cho ví dụ ký thay của chương 5: hạt giống [b"kho", <khóa người dùng>] với một program id cố định.

Hai cách tính, đối chiếu nhau:
  - solders (Pubkey.find_program_address, Pubkey.create_program_address);
  - cài đặt tay của code/ch2/pda.py: SHA-256(hạt giống || program_id || "ProgramDerivedAddress") và phép kiểm
    "nằm ngoài đường cong" theo quy tắc của curve25519-dalek (xem chú thích đầu tệp đó).

Khóa dùng trong ví dụ là khóa tất định, không phải khóa của ai:
  - người dùng  = khóa công khai Ed25519 với hạt 32 byte SHA-256(b"nguoi-dung-chuong-5");
  - program id  = khóa công khai Ed25519 với hạt 32 byte SHA-256(b"ky-thay-chuong-5").
Đổi bằng biến môi trường PROGRAM_ID và NGUOI_DUNG (base58), ví dụ để lấy đúng program id của chương trình
ky-thay đã biên dịch:  PROGRAM_ID=<id> NGUOI_DUNG=<khóa> python3 pda.py

Liên hệ với mã Agave v4.5.0: khi chương trình gọi invoke_signed, translate_signers
(agave:program-runtime/src/cpi.rs:734-777) gọi Pubkey::create_program_address(hạt giống, program id của CHƯƠNG
TRÌNH GỌI) cho từng bộ hạt giống. Bộ cho ra điểm nằm trên đường cong trả lỗi BadSeeds (dòng 770-771); bộ cho ra
địa chỉ khác với tài khoản cần ký thì địa chỉ đó không có trong signers và verify_instruction_accounts trả
PrivilegeEscalation (agave:program-runtime/src/invoke_context.rs:371-376).

Chạy: python3 pda.py > ket-qua/pda.txt"""
import hashlib
import os
import sys

import base58
from solders.keypair import Keypair
from solders.pubkey import Pubkey

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "ch2"))
import pda as pda_tay  # noqa: E402  (code/ch2/pda.py)

import hang_so as hs  # noqa: E402
from hang_so import cham  # noqa: E402

HAT_GIONG_DAU = b"kho"


def khoa_tat_dinh(nhan):
    return Keypair.from_seed(hashlib.sha256(nhan).digest()).pubkey()


def b58(b):
    return base58.b58encode(bytes(b)).decode()


def lan_luot_bump(seeds, program_id):
    """In từng bump từ 255 trở xuống cho tới bump đầu tiên được nhận; trả (địa chỉ, bump, các bump bị loại)."""
    bi_loai = []
    for bump in range(255, 0, -1):
        bam = pda_tay.bam_pda(list(seeds) + [bytes([bump])], program_id)
        tren = pda_tay.tren_duong_cong(bam)
        print(f"  bump {bump}: SHA-256 = {bam.hex()}  {'TREN duong cong -> loai' if tren else 'NGOAI duong cong -> nhan'}")
        if not tren:
            return bam, bump, bi_loai
        bi_loai.append(bump)
    return None, None, bi_loai


if __name__ == "__main__":
    nguoi_dung = Pubkey.from_string(os.environ["NGUOI_DUNG"]) if os.environ.get("NGUOI_DUNG") \
        else khoa_tat_dinh(b"nguoi-dung-chuong-5")
    program_id = Pubkey.from_string(os.environ["PROGRAM_ID"]) if os.environ.get("PROGRAM_ID") \
        else khoa_tat_dinh(b"ky-thay-chuong-5")
    seeds = [HAT_GIONG_DAU, bytes(nguoi_dung)]

    print("# PDA cua vi du ky thay (chuong 5); solders", __import__("solders").__version__)
    print("program id =", program_id, "(tat dinh tu b'ky-thay-chuong-5')" if not os.environ.get("PROGRAM_ID") else "(tu PROGRAM_ID)")
    print("nguoi dung =", nguoi_dung, "(tat dinh tu b'nguoi-dung-chuong-5')" if not os.environ.get("NGUOI_DUNG") else "(tu NGUOI_DUNG)")
    print(f'hat giong  = [b"kho" ({len(HAT_GIONG_DAU)} byte), khoa nguoi dung (32 byte)]')
    print(f"  dang hex: {HAT_GIONG_DAU.hex()} | {bytes(nguoi_dung).hex()}")
    print(f"dau vao bam = hat giong || bump (1 byte) || program id (32 byte) || {pda_tay.PDA_MARKER!r} "
          f"({len(HAT_GIONG_DAU) + 32 + 1 + 32 + len(pda_tay.PDA_MARKER)} byte)")

    print("\n== 1. Tim bump (cai dat tay, bump tu 255 giam dan)")
    dia_chi, bump, bi_loai = lan_luot_bump(seeds, bytes(program_id))
    so_lan = len(bi_loai) + 1
    print("PDA =", b58(dia_chi), "; bump =", bump, "; cac bump bi loai:", bi_loai if bi_loai else "khong co")
    print(f"so lan thu = {so_lan}; sol_try_find_program_address ton {so_lan} x {cham(hs.CU_DAN_XUAT_PDA)} = "
          f"{cham(so_lan * hs.CU_DAN_XUAT_PDA)} CU; sol_create_program_address voi bump da biet ton {cham(hs.CU_DAN_XUAT_PDA)} CU")

    print("\n== 2. Doi chieu solders")
    s_dia_chi, s_bump = Pubkey.find_program_address(seeds, program_id)
    print("solders.find_program_address =", s_dia_chi, s_bump, "| khop:", bytes(s_dia_chi) == dia_chi and s_bump == bump)
    s_tao = Pubkey.create_program_address(seeds + [bytes([bump])], program_id)
    print("solders.create_program_address voi bump", bump, "=", s_tao, "| khop:", bytes(s_tao) == dia_chi)
    print("PDA nam ngoai duong cong (solders.is_on_curve):", not s_dia_chi.is_on_curve())
    t_dia_chi, t_bump, t_lan = pda_tay.try_find_program_address(seeds, bytes(program_id))
    print("code/ch2/pda.py try_find_program_address khop:", (t_dia_chi, t_bump, t_lan) == (dia_chi, bump, so_lan))

    print("\n== 3. Ba cach ky thay sai")
    print("a) dung bump bi loai (diem tren duong cong): create_program_address tra InvalidSeeds -> CPI tra BadSeeds")
    bump_tren = bi_loai[0] if bi_loai else next(
        b for b in range(bump - 1, 0, -1) if pda_tay.tren_duong_cong(pda_tay.bam_pda(seeds + [bytes([b])], bytes(program_id))))
    try:
        pda_tay.create_program_address(seeds + [bytes([bump_tren])], bytes(program_id))
        kq = "nhan"
    except ValueError as loi:
        kq = "loi " + str(loi)
    try:
        Pubkey.create_program_address(seeds + [bytes([bump_tren])], program_id)
        kq_s = "nhan"
    except BaseException as loi:  # solders báo lỗi bằng panic của Rust
        kq_s = "loi " + type(loi).__name__
    print(f"   bump {bump_tren}: cai dat tay: {kq} | solders: {kq_s}")
    print("b) dung hat giong khac (dia chi hop le nhung khac PDA can ky) -> PrivilegeEscalation")
    khac, bump_khac, _ = pda_tay.try_find_program_address([b"khac", bytes(nguoi_dung)], bytes(program_id))
    print(f'   [b"khac", nguoi dung] -> {b58(khac)} (bump {bump_khac}); khac PDA: {khac != dia_chi}')
    bump_ngoai = next(b for b in range(bump - 1, 0, -1)
                      if not pda_tay.tren_duong_cong(pda_tay.bam_pda(seeds + [bytes([b])], bytes(program_id))))
    dc_ngoai = pda_tay.create_program_address(seeds + [bytes([bump_ngoai])], bytes(program_id))
    print(f"   cung hat giong, bump {bump_ngoai} (ngoai duong cong nhung khong phai bump chuan) -> {b58(dc_ngoai)}; khac PDA: {dc_ngoai != dia_chi}")
    print("c) chuong trinh khac dung cung hat giong: dia chi dan xuat voi program id cua chuong trinh goi")
    for ten, pid in (("System Program", bytes(32)), ("chuong trinh tat dinh b'chuong-trinh-khac'", bytes(khoa_tat_dinh(b"chuong-trinh-khac")))):
        dc, bp, lan = pda_tay.try_find_program_address(seeds, pid)
        print(f"   {ten} ({b58(pid)}): {b58(dc)} (bump {bp}, {lan} lan thu); khac PDA: {dc != dia_chi}")

    print("\n== 4. Gioi han cua mot loi goi ky thay")
    print(f"toi da {hs.SO_BO_HAT_GIONG_TOI_DA} bo hat giong moi CPI ({hs.nguon('SO_BO_HAT_GIONG_TOI_DA')}); "
          f"moi bo toi da {pda_tay.MAX_SEEDS} hat giong, moi hat giong toi da {pda_tay.MAX_SEED_LEN} byte "
          "(registry:solana-address-2.9.0/src/lib.rs:60, 58)")
    print(f"bo hat giong cua vi du: {len(seeds) + 1} hat giong (ke ca bump), dai nhat {max(len(s) for s in seeds)} byte")
