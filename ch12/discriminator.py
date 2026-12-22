"""Discriminator của Anchor: 8 byte đầu của SHA-256("<không gian tên>:<tên>") (tính tay bằng hashlib).

Nguồn quy tắc: anchor:lang/syn/src/codegen/program/common.rs:11-17 (sighash; không gian tên "global" ở dòng 5);
tài khoản dùng "account:<TênStruct>" (anchor:lang/attribute/account/src/lib.rs:140-148); sự kiện dùng "event:<Tên>"
(anchor:lang/attribute/event/src/lib.rs:45). Đây là quy ước của khung Anchor, không phải quy tắc của giao thức.
Chạy riêng tệp này in phần "Discriminator" của ket-qua/quy_uoc.txt. Không gọi mạng."""
import hashlib

import hang_so as H


def sighash(khong_gian, ten):
    return hashlib.sha256(f"{khong_gian}:{ten}".encode()).digest()[:H.DISC_LEN]


def lenh(ten):
    return sighash("global", ten)


def tai_khoan(ten):
    return sighash("account", ten)


MAU = [("global", "initialize"), ("account", "Counter"), ("global", "khoi_tao"), ("global", "nhan"), ("global", "huy"),
       ("account", "KyQuy"), ("event", "DaNhan"), ("global", "transfer")]


def in_ket_qua():
    dong = ["## Discriminator cua Anchor (tinh tay bang hashlib; quy uoc cua khung, khong phai cua giao thuc)",
            "# nguon: anchor:lang/syn/src/codegen/program/common.rs:11-17; 8 byte dau cua SHA-256(\"namespace:name\")",
            "# tien anh | 8 byte (hex) | 8 byte (thap phan) | SHA-256 day du"]
    for kg, ten in MAU:
        d = sighash(kg, ten)
        dong.append(f"{kg}:{ten} | {d.hex(' ')} | {list(d)} | {hashlib.sha256(f'{kg}:{ten}'.encode()).hexdigest()}")
    if lenh("initialize").hex(" ") != "af af 6d 1f 0d 98 9b ed" or tai_khoan("Counter").hex(" ") != "ff b0 04 f5 bc fd 7c 19":
        raise SystemExit("LECH: discriminator mau khac gia tri ghi trong dan y")
    dong.append("du lieu lenh cua mot chuong trinh Anchor = 8 byte discriminator + tham so Borsh; vi du khoi_tao(so_x: u64 = 100, "
                f"so_y: u64 = 30): {(lenh('khoi_tao') + (100).to_bytes(8, 'little') + (30).to_bytes(8, 'little')).hex(' ')}")
    dong.append("ten lenh global:khoi_tao, global:nhan, global:huy va tai khoan account:KyQuy la ten DE XUAT cho chuong trinh ky quy "
                "cua sach neu viet ban Anchor; ban no_std cua sach dung so lenh 1 byte.")
    return dong


if __name__ == "__main__":
    print("\n".join(in_ket_qua()))
