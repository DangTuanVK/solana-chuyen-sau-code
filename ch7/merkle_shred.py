"""Cây Merkle của nhóm FEC, cài lại theo agave:ledger/src/shred/merkle_tree.rs (đọc từ mã, chưa chạy mã Agave).

  la(x)       = SHA-256("\\x00SOLANA_MERKLE_SHREDS_LEAF" || x)                 get_merkle_node, merkle.rs:553-558
  noi(a, b)   = SHA-256("\\x01SOLANA_MERKLE_SHREDS_NODE" || a[..20] || b[..20])  join_nodes, merkle_tree.rs:112-116
  cay(la)     : mảng phẳng, lá trước, từng tầng nối sau, gốc cuối cùng; nút lẻ cuối tầng ghép với chính mình
                (MerkleTree::try_new_with_len, merkle_tree.rs:54-75)
  proof(i)    : mỗi tầng lấy 20 byte đầu của anh em (i ^ 1, chặn ở size - 1)   make_merkle_proof, merkle_tree.rs:83-108
  goc(i, la, proof): gấp từ lá lên, kết thúc phải có i == 0                   get_merkle_root, merkle_tree.rs:121-138

Chế độ `4`: nhóm FEC thu nhỏ (4, 2) của chương (hai mảnh dữ liệu và hai mảnh mã của rs_gf256.py), cây 4 lá.
Chế độ `64`: một nhóm FEC đúng định dạng byte của mạng chính (32 shred dữ liệu 1.203 byte, 32 shred mã 1.228 byte),
dựng theo thứ tự của finish_erasure_batch (merkle.rs:1321-1373): ghi header, mã hóa Reed-Solomon, ghi chained root,
dựng cây, ký gốc bằng Ed25519, ghi proof và chữ ký. Khóa ký, slot và dữ liệu là của sách (không phải shred của mạng chính)."""
import hashlib
import struct
import sys

import hang_so as H
import rs_gf256 as RS
from hang_so import cham


def sha256(*manh):
    h = hashlib.sha256()
    for m in manh:
        h.update(m)
    return h.digest()


def la(x):
    return sha256(H.TIEN_TO_LA, x)


def noi(a, b):
    return sha256(H.TIEN_TO_NUT, a[:H.CO_MUC_PROOF], b[:H.CO_MUC_PROOF])


def cay(cac_la):
    """Trả mảng phẳng các nút (bytes 32 byte): lá, rồi từng tầng, gốc ở cuối."""
    nut = list(cac_la)
    kich_thuoc = len(nut)
    while kich_thuoc > 1:
        dau = len(nut) - kich_thuoc
        for i in range(dau, dau + kich_thuoc, 2):
            nut.append(noi(nut[i], nut[min(i + 1, dau + kich_thuoc - 1)]))
        kich_thuoc = (kich_thuoc + 1) >> 1
    return nut


def proof(nut, chi_so, so_la):
    kq, dau, kich_thuoc = [], 0, so_la
    while kich_thuoc > 1:
        kq.append(nut[dau + min(chi_so ^ 1, kich_thuoc - 1)][:H.CO_MUC_PROOF])
        dau += kich_thuoc
        kich_thuoc = (kich_thuoc + 1) >> 1
        chi_so >>= 1
    return kq


def goc_tu_proof(chi_so, nut_la, pf):
    nut = nut_la
    for anh_em in pf:
        nut = noi(nut, anh_em) if chi_so % 2 == 0 else noi(anh_em, nut)
        chi_so >>= 1
    if chi_so != 0:
        raise ValueError("InvalidMerkleProof")
    return nut


def so_nut(so_la):
    """get_merkle_tree_size (merkle_tree.rs:166-168)."""
    tong, k = 0, so_la
    while True:
        tong += k
        if k <= 1:
            return tong
        k = (k + 1) >> 1


def so_muc_proof(so_la):
    """get_proof_size (merkle_tree.rs:171-180)."""
    bit = so_la.bit_length()
    return bit - 1 if so_la & (so_la - 1) == 0 else bit


# --- Nhóm FEC thu nhỏ (4, 2) của chương ---
D0 = bytes([0x01, 0x02, 0x80, 0xff])
D1 = bytes([0x05, 0x06, 0x53, 0xca])


def nhom_thu_nho(t, goc_truoc):
    """Nhóm thu nhỏ thứ t: dữ liệu = (D0, D1) XOR t từng byte; hai mảnh mã từ mã (4, 2); vùng lá = mảnh || chained root.
    Trả (4 mảnh, mảng nút của cây 4 lá)."""
    d = [bytes(x ^ t for x in D0), bytes(x ^ t for x in D1)]
    manh = d + RS.ReedSolomon(2, 2).ma_hoa(d)
    return manh, cay([la(m + goc_truoc) for m in manh])


def vi_du_4_la():
    print("# Cay Merkle 4 la cua nhom FEC thu nho (4, 2)")
    print(f"tien to la  = {H.TIEN_TO_LA!r} ({len(H.TIEN_TO_LA)} byte)   {H.nguon('TIEN_TO_LA')}")
    print(f"tien to nut = {H.TIEN_TO_NUT!r} ({len(H.TIEN_TO_NUT)} byte)   {H.nguon('TIEN_TO_NUT')}")
    print("vung la cua vi du = manh (4 byte) || chained merkle root (32 byte); nhom dau tien dung chained root = 32 byte 0")
    print("(shred that: vung la = header || than || chained root, 1.019 byte o shred du lieu va 1.044 byte o shred ma)")
    goc_truoc = bytes(32)
    manh, nut = nhom_thu_nho(0, goc_truoc)
    ten = ["d0", "d1", "c0", "c1"]
    print()
    for i in range(4):
        print(f"manh {i} ({ten[i]}) = {RS.hex_(manh[i])}")
    print()
    for i in range(4):
        print(f"nut[{i}] = la({ten[i]} || chained)   = {nut[i].hex()}")
    print(f"nut[4] = noi(nut[0], nut[1])  = {nut[4].hex()}")
    print(f"nut[5] = noi(nut[2], nut[3])  = {nut[5].hex()}")
    print(f"nut[6] = noi(nut[4], nut[5])  = {nut[6].hex()}   <- goc r_0 (32 byte day du)")
    assert len(nut) == so_nut(4) == 7
    pf = proof(nut, 2, 4)
    print(f"\nproof cua la 2 (c0): {len(pf)} muc x {H.CO_MUC_PROOF} byte = {len(pf) * H.CO_MUC_PROOF} byte")
    print(f"  muc 0 = nut[3][..20] = {pf[0].hex()}")
    print(f"  muc 1 = nut[4][..20] = {pf[1].hex()}")
    assert pf == [nut[3][:20], nut[4][:20]]
    buoc1 = noi(nut[2], pf[0])
    buoc2 = noi(pf[1], buoc1)
    print("kiem proof: chi so 2 (chan) -> noi(la, muc 0); chi so 1 (le) -> noi(muc 1, ket qua); chi so 0 -> dung")
    print(f"  buoc 1 = {buoc1.hex()}")
    print(f"  buoc 2 = {buoc2.hex()}  {'== goc' if buoc2 == nut[6] else '!= goc'}")
    assert goc_tu_proof(2, nut[2], pf) == nut[6]
    print("proof cua moi la deu dung lai goc: " + str(all(goc_tu_proof(i, nut[i], proof(nut, i, 4)) == nut[6] for i in range(4))))
    sai = bytearray(manh[2])
    sai[0] ^= 1
    print("doi 1 bit cua manh c0: goc dung lai = " + goc_tu_proof(2, la(bytes(sai) + goc_truoc), pf).hex()[:16] + "... (khac goc)")
    try:
        goc_tu_proof(4, nut[2], pf)
    except ValueError as loi:
        print(f"chi so 4 voi proof 2 muc: {loi} (chi so chua ve 0)")
    print("\nchuoi goc cua ba nhom thu nho (du lieu nhom t = du lieu nhom 0 XOR t; chained root nhom t = goc nhom t-1):")
    for t in range(3):
        _, nut_t = nhom_thu_nho(t, goc_truoc)
        print(f"  r_{t} = {nut_t[-1].hex()}   (chained root = {goc_truoc.hex()[:16]}...)")
        goc_truoc = nut_t[-1]
    print("\nso nut va so muc proof theo so la (get_merkle_tree_size, get_proof_size):")
    for n in (1, 2, 3, 4, 5, 8, 32, 64, 65, 513):
        print(f"  {n:4} la: {so_nut(n):5} nut, proof {so_muc_proof(n):2} muc = {so_muc_proof(n) * H.CO_MUC_PROOF:3} byte")


# --- Nhóm FEC đúng định dạng byte ---
def header_chung(variant, slot, chi_so, phien_ban, fec_set_index):
    return struct.pack("<BQIHI", variant, slot, chi_so, phien_ban, fec_set_index)


def dung_nhom_fec(du_lieu, slot, slot_cha, phien_ban, tick, chi_so_dau, chi_so_ma_dau, goc_truoc, cuoi_slot, ky):
    """Một lời gọi make_shreds_from_data với len(du_lieu) <= 30.816: một nhóm 32 + 32. Trả (64 payload, gốc, chữ ký)."""
    assert len(du_lieu) <= H.DU_LIEU_MOI_NHOM
    co_tick = min(H.CO_TICK, tick)
    data, code = [], []
    for i in range(32):
        khuc = du_lieu[i * H.CO_THAN_DU_LIEU:(i + 1) * H.CO_THAN_DU_LIEU]
        co = co_tick | ((H.CO_LAST_IN_SLOT if cuoi_slot else H.CO_DATA_COMPLETE) if i == 31 else 0)
        p = bytearray(H.CO_SHRED_DU_LIEU)
        p[64:88] = header_chung(H.VARIANT_DU_LIEU | H.SO_MUC_PROOF, slot, chi_so_dau + i, phien_ban, chi_so_dau) \
            + struct.pack("<HBH", slot - slot_cha, co, H.CO_HEADER_DU_LIEU + len(khuc))
        p[88:88 + len(khuc)] = khuc
        data.append(p)
    ma = RS.ReedSolomon(32, 32).ma_hoa([bytes(p[64:1051]) for p in data])      # mảnh mã xóa: byte 64..1051
    for j in range(32):
        p = bytearray(H.CO_SHRED_MA)
        p[64:89] = header_chung(H.VARIANT_MA | H.SO_MUC_PROOF, slot, chi_so_ma_dau + j, phien_ban, chi_so_dau) \
            + struct.pack("<HHH", 32, 32, j)
        p[89:1076] = ma[j]
        code.append(p)
    for p in data:
        p[1051:1083] = goc_truoc                                               # ghi SAU khi mã hóa
    for p in code:
        p[1076:1108] = goc_truoc
    nut = cay([la(bytes(p[64:1083])) for p in data] + [la(bytes(p[64:1108])) for p in code])
    goc = nut[-1]
    chu_ky = ky(goc)
    tat_ca = data + code
    for i, p in enumerate(tat_ca):
        pf = b"".join(proof(nut, i, 64))
        p[len(p) - H.CO_PROOF:] = pf
        p[0:64] = chu_ky
    return [bytes(p) for p in tat_ca], goc, chu_ky


def doc_shred(p):
    """Tách một payload: trả (loại, chỉ số lá, vùng lá, proof 6 mục, chữ ký)."""
    variant = p[H.OFFSET["VARIANT"]]
    chi_so, = struct.unpack_from("<I", p, H.OFFSET["INDEX"])
    fec, = struct.unpack_from("<I", p, H.OFFSET["FEC_SET_INDEX"])
    if variant & 0xF0 == H.VARIANT_DU_LIEU:
        loai, vi_tri, cuoi_la = "du_lieu", chi_so - fec, 1083
    else:
        so_dl, _so_ma, vt = struct.unpack_from("<HHH", p, H.OFFSET["NUM_DATA_SHREDS"])
        loai, vi_tri, cuoi_la = "ma", so_dl + vt, 1108
    pf = [p[cuoi_la + 20 * k:cuoi_la + 20 * (k + 1)] for k in range(H.SO_MUC_PROOF)]
    return loai, vi_tri, p[64:cuoi_la], pf, p[:64]


def vi_du_64_la():
    print("# Nhom FEC 32 + 32 dung dinh dang byte, cay Merkle 64 la")
    try:
        from solders.keypair import Keypair
        kp = Keypair.from_seed(bytes([7]) * 32)
        ky = lambda thong_diep: bytes(kp.sign_message(thong_diep))
        khoa = str(kp.pubkey())
    except ImportError:
        kp, khoa = None, "(khong co solders: chu ky de 64 byte 0)"
        ky = lambda thong_diep: bytes(64)
    du_lieu = bytes((7 * j + 1) % 256 for j in range(2500))
    slot, cha, phien_ban = 1, 0, 1
    print(f"tham so: slot {slot}, slot cha {cha}, shred version {phien_ban}, reference tick 0, next_shred_index 0, next_code_index 0,")
    print(f"  du lieu 2.500 byte (byte j = (7*j + 1) mod 256), is_last_in_slot = false, chained root = 32 byte 0,")
    print(f"  khoa lanh dao = Ed25519 tu hat giong 32 byte 0x07, khoa cong khai {khoa}")
    shred, goc, chu_ky = dung_nhom_fec(du_lieu, slot, cha, phien_ban, 0, 0, 0, bytes(32), False, ky)
    print(f"\nso la = 64; so nut = {so_nut(64)}; proof = {so_muc_proof(64)} muc x {H.CO_MUC_PROOF} = {H.CO_PROOF} byte "
          f"(neu khong cat: {so_muc_proof(64)} x 32 = {so_muc_proof(64) * 32} byte, mat them {so_muc_proof(64) * 12} byte moi shred)")
    assert so_nut(64) == 127 and so_muc_proof(64) == 6
    print(f"goc Merkle cua nhom r = {goc.hex()}")
    print(f"chu ky tren goc     = {chu_ky.hex()}")
    print(f"shred du lieu 0: {len(shred[0])} byte, sha256 = {hashlib.sha256(shred[0]).hexdigest()}")
    print(f"  byte 64..88 (header) = {shred[0][64:88].hex()}")
    print(f"shred du lieu 2 (nua day): size = {struct.unpack_from('<H', shred[2], 86)[0]}; shred du lieu 3 (dem): size = "
          f"{struct.unpack_from('<H', shred[3], 86)[0]}; shred du lieu 31: flags = {shred[31][85]:#04x}")
    print(f"shred ma 0: {len(shred[32])} byte, sha256 = {hashlib.sha256(shred[32]).hexdigest()}")
    print(f"  byte 64..89 (header) = {shred[32][64:89].hex()}")
    print(f"sha256 cua 64 payload noi lien = {hashlib.sha256(b''.join(shred)).hexdigest()}")
    print(f"tong byte tren day = 32 x {cham(H.CO_SHRED_DU_LIEU)} + 32 x {cham(H.CO_SHRED_MA)} = {cham(sum(map(len, shred)))}")

    dung = 0
    for i, p in enumerate(shred):
        _loai, vi_tri, vung_la, pf, ck = doc_shred(p)
        assert vi_tri == i and ck == chu_ky
        dung += goc_tu_proof(vi_tri, la(vung_la), pf) == goc
    print(f"\nphia nhan: tinh goc tu la va proof cua chinh tung shred: {dung}/64 shred cho dung goc r")
    if kp is not None:
        from solders.signature import Signature
        print("kiem chu ky Ed25519 tren goc bang khoa cong khai: " + str(Signature.from_bytes(chu_ky).verify(kp.pubkey(), goc)))
    hong = bytearray(shred[5])
    hong[500] ^= 0x01
    _l, vt, vung_la, pf, _c = doc_shred(bytes(hong))
    print(f"doi 1 bit o byte 500 cua shred du lieu 5: goc tinh lai = {goc_tu_proof(vt, la(vung_la), pf).hex()[:16]}... (khac r, chu ky khong khop)")

    print("\n# Dung lai nhom khi chi nhan 32 trong 64 shred (cac buoc cua rebuild_erasure_batch_with_buffer)")
    con = [i for i in range(64) if i % 3 != 0][:32]          # 32 shred nhận được: lẫn dữ liệu và mã
    print(f"nhan {len(con)} shred, chi so la: {con}")
    manh = [None] * 64
    for i in con:
        manh[i] = shred[i][64:1051] if i < 32 else shred[i][89:1076]
    day_du, _dung, _giai = RS.ReedSolomon(32, 32).khoi_phuc(manh)
    goc_tham_chieu = goc_tu_proof(*((lambda t: (t[1], la(t[2]), t[3]))(doc_shred(shred[con[-1]]))))
    chained = shred[con[-1]][1076:1108] if con[-1] >= 32 else shred[con[-1]][1051:1083]
    la_moi = []
    for i in range(64):
        if i < 32:
            vung = day_du[i] + chained                        # header + thân lấy từ mảnh khôi phục, cộng chained root
        else:
            hd = header_chung(H.VARIANT_MA | H.SO_MUC_PROOF, slot, i - 32, phien_ban, 0) + struct.pack("<HHH", 32, 32, i - 32)
            vung = hd + day_du[i] + chained                   # header shred mã dựng lại từ header tham chiếu
        la_moi.append(la(vung))
    nut_moi = cay(la_moi)
    print(f"goc tham chieu (tu shred nhan duoc cuoi cung) = {goc_tham_chieu.hex()}")
    print(f"goc cua cay dung lai tu 64 manh               = {nut_moi[-1].hex()}  "
          f"{'== goc tham chieu: nhom hop le' if nut_moi[-1] == goc_tham_chieu else 'KHAC: InvalidMerkleRoot'}")
    assert nut_moi[-1] == goc == goc_tham_chieu
    khoi_phuc_dl = [i for i in range(32) if i not in con]
    for i in khoi_phuc_dl:
        payload = bytes(64) + day_du[i] + chained + b"".join(proof(nut_moi, i, 64))
        payload = chu_ky + payload[64:]
        assert payload == shred[i]
    print(f"{len(khoi_phuc_dl)} shred du lieu khoi phuc (chi so {khoi_phuc_dl}) trung tung byte voi shred goc, ke ca proof va chu ky chep lai")
    manh_gia = list(manh)
    xau = bytearray(manh_gia[con[0]])
    xau[10] ^= 0xff
    manh_gia[con[0]] = bytes(xau)
    day_du_gia, _d, _g = RS.ReedSolomon(32, 32).khoi_phuc(manh_gia)
    la_gia = [la((day_du_gia[i] if i < 32 else header_chung(H.VARIANT_MA | 6, slot, i - 32, phien_ban, 0)
                  + struct.pack("<HHH", 32, 32, i - 32) + day_du_gia[i]) + chained) for i in range(64)]
    print(f"neu mot manh nhan duoc bi sua 1 byte: goc dung lai = {cay(la_gia)[-1].hex()[:16]}... khac goc tham chieu -> InvalidMerkleRoot")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "64":
        vi_du_64_la()
    else:
        vi_du_4_la()
