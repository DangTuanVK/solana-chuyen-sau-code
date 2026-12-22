"""Lời giải hai bài toán có lời giải và bốn bài tập của chương 11, gom từ các chương trình khác của chương, kèm kiểm chéo.

Mỗi lời giải ghi rõ loại số: mô phỏng của sách, tính tay, hay số đo mạng chính (đọc lại từ tệp JSON đã lưu, không gọi mạng).
Kiểm chéo: cùng một đại lượng tính ở hai chương trình phải trùng; lệch thì chương trình dừng.
Chạy: python3 bai_tap.py > ket-qua/bai_tap.txt"""
import json
import os
import struct

import ancient as AN
import bam_tai_khoan as B
import ban_ghi_appendvec as G
import dan_thu_nho as D
import hang_so as H
import kich_ban as K
import lthash as L
import mo_phong_kho as M
import thu_nho as T

KQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua")
c = H.cham


def dung_lai_tu_tep(cac_tep, bo_bia_mo=False):
    """Dựng chỉ mục từ các tệp như generate_index (agave:accounts-db/src/accounts_db.rs:4656): với mỗi địa chỉ giữ bản ở
    slot lớn nhất; cộng lamport và LtHash của các bản khác 0 lamport. cac_tep: danh sách (slot, [(pubkey, tài khoản)]).
    bo_bia_mo=True: lược các bản ghi 0 lamport khỏi đầu vào (trường hợp sai của bài tập 3)."""
    moi_nhat = {}
    for slot, ban_ghi in cac_tep:
        for pk, t in ban_ghi:
            if bo_bia_mo and t["lamports"] == 0:
                continue
            if pk not in moi_nhat or slot > moi_nhat[pk][0]:
                moi_nhat[pk] = (slot, t)
    lam, von = L.don_vi(), 0
    for pk, (_slot, t) in moi_nhat.items():
        lam = L.mix_in(lam, B.bam(K.TEN[pk], t))
        von += t["lamports"]
    return lam, von, {K.TEN[pk]: t for pk, (_s, t) in moi_nhat.items() if t["lamports"] != 0}


def main():
    L.kiem_vecto()
    print("# Loi giai hai bai toan co loi giai va bon bai tap cua chuong 11; kiem cheo giua cac chuong trinh.")
    print("# loai so ghi o tung muc. Tai khoan A, B, C va cac tep (stored, alive) la so lieu minh hoa cua sach.")
    R = B.tinh()
    S = M.chay()

    print("\n## Bai toan 1 (MO PHONG CUA SACH theo agave:accounts-db/src/accounts_db.rs:2127-2206): chon tep thu nho")
    chon, hoan, vet = T.chon(T.VI_DU)
    print("   ba tep (stored, alive) = (100, 10), (100, 60), (100, 95); nguong 0,80")
    print("   sap theo ti le song rieng: 0,10; 0,60; 0,95")
    for ten, S_, T_, ti_le, rieng, ghi in vet:
        print(f"   {ten}: S / T = {ti_le:.4f} -> {ghi}")
    print(f"   dap so: chon {chon}; dung o ti le {vet[-1][3]:.4f} > 0,80; tep 3 khong bi dung toi")

    print("\n## Bai toan 2 (TINH TAY tren dan n = 4, mo-dun 2^16; lap lai tren 1.024 phan tu bang cai lai cua sach)")
    Tn = D.tinh()
    print(f"   Lambda cu = a + b = {Tn['a+b']}; h(A) cu = a = {D.a}; h(A) moi = c = {D.c}")
    print(f"   mix_out: Lambda - a = {L.mix_out(Tn['a+b'], D.a)}")
    print(f"   mix_in:  (Lambda - a) + c = {Tn['moi']}")
    print(f"   bam lai tu dau b + c = {Tn['tu_dau']}; trung: {Tn['moi'] == Tn['tu_dau']}")
    moi = L.mix_in(L.mix_out(R["11"]["lam"], B.bam("A", K.A11)), B.bam("A", K.A12))
    moi = L.mix_out(moi, B.bam("C", K.C10))
    print(f"   ban 1.024 phan tu, slot 12 cua kich ban: Lambda_11 - h(A 4 ti) + h(A 3 ti) - h(C) co 4 phan tu dau {L.hex4(moi[:4])}; "
          f"trung Lambda_12 cua bam_tai_khoan.py: {moi == R['12']['lam']}")
    assert moi == R["12"]["lam"] and Tn["moi"] == Tn["tu_dau"]

    print("\n## Bai tap 1 (TINH TAY): kich thuoc luu va offset logic")
    kt = H.kich_thuoc_luu(1000)
    gib = 1 << 30
    print(f"   1.000 byte du lieu: 136 + 1000 = 1136, da la boi cua 8 -> {c(kt)} byte")
    print(f"   tep 1 GiB = {c(gib)} byte co {c(gib // 8)} offset logic (0 .. {c(gib // 8 - 1)})")
    print(f"   ban ghi {c(kt)} byte cuoi cung bat dau o offset tep {c(gib - kt)}, offset logic {c((gib - kt) // 8)}")
    print(f"   ban ghi nho nhat (136 byte) cuoi cung: offset logic {c((gib - 136) // 8)}; ca hai nho hon tran 2^31 - 1 = {c(H.OFFSET_LOGIC_TOI_DA)}")
    assert kt == 1136 and gib % kt != 0

    print("\n## Bai tap 2 (MO PHONG CUA SACH theo agave:accounts-db/src/accounts_index.rs:416-450): latest_slot")
    sl = [(10, "x"), (12, "y")]
    for to_tien in ({11, 10}, {12, 10}):
        i = M.Kho.latest_slot(sl, to_tien, 10)
        print(f"   slot list {sl}, to tien {sorted(to_tien, reverse=True)}, max_root 10 -> {sl[i]}")
        assert S[("bt2", tuple(sorted(to_tien)), 10)] == sl[i]
    print("   to tien {11, 10}: slot 12 khong thuoc to tien nen bi bo du 12 > 10; muc (10, x) thuoc to tien va duoc chon")
    print("   to tien {12, 10}: ca hai muc thuoc to tien, lay slot lon nhat (12, y)")

    print("\n## Bai tap 3 (MO PHONG CUA SACH): ban chup tang dan phai mang bia mo")
    kho = S["kho"]
    tep_10 = (10, [(K.DIA_CHI[t], tk) for t, tk in G.TEP_SLOT_10])      # nội dung bản đầy đủ ở slot 10
    tang_dan = [(s, [(pk, t) for _o, pk, t, _kt in tep.ban_ghi]) for s, tep in sorted(kho.tep.items()) if s > 10]
    print("   ban day du o slot 10 chua tep 10.0 (A, B, C); ban tang dan (goc 10, slot 12) chua cac tep co slot > 10:",
          ", ".join(f"{kho.tep[s].ten()} ({len(b)} ban ghi)" for s, b in tang_dan))
    von_dung = sum(t["lamports"] for t in K.TRANG_THAI["12"].values())
    for ten, bo in (("giu bia mo", False), ("luoc bo bia mo", True)):
        lam, von, song = dung_lai_tu_tep([tep_10] + tang_dan, bo_bia_mo=bo)
        print(f"   {ten}: tai khoan song = {sorted(song)}; tong lamport = {c(von)} (dung: {c(von_dung)}); "
              f"LtHash tinh lai trung Lambda_12: {lam == R['12']['lam']}; checksum = {L.b58(L.checksum(lam))}")
        if not bo:
            assert lam == R["12"]["lam"] and von == von_dung and sorted(song) == ["A", "B"]
        else:
            assert lam != R["12"]["lam"] and von == von_dung + K.C10["lamports"] and "C" in song
            assert lam == L.mix_in(R["12"]["lam"], B.bam("C", K.C10))
    print(f"   trang thai sai khi luoc bo: C song lai voi {c(K.C10['lamports'])} lamport cua ban o slot 10; tong lamport lech dung "
          f"{c(K.C10['lamports'])}; LtHash tinh lai = Lambda_12 + h(C)")
    print("   phep kiem phat hien: so capitalization (agave:runtime/src/snapshot_bank_utils.rs:224-233), neu qua duoc thi "
          "verify_accounts (agave:runtime/src/bank.rs:5661-5692)")

    print("\n## Bai tap 4 (CAI LAI CUA SACH, sua co y): bam them rent_epoch")

    def bam_sai(ten, t):
        if t["lamports"] == 0:
            return L.don_vi()
        return L.lthash(B.dau_vao(K.DIA_CHI[ten], t) + struct.pack("<Q", t["rent_epoch"]))

    lam_sai = L.don_vi()
    for ten, t in K.TRANG_THAI["12"].items():
        lam_sai = L.mix_in(lam_sai, bam_sai(ten, t))
    dung = R["12"]
    print(f"   Lambda_12 dung: checksum {L.b58(dung['ck'])}; Lambda_12 khi bam them 8 byte rent_epoch: checksum {L.b58(L.checksum(lam_sai))}")
    print(f"   hai LtHash khac nhau: {lam_sai != dung['lam']}")
    print("   nut dung ham bam da sua nap mot ban chup dung cua mang:")
    print(f"   - capitalization: khop (khong phu thuoc ham bam)")
    print(f"   - bam trong ten tep = checksum cua LtHash doc tu ban chup: khop ({L.b58(dung['ck'])}; ca hai ve deu lay tu ban chup)")
    _b1, bank = B.bam_bank(dung["cha"], B.SO_CHU_KY["12"], B.BLOCKHASH["12"], dung["lam"])
    print(f"   - verify_hash (tinh lai bam bank tu LtHash doc tu ban chup): khop ({bank == dung['bank']})")
    print(f"   - verify_accounts (LtHash tinh lai luc dung chi muc so voi LtHash doc tu ban chup): LECH ({lam_sai != dung['lam']}) -> "
          f"verify_snapshot_bank tra false -> panic o agave:runtime/src/snapshot_bank_utils.rs:268-272")
    assert lam_sai != dung["lam"] and bank == dung["bank"]

    print("\n## Kiem cheo giua cac chuong trinh")
    tep, vi_tri = G.dung_tep(G.TEP_SLOT_10)
    print(f"   tep slot 10: ban_ghi_appendvec.py {len(tep)} byte, offset {[o for _, o, _ in vi_tri]}; mo_phong_kho.py {S['tep_10'][0]} byte, "
          f"offset {[o for o, _ in S['tep_10'][1]]}: {len(tep) == S['tep_10'][0] and [(o, k) for _, o, k in vi_tri] == S['tep_10'][1]}")
    assert len(tep) == S["tep_10"][0] and [(o, k) for _, o, k in vi_tri] == S["tep_10"][1]
    for ten_kho, nhan in (("kho", "flush co don"), ("kho_khong_don", "flush khong don")):
        k = S[ten_kho]
        cac_tep = [(s, [(pk, t) for _o, pk, t, _kt in tp.ban_ghi]) for s, tp in sorted(k.tep.items())]
        # chỉ lấy các bản còn được chỉ mục trỏ tới hoặc bia mộ: dựng lại theo slot lớn nhất là đủ
        lam, von, song = dung_lai_tu_tep(cac_tep)
        print(f"   {nhan}: LtHash dung lai tu cac tep cua mo phong trung Lambda_12 cua bam_tai_khoan.py: {lam == R['12']['lam']}; "
              f"tong lamport {c(von)}; tai khoan song {sorted(song)}")
        assert lam == R["12"]["lam"] and von == von_dung
    print(f"   so muc slot list cua A: truoc flush lo {{11, 12}} = {S['so_muc_A_truoc']}; sau flush co don = {S['so_muc_A_sau']}; "
          f"sau flush khong don = {S['so_muc_A_khong_don']}")
    print(f"   byte tren dia sau flush co don: luu {S['byte_sau_don'][0]}, song {S['byte_sau_don'][1]}, sau khi thu nho tep 12 con "
          f"{S['byte_sau_don'][1] - (S['tep_sau_don'][12][1] - S['sau_thu_nho_12'])}; khong don: luu {S['byte_khong_don'][0]}")
    assert (S["so_muc_A_truoc"], S["so_muc_A_sau"], S["so_muc_A_khong_don"]) == (1, 1, 3)
    assert S["byte_sau_don"] == (576, 576) and S["byte_khong_don"][0] == 1376
    assert AN.oldest_non_ancient(AN.MAX_ROOT_VI_DU) == 480_561_300
    print(f"   ancient.py: oldest_non_ancient({c(AN.MAX_ROOT_VI_DU)}) = {c(AN.oldest_non_ancient(AN.MAX_ROOT_VI_DU))}")
    tep_rpc = os.path.join(KQ, "ban_chup_rpc.json")
    if os.path.exists(tep_rpc):
        J = json.load(open(tep_rpc, encoding="utf8"))
        if J.get("khoi_day_du", ["loi"])[0] == "ok":
            bh = J["khoi_day_du"][1]["blockHeight"]
            print(f"   SO DO mang chinh (doc lai ban_chup_rpc.json, lay luc {J['gio_bat_dau']}): ban day du o slot "
                  f"{c(J['ban_chup'][1]['full'])}, chieu cao khoi {c(bh)}, chia het cho {c(H.CHU_KY_DAY_DU)}: {bh % H.CHU_KY_DAY_DU == 0}")
    else:
        print("   chua co ket-qua/ban_chup_rpc.json (chua chay ban_chup_rpc.py)")
    print("   moi phep kiem cheo deu khop.")


if __name__ == "__main__":
    main()
