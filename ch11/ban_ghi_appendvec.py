"""Bố cục bản ghi AppendVec: kích thước lưu và một tệp ba bản ghi do sách tự dựng. TÍNH TAY bằng struct của Python.

Bố cục theo mã (mọi số nguyên byte thấp trước, hai struct là #[repr(C)]):
  offset 0   8 byte  write_version_obsolete (luôn 0)        StoredMeta, agave:accounts-db/src/append_vec/meta.rs:11-20
  offset 8   8 byte  data_len
  offset 16  32 byte pubkey
  offset 48  8 byte  lamports                               AccountMeta, meta.rs:26-35
  offset 56  8 byte  rent_epoch
  offset 64  32 byte owner
  offset 96  1 byte  executable, sau đó 7 byte đệm của repr(C)
  offset 104 32 byte băm từng tài khoản kiểu cũ (luôn 0)    ObsoleteAccountHash, agave:accounts-db/src/append_vec.rs:1057
  offset 136 data_len byte dữ liệu, sau đó 0-7 byte 0 tới bội của 8
Hàm ghi thật: AppendVecAccountWriter::write_account (append_vec.rs:1074-1134); kích thước lưu:
calculate_stored_size (append_vec.rs:820-821). Tệp ở đây KHÔNG phải tệp của trình xác thực; đó là tệp sách tự tạo theo
đúng bố cục trên, ghi vào thư mục tạm của hệ thống và xóa sau khi đọc lại. Tệp AppendVec không có tiêu đề.
Chạy: python3 ban_ghi_appendvec.py > ket-qua/ban_ghi.txt"""
import hashlib
import os
import struct
import tempfile

import hang_so as H
import kich_ban as K
import lthash as L

DINH_DANG = "<QQ32sQQ32sB7x32s"
assert struct.calcsize(DINH_DANG) == H.PHAN_CO_DINH


def ban_ghi(pubkey, t):
    dau = struct.pack(DINH_DANG, 0, len(t["data"]), pubkey, t["lamports"], t["rent_epoch"], t["owner"],
                      1 if t["executable"] else 0, bytes(32))
    than = dau + t["data"]
    return than + bytes(H.kich_thuoc_luu(len(t["data"])) - len(than))


def dung_tep(cac_tai_khoan):
    """Nối các bản ghi; trả (byte của tệp, danh sách (tên, offset tệp, kích thước lưu))."""
    tep, vi_tri = b"", []
    for ten, t in cac_tai_khoan:
        b = ban_ghi(K.DIA_CHI[ten], t)
        vi_tri.append((ten, len(tep), len(b)))
        tep += b
    return tep, vi_tri


def doc_tep(du_lieu):
    """Quét tệp từ offset 0: trả danh sách (offset, pubkey, tài khoản, kích thước lưu)."""
    kq, o = [], 0
    while o + H.PHAN_CO_DINH <= len(du_lieu):
        wv, n, pk, lam, re_, owner, ex, bam_cu = struct.unpack_from(DINH_DANG, du_lieu, o)
        kt = H.kich_thuoc_luu(n)
        t = {"lamports": lam, "data": du_lieu[o + H.PHAN_CO_DINH:o + H.PHAN_CO_DINH + n], "owner": owner,
             "executable": bool(ex), "rent_epoch": re_, "_wv": wv, "_bam_cu": bam_cu}
        kq.append((o, pk, t, kt))
        o += kt
    return kq


TEP_SLOT_10 = [("A", K.A10), ("B", K.B10), ("C", K.C10)]

if __name__ == "__main__":
    print("# Ban ghi AppendVec: TINH TAY bang struct cua Python; tep ba ban ghi do SACH TU DUNG theo bo cuc cua ma, khong phai")
    print("# tep cua trinh xac thuc. Tai khoan la so lieu minh hoa co dinh (kich_ban.py).")
    print(f"# quy tac: {H.nguon('STORE_META_OVERHEAD')}; agave:accounts-db/src/append_vec/meta.rs:11-35; "
          f"agave:accounts-db/src/append_vec.rs:820-821, :1057, :1074-1134; {H.nguon('MAX_OFFSET')}")

    print("\n## 1. Kich thuoc luu = lam tron len boi cua 8 cua (136 + so byte du lieu)")
    for ten, n in (("tai khoan khong du lieu", 0), ("tai khoan token", 165), ("mint", 82), ("tai khoan stake", 200),
                   ("bai tap 1", 1000), ("lon nhat 10 MiB", 10 * 1024 * 1024)):
        kt = H.kich_thuoc_luu(n)
        print(f"{ten}: {n} byte du lieu -> 136 + {n} = {136 + n} -> {H.cham(kt)} byte ({kt - 136 - n} byte dem; "
              f"phan co dinh chiem {136 / kt * 100:.1f}%)")
    assert [H.kich_thuoc_luu(n) for n in (0, 165, 82, 200)] == [136, 304, 224, 336]

    print("\n## 2. Bo cuc 136 byte co dinh (offset, so byte, truong)")
    for o, n, ten in ((0, 8, "write_version_obsolete (luon 0)"), (8, 8, "data_len"), (16, 32, "pubkey"), (48, 8, "lamports"),
                      (56, 8, "rent_epoch"), (64, 32, "owner"), (96, 1, "executable"), (97, 7, "dem cua repr(C)"),
                      (104, 32, "bam tung tai khoan kieu cu (luon 0)")):
        print(f"   {o:>3}  {n:>2}  {ten}")
    print(f"dinh dang struct: {DINH_DANG} -> {struct.calcsize(DINH_DANG)} byte; hai truong chet chiem 8 + 32 = 40 byte moi ban ghi")

    print("\n## 3. Tep cua slot 10 trong vi du: ba ban ghi A, B, C")
    tep, vi_tri = dung_tep(TEP_SLOT_10)
    for ten, o, kt in vi_tri:
        print(f"{ten}: offset tep {o}, offset logic {o // H.CAN} (= {o} / 8), kich thuoc luu {kt}")
    print(f"tong = {' + '.join(str(kt) for _, _, kt in vi_tri)} = {len(tep)} byte; SHA-256 cua tep = {hashlib.sha256(tep).hexdigest()}")
    assert [(o, kt) for _, o, kt in vi_tri] == [(0, 136), (136, 304), (440, 224)] and len(tep) == 664
    print("136 byte dau (ban ghi A), 16 byte moi dong:")
    for i in range(0, 136, 16):
        print(f"   {i:>3}: {tep[i:i + 16].hex(' ')}")

    print("\n## 4. Ghi ra tep tam va doc lai")
    with tempfile.TemporaryDirectory() as thu_muc:
        duong_dan = os.path.join(thu_muc, "10.0")      # ten tep that: "{slot}.{id}", agave:accounts-db/src/accounts_file.rs:177-179
        with open(duong_dan, "wb") as f:
            f.write(tep)
        doc = open(duong_dan, "rb").read()
        print(f"ten tep theo quy uoc {{slot}}.{{id}}: 10.0; kich thuoc tren dia {os.path.getsize(duong_dan)} byte")
    for (o, pk, t, kt), (ten, goc) in zip(doc_tep(doc), TEP_SLOT_10):
        khop = pk == K.DIA_CHI[ten] and all(t[k] == goc[k] for k in ("lamports", "data", "owner", "executable", "rent_epoch"))
        print(f"offset {o}: pubkey {L.b58(pk)[:8]}.. ({K.TEN[pk]}), {t['lamports']} lamport, data_len {len(t['data'])}, "
              f"owner {L.b58(t['owner'])[:8]}.., rent_epoch {t['rent_epoch']}, write_version {t['_wv']}, "
              f"bam cu toan 0: {t['_bam_cu'] == bytes(32)}; khop ban goc: {khop}")
        assert khop
    print(f"so ban ghi doc duoc = {len(doc_tep(doc))}; ban ghi dau o offset 0 (tep khong co tieu de)")

    print("\n## 5. Offset logic va tran 16 GiB")
    print(f"offset logic toi da = 2^31 - 1 = {H.cham(H.OFFSET_LOGIC_TOI_DA)}; x 8 = offset tep {H.cham(H.OFFSET_LOGIC_TOI_DA * 8)}")
    print(f"tran tep = 2^31 x 8 = {H.cham(H.TRAN_TEP)} byte = {H.TRAN_TEP / 2**30:.0f} GiB")
    gib = 1 << 30
    print(f"tep 1 GiB (bai tap 1): ban ghi cuoi cung co the bat dau o offset tep {H.cham(gib - 136)} "
          f"(ban ghi 136 byte), offset logic {H.cham((gib - 136) // 8)}; so offset logic cua tep = {H.cham(gib // 8)} = 2^27")
    print(f"so ban ghi 304 byte (tai khoan token) vua mot tep 16 GiB: {H.cham(H.TRAN_TEP // 304)}")
