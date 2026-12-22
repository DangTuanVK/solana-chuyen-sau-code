"""Dựng và giải mã hai dấu khối BlockHeaderV1 và UpdateParentV1 (SIMD-0337).

TÍNH TAY bằng module struct, theo bố cục ghi ở hai nơi (các giá trị được hang_so.py đọc lại, dừng nếu lệch):
  simd:0337-parent-ready-update-marker.md:71-93    tải V1: Parent Slot (8 byte, u64 byte thấp trước), Parent Block ID (32)
  simd:0337-parent-ready-update-marker.md:159-180  dạng trong BlockComponent: 8 + 2 + 1 + 2 + 41 = 54 byte
  agave:entry/src/block_component.rs:252-261       struct BlockHeaderV1, UpdateParentV1
  agave:entry/src/block_component.rs:388-411       lớp phiên bản (thẻ u8 = 1), BlockMarkerV1 (thẻ u8 theo thứ tự biến thể)
  agave:entry/src/block_component.rs:459-464       VersionedBlockMarker (thẻ u16 = 1)
  agave:entry/src/block_component.rs:617-626       BlockComponent ghi 8 byte 0 (số mục = 0) trước dấu
  fd:src/flamenco/alpenglow/fd_block_marker_serde.h:23-34, 91-93   Firedancer: phần đầu 13 byte, thân 41 byte
Chương trình KHÔNG gọi mã Agave hay Firedancer: đây là bản dựng lại theo đặc tả. Slot và block id trong ví dụ là SỐ
LIỆU MINH HỌA của sách (block id là SHA-256 của một chuỗi cố định), không phải khối thật.
"""
import hashlib
import struct
import sys

import hang_so as H

TEN_BIEN_THE = {H.THE_BLOCK_FOOTER: "BlockFooter", H.THE_BLOCK_HEADER: "BlockHeader",
                H.THE_UPDATE_PARENT: "UpdateParent", H.THE_GENESIS_CERT: "GenesisCertificate"}


def than_v1(slot_cha, block_id_cha):
    """Tải V1 có byte phiên bản: 1 + 8 + 32 = 41 byte. Dùng chung cho BlockHeaderV1 và UpdateParentV1."""
    assert len(block_id_cha) == 32
    return struct.pack("<BQ", 1, slot_cha) + block_id_cha


def dau_khoi(bien_the, slot_cha, block_id_cha):
    """Một BlockComponent chứa dấu khối: số mục = 0 (8), phiên bản dấu = 1 (2), thẻ biến thể (1), độ dài (2), thân."""
    than = than_v1(slot_cha, block_id_cha)
    return struct.pack("<QHBH", 0, H.THE_PHIEN_BAN_DAU, bien_the, len(than)) + than


def block_header_v1(slot_cha, block_id_cha):
    return dau_khoi(H.THE_BLOCK_HEADER, slot_cha, block_id_cha)


def update_parent_v1(slot_cha_moi, block_id_cha_moi):
    return dau_khoi(H.THE_UPDATE_PARENT, slot_cha_moi, block_id_cha_moi)


def giai_ma_than(than, ten):
    """Giải mã thân 41 byte có phiên bản. Trả về (slot cha, block id cha). Lời giải bài tập 3 dùng hàm này."""
    if len(than) != H.SIMD_CO_PHIEN_BAN:
        raise ValueError(f"{ten}: than dai {len(than)} byte, can {H.SIMD_CO_PHIEN_BAN}")
    phien_ban, slot_cha = struct.unpack_from("<BQ", than, 0)
    if phien_ban != 1:
        raise ValueError(f"{ten}: phien ban {phien_ban} khong ho tro")
    return slot_cha, than[9:41]


def giai_ma_update_parent_v1(than):
    """Bài tập 3: giải mã một dấu UpdateParentV1 41 byte (byte phiên bản + slot cha mới + block id cha mới)."""
    return giai_ma_than(than, "UpdateParentV1")


def giai_ma_dau_khoi(du_lieu):
    """Giải mã một BlockComponent chứa dấu BlockHeader hoặc UpdateParent. Trả về (tên biến thể, slot cha, block id)."""
    if len(du_lieu) < H.FD_PREAMBLE_SZ:
        raise ValueError("thieu phan dau 13 byte")
    so_muc, phien_ban_dau, bien_the, do_dai = struct.unpack_from("<QHBH", du_lieu, 0)
    if so_muc != 0:
        raise ValueError("so muc khac 0: day la lo muc, khong phai dau khoi")
    if phien_ban_dau != H.THE_PHIEN_BAN_DAU:
        raise ValueError(f"phien ban dau {phien_ban_dau} khong ho tro")
    if bien_the not in (H.THE_BLOCK_HEADER, H.THE_UPDATE_PARENT):
        raise ValueError(f"bien the {bien_the} ({TEN_BIEN_THE.get(bien_the, '?')}) khong phai dau chi khoi cha")
    than = du_lieu[H.FD_PREAMBLE_SZ:]
    if do_dai != len(than):
        # Agave: LengthPrefixed::read bao loi khi do dai khong khop kich thuoc than (block_component.rs:196-200)
        raise ValueError(f"truong do dai {do_dai} khong khop than {len(than)} byte")
    slot_cha, block_id = giai_ma_than(than, TEN_BIEN_THE[bien_the])
    return TEN_BIEN_THE[bien_the], slot_cha, block_id


def hex_nhom(b, nhom=16):
    return "\n".join("  " + b[i:i + nhom].hex(" ") for i in range(0, len(b), nhom))


# Kịch bản minh họa: cửa sổ lãnh đạo bắt đầu ở slot S (S chia hết cho 4). Lãnh đạo dựng khối trên khối cha tạm ở slot
# S - 1; ParentReady sau đó chỉ khối ở slot S - 5 (cả cửa sổ trước bị bỏ qua), nên lãnh đạo phát UpdateParent.
S = 484_308_552
SLOT_CHA_TAM, SLOT_CHA_MOI = S - 1, S - 5
ID_CHA_TAM = hashlib.sha256(b"Solana chuyen sau - chuong 13 - khoi cha tam").digest()
ID_CHA_MOI = hashlib.sha256(b"Solana chuyen sau - chuong 13 - khoi cha moi").digest()


def main():
    assert S % H.SO_SLOT_CUA_SO == 0
    print("# Dau khoi BlockHeaderV1 va UpdateParentV1 (SIMD-0337). TINH TAY bang struct theo dac ta va bo cuc trong ma Agave;")
    print("# khong goi ma Agave/Firedancer. Slot va block id la SO LIEU MINH HOA cua sach (block id = SHA-256 cua mot chuoi).")
    print(f"# nguon bo cuc: {H.nguon('SIMD-0337 payload + version')}, {H.nguon('SIMD-0337 dau khoi trong BlockComponent')}, "
          f"{H.nguon('BlockMarkerV1 (the bien the)')}, {H.nguon('FD_BLOCK_MARKER_PREAMBLE_SZ')}")
    print()
    print("== 1. Kich thuoc")
    than = than_v1(SLOT_CHA_TAM, ID_CHA_TAM)
    print(f"than co phien ban: 1 + 8 + 32 = {len(than)} byte (SIMD-0337: {H.SIMD_CO_PHIEN_BAN}; Firedancer: {H.FD_HEADER_SER_SZ})")
    dau = block_header_v1(SLOT_CHA_TAM, ID_CHA_TAM)
    print(f"trong BlockComponent: 8 + 2 + 1 + 2 + {len(than)} = {len(dau)} byte "
          f"(SIMD-0337: {H.SIMD_TRONG_KHOI}; Firedancer: {H.FD_PREAMBLE_SZ} + {H.FD_HEADER_SER_SZ})")
    assert len(than) == H.SIMD_CO_PHIEN_BAN == H.FD_HEADER_SER_SZ == H.FD_UPDATE_PARENT_SER_SZ == 41
    assert len(dau) == H.SIMD_TRONG_KHOI == H.FD_PREAMBLE_SZ + H.FD_HEADER_SER_SZ == 54
    print()
    print("== 2. Bang truong (offset trong BlockComponent | kich thuoc | truong | gia tri cua vi du BlockHeader)")
    truong = [(0, 8, "so muc (Entry Count) = 0", dau[0:8].hex(" ")),
              (8, 2, "phien ban dau (Marker Version) = 1", dau[8:10].hex(" ")),
              (10, 1, f"the bien the: {H.THE_BLOCK_HEADER} BlockHeader, {H.THE_UPDATE_PARENT} UpdateParent", dau[10:11].hex()),
              (11, 2, f"do dai than (Length) = {len(than)}", dau[11:13].hex(" ")),
              (13, 1, "phien ban than (Version) = 1", dau[13:14].hex()),
              (14, 8, f"slot cha = {SLOT_CHA_TAM}", dau[14:22].hex(" ")),
              (22, 32, "block id cha", dau[22:54].hex()[:16] + "..." + dau[22:54].hex()[-8:])]
    for off, kt, ten, gt in truong:
        print(f"{off:>3} | {kt:>2} | {ten} | {gt}")
    assert sum(t[1] for t in truong) == 54
    print()
    print(f"== 3. BlockHeaderV1: cua so bat dau o slot S = {S}; khoi cha tam o slot S - 1 = {SLOT_CHA_TAM}")
    print(f"block id cha tam = {ID_CHA_TAM.hex()}")
    print(hex_nhom(dau))
    ten, slot_cha, bid = giai_ma_dau_khoi(dau)
    print(f"giai ma lai: {ten}, slot cha {slot_cha}, block id khop: {bid == ID_CHA_TAM}")
    assert (ten, slot_cha, bid) == ("BlockHeader", SLOT_CHA_TAM, ID_CHA_TAM)
    print()
    print(f"== 4. UpdateParentV1: ParentReady chi khoi o slot S - 5 = {SLOT_CHA_MOI} (cua so truoc bi bo qua)")
    up = update_parent_v1(SLOT_CHA_MOI, ID_CHA_MOI)
    print(f"block id cha moi = {ID_CHA_MOI.hex()}")
    print(hex_nhom(up))
    ten, slot_cha, bid = giai_ma_dau_khoi(up)
    print(f"giai ma lai: {ten}, slot cha moi {slot_cha}, block id khop: {bid == ID_CHA_MOI}")
    assert (ten, slot_cha, bid) == ("UpdateParent", SLOT_CHA_MOI, ID_CHA_MOI)
    khac = [i for i in range(54) if dau[i] != up[i]]
    print(f"hai dau khac nhau o {len(khac)} byte; ngoai slot va block id chi khac byte {khac[0]} (the bien the): "
          f"{dau[10]} -> {up[10]}")
    print()
    print("== 5. Bai tap 3: giai ma than 41 byte cua UpdateParentV1")
    than_up = up[H.FD_PREAMBLE_SZ:]
    slot_cha, bid = giai_ma_update_parent_v1(than_up)
    print(f"dau vao {len(than_up)} byte: {than_up[:9].hex(' ')} | {than_up[9:].hex()[:16]}...")
    print(f"ket qua: slot cha moi = {slot_cha}; block id = {bid.hex()}")
    assert (slot_cha, bid) == (SLOT_CHA_MOI, ID_CHA_MOI)
    print()
    print("== 6. Truong hop loi cua bo giai ma")
    thu = [("cat con 53 byte", up[:53]),
           ("truong do dai ghi 40", up[:11] + struct.pack("<H", 40) + up[13:]),
           ("phien ban than = 2", up[:13] + b"\x02" + up[14:]),
           ("the bien the = 0 (BlockFooter)", up[:10] + b"\x00" + up[11:]),
           ("so muc = 1", struct.pack("<Q", 1) + up[8:]),
           ("phien ban dau = 2", up[:8] + struct.pack("<H", 2) + up[10:])]
    for ten, du_lieu in thu:
        try:
            giai_ma_dau_khoi(du_lieu)
            raise SystemExit(f"LE RA PHAI LOI: {ten}")
        except ValueError as loi:
            print(f"{ten}: {loi}")
    print()
    print("== 7. Chi phi trong khoi")
    kt_shred = 32
    print(f"SIMD-0337 dong 184-185 dat BlockHeader o dau nhom FEC dau tien; Firedancer ghi ca nhom {H.FD_FEC_SHRED_CNT} shred "
          f"chi chua dau nay, phan con lai la dem (fd:src/discof/motor/fd_motor_tile.c:17-20).")
    print(f"moi khoi them {len(dau)} byte cho BlockHeader; khoi dau cua so co doi cha them {len(up)} byte nua "
          f"(toi da mot UpdateParent moi khoi, chi o slot dau cua cua so {H.SO_SLOT_CUA_SO} slot).")
    assert kt_shred == H.FD_FEC_SHRED_CNT == H.SO_SHRED_DU_LIEU == H.SIMD_SHRED_NHOM


if __name__ == "__main__":
    sys.exit(main())
