"""Phiên bản SBPF của vài chương trình phổ biến trên mạng chính, đọc từ header ELF qua RPC công khai (chỉ đọc).

Với mỗi địa chỉ chương trình:
  1. getAccountInfo của tài khoản chương trình (dataSlice 0..100): lấy chủ sở hữu (loader) và 36 byte trạng thái;
  2. nếu chủ là loader v3 (BPFLoaderUpgradeab1e...): trạng thái Program { programdata_address } gồm 4 byte biệt số
     (= 2) và 32 byte địa chỉ ProgramData; gọi getAccountInfo của ProgramData với dataSlice 0..109 để lấy 45 byte
     quản lý (4 byte biệt số = 3, 8 byte slot triển khai gần nhất, 1 + 32 byte thẩm quyền nâng cấp) và 64 byte
     header ELF đứng ngay sau; không tải cả ELF;
  3. nếu chủ là loader v2 hoặc v1: ELF nằm ngay trong tài khoản chương trình, header là 64 byte đầu.
Phiên bản SBPF là trường e_flags (byte 48-51 của header ELF), như get_sbpf_version của sbpf (src/elf.rs:1307-1323).

Kết quả là ảnh chụp tại slot ghi ở dòng đầu; danh sách chương trình do tác giả chọn, không phải mẫu thống kê.
Chạy: python3 phien_ban_mainnet.py > ket-qua/phien_ban_mainnet.txt   (khoảng 25 lần gọi RPC, nghỉ 1,5 giây)"""
import base64
import os
import struct
import sys
import time

import base58

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham, dau_trang, rpc  # noqa: E402

import hang_so as hs  # noqa: E402

LOADER = {
    "BPFLoaderUpgradeab1e11111111111111111111111": "v3",
    "BPFLoader2111111111111111111111111111111111": "v2",
    "BPFLoader1111111111111111111111111111111111": "v1",
    "LoaderV411111111111111111111111111111111111": "v4",
    "NativeLoader1111111111111111111111111111111": "native",
}
CHUONG_TRINH = [
    ("SPL Token", "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"),
    ("Token-2022", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"),
    ("Associated Token", "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"),
    ("Memo v2", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"),
    ("Stake", "Stake11111111111111111111111111111111111111"),
    ("Address Lookup Table", "AddressLookupTab1e1111111111111111111111111"),
    ("Config", "Config1111111111111111111111111111111111111"),
    ("Feature Gate", "Feature111111111111111111111111111111111111"),
    ("Jupiter v6", "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"),
    ("Orca Whirlpool", "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc"),
    ("Raydium AMM v4", "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"),
    ("Metaplex Token Metadata", "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"),
]
NGHI = 1.5
SLOT_MOI_EPOCH = 432_000


def tai_khoan(dia_chi, do_dai):
    """Trả (chủ sở hữu, bytes của lát cắt, kích thước dữ liệu đầy đủ) hoặc None. Thử lại khi bị giới hạn tần suất."""
    for lan in range(5):
        try:
            tra = rpc("getAccountInfo", [dia_chi, {"encoding": "base64", "commitment": "finalized",
                                                  "dataSlice": {"offset": 0, "length": do_dai}}], thu_lai=1)
            break
        except Exception as e:  # 429 hoặc lỗi mạng: chờ lâu dần
            if lan == 4:
                raise
            print(f"# thu lai {dia_chi[:8]}... sau loi {type(e).__name__}", file=sys.stderr)
            time.sleep(5 * (lan + 1))
    time.sleep(NGHI)
    v = tra["value"]
    if v is None:
        return None
    return v["owner"], base64.b64decode(v["data"][0]), v.get("space")


def doc_header(b):
    """64 byte header ELF -> (hợp lệ?, e_flags, e_machine, e_entry, e_phnum)."""
    if len(b) < 64 or b[:4] != b"\x7fELF":
        return None
    e_machine = struct.unpack_from("<H", b, 18)[0]
    e_entry = struct.unpack_from("<Q", b, 24)[0]
    e_flags = struct.unpack_from("<I", b, 48)[0]
    e_phnum = struct.unpack_from("<H", b, 56)[0]
    return e_flags, e_machine, e_entry, e_phnum


if __name__ == "__main__":
    dong_dau, ei = dau_trang()
    print(dong_dau)
    cong, nguon_cong = hs.cong_mainnet()
    s500 = cong["disable_sbpf_v0_v1_v2_deployment"][0]
    s3 = cong["enable_sbpf_v3_deployment_and_execution"][0]
    print(f"# moc so sanh (phan-tich/cong-tinh-nang.txt): V3 duoc bat o slot {cham(s3)}; chan trien khai V0-V2 tu slot {cham(s500)}")
    print("# e_flags = phien ban SBPF; 'slot trien khai' la truong slot trong 45 byte quan ly cua ProgramData (lan trien khai")
    print("# hoac nang cap gan nhat); chuong trinh cua loader v2 khong co truong nay. Danh sach do tac gia chon, khong phai mau thong ke.")
    print("# e_machine: 247 = EM_BPF, 263 = EM_SBPF (bo phan tich long nhan ca hai; bo phan tich chat cua V3 chi nhan 247).")
    print("# kich thuoc du lieu cua ProgramData = 45 byte quan ly + phan danh cho ELF (co the lon hon ELF that neu tai khoan")
    print("# duoc cap du).")
    print(f"{'chuong trinh':<24} {'loader':<6} {'SBPF':<5} {'e_machine':>9} {'e_phnum':>7} {'slot trien khai':>15} {'epoch':>5} "
          f"{'so voi moc':<13} {'tham quyen':<10} {'kich thuoc du lieu':>25}  dia chi")
    dem = {}
    for ten, dia_chi in CHUONG_TRINH:
        tk = tai_khoan(dia_chi, 100)
        if tk is None:
            print(f"{ten:<24} khong co tai khoan  {dia_chi}")
            continue
        chu, du_lieu, co = tk
        loader = LOADER.get(chu, chu[:8])
        slot = tham_quyen = None
        if loader == "v3":
            bs, = struct.unpack_from("<I", du_lieu, 0)
            if bs != 2 or len(du_lieu) < hs.CO_PROGRAMDATA_METADATA - 9:
                print(f"{ten:<24} {loader:<6} trang thai khong phai Program (biet so {bs})  {dia_chi}")
                continue
            dc_pd = base58.b58encode(du_lieu[4:36]).decode()
            pd = tai_khoan(dc_pd, hs.CO_PROGRAMDATA_METADATA + 64)
            if pd is None:
                print(f"{ten:<24} {loader:<6} ProgramData khong ton tai (da dong)  {dia_chi}")
                continue
            _chu_pd, du_lieu_pd, co = pd
            bs_pd, slot, co_tq = struct.unpack_from("<IQB", du_lieu_pd, 0)
            assert bs_pd == 3, "khong phai trang thai ProgramData"
            tham_quyen = "con" if co_tq == 1 else "da bo"
            header = doc_header(du_lieu_pd[hs.CO_PROGRAMDATA_METADATA:])
            mo_ta_co = f"{cham(co)} (45 + {cham(co - hs.CO_PROGRAMDATA_METADATA)})" if co else "?"
        elif loader in ("v2", "v1"):
            header = doc_header(du_lieu)
            mo_ta_co = f"{cham(co)} (chi ELF)" if co else "?"
        else:
            print(f"{ten:<24} {loader:<6} khong phai chuong trinh SBF  {dia_chi}")
            continue
        if header is None:
            print(f"{ten:<24} {loader:<6} khong thay header ELF  {dia_chi}")
            continue
        e_flags, e_machine, _e_entry, e_phnum = header
        pb = f"V{e_flags}" if e_flags <= 4 else f"?{e_flags:#x}"
        dem[pb] = dem.get(pb, 0) + 1
        if slot is None:
            cot_slot, cot_epoch, moc = "-", "-", "-"
        else:
            cot_slot, cot_epoch = cham(slot), str(slot // SLOT_MOI_EPOCH)
            moc = "sau SIMD-0500" if slot >= s500 else ("sau khi co V3" if slot >= s3 else "truoc V3")
        print(f"{ten:<24} {loader:<6} {pb:<5} {e_machine:>9} {e_phnum:>7} {cot_slot:>15} {cot_epoch:>5} {moc:<13} "
              f"{tham_quyen or '-':<10} {mo_ta_co:>25}  {dia_chi}")
    print("# tong hop trong danh sach nay: " + ", ".join(f"{k}: {v}" for k, v in sorted(dem.items())))
    print(f"# epoch cua slot trien khai tinh bang slot // {cham(SLOT_MOI_EPOCH)} (dung cho mang chinh sau giai doan khoi dong)")
