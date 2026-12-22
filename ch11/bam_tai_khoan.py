"""Băm tài khoản, LtHash của từng slot và băm bank trên kịch bản A, B, C. CÀI LẠI CỦA SÁCH, đầu vào là số liệu minh họa.

Quy tắc theo mã:
  - đầu vào băm một tài khoản: lamports (8 byte, byte thấp trước) || data || executable (1 byte) || owner (32) || pubkey (32)
    (write_account_hash_input, agave:accounts-db/src/accounts_db.rs:3059-3070); rent_epoch và độ dài dữ liệu không được băm;
  - tài khoản 0 lamport cho phần tử đơn vị (lt_hash_account_with_hasher, accounts_db.rs:3027-3039);
  - cập nhật một slot: chỉ bản đầu và bản cuối của mỗi tài khoản, trừ bản đầu, cộng bản cuối
    (enqueue_on_chain_accounts_lt_hash_updates, agave:runtime/src/bank/accounts_lt_hash.rs:59-94; process, :423-438);
  - băm bank: SHA-256(băm cha || số chữ ký 8 byte || blockhash cuối), sau đó SHA-256(kết quả || 2.048 byte LtHash)
    (hash_internal_state, agave:runtime/src/bank.rs:5596-5605); băm bản chụp = checksum (bank.rs:5837-5839).
Đầu vào cố định (kich_ban.py), không có số ngẫu nhiên; phần Rust của chương đối chiếu từng giá trị in ở đây.
Giá trị dựng tay cho băm bank: băm cha của slot 10 = 32 byte 0x11; blockhash cuối của slot 10, 11, 12 = 32 byte 0x22, 0x33,
0x44; số chữ ký 3, 2, 2; băm cha của slot sau là băm bank của slot trước.
Chạy: python3 bam_tai_khoan.py > ket-qua/bam_tai_khoan.txt"""
import hashlib
import struct

import hang_so as H
import kich_ban as K
import lthash as L


def dau_vao(pubkey, t):
    return struct.pack("<Q", t["lamports"]) + t["data"] + bytes([1 if t["executable"] else 0]) + t["owner"] + pubkey


def bam(ten, t):
    """h(t): mã băm LtHash của tài khoản; None hoặc 0 lamport cho phần tử đơn vị."""
    if t is None or t["lamports"] == 0:
        return L.don_vi()
    return L.lthash(dau_vao(K.DIA_CHI[ten], t))


def bam_tu_dau(trang_thai):
    lam = L.don_vi()
    for ten, t in trang_thai.items():
        lam = L.mix_in(lam, bam(ten, t))
    return lam


def cap_nhat_slot(lam, truoc, cac_lan_ghi):
    """Khử trùng: duyệt ngược danh sách ghi, giữ bản cuối của mỗi địa chỉ; prev lấy từ trạng thái trước slot."""
    da_thay, cap_nhat = set(), []
    for ten, t in reversed(cac_lan_ghi):
        if ten in da_thay:
            continue
        da_thay.add(ten)
        prev = truoc.get(ten)
        prev = prev if prev is not None and prev["lamports"] != 0 else None
        curr = t if t["lamports"] != 0 else None
        if prev is None and curr is None:
            continue
        cap_nhat.append((ten, prev, curr))
    for ten, prev, curr in cap_nhat:
        if prev is not None:
            lam = L.mix_out(lam, bam(ten, prev))
        if curr is not None:
            lam = L.mix_in(lam, bam(ten, curr))
    return lam, cap_nhat


def bam_bank(bam_cha, so_chu_ky, blockhash_cuoi, lam):
    b1 = hashlib.sha256(bam_cha + struct.pack("<Q", so_chu_ky) + blockhash_cuoi).digest()
    return b1, hashlib.sha256(b1 + L.thanh_byte(lam)).digest()


BAM_CHA_10 = bytes([0x11]) * 32
BLOCKHASH = {"10": bytes([0x22]) * 32, "11": bytes([0x33]) * 32, "12": bytes([0x44]) * 32}
SO_CHU_KY = {"10": 3, "11": 2, "12": 2}


def tinh():
    """Λ, checksum và băm bank sau slot 10, 11, 12 (nhánh 10 -> 11 -> 12). Trả về dict theo tên slot."""
    kq, lam, cha, truoc = {}, L.don_vi(), BAM_CHA_10, {}
    for ten, _slot, _bank_id, _cha, ghi in K.BANK[:3]:
        lam, cap_nhat = cap_nhat_slot(lam, truoc, ghi)
        truoc = K.TRANG_THAI[ten]
        b1, b2 = bam_bank(cha, SO_CHU_KY[ten], BLOCKHASH[ten], lam)
        kq[ten] = {"lam": lam, "ck": L.checksum(lam), "b1": b1, "bank": b2, "cap_nhat": cap_nhat, "cha": cha}
        cha = b2
    return kq


if __name__ == "__main__":
    L.kiem_vecto()
    print("# Bam tai khoan, LtHash theo slot va bam bank: CAI LAI CUA SACH bang Python; tai khoan la SO LIEU MINH HOA co dinh.")
    print("# quy tac: agave:accounts-db/src/accounts_db.rs:3027-3039, :3059-3070; agave:runtime/src/bank/accounts_lt_hash.rs:59-94,")
    print("#          :423-438; agave:runtime/src/bank.rs:5596-5605, :5837-5839; SIMD-0215 dong 96-108, 132-138; SIMD-0220 dong 46")
    print("# ban Python da khop 2 vecto test_hello_world cua agave:lattice-hash/src/lt_hash.rs truoc khi tinh.")

    print("\n## 1. Dau vao bam cua tung phien ban tai khoan")
    print("dia chi: A =", L.b58(K.DIA_CHI["A"]), "| B =", L.b58(K.DIA_CHI["B"]), "| C =", L.b58(K.DIA_CHI["C"]))
    print("chu so huu: System =", L.b58(K.HE_THONG), "| Token =", L.b58(K.TOKEN))
    cac_ban = [("A", "slot 10", K.A10), ("B", "slot 10", K.B10), ("C", "slot 10", K.C10), ("A", "slot 11", K.A11),
               ("B", "slot 11", K.B11), ("A", "slot 12", K.A12), ("C", "slot 12", K.C12), ("B", "slot 12'", K.B12P)]
    for ten, o, t in cac_ban:
        dv = dau_vao(K.DIA_CHI[ten], t)
        h = bam(ten, t)
        n = len(t["data"])
        print(f"{ten} o {o}: {K.mo_ta(t)}")
        if t["lamports"] == 0:
            print("   0 lamport -> phan tu don vi (1.024 so 0), khong goi ham bam")
            continue
        print(f"   dau vao {len(dv)} byte = 8 + {n} + 1 + 32 + 32: lamports {dv[:8].hex()} || data ({n} byte) || "
              f"executable {dv[8 + n:9 + n].hex()} || owner {dv[9 + n:13 + n].hex()}.. || pubkey {dv[41 + n:45 + n].hex()}..")
        print(f"   SHA-256 cua dau vao (de doi chieu byte) = {hashlib.sha256(dv).hexdigest()}")
        print(f"   h: 4 phan tu dau = {L.hex4(h[:4])}, 4 phan tu cuoi = {L.hex4(h[-4:])}; checksum cua h = {L.b58(L.checksum(h))}")

    print("\n## 2. rent_epoch va do dai du lieu khong nam trong dau vao bam")
    a_khac = dict(K.A10, rent_epoch=0)
    print("A slot 10 voi rent_epoch = 0 cho cung ma bam:", bam("A", a_khac) == bam("A", K.A10))
    print("B slot 10 va B slot 11 (khac 1 byte du lieu) cho ma bam khac:", bam("B", K.B10) != bam("B", K.B11))
    print("cung noi dung, khac dia chi (A va tai khoan 5 SOL o dia chi C) cho ma bam khac:", bam("A", K.A10) != bam("C", K.A10))

    print("\n## 3. Lambda sau tung slot: cap nhat gia tang so voi bam lai toan bo")
    R = tinh()
    for ten in ("10", "11", "12"):
        r = R[ten]
        print(f"slot {ten}:")
        for tk_ten, prev, curr in r["cap_nhat"]:
            print(f"   {tk_ten}: prev = {K.mo_ta(prev)}; curr = {K.mo_ta(curr)} -> "
                  f"{'mix_out, ' if prev else ''}{'mix_in' if curr else '(khong mix_in: da dong)'}")
        tu_dau = bam_tu_dau(K.TRANG_THAI[ten])
        print(f"   Lambda_{ten}: 4 phan tu dau = {L.hex4(r['lam'][:4])}, 4 phan tu cuoi = {L.hex4(r['lam'][-4:])}")
        print(f"   bam lai toan bo {sorted(K.TRANG_THAI[ten])} cho cung 1.024 phan tu: {tu_dau == r['lam']}")
        print(f"   SHA-256 cua 2048 byte Lambda_{ten} = {hashlib.sha256(L.thanh_byte(r['lam'])).hexdigest()}")
        print(f"   checksum = {r['ck'].hex()}")
        print(f"   checksum Base58 (bam ban chup, phan <hash> cua ten tep) = {L.b58(r['ck'])}")
        assert tu_dau == r["lam"]
    lam_12p, _ = cap_nhat_slot(R["11"]["lam"], K.TRANG_THAI["11"], K.BANK[3][4])
    print("nhanh 12' (con cua 11, chi ghi B):")
    print(f"   Lambda_12': 4 phan tu dau = {L.hex4(lam_12p[:4])}; checksum Base58 = {L.b58(L.checksum(lam_12p))}")
    print(f"   bam lai toan bo cho cung ket qua: {bam_tu_dau(K.TRANG_THAI[chr(49) + chr(50) + chr(39)]) == lam_12p}; "
          f"khac Lambda_12: {lam_12p != R['12']['lam']}")

    print("\n## 4. Khu trung trong mot slot: A duoc ghi hai lan o slot 11 (5 -> 4,5 -> 4 ti lamport)")
    ghi_2_lan = [("A", K.tk(4_500_000_000)), ("B", K.B11), ("A", K.A11)]
    lam_2, cn = cap_nhat_slot(R["10"]["lam"], K.TRANG_THAI["10"], ghi_2_lan)
    print(f"so cap nhat sau khu trung = {len(cn)} (3 lan ghi); Lambda trung voi Lambda_11: {lam_2 == R['11']['lam']}")
    tam = [("C", K.tk(0))]
    lam_3, cn3 = cap_nhat_slot(R["12"]["lam"], K.TRANG_THAI["12"], tam)
    print(f"tai khoan tao va dong trong cung slot (prev va curr deu khong co): so cap nhat = {len(cn3)}; Lambda khong doi: "
          f"{lam_3 == R['12']['lam']}")

    print("\n## 5. Bam bank theo hash_internal_state (bam cha, so chu ky, blockhash la GIA TRI DUNG TAY)")
    for ten in ("10", "11", "12"):
        r = R[ten]
        print(f"slot {ten}: bam cha = {r['cha'].hex()}")
        print(f"   so chu ky = {SO_CHU_KY[ten]} -> {struct.pack('<Q', SO_CHU_KY[ten]).hex()}; blockhash cuoi = {BLOCKHASH[ten].hex()}")
        print(f"   buoc 1: SHA-256(72 byte) = {r['b1'].hex()}")
        print(f"   buoc 2: SHA-256(buoc 1 || 2048 byte Lambda_{ten}) [2080 byte] = {r['bank'].hex()}")
        print(f"   bam bank Base58 = {L.b58(r['bank'])}")
        sai = hashlib.sha256(r["b1"] + r["ck"]).digest()
        print(f"   neu bam checksum 32 byte thay cho 2048 byte se ra {sai.hex()[:16]}.. (khac: {sai != r['bank']})")
    print(f"ten tep ban chup day du cua slot 12 trong vi du: snapshot-12-{L.b58(R['12']['ck'])}.tar.zst")
    print(f"ten tep ban chup tang dan (goc 10, slot 12): incremental-snapshot-10-12-{L.b58(R['12']['ck'])}.tar.zst")
