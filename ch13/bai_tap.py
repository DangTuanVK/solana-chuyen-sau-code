"""Lời giải bài toán có lời giải và bốn bài tập của chương 13, kèm các phép kiểm chéo.

Loại kết quả của từng phần (ghi lại trong tệp kết quả):
  bài toán: MÔ HÌNH của sách chép ba nhánh của compute_active_feature_set (agave:runtime/src/bank.rs:6521-6553) và
            from_account (sdk:feature-gate-interface/src/state.rs:43); dữ liệu tài khoản đọc từ
            ket-qua/cong-tinh-nang.json (SỐ ĐO qua RPC, có slot và giờ) khi tệp có mặt.
  bài tập 1: tính tay trên ket-qua/cong_chua_bat.tsv (do phan_nhom_cong.py ghi).
  bài tập 2: tính tay (rotor.py).
  bài tập 3: tính tay (dau_khoi.py).
  bài tập 4: MÔ HÌNH của sách về một vòng mcache; quy tắc tín dụng theo fd:src/disco/stem/fd_stem.c:459 và quy tắc
            ghi đè theo fd:src/tango/mcache/fd_mcache.h:283-292. Không chạy mã Firedancer hay Agave.
"""
import json
import os
import struct
import sys
from fractions import Fraction as F

import dau_khoi as D
import hang_so as H
import rotor as R
from cong_tinh_nang import TEP_JSON

DAY = os.path.dirname(os.path.abspath(__file__))
TEP_TSV = os.path.join(DAY, "ket-qua", "cong_chua_bat.tsv")
SYSTEM = "11111111111111111111111111111111"
KT_FEATURE = 9            # byte dữ liệu của tài khoản cổng: thẻ Option (1) + slot (8)
PHAN_DAU_TK = 128         # byte siêu dữ liệu tính vào tiền ký gửi của mọi tài khoản (chương 3)


# ----------------------------------------------------------------------------------------------------------------
# Bài toán: mô hình ba nhánh
def from_account(tk):
    """sdk:feature-gate-interface/src/state.rs:43 - None khi sai chủ sở hữu hoặc thiếu dữ liệu."""
    if tk["owner"] != H.CHUONG_TRINH_FEATURE or len(tk["data"]) < KT_FEATURE:
        return None
    return {"activated_at": struct.unpack("<Q", tk["data"][1:9])[0] if tk["data"][0] == 1 else None}


def compute_active_feature_set(tai_khoan, inactive, slot, include_pending):
    """agave:runtime/src/bank.rs:6521 - trả về (active mới, inactive mới, pending). tai_khoan: địa chỉ -> tài khoản."""
    active, con_inactive, pending = {}, set(), set()
    for dia_chi in inactive:
        activated = None
        tk = tai_khoan.get(dia_chi)
        f = from_account(tk) if tk is not None else None
        if f is not None:
            if f["activated_at"] is None and include_pending:
                pending.add(dia_chi)
                activated = slot
            elif f["activated_at"] is not None and slot >= f["activated_at"]:
                activated = f["activated_at"]
        if activated is not None:
            active[dia_chi] = activated
        else:
            con_inactive.add(dia_chi)
    return active, con_inactive, pending


def bai_toan():
    print("== Bai toan: dia chi cong co 695.960 lamport, chu so huu System Program, du lieu rong")
    print("   MO HINH cua sach chep ba nhanh cua compute_active_feature_set (agave:runtime/src/bank.rs:6521-6553) va")
    print("   from_account (sdk:feature-gate-interface/src/state.rs:43)")
    cong = H.ID_FLH
    slot_hien_tai, epoch = 484_308_550, 1121
    if os.path.exists(TEP_JSON):
        kq = json.load(open(TEP_JSON, encoding="utf8"))
        c = next(x for x in kq["cong"] if x["dia_chi"] == cong)
        print(f"   so do: cong {c['ten']} ({cong}) tai slot {kq['slot']}, {kq['gio_utc']}: {c['trang_thai']}; {c['ghi_chu']}")
        assert c["trang_thai"] == "chua-dang-ky" and "lamports=695960" in c["ghi_chu"], "trang thai cong da doi: viet lai bai toan"
        slot_hien_tai, epoch = kq["slot"], kq["epoch"]
    dau_epoch_sau = (epoch + 1) * 432_000
    hien_trang = {"owner": SYSTEM, "data": b"", "lamports": 695_960}
    cac_truong_hop = [
        ("a. hien trang: System Program, 0 byte", hien_trang, slot_hien_tai, False),
        ("b. hien trang, tai bank dau tien cua epoch sau", hien_trang, dau_epoch_sau, True),
        ("c. da cap 9 byte nhung chua gan chu so huu", dict(hien_trang, data=bytes(9)), dau_epoch_sau, True),
        ("d. da gan chu so huu Feature nhung du lieu 0 byte", dict(hien_trang, owner=H.CHUONG_TRINH_FEATURE), dau_epoch_sau, True),
        ("e. tai khoan Feature 9 byte, byte dau 0; bank giua epoch", dict(owner=H.CHUONG_TRINH_FEATURE, data=bytes(9), lamports=695_960),
         slot_hien_tai, False),
        ("f. tai khoan Feature 9 byte, byte dau 0; bank dau tien cua epoch sau",
         dict(owner=H.CHUONG_TRINH_FEATURE, data=bytes(9), lamports=695_960), dau_epoch_sau, True),
        ("g. sau khi bat: byte dau 1 + slot; nut nap tu ban chup",
         dict(owner=H.CHUONG_TRINH_FEATURE, data=b"\x01" + struct.pack("<Q", dau_epoch_sau), lamports=695_960), dau_epoch_sau + 1000, False),
        ("h. nhu g nhung bank co slot nho hon slot kich hoat (phat lai khoi cu)",
         dict(owner=H.CHUONG_TRINH_FEATURE, data=b"\x01" + struct.pack("<Q", dau_epoch_sau), lamports=695_960), dau_epoch_sau - 1, False),
        ("i. chua co tai khoan", None, dau_epoch_sau, True),
    ]
    print("   truong hop | from_account | slot cua bank | include_pending | ket qua")
    mong_doi = ["inactive", "inactive", "inactive", "inactive", "inactive", "pending", "active", "inactive", "inactive"]
    for (ten, tk, slot, pend), md in zip(cac_truong_hop, mong_doi):
        active, inactive, pending = compute_active_feature_set({cong: tk} if tk else {}, {cong}, slot, pend)
        f = from_account(tk) if tk else "(khong co tai khoan)"
        kq_ = ("pending" if cong in pending else "active") if cong in active else "inactive"
        chi_tiet = f"bat o slot {active[cong]}" if cong in active else "khong bat"
        print(f"   {ten} | {f} | {slot} | {pend} | {kq_}: {chi_tiet}")
        assert kq_ == md, (ten, kq_, md)
    print("   loi giai: (a) from_account tra None vi chu so huu la System Program -> cong o tap inactive, giong truong hop chua co")
    print("   tai khoan (i). De bat o ranh gioi epoch ke tiep can truong hop (f): tai khoan thuoc chuong trinh Feature, du 9 byte,")
    print(f"   byte dau 0 (activated_at = None), ton tai truoc bank dau tien cua epoch {epoch + 1} (slot {H.cham(dau_epoch_sau)}); "
          "khi do include_pending dung.")
    print(f"   kiem so du: 695.960 = ({PHAN_DAU_TK} + {KT_FEATURE}) x {H.GIA_5080} = {(PHAN_DAU_TK + KT_FEATURE) * H.GIA_5080}: "
          f"{(PHAN_DAU_TK + KT_FEATURE) * H.GIA_5080 == 695_960} (gia 5.080 lamport/byte la nac cua epoch 1033-1109);")
    print(f"   voi gia hien hanh {H.GIA_2575}: ({PHAN_DAU_TK} + {KT_FEATURE}) x {H.GIA_2575} = {H.cham((PHAN_DAU_TK + KT_FEATURE) * H.GIA_2575)} lamport, "
          "nen 695.960 lamport van du mien tien ky gui cho tai khoan 9 byte.")
    assert (PHAN_DAU_TK + KT_FEATURE) * H.GIA_5080 == 695_960
    print()


# ----------------------------------------------------------------------------------------------------------------
def bai_tap_1():
    print("== Bai tap 1: cac cong chua bat thay doi hanh vi cua chuong 5 va chuong 6 (tinh tay tren cong_chua_bat.tsv)")
    if not os.path.exists(TEP_TSV):
        print("   (chua co ket-qua/cong_chua_bat.tsv: chay phan_nhom_cong.py truoc)")
        print()
        return
    dong = [d.rstrip("\n").split("\t") for d in open(TEP_TSV, encoding="utf8") if not d.startswith("#")]
    cot = dong[0]
    hang = [dict(zip(cot, d)) for d in dong[1:]]
    print("   " + [d for d in open(TEP_TSV, encoding="utf8")][0].strip()[2:])
    for ch in ("5", "6"):
        ds = [h for h in hang if h["chuong"] == ch]
        print(f"   chuong {ch}: {len(ds)} cong")
        for h in ds:
            print(f"     {h['ten']} | {h['trang_thai']} | SIMD {h['simd']} | {h['mo_ta_viet']} | hang so: {h['hang_so']}")
    co_hang = [h for h in hang if h["chuong"] in ("5", "6") and h["hang_so"] != "-"]
    print(f"   hang so cua hai chuong se doi (da doc lai trong ma): {len(co_hang)}")
    print(f"     MAX_INSTRUCTION_STACK_DEPTH: {H.DO_SAU_NGAN_XEP} -> {H.DO_SAU_NGAN_XEP_0268} ({H.nguon('MAX_INSTRUCTION_STACK_DEPTH')}, "
          f"{H.nguon('MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268')}): so tang goi cheo {H.DO_SAU_NGAN_XEP - 1} -> {H.DO_SAU_NGAN_XEP_0268 - 1}")
    print("   cac cong con lai cua hai chuong them hoac bo mot kha nang (syscall, lenh cua loader, phien ban SBPF), khong doi hang so")
    print("   nao da neu trong hai chuong; cot hang_so cua tep .tsv chi dien cho gia tri da doc lai bang hang_so.py.")
    print()


def bai_tap_2():
    print("== Bai tap 2: ty le relay loi lon nhat de ky vong so manh toi dich khong nho hon gamma (tinh tay)")
    g, G = H.GAMMA_NHO, H.GAMMA_LON
    f = 1 - F(g, G)
    print(f"   (1 - f) x Gamma >= gamma  <=>  f <= 1 - gamma/Gamma = 1 - {g}/{G} = {f}")
    print(f"   kiem: (1 - {f}) x {G} = {(1 - f) * G} = gamma; voi f = 0,51: {R.tp((1 - F(51, 100)) * G, 2)} < {g}")
    print(f"   luu y: tai f = 1/2 xac suat nhan du (gia thiet doc lap, minh hoa) chi la {R.tp(R.nhi_thuc_it_nhat(G, g, F(1, 2)))}; "
          f"tai f = 0,4 la {R.tp(R.nhi_thuc_it_nhat(G, g, F(3, 5)))}")
    assert f == F(1, 2) and (1 - f) * G == g
    print()


def bai_tap_3():
    print("== Bai tap 3: giai ma mot dau UpdateParentV1 41 byte (tinh tay; ham giai_ma_update_parent_v1 cua dau_khoi.py)")
    dau = D.update_parent_v1(D.SLOT_CHA_MOI, D.ID_CHA_MOI)
    than = dau[H.FD_PREAMBLE_SZ:]
    slot, bid = D.giai_ma_update_parent_v1(than)
    print(f"   dau vao ({len(than)} byte, phan than cua dau khoi trong dau_khoi.txt muc 4): {than.hex()}")
    print(f"   byte 0 = {than[0]} (phien ban); byte 1-8 = {than[1:9].hex(' ')} -> slot {slot} (u64 byte thap truoc); byte 9-40 = block id")
    print(f"   ket qua: slot cha moi {slot}, block id {bid.hex()}")
    assert slot == D.SLOT_CHA_MOI == int.from_bytes(than[1:9], "little") and bid == D.ID_CHA_MOI
    # Kiểm chéo: giải mã cả 54 byte cho cùng kết quả
    assert D.giai_ma_dau_khoi(dau) == ("UpdateParent", slot, bid)
    print("   kiem cheo: giai ma ca 54 byte (co phan dau 13 byte) cho cung slot va block id")
    print()


# ----------------------------------------------------------------------------------------------------------------
# Bài tập 4: mô hình một vòng mcache
def mo_phong(depth, toc_do_gui, toc_do_nhan, so_nhip, tin_cay):
    """Bên gửi phát toc_do_gui mảnh mỗi nhịp, bên nhận đọc toc_do_nhan mảnh mỗi nhịp, vòng mcache sâu depth.
    tin_cay: bên gửi chỉ phát khi còn tín dụng, cr_avail = depth - (seq_gui - seq_nhan) (fd_stem.c:459).
    không tin_cay: bên gửi luôn phát; mảnh seq - depth bị ghi đè (fd_mcache.h:283-292); bên nhận thấy khoảng trống
    số thứ tự và nhảy tới mảnh cũ nhất còn trong vòng. Trả về (đã phát, đã nhận, mất, số nhịp bên gửi bị chặn)."""
    seq_gui = seq_nhan = nhan = mat = bi_chan = 0
    for _ in range(so_nhip):
        for _ in range(toc_do_gui):
            if tin_cay and depth - (seq_gui - seq_nhan) <= 0:
                bi_chan += 1
                continue
            seq_gui += 1
        for _ in range(toc_do_nhan):
            if seq_nhan == seq_gui:
                break
            if seq_gui - seq_nhan > depth:           # bị vượt: các mảnh cũ đã bị ghi đè
                mat += seq_gui - depth - seq_nhan
                seq_nhan = seq_gui - depth
            seq_nhan += 1
            nhan += 1
    return seq_gui, nhan, mat, bi_chan


def bai_tap_4():
    print("== Bai tap 4: ben nhan cham hon ben gui (MO HINH cua sach ve mot vong mcache; khong chay ma Firedancer/Agave)")
    print("   quy tac: tin dung cr_avail = depth - (seq_gui - seq_nhan) (fd:src/disco/stem/fd_stem.c:459); ghi de manh seq - depth")
    print("   (fd:src/tango/mcache/fd_mcache.h:283-292); phat hien bi vuot qua khoang trong so thu tu (fd:src/tango/fd_tango_base.h:36-41)")
    depth, gui, nhan_, nhip = 8, 3, 2, 20
    print(f"   depth = {depth}, ben gui {gui} manh/nhip, ben nhan {nhan_} manh/nhip, {nhip} nhip (so lieu minh hoa)")
    print("   kieu noi | da phat | da nhan | mat | so lan ben gui bi chan | con trong vong")
    for ten, tc in (("RELIABLE (co kiem soat luong)", True), ("UNRELIABLE (khong kiem soat luong)", False)):
        da_phat, da_nhan, mat, chan = mo_phong(depth, gui, nhan_, nhip, tc)
        print(f"   {ten} | {da_phat} | {da_nhan} | {mat} | {chan} | {da_phat - da_nhan - mat}")
        assert da_phat == da_nhan + mat + (da_phat - da_nhan - mat)
        if tc:
            assert mat == 0 and chan > 0
        else:
            assert mat > 0 and chan == 0 and da_phat == gui * nhip
    print("   doc ket qua: link RELIABLE khong mat manh nhung ben gui bi giu lai o toc do cua ben nhan (ap luc nguoc lan nguoc dong);")
    print("   link UNRELIABLE khong lam cham ben gui, ben nhan mat cac manh bi ghi de va biet minh mat bao nhieu manh.")
    print("   Topo cua Firedancer v26.11.3 khai bao tung cap (tile doc, link) la RELIABLE hoac UNRELIABLE: xem ket-qua/topo_firedancer.txt")
    print("   (vi du net -> shred, net -> quic, quic -> verify la UNRELIABLE; verify -> dedup, pack -> execle, motor -> shred la RELIABLE).")
    print("   Agave: cac stage noi bang kenh crossbeam co dung luong (vd. bounded(1024) o agave:core/src/tvu.rs:845); khi kenh day,")
    print("   moi stage tu chon cach xu ly trong ma cua minh: loai lo moi, loai lo cu nhat, hoac cho. Bang kenh cua chuong 4")
    print("   (tab:ch4-kenh, nguon agave:core/src/tpu.rs:91) ghi tung truong hop. Khac biet: o Firedancer lua chon nay la mot")
    print("   thuoc tinh khai bao cua cap (tile doc, link) trong topo, va ben nhan cua link UNRELIABLE dem duoc so manh da mat.")
    print()


def kiem_cheo():
    print("== Kiem cheo")
    ok = []
    ok.append(("dau khoi 54 byte = 13 + 41 (SIMD-0337 = Firedancer)", H.SIMD_TRONG_KHOI == H.FD_PREAMBLE_SZ + H.FD_HEADER_SER_SZ == 54))
    ok.append(("the bien the Agave = Firedancer (0, 1, 2, 3)",
               (H.THE_BLOCK_FOOTER, H.THE_BLOCK_HEADER, H.THE_UPDATE_PARENT, H.THE_GENESIS_CERT)
               == (H.FD_KIND_FOOTER, H.FD_KIND_HEADER, H.FD_KIND_UPDATE_PARENT, H.FD_KIND_GENESIS_CERT)))
    ok.append(("nhom FEC 32 shred du lieu: Agave = Firedancer = SIMD-0337 = gamma cua sach trang",
               H.SO_SHRED_DU_LIEU == H.FD_FEC_SHRED_CNT == H.SIMD_SHRED_NHOM == H.GAMMA_NHO == 32))
    ok.append(("LtHash 1024 x 2 = 2048 byte (Firedancer; chuong 2 va 11 dung cung so cho Agave)",
               H.FD_LTHASH_LEN_ELEMS * 2 == H.FD_LTHASH_LEN_BYTES))
    ok.append(("ID cong CPI 8: Agave = Firedancer, khac tep SIMD-0268",
               any(x["pubkey"] == H.ID_CPI8 and x["name"] == "raise_cpi_nesting_limit_to_8" for x in H.BAN_DO_CONG_FD)
               and H.ID_CPI8 != H.ID_CPI8_SIMD))
    ok.append(("cong chuyen giao lanh dao nhanh: Firedancer ghi implemented 0",
               any(x["pubkey"] == H.ID_FLH and x["implemented"] == 0 for x in H.BAN_DO_CONG_FD)))
    ok.append(("ky vong Rotor 0,6 x 64 = 38,4", F(3, 5) * H.GAMMA_LON == F(192, 5)))
    bins, k, _ = R.ps_p([F(4, 10), F(3, 10), F(2, 10), F(1, 10)], 4)
    ok.append(("PS-P Gamma = 4: 2 bin nguyen + 2 bin chia", k == 2 and len(bins) == 4))
    for ten, dung in ok:
        print(f"   {'dung' if dung else 'SAI'}: {ten}")
    if not all(d for _, d in ok):
        raise SystemExit("co phep kiem cheo sai")
    print(f"   {len(ok)} phep kiem cheo deu dung")


def main():
    print("# Loi giai bai toan va bon bai tap cua chuong 13. Moi phan ghi loai ket qua: mo hinh cua sach, tinh tay, hay so do qua RPC.")
    print()
    bai_toan()
    bai_tap_1()
    bai_tap_2()
    bai_tap_3()
    bai_tap_4()
    kiem_cheo()


if __name__ == "__main__":
    sys.exit(main())
