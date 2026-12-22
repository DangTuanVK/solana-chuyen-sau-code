"""Merkle kép: block id của khối Alpenglow, cài lại theo mã Agave v4.5.0 (đọc từ mã, chưa chạy mã Agave).

Hai nơi dựng trong mã cho cùng kết quả:
  - lãnh đạo:  agave:turbine/src/broadcast_stage/standard_broadcast_run.rs:302-308 (parent_info_leaf), 503-520
  - phía nhận: agave:ledger/src/blockstore.rs:2091-2135 (build_double_merkle_tree)
Cách dựng: n lá đầu là gốc Merkle 32 byte của n nhóm FEC, DÙNG NGUYÊN (không băm thêm tiền tố lá); lá thứ n là
  SHA-256(parent_slot (u64 LE) || parent_block_id (32 byte) || fec_set_count (u32 LE)), không có tiền tố;
cây dựng bằng cùng MerkleTree::try_new_with_len (tiền tố nút, cắt 20 byte, nút lẻ ghép với chính mình).
Phía sửa chữa kiểm lá cha và gốc nhóm bằng verify_merkle_proof (agave:core/src/repair/serve_repair.rs:317-398).

Ví dụ dùng ba gốc nhóm r_0, r_1, r_2 của nhóm FEC thu nhỏ trong merkle_shred.py."""
import struct

import hang_so as H
import merkle_shred as M


def la_cha(slot_cha, block_id_cha, so_nhom, co_so_nhom=True):
    than = struct.pack("<Q", slot_cha) + block_id_cha
    if co_so_nhom:
        than += struct.pack("<I", so_nhom)
    return M.sha256(than)


def merkle_kep(goc_nhom, slot_cha, block_id_cha, co_so_nhom=True):
    """Trả mảng nút của cây trên len(goc_nhom) + 1 lá; block id là phần tử cuối."""
    return M.cay(list(goc_nhom) + [la_cha(slot_cha, block_id_cha, len(goc_nhom), co_so_nhom)])


def kiem_la_cha(block_id, slot_cha, block_id_cha, so_nhom, pf, co_so_nhom=True):
    """Phép kiểm phản hồi ParentFecSetCount (serve_repair.rs:331-354)."""
    if so_nhom == 0 or so_nhom > H.SO_NHOM_TOI_DA_TINH:
        return False
    if len(pf) != M.so_muc_proof(so_nhom + 1):
        return False
    try:
        return M.goc_tu_proof(so_nhom, la_cha(slot_cha, block_id_cha, so_nhom, co_so_nhom), pf) == block_id
    except ValueError:
        return False


def kiem_goc_nhom(block_id, chi_so_la, so_nhom, goc_nhom_20, pf):
    """Phép kiểm phản hồi FecSetRoot (serve_repair.rs:369-393): chỉ 20 byte đầu của gốc nhóm được xác thực."""
    if chi_so_la >= so_nhom or len(pf) != M.so_muc_proof(so_nhom + 1):
        return False
    try:
        return M.goc_tu_proof(chi_so_la, goc_nhom_20, pf) == block_id
    except ValueError:
        return False


def in_cay(nut, so_la, ten_la):
    dau, kich_thuoc, tang = 0, so_la, 0
    while True:
        for i in range(kich_thuoc):
            nhan = ten_la[i] if tang == 0 else f"tang {tang} nut {i}"
            print(f"  nut[{dau + i:2}] {nhan:22} = {nut[dau + i].hex()}")
        if kich_thuoc <= 1:
            break
        dau += kich_thuoc
        kich_thuoc = (kich_thuoc + 1) >> 1
        tang += 1


if __name__ == "__main__":
    # ba gốc nhóm của ví dụ thu nhỏ
    goc_truoc, r = bytes(32), []
    for t in range(3):
        _, nut_t = M.nhom_thu_nho(t, goc_truoc)
        r.append(nut_t[-1])
        goc_truoc = nut_t[-1]
    slot_cha = 99
    block_id_cha = M.sha256(b"khoi cha cua vi du chuong 7")
    print("# Merkle kep: block id cua khoi Alpenglow")
    print(f"khoi cha cua vi du: parent_slot = {slot_cha}, parent_block_id = SHA-256('khoi cha cua vi du chuong 7') = {block_id_cha.hex()}")
    for t in range(3):
        print(f"goc nhom r_{t} = {r[t].hex()}")

    print("\n## Khoi 3 nhom FEC -> 4 la")
    nut3 = merkle_kep(r, slot_cha, block_id_cha)
    print(f"la cha = SHA-256(99 (8 byte LE) || parent_block_id || 3 (4 byte LE)) = {nut3[3].hex()}")
    in_cay(nut3, 4, ["la 0 = r_0", "la 1 = r_1", "la 2 = r_2", "la 3 = la cha"])
    print(f"block id (3 nhom) = {nut3[-1].hex()}")
    assert len(nut3) == 7

    print("\n## Khoi 2 nhom FEC -> 3 la (tang le: la cuoi ghep voi chinh minh)")
    nut2 = merkle_kep(r[:2], slot_cha, block_id_cha)
    print(f"la cha = SHA-256(99 || parent_block_id || 2) = {nut2[2].hex()}")
    in_cay(nut2, 3, ["la 0 = r_0", "la 1 = r_1", "la 2 = la cha"])
    assert nut2[4] == M.noi(nut2[2], nut2[2]) and len(nut2) == 6
    print("  nut[4] = noi(la cha, la cha): nut le cuoi tang ghep voi chinh minh")
    print(f"block id (2 nhom) = {nut2[-1].hex()}")

    print("\n## Sua chua theo block id: kiem phan hoi bang proof (khoi 3 nhom)")
    pf_cha = M.proof(nut3, 3, 4)
    print(f"ParentFecSetCount(fec_set_count = 3, parent = (99, ...), proof {len(pf_cha)} muc x 20 byte): "
          f"{kiem_la_cha(nut3[-1], slot_cha, block_id_cha, 3, pf_cha)}")
    for t in range(3):
        pf = M.proof(nut3, t, 4)
        print(f"FecSetRoot(fec_set_index = {32 * t}, goc 20 byte = {r[t][:20].hex()}): {kiem_goc_nhom(nut3[-1], t, 3, r[t][:20], pf)}")
    print(f"ParentFecSetCount voi fec_set_count = 2 (sai) va cung proof: {kiem_la_cha(nut3[-1], slot_cha, block_id_cha, 2, pf_cha)}")
    print(f"ParentFecSetCount voi parent_slot = 98 (sai): {kiem_la_cha(nut3[-1], 98, block_id_cha, 3, pf_cha)}")

    print("\n## Bai tap 3: bo fec_set_count khoi la cha")
    k2 = merkle_kep(r[:2], slot_cha, block_id_cha, co_so_nhom=False)
    p = k2[2]
    print(f"la cha khong co so nhom P = SHA-256(99 || parent_block_id) = {p.hex()}")
    print(f"khoi that co 2 nhom: la = [r_0, r_1, P], block id' = {k2[-1].hex()}")
    k3_gia = M.cay([r[0], r[1], p, p])
    print(f"cay 4 la [r_0, r_1, P, P]:               goc      = {k3_gia[-1].hex()}")
    print(f"hai goc trung nhau: {k2[-1] == k3_gia[-1]}  (tang le: noi(P, P) xuat hien o ca hai cay)")
    assert k2[-1] == k3_gia[-1]
    pf_gia = M.proof(k3_gia, 3, 4)
    print("ke phuc vu gian tra loi getSliceCount: fec_set_count = 3, la cha o vi tri 3, proof = [P[..20], noi(r_0, r_1)[..20]]")
    print(f"  phep kiem KHONG co so nhom trong la chap nhan: {kiem_la_cha(k2[-1], slot_cha, block_id_cha, 3, pf_gia, co_so_nhom=False)}")
    print(f"  va chap nhan 'goc nhom thu 2' = P[..20] o la 2: {kiem_goc_nhom(k2[-1], 2, 3, p[:20], M.proof(k3_gia, 2, 4))}")
    print("  he qua: nut xin tin khoi co 3 nhom va xin 32 shred cua nhom thu ba, la nhom khong ton tai")
    print("  (khong shred nao co goc Merkle voi 20 byte dau bang P[..20], nen viec sua chua khong ket thuc).")
    that = merkle_kep(r[:2], slot_cha, block_id_cha)
    gia4 = M.cay([r[0], r[1], that[2], that[2]])
    pf4 = M.proof(gia4, 3, 4)
    print("voi cach dung that (co so nhom trong la): cung cach tan cong")
    print(f"  cay [r_0, r_1, L2, L2] van trung goc voi khoi 2 nhom: {gia4[-1] == that[-1]}  (L2 = la cha ghi so nhom 2)")
    print(f"  nhung phep kiem tinh lai la cha voi so nhom 3: {kiem_la_cha(that[-1], slot_cha, block_id_cha, 3, pf4)}  "
          f"(SHA-256(.. || 3) khac L2)")
    print(f"  cau tra loi trung thuc (so nhom 2, la cha o vi tri 2) van qua: "
          f"{kiem_la_cha(that[-1], slot_cha, block_id_cha, 2, M.proof(that, 2, 3))}")
    print("ghi chu: phan vi du nay KHONG dung duoc hai khoi hop le khac so nhom co cung block id (muon vay can mot nhom FEC")
    print("co goc bang P, tuc mot tien anh cua SHA-256); dieu dung duoc la hai CAU TRA LOI khac so nhom cung qua phep kiem.")
    print("so chan/le: tan cong can tong so la le, tuc so nhom chan (chu thich o blockstore.rs:2122-2126).")
    for n in (1, 2, 3, 4, 5, 6):
        goc_n = [M.sha256(b"nhom", bytes([i])) for i in range(n)]
        kn = merkle_kep(goc_n, slot_cha, block_id_cha, co_so_nhom=False)
        pn = kn[n]
        trung = M.cay(goc_n + [pn, pn])[-1] == kn[-1]
        print(f"  n = {n} nhom ({n + 1} la): cay them mot la P co cung goc: {trung}")
