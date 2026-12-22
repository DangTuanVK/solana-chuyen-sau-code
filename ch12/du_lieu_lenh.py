"""Byte dữ liệu lệnh của chương trình Token: Transfer, TransferChecked, Batch và vài lệnh khác (tính tay kiểm bằng Python).

Nguồn quy tắc: số lệnh ở token:pinocchio/interface/src/instruction.rs (TokenInstruction, đọc lại qua hang_so.py);
cách đọc dữ liệu ở token:pinocchio/program/src/processor/mod.rs:212-236 (unpack_amount, unpack_amount_and_decimals),
processor/shared/initialize_mint.rs:24-46, processor/initialize_account3.rs:16-21, processor/unwrap_lamports.rs:19-29,
processor/batch.rs:12-47 (Batch: sau byte 255, mỗi lệnh con = số tài khoản u8 + độ dài dữ liệu u8 + dữ liệu, độ dài
tính cả byte số lệnh). Chương trình Token không dùng Borsh và không có discriminator 8 byte. Không gọi mạng."""
import hang_so as H
import kich_ban as K

L = H.LENH


def u64(n):
    return n.to_bytes(8, "little")


def transfer(so_luong):
    return bytes([L["Transfer"]]) + u64(so_luong)


def transfer_checked(so_luong, thap_phan):
    return bytes([L["TransferChecked"]]) + u64(so_luong) + bytes([thap_phan])


def approve(so_luong):
    return bytes([L["Approve"]]) + u64(so_luong)


def close_account():
    return bytes([L["CloseAccount"]])


def initialize_account3(chu_token):
    return bytes([L["InitializeAccount3"]]) + chu_token


def initialize_mint2(thap_phan, mint_authority, freeze_authority=None):
    return bytes([L["InitializeMint2"], thap_phan]) + mint_authority \
        + (bytes([1]) + freeze_authority if freeze_authority else bytes([0]))


def unwrap_lamports(so_luong=None):
    return bytes([L["UnwrapLamports"]]) + (bytes([0]) if so_luong is None else bytes([1]) + u64(so_luong))


def batch(cac_lenh_con):
    """cac_lenh_con: [(số tài khoản, dữ liệu lệnh con)]."""
    b = bytes([L["Batch"]])
    for so_tk, du_lieu in cac_lenh_con:
        assert so_tk < 256 and 0 < len(du_lieu) < 256
        b += bytes([so_tk, len(du_lieu)]) + du_lieu
    return b


def tach_batch(du_lieu):
    """Tách dữ liệu sau byte 255 như process_batch (batch.rs:16-47, 100-106): [(số tài khoản, dữ liệu lệnh con)]."""
    kq = []
    while True:
        so_tk, het = du_lieu[0], H.IX_HEADER_SIZE + du_lieu[1]
        kq.append((so_tk, du_lieu[H.IX_HEADER_SIZE:het]))
        if het == len(du_lieu):
            return kq
        du_lieu = du_lieu[het:]


BATCH_MAU = batch([(3, transfer(10)), (3, transfer(K.SO_Y))])


def in_ket_qua():
    dong = ["# Byte du lieu lenh cua chuong trinh Token: TINH TAY kiem bang Python (khong goi mang).",
            "# nguon: token:pinocchio/interface/src/instruction.rs (so lenh); token:pinocchio/program/src/processor/mod.rs:212-236;",
            "#        processor/batch.rs:12-47. So nguyen viet little-endian; khong co Borsh, khong co discriminator 8 byte.",
            "# lenh | so byte | byte (hex) | cau tao"]
    for ten, b, mo_ta in [
            (f"Transfer {K.SO_CHUYEN}", transfer(K.SO_CHUYEN), "[3] + u64 so luong"),
            (f"TransferChecked {K.SO_CHUYEN}, {K.THAP_PHAN} chu so", transfer_checked(K.SO_CHUYEN, K.THAP_PHAN), "[12] + u64 so luong + u8 decimals"),
            (f"Approve {K.HAN_MUC_D}", approve(K.HAN_MUC_D), "[4] + u64 han muc"),
            ("CloseAccount", close_account(), "[9]"),
            ("InitializeAccount3 (chu = NGUOI_BAN)", initialize_account3(K.NGUOI_BAN), "[18] + 32 byte chu token"),
            ("InitializeMint2 (6 chu so, quyen = NGUOI_BAN, khong co quyen dong bang)",
             initialize_mint2(K.THAP_PHAN, K.NGUOI_BAN), "[20] + u8 decimals + 32 byte mint_authority + [0]"),
            ("InitializeMint2 (co quyen dong bang = NGUOI_MUA)", initialize_mint2(K.THAP_PHAN, K.NGUOI_BAN, K.NGUOI_MUA),
             "[20] + u8 + 32 byte + [1] + 32 byte freeze_authority"),
            ("UnwrapLamports (toan bo)", unwrap_lamports(), "[45] + [0]"),
            ("UnwrapLamports 1.000.000", unwrap_lamports(1_000_000), "[45] + [1] + u64"),
            ("Batch hai Transfer (10 va 30)", BATCH_MAU, "[255] + ([3 tai khoan][9 byte][3 + u64]) x 2"),
    ]:
        dong.append(f"{ten} | {len(b)} | {b.hex(' ')} | {mo_ta}")
    dong.append("## Tach Batch mau nhu process_batch")
    for i, (so_tk, dl) in enumerate(tach_batch(BATCH_MAU[1:]), 1):
        dong.append(f"  lenh con {i}: {so_tk} tai khoan, {len(dl)} byte du lieu: {dl.hex(' ')} (so lenh {dl[0]}, so luong "
                    f"{int.from_bytes(dl[1:9], 'little')})")
    dong.append(f"  tong: 1 + 2 x (2 + 9) = {len(BATCH_MAU)} byte; 6 tai khoan chia thanh 3 + 3 theo thu tu")
    dong.append("## So sanh voi lenh cua mot chuong trinh Anchor: 8 byte discriminator + tham so ma hoa Borsh (xem quy_uoc.txt)")
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
