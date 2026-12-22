"""Số dư tối thiểu của tài khoản: công thức (128 + n) x lamports_per_byte, đối chiếu với mạng chính.

Công thức: Rent::minimum_balance_unchecked, nhánh exemption_threshold = 1.0
  solana-rent-4.5.0/src/lib.rs:143-169 (bản Agave v4.5.0 biên dịch; trùng số dòng với kho solana-sdk)
  ACCOUNT_STORAGE_OVERHEAD = 128 ở :86; sysvar Rent dài 17 byte ở :43-46
Các nấc giá: agave/feature-set/src/lib.rs (mô-đun set_lamports_per_byte_to_*), áp ở
  agave/runtime/src/bank.rs:6361-6404 khi cổng bật tại ranh giới epoch.
Trạng thái cổng đọc từ phan-tich/cong-tinh-nang.txt (đã lấy từ mạng chính, ghi ngày ở đầu tệp đó).

Gọi RPC công khai của mạng chính (chỉ đọc): getAccountInfo của sysvar Rent,
getMinimumBalanceForRentExemption. Chạy: python3 so_du_toi_thieu.py > ket-qua/so_du.txt"""
import base64
import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc  # noqa: E402

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
TEP_CONG = os.path.join(GOC, "phan-tich", "cong-tinh-nang.txt")
TEP_FEATURE_SET = os.path.join(GOC, "code-solana", "agave", "feature-set", "src", "lib.rs")

PHAN_DAU = 128                                   # ACCOUNT_STORAGE_OVERHEAD
KICH_THUOC = [(0, "tai khoan he thong (vi)"), (80, "tai khoan nonce"), (165, "tai khoan token"),
              (200, "bai tap 1"), (10 * 1024 * 1024, "toi da 10 MiB")]
SYSVAR_RENT = "SysvarRent111111111111111111111111111111111"
SLOT_MOI_EPOCH = 432_000


def toi_thieu(n, gia):
    """Nhánh exemption_threshold = 1.0 của minimum_balance_unchecked (lib.rs:156-157)."""
    return (PHAN_DAU + n) * gia


def doc_nac_gia():
    """Lấy hằng số LAMPORTS_PER_BYTE của từng mô-đun set_lamports_per_byte_to_* trong feature-set."""
    nac = {}
    ten = None
    for so_dong, dong in enumerate(open(TEP_FEATURE_SET, encoding="utf8"), start=1):
        m = re.match(r"pub mod (set_lamports_per_byte_to_\d+)", dong)
        if m:
            ten = m.group(1)
        m = re.search(r"pub const LAMPORTS_PER_BYTE: u64 = ([\d_]+);", dong)
        if m and ten:
            nac[ten] = (int(m.group(1).replace("_", "")), so_dong)
            ten = None
    return nac


def doc_trang_thai_cong():
    """Trả {tên cổng: (slot kích hoạt, epoch)} hoặc {tên: chuỗi trạng thái} từ cong-tinh-nang.txt."""
    tt = {}
    dong_dau = ""
    for dong in open(TEP_CONG, encoding="utf8"):
        if dong.startswith("lay luc"):
            dong_dau = dong.strip()
        m = re.match(r"(\d+) ep (\d+) (set_lamports_per_byte_to_\d+) ", dong)
        if m:
            tt[m.group(3)] = (int(m.group(1)), int(m.group(2)))
        m = re.match(r"(None|khong-phai-feature) (set_lamports_per_byte_to_\d+) ", dong)
        if m:
            tt[m.group(2)] = m.group(1)
    return tt, dong_dau


dau, ei = dau_trang()
print(dau)

nac = doc_nac_gia()
trang_thai, luc_lay_cong = doc_trang_thai_cong()
gia_goc = 6960                                   # DEFAULT_LAMPORTS_PER_BYTE, solana-rent-4.5.0/src/lib.rs:58
thu_tu = sorted(nac, key=lambda t: -nac[t][0] if nac[t][0] != 6960 else 1)   # 6333, 5080, ..., 696, cuối là 6960

print("== 1. Cac nac gia lamports_per_byte (hang so trong agave/feature-set/src/lib.rs)")
print(f"trang thai cong: phan-tich/cong-tinh-nang.txt ({luc_lay_cong})")
print(f"{'cong':<32} {'gia':>6} {'dong':>5}  trang thai tren mang chinh")
print(f"{'(gia goc truoc SIMD-0437)':<32} {cham(gia_goc):>6} {'-':>5}  DEFAULT_LAMPORTS_PER_BYTE")
gia_hien_hanh, slot_moi_nhat = gia_goc, -1
for ten in thu_tu:
    gia, dong = nac[ten]
    tt = trang_thai.get(ten, "khong co trong tep")
    if isinstance(tt, tuple):
        slot, ep = tt
        assert slot == ep * SLOT_MOI_EPOCH, "cong bat o ranh gioi epoch"
        mo_ta = f"da bat o slot {cham(slot)} = {ep} x {cham(SLOT_MOI_EPOCH)} (dau epoch {ep})"
        if slot > slot_moi_nhat:
            gia_hien_hanh, slot_moi_nhat = gia, slot
    elif tt == "khong-phai-feature":
        mo_ta = "chua dang ky (dia chi co lamport nhung chua la tai khoan Feature): chua bat, chua xep lich"
    else:
        mo_ta = f"chua co tai khoan ({tt})"
    print(f"{ten:<32} {cham(gia):>6} {dong:>5}  {mo_ta}")
print(f"gia suy tu cong bat gan nhat: {cham(gia_hien_hanh)} lamport moi byte")
print()

cac_gia = [gia_goc] + [nac[t][0] for t in thu_tu if nac[t][0] != gia_goc]
print("== 2. So du toi thieu = (128 + n) x gia, don vi lamport")
print(f"{'n (byte)':>10} " + " ".join(f"{cham(g):>14}" for g in cac_gia) + "  ghi chu")
for n, ghi_chu in KICH_THUOC:
    print(f"{cham(n):>10} " + " ".join(f"{cham(toi_thieu(n, g)):>14}" for g in cac_gia) + f"  {ghi_chu}")
print("cung bang, don vi SOL (1 SOL = 10^9 lamport):")
for n, ghi_chu in KICH_THUOC:
    print(f"{cham(n):>10} " + " ".join(f"{toi_thieu(n, g) / 1e9:>14.9f}" for g in cac_gia))
print()

print("== 3. Sysvar Rent tren mang chinh")
tk = rpc("getAccountInfo", [SYSVAR_RENT, {"encoding": "base64", "commitment": "finalized"}])
gt = tk["value"]
du_lieu = base64.b64decode(gt["data"][0])
print(f"dia chi {SYSVAR_RENT}; doc o slot {tk['context']['slot']} (finalized)")
print(f"chu so huu: {gt['owner']}; lamports: {cham(gt['lamports'])}; executable: {gt['executable']}; "
      f"rentEpoch: {gt['rentEpoch']} (u64::MAX = {2**64 - 1}: {gt['rentEpoch'] == 2**64 - 1})")
print(f"du lieu {len(du_lieu)} byte: {du_lieu.hex()}")
assert len(du_lieu) == 17
gia_mang, nguong_byte, dot = struct.unpack("<Q8sB", du_lieu)
nguong = struct.unpack("<d", nguong_byte)[0]
print(f"  byte 0-7   lamports_per_byte   (u64 LE)  {du_lieu[0:8].hex()} = {cham(gia_mang)}")
print(f"  byte 8-15  exemption_threshold (f64 LE)  {du_lieu[8:16].hex()} = {nguong}")
print(f"  byte 16    burn_percent        (u8)      {du_lieu[16:17].hex()} = {dot}")
print(f"so du cua chinh tai khoan sysvar (17 byte): {cham(gt['lamports'])}; "
      f"(128 + 17) x {cham(gia_mang)} = {cham(toi_thieu(17, gia_mang))}")
thuong, du = divmod(gt["lamports"], PHAN_DAU + len(du_lieu))
print(f"  {cham(gt['lamports'])} = (128 + 17) x {cham(thuong)} + {du}: so du nay tinh theo gia {cham(thuong)}, "
      f"khong giam khi gia giam")
print(f"gia doc tu mang trung voi gia suy tu cong: {gia_mang == gia_hien_hanh}")
print()

print("== 4. getMinimumBalanceForRentExemption so voi cong thuc")
for n in (0, 80, 165):
    tu_mang = rpc("getMinimumBalanceForRentExemption", [n])
    tinh = int(toi_thieu(n, gia_mang) * nguong)
    print(f"n = {n:>3}: RPC tra {cham(tu_mang):>9}; (128 + {n}) x {cham(gia_mang)} x {nguong} = {cham(tinh):>9}; khop: {tu_mang == tinh}")
    assert tu_mang == tinh
print()

print("== 5. Con so cu va moi (gia 6.960 so voi gia tren mang)")
for n, ghi_chu in KICH_THUOC[:3]:
    cu, moi = toi_thieu(n, gia_goc), toi_thieu(n, gia_mang)
    print(f"{ghi_chu:<24} n = {n:>3}: {cham(cu):>9} -> {cham(moi):>9} lamport ({moi / cu * 100:.1f}% muc cu)")
