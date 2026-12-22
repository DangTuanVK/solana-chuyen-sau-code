"""Mô phỏng ba tầng lưu trữ của AccountsDb trên kịch bản A, B, C (slot 10, 11, 12, 12'). MÔ PHỎNG CỦA SÁCH bằng Python.

Chương trình không gọi mã Agave. Mỗi hàm chép lại quy tắc của một hàm Rust, ghi ở chú thích của hàm đó:
  AccountsCache::load_latest          agave:accounts-db/src/accounts_cache.rs:349-393
  AccountsCache::add_root             accounts_cache.rs:403-412
  AccountsIndex::latest_slot          agave:accounts-db/src/accounts_index.rs:416-450
  AccountsIndex::get_with_and_then    accounts_index.rs:273-287 (max_root = slot của tổ tiên cũ nhất)
  update_slot_list (upsert)           agave:accounts-db/src/accounts_index/in_mem_accounts_index.rs:756-809
  delete                              in_mem_accounts_index.rs:384-395
  AccountsDb::do_load, load           agave:accounts-db/src/accounts_db.rs:2611-2689
  write_accounts_to_cache             accounts_db.rs:4208-4258 (và is_ancestor_zero_lamport, :4188-4201)
  flush_rooted_accounts_cache         accounts_db.rs:3227-3266
  select_pubkeys_to_store             accounts_db.rs:3272-3309
  do_flush_slot_cache                 accounts_db.rs:3311-3424
  store_accounts_for_flush            accounts_db.rs:4099-4173
  update_index_for_flush              accounts_db.rs:3740-3783
  remove_dead_accounts                accounts_db.rs:3861-3963
  alive_bytes_after_shrink            accounts_db.rs:3810-3825
  purge_slot (chỉ phần bộ đệm ghi)    accounts_db.rs:2772
Chỗ mô phỏng khác mã thật: (1) một SlotCache của Agave là DashMap, thứ tự duyệt khi flush phụ thuộc hàm băm ngẫu nhiên
của tiến trình; mô phỏng duyệt theo địa chỉ tăng dần, nên thứ tự bản ghi trong tệp (A, B, C) là quy ước của ví dụ;
(2) AccountsFileId do bộ đếm next_id cấp, mô phỏng cấp 0, 1, 2 theo thứ tự tạo tệp; (3) không có bộ đệm đọc theo dung
lượng, chỉ mục phụ, thống kê, khóa và luồng; (4) BankId do sách tự gán 1, 2, 3, 4.
Tài khoản là số liệu minh họa cố định (kich_ban.py); không có số ngẫu nhiên.
Chạy: python3 mo_phong_kho.py > ket-qua/mo_phong_kho.txt"""
import copy

import hang_so as H
import kich_ban as K

TAT_CA = "All"


class Tep:
    """AccountStorageEntry: một tệp cho một slot."""

    def __init__(self, id_, slot):
        self.id, self.slot = id_, slot
        self.ban_ghi = []            # (offset tệp, pubkey, tài khoản, kích thước lưu)
        self.so_song = 0             # num_alive_accounts
        self.byte_song = 0           # num_alive_bytes
        self.byte_luu = 0            # num_stored_bytes
        self.bia_mo = set()          # tombstone_offsets (offset logic)
        self.loi_thoi = []           # obsolete_accounts: (offset logic, data_len, slot đánh dấu)

    def ten(self):
        return f"{self.slot}.{self.id}"

    def ghi(self, pubkey, t):
        o = self.byte_luu
        kt = H.kich_thuoc_luu(len(t["data"]))
        self.ban_ghi.append((o, pubkey, t, kt))
        self.so_song += 1
        self.byte_song += kt
        self.byte_luu += kt
        return o // H.CAN

    def kich_thuoc_tai(self, offset_logic):
        return next(kt for o, _, _, kt in self.ban_ghi if o == offset_logic * H.CAN)

    def doc(self, offset_logic):
        return next(t for o, _, t, _ in self.ban_ghi if o == offset_logic * H.CAN)


class Kho:
    def __init__(self):
        self.bo_dem_ghi = {}         # BankId -> (slot, {pubkey: tài khoản})
        self.chi_muc_bo_dem = {}     # AccountsCacheIndex: pubkey -> [BankId lớn nhất đã ghi, số SlotCache đang giữ]
        self.goc_chua_flush = {}     # unflushed_roots: BankId -> slot
        self.bo_dem_doc = {}         # pubkey -> (slot, tài khoản)
        self.chi_muc = {}            # pubkey -> [(slot, (id tệp, offset logic, là 0 lamport))]
        self.tep = {}                # slot -> Tep
        self.id_ke = 0
        self.max_root = None
        self.ung_vien_thu_nho = set()
        self.chua_don = {}           # uncleaned_pubkeys: slot -> [pubkey]
        self.ban_chup_day_du = None  # latest_full_snapshot_slot
        self.tep_da_xoa = []
        self.nhat_ky = []

    # ---- bộ đệm ghi ----
    def load_latest(self, pubkey, to_tien):
        """to_tien: danh sách (slot, bank_id) tăng theo slot."""
        if pubkey not in self.chi_muc_bo_dem:
            return None
        id_lon_nhat = self.chi_muc_bo_dem[pubkey][0]
        for _slot, bank_id in reversed(to_tien):
            if bank_id > id_lon_nhat:
                continue                      # skip_while: chỉ bỏ ở đầu dãy giảm dần, tương đương vì dãy đã sắp
            hit = self._load_bank(bank_id, pubkey)
            if hit:
                return hit
        tran = min(to_tien[0][1], id_lon_nhat) if to_tien else id_lon_nhat
        for bank_id in sorted((b for b in self.goc_chua_flush if b <= tran), reverse=True):
            hit = self._load_bank(bank_id, pubkey)
            if hit:
                return hit
        return None

    def _load_bank(self, bank_id, pubkey):
        if bank_id in self.bo_dem_ghi and pubkey in self.bo_dem_ghi[bank_id][1]:
            return self.bo_dem_ghi[bank_id][1][pubkey], self.bo_dem_ghi[bank_id][0]
        return None

    def is_ancestor_zero_lamport(self, pubkey, to_tien):
        hit = self.load_latest(pubkey, to_tien)
        if hit:
            return hit[0]["lamports"] == 0
        muc = self.tra_chi_muc(pubkey, to_tien)
        return None if muc is None else muc[1][2]

    def ghi_vao_bo_dem(self, slot, bank_id, cac_lan_ghi, to_tien):
        """write_accounts_to_cache: duyệt ngược, giữ bản cuối; bỏ tài khoản 0 lamport không cần ghi. Trả về ghi chú."""
        da_thay, ghi_chu = set(), []
        for ten, t in reversed(cac_lan_ghi):
            pk = K.DIA_CHI[ten]
            if pk in da_thay:
                ghi_chu.append(f"{ten}: bo ban trung trong lo")
                continue
            da_thay.add(pk)
            if t["lamports"] == 0:
                z = self.is_ancestor_zero_lamport(pk, to_tien)
                if z is None:
                    ghi_chu.append(f"{ten}: 0 lamport, khong co o bo dem lan chi muc -> khong ghi")
                    continue
                if z:
                    ghi_chu.append(f"{ten}: 0 lamport, ban to tien gan nhat cung 0 lamport -> khong ghi")
                    continue
            self.bo_dem_ghi.setdefault(bank_id, (slot, {}))[1][pk] = t
            muc = self.chi_muc_bo_dem.setdefault(pk, [bank_id, 0])
            muc[0] = max(muc[0], bank_id)
            muc[1] += 1
            ghi_chu.append(f"{ten}: ghi vao SlotCache cua bank {bank_id} (slot {slot})")
        return list(reversed(ghi_chu))

    def add_root(self, bank_id):
        if bank_id in self.bo_dem_ghi:
            slot = self.bo_dem_ghi[bank_id][0]
            self.goc_chua_flush[bank_id] = slot
            self.max_root = slot if self.max_root is None else max(self.max_root, slot)
            return slot
        return None

    def remove_bank(self, bank_id):
        _slot, tk = self.bo_dem_ghi.pop(bank_id)
        self.goc_chua_flush.pop(bank_id, None)
        for pk in tk:
            self.chi_muc_bo_dem[pk][1] -= 1
            if self.chi_muc_bo_dem[pk][1] == 0:
                del self.chi_muc_bo_dem[pk]

    def purge_slot(self, bank_id):
        """Bank bị loại: chỉ xóa SlotCache; id lớn nhất trong chỉ mục bộ đệm có thể còn giữ giá trị cũ."""
        self.remove_bank(bank_id)

    # ---- chỉ mục ----
    @staticmethod
    def latest_slot(slot_list, to_tien_slots, max_root_inclusive):
        """Trả chỉ số trong slot_list hoặc None. to_tien_slots: tập slot của tổ tiên (None hoặc rỗng: bỏ nhánh đầu)."""
        rv, lon_nhat = None, 0
        if to_tien_slots:
            for i, (slot, _) in enumerate(reversed(slot_list)):
                if (rv is None or slot > lon_nhat) and slot in to_tien_slots:
                    rv, lon_nhat = i, slot
        if rv is not None:
            return len(slot_list) - 1 - rv
        tran = max_root_inclusive if max_root_inclusive is not None else (1 << 64) - 1
        ung_vien = [(slot, i) for i, (slot, _) in enumerate(slot_list) if slot <= tran]
        return max(ung_vien)[1] if ung_vien else None

    def tra_chi_muc(self, pubkey, to_tien):
        sl = self.chi_muc.get(pubkey)
        if not sl:
            return None
        i = self.latest_slot(sl, {s for s, _ in to_tien}, to_tien[0][0] if to_tien else None)
        return None if i is None else sl[i]

    def upsert(self, slot, pubkey, info, thu_hoi, co_don):
        """update_slot_list với old_slot = slot."""
        sl = self.chi_muc.setdefault(pubkey, [])
        moi, thay = [], False
        for cur_slot, cur_info in sl:
            if cur_slot == slot:
                if co_don:
                    thu_hoi.append((cur_slot, cur_info))
                moi.append((slot, info))
                thay = True
            elif co_don and cur_slot < slot:
                thu_hoi.append((cur_slot, cur_info))
            else:
                assert cur_slot != slot
                moi.append((cur_slot, cur_info))
        if not thay:
            moi.append((slot, info))
        self.chi_muc[pubkey] = moi

    def delete(self, pubkey, thu_hoi):
        thu_hoi.extend(self.chi_muc.pop(pubkey, []))

    # ---- đọc ----
    def do_load(self, pubkey, to_tien, dua_vao_bo_dem_doc=True):
        """Trả (tài khoản, slot, tầng) hoặc None."""
        hit = self.load_latest(pubkey, to_tien)
        if hit:
            return hit[0], hit[1], "bo dem ghi"
        if pubkey in self.bo_dem_doc:
            slot, t = self.bo_dem_doc[pubkey]
            if not to_tien or slot <= to_tien[0][0] or slot in {s for s, _ in to_tien}:      # Ancestors::is_ancestor
                return t, slot, "bo dem doc"
        muc = self.tra_chi_muc(pubkey, to_tien)
        if muc is None:
            return None
        slot, (id_tep, offset, _zero) = muc
        tep = self.tep[slot]
        assert tep.id == id_tep
        t = tep.doc(offset)
        if dua_vao_bo_dem_doc and t["lamports"] != 0:
            sl = self.chi_muc[pubkey]
            if sl[self.latest_slot(sl, None, None)][0] == slot:          # store_in_read_cache_if_newest
                self.bo_dem_doc[pubkey] = (slot, t)
        return t, slot, f"chi muc + tep {tep.ten()}"

    def load(self, pubkey, to_tien, dua_vao_bo_dem_doc=True):
        kq = self.do_load(pubkey, to_tien, dua_vao_bo_dem_doc)
        if kq is None:
            return None, None, "khong tim thay o ca ba tang"
        if kq[0]["lamports"] == 0:
            return None, kq[1], kq[2] + " (ban 0 lamport, load tra None)"
        return kq

    # ---- flush ----
    def select_pubkeys_to_store(self, goc, max_clean_root):
        """goc: dict slot -> bank_id. Trả dict slot -> tập pubkey hoặc TAT_CA."""
        chon, da_ghi = {}, set()
        for slot in sorted(goc, reverse=True):
            if max_clean_root is not None and slot > max_clean_root:
                chon[slot] = TAT_CA
                continue
            khoa = set()
            for pk in sorted(self.bo_dem_ghi[goc[slot]][1]):
                if pk not in da_ghi:
                    da_ghi.add(pk)
                    khoa.add(pk)
            chon[slot] = khoa
        return chon

    def flush(self, requested_flush_root, co_don=True, max_clean_root="mac dinh"):
        """flush_rooted_accounts_cache. max_clean_root mặc định = requested_flush_root (không có lượt quét nào)."""
        goc = {slot: b for b, slot in self.goc_chua_flush.items() if requested_flush_root is None or slot <= requested_flush_root}
        if co_don:
            mcr = requested_flush_root if max_clean_root == "mac dinh" else max_clean_root
            chon = self.select_pubkeys_to_store(goc, mcr)
        else:
            chon = {slot: TAT_CA for slot in goc}
        self.nhat_ky.append("chon ghi: " + "; ".join(
            f"slot {s}: " + ("tat ca" if chon[s] == TAT_CA else "{" + ", ".join(sorted(K.TEN[p] for p in chon[s])) + "}")
            for s in sorted(chon, reverse=True)))
        for slot in sorted(goc):
            self.do_flush_slot_cache(goc[slot], chon[slot])

    def do_flush_slot_cache(self, bank_id, chon):
        slot, tk = self.bo_dem_ghi[bank_id]
        co_don = chon != TAT_CA
        ghi = []
        for pk in sorted(tk):
            t = tk[pk]
            nen_ghi = True if chon == TAT_CA else pk in chon
            if nen_ghi and t["lamports"] == 0 and pk not in self.chi_muc:
                self.nhat_ky.append(f"slot {slot}: {K.TEN[pk]} 0 lamport, khong co trong chi muc -> bo qua")
                nen_ghi = False
            if nen_ghi:
                ghi.append((pk, t))
            else:
                self.nhat_ky.append(f"slot {slot}: khong ghi {K.TEN[pk]} ({H.kich_thuoc_luu(len(t['data']))} byte)")
        if ghi:
            self.store_accounts_for_flush(slot, ghi, co_don)
        self.remove_bank(bank_id)
        if not co_don:
            self.chua_don.setdefault(slot, []).extend(pk for pk, _ in ghi)

    def store_accounts_for_flush(self, slot, ghi, co_don):
        tep = Tep(self.id_ke, slot)
        self.id_ke += 1
        infos = [(tep.id, tep.ghi(pk, t), t["lamports"] == 0) for pk, t in ghi]
        self.tep[slot] = tep                                   # tệp có mặt trước khi chỉ mục trỏ tới
        self.nhat_ky.append(f"slot {slot}: tao tep {tep.ten()} voi " + ", ".join(
            f"{K.TEN[pk]}@{info[1] * H.CAN}" for (pk, _), info in zip(ghi, infos)) + f" ({tep.byte_luu} byte)")
        thu_hoi = []
        for (pk, _t), info in zip(ghi, infos):                 # update_index_for_flush
            if info[2] and co_don:
                self.delete(pk, thu_hoi)
                thu_hoi.append((slot, info))
                self.nhat_ky.append(f"slot {slot}: {K.TEN[pk]} 0 lamport -> xoa khoi chi muc, ban ghi vua viet la bia mo")
                continue
            self.upsert(slot, pk, info, thu_hoi, co_don)
        for pk, _t in ghi:                                     # mỗi tài khoản vừa ghi thay mục của nó trong bộ đệm đọc
            self.bo_dem_doc.pop(pk, None)
        if thu_hoi:
            chet = self.remove_dead_accounts(thu_hoi, slot)
            for s in {s for s, _ in thu_hoi}:                  # queue_shrink_candidates
                if s in self.tep and self.alive_bytes_after_shrink(self.tep[s]) < self.tep[s].byte_luu:
                    self.ung_vien_thu_nho.add(s)
            for s in chet:                                     # process_dead_slots
                self.tep_da_xoa.append(self.tep.pop(s).ten())
                self.ung_vien_thu_nho.discard(s)
                self.nhat_ky.append(f"slot {slot}: tep cua slot {s} khong con ban ghi song -> xoa tep")

    def remove_dead_accounts(self, thu_hoi, slot_danh_dau):
        theo_slot = {}
        for s, info in thu_hoi:
            theo_slot.setdefault(s, set()).add(info[1])
        chet = set()
        for s, offsets in sorted(theo_slot.items()):
            tep = self.tep.get(s)
            if tep is None:
                continue
            if s == slot_danh_dau:                             # is_tombstone_reclaim
                tep.bia_mo |= offsets
                con = tep.so_song
            elif len(offsets) == tep.so_song:
                tep.byte_song, tep.so_song = 0, 0
                con = 0
                self.nhat_ky.append(f"slot {slot_danh_dau}: thu hoi {len(offsets)} ban ghi con lai cua tep {tep.ten()}")
            else:
                for o in sorted(offsets):
                    kt = tep.kich_thuoc_tai(o)
                    tep.byte_song -= kt
                    tep.so_song -= 1
                    tep.loi_thoi.append((o, len(tep.doc(o)["data"]), slot_danh_dau))
                    self.nhat_ky.append(f"slot {slot_danh_dau}: ban ghi offset {o * H.CAN} cua tep {tep.ten()} "
                                        f"thanh loi thoi tu slot {slot_danh_dau} ({kt} byte)")
                con = tep.so_song
            if con == 0 or (con == len(tep.bia_mo) and self.can_purge_zero_lamport_accounts(s)):
                chet.add(s)
        return chet

    def can_purge_zero_lamport_accounts(self, slot):
        return self.ban_chup_day_du is None or slot <= self.ban_chup_day_du

    def alive_bytes_after_shrink(self, tep):
        if self.can_purge_zero_lamport_accounts(tep.slot):
            return tep.byte_song - len(tep.bia_mo) * H.kich_thuoc_luu(0)
        return tep.byte_song

    # ---- in ----
    def in_trang_thai(self, tieu_de):
        print(f"-- {tieu_de}")
        print("   bo dem ghi: " + ("; ".join(
            f"bank {b} (slot {s}{', goc' if b in self.goc_chua_flush else ''}): {{" + ", ".join(
                f"{K.TEN[pk]}: {K.mo_ta(t)}" for pk, t in sorted(tk.items())) + "}"
            for b, (s, tk) in sorted(self.bo_dem_ghi.items())) or "rong"))
        print("   bo dem doc: " + (", ".join(f"{K.TEN[pk]}@slot {s}" for pk, (s, _) in sorted(self.bo_dem_doc.items())) or "rong"))
        for ten in "ABC":
            sl = self.chi_muc.get(K.DIA_CHI[ten])
            print(f"   slot list {ten}: " + ("[" + ", ".join(
                f"({s}, tep {i}, offset logic {o}{', 0 lamport' if z else ''})" for s, (i, o, z) in sl) + "]" if sl
                else "khong co muc chi muc"))
        for s, tep in sorted(self.tep.items()):
            print(f"   tep {tep.ten()}: luu {tep.byte_luu} byte, song {tep.so_song} ban ghi / {tep.byte_song} byte"
                  + (f", bia mo o offset {sorted(o * H.CAN for o in tep.bia_mo)}" if tep.bia_mo else "")
                  + (f", loi thoi {[(o * H.CAN, n, sl) for o, n, sl in tep.loi_thoi]} (offset, data_len, slot)" if tep.loi_thoi else ""))
        if not self.tep:
            print("   tep: chua co")
        if self.tep_da_xoa:
            print("   tep da xoa:", ", ".join(self.tep_da_xoa))
        print(f"   ung vien thu nho: {sorted(self.ung_vien_thu_nho) or 'khong'}; uncleaned_pubkeys: "
              + (str({s: sorted(K.TEN[p] for p in v) for s, v in sorted(self.chua_don.items())}) if self.chua_don else "rong"))

    def xa_nhat_ky(self):
        for d in self.nhat_ky:
            print("   *", d)
        self.nhat_ky = []


TO_TIEN = {"10": [(10, 1)], "11": [(10, 1), (11, 2)], "12": [(10, 1), (11, 2), (12, 3)], "12'": [(10, 1), (11, 2), (12, 4)],
           "13": [(12, 3), (13, 5)]}


def tra(kho, nhanh, in_ra=True, dua_vao_bo_dem_doc=True):
    kq = {}
    for ten in "ABC":
        t, slot, tang = kho.load(K.DIA_CHI[ten], TO_TIEN[nhanh], dua_vao_bo_dem_doc)
        kq[ten] = (t, slot, tang)
        if in_ra:
            print(f"   {ten} nhin tu nhanh {nhanh}: {K.mo_ta(t)}" + (f" (slot {slot})" if slot is not None else "") + f" <- {tang}")
    return kq


def dung_den_truoc_flush():
    """Chạy kịch bản tới lúc 11 và 12 đã thành gốc, 12' đã bị loại, chưa flush lô {11, 12}. Trả về kho."""
    kho = Kho()
    kho.ghi_vao_bo_dem(10, 1, K.BANK[0][4], TO_TIEN["10"])
    kho.add_root(1)
    kho.flush(10)
    kho.nhat_ky = []
    for ten, slot, bank_id, _cha, ghi in K.BANK[1:]:
        kho.ghi_vao_bo_dem(slot, bank_id, ghi, TO_TIEN[ten])
    for bank_id in (1, 2, 3):
        kho.add_root(bank_id)
    kho.purge_slot(4)
    return kho


def chay():
    """Chạy cả kịch bản mà không in; trả dict số liệu cho bai_tap.py."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return _chay()


def _chay():
    S = {}
    print("\n## 1. Slot 10: ghi A, B, C, thanh goc va flush rieng")
    kho = Kho()
    for d in kho.ghi_vao_bo_dem(10, 1, K.BANK[0][4], TO_TIEN["10"]):
        print("   *", d)
    kho.in_trang_thai("sau khi ghi (chua la goc): chi muc va tep chua co gi")
    print(f"   add_root(bank 1) -> slot {kho.add_root(1)}; max_root = {kho.max_root}; chua ghi dia, chua dung chi muc")
    kho.flush(10)
    kho.xa_nhat_ky()
    kho.in_trang_thai("sau flush co don toi goc 10")
    S["tep_10"] = (kho.tep[10].byte_luu, [(o, kt) for o, _, _, kt in kho.tep[10].ban_ghi])
    S["so_muc_A_sau_flush_10"] = len(kho.chi_muc[K.DIA_CHI["A"]])

    print("\n## 2. Slot 11, 12 va 12' ghi vao bo dem ghi (chua slot nao thanh goc)")
    for ten, slot, bank_id, cha, ghi in K.BANK[1:]:
        print(f"   bank {bank_id} = slot {ten} (con cua {cha}), to tien {TO_TIEN[ten]}:")
        for d in kho.ghi_vao_bo_dem(slot, bank_id, ghi, TO_TIEN[ten]):
            print("      *", d)
    kho.in_trang_thai("sau khi ghi ba bank")
    print("   AccountsCacheIndex (dia chi -> BankId lon nhat, so SlotCache):",
          {K.TEN[pk]: tuple(v) for pk, v in sorted(kho.chi_muc_bo_dem.items())})

    print("\n## 3. Tra theo to tien truoc khi 11, 12 thanh goc")
    S["tra_12"] = tra(kho, "12")
    S["tra_12p"] = tra(kho, "12'")
    S["tra_11"] = tra(kho, "11")
    print("   (C nhin tu nhanh 12' va 11 duoc doc tu tep 10.0 va vao bo dem doc; nhanh 12 thay ban 0 lamport trong bo dem ghi)")
    kho.in_trang_thai("sau cac lan tra")
    for nhanh in ("12", "12'", "11"):
        for ten in "ABC":
            mong = K.TRANG_THAI[nhanh].get(ten)
            assert S["tra_" + {"12": "12", "12'": "12p", "11": "11"}[nhanh]][ten][0] == mong, (nhanh, ten)
    print("   doi chieu voi trang thai mong doi cua kich_ban.py: khop ca 9 lan tra")

    print("\n## 4. Slot 11 va 12 thanh goc, bank cua 12' bi loai")
    for bank_id in (1, 2, 3):
        print(f"   add_root(bank {bank_id}) -> {kho.add_root(bank_id)}" + ("  (bank 1 khong con SlotCache: khong theo doi)" if bank_id == 1 else ""))
    kho.purge_slot(4)
    print("   purge_slot(bank 4): xoa SlotCache cua 12'; BankId lon nhat cua B trong AccountsCacheIndex van la",
          kho.chi_muc_bo_dem[K.DIA_CHI["B"]][0], "(gia tri cu, load_latest chiu duoc)")
    kho.in_trang_thai("sau khi co goc moi, truoc flush: chi muc van chi co slot 10")
    print("   bank moi 13 (bank 5, con cua 12), to tien", TO_TIEN["13"])
    S["tra_13_truoc"] = tra(kho, "13")
    print("   (B khong nam trong SlotCache cua to tien 12; tim thay o goc chua flush bank 2, vi bank 2 <= to tien cu nhat bank 3)")
    S["so_muc_A_truoc"] = len(kho.chi_muc[K.DIA_CHI["A"]])
    kho_khong_don = copy.deepcopy(kho)
    kho_co_ban_chup = copy.deepcopy(kho)

    print("\n## 5. Flush co don lo {11, 12} (requested_flush_root = 12, khong co luot quet: max_clean_root = 12)")
    kho.flush(12)
    kho.xa_nhat_ky()
    kho.in_trang_thai("sau flush co don")
    S["tra_13_sau"] = tra(kho, "13")
    S["so_muc_A_sau"] = len(kho.chi_muc[K.DIA_CHI["A"]])
    S["tep_sau_don"] = {s: (t.byte_luu, t.byte_song, t.so_song, sorted(t.bia_mo)) for s, t in kho.tep.items()}
    S["tep_da_xoa"] = list(kho.tep_da_xoa)
    S["co_C_sau_don"] = K.DIA_CHI["C"] in kho.chi_muc
    tong_luu = sum(t.byte_luu for t in kho.tep.values())
    tong_song = sum(t.byte_song for t in kho.tep.values())
    S["byte_sau_don"] = (tong_luu, tong_song)
    print(f"   tong byte luu = {tong_luu}, byte song = {tong_song} (ke ca bia mo 136 byte); "
          f"alive_bytes_after_shrink cua tep 12 = {kho.alive_bytes_after_shrink(kho.tep[12])} khi chua co ban chup day du")
    S["sau_thu_nho_12"] = kho.alive_bytes_after_shrink(kho.tep[12])
    for ten in "ABC":
        assert S["tra_13_sau"][ten][0] == K.TRANG_THAI["12"].get(ten)

    print("\n## 6. Bien the: nut da co ban chup day du o slot 10 (latest_full_snapshot_slot = 10)")
    kho_co_ban_chup.ban_chup_day_du = 10
    kho_co_ban_chup.flush(12)
    kho_co_ban_chup.nhat_ky = []
    t12 = kho_co_ban_chup.tep[12]
    print(f"   tep 12: song {t12.byte_song} byte, alive_bytes_after_shrink = {kho_co_ban_chup.alive_bytes_after_shrink(t12)} "
          f"(bia mo o slot 12 > 10 chua duoc xoa, vi ban chup tang dan dung goc 10 phai mang bia mo nay)")
    print(f"   ung vien thu nho: {sorted(kho_co_ban_chup.ung_vien_thu_nho) or 'khong'} (bien the khong co ban chup: "
          f"{sorted(kho.ung_vien_thu_nho)})")
    S["ung_vien_co_ban_chup"] = sorted(kho_co_ban_chup.ung_vien_thu_nho)
    S["ung_vien_khong_ban_chup"] = sorted(kho.ung_vien_thu_nho)

    print("\n## 7. Bien the: flush KHONG don cung lo {11, 12} (moi goc ghi tat ca, IgnoreReclaims)")
    kho_khong_don.flush(12, co_don=False)
    kho_khong_don.xa_nhat_ky()
    kho_khong_don.in_trang_thai("sau flush khong don")
    S["tra_13_khong_don"] = tra(kho_khong_don, "13", dua_vao_bo_dem_doc=False)
    S["so_muc_A_khong_don"] = len(kho_khong_don.chi_muc[K.DIA_CHI["A"]])
    S["byte_khong_don"] = (sum(t.byte_luu for t in kho_khong_don.tep.values()), sum(t.byte_song for t in kho_khong_don.tep.values()))
    for ten in "ABC":
        assert S["tra_13_khong_don"][ten][0] == K.TRANG_THAI["12"].get(ten)
    print(f"   tong byte luu = {S['byte_khong_don'][0]} (co don: {tong_luu}); so muc slot list cua A = {S['so_muc_A_khong_don']} "
          f"(co don: {S['so_muc_A_sau']}); phan con lai do clean_accounts xu ly sau")
    print("   ca hai bien the cho cung ket qua doc tu bank 13: True")

    print("\n## 8. latest_slot tren slot list dung tay (bai tap 2)")
    sl = [(10, "x"), (12, "y")]
    for to_tien, max_root in (({11, 10}, 10), ({12, 10}, 10), (set(), 10), (set(), 12), ({11}, 10), ({13, 12}, 12)):
        i = Kho.latest_slot(sl, to_tien, max_root)
        print(f"   slot list {sl}, to tien {sorted(to_tien, reverse=True) or '{}'}, max_root {max_root} -> "
              + (f"muc {sl[i]}" if i is not None else "None"))
        S[("bt2", tuple(sorted(to_tien)), max_root)] = None if i is None else sl[i]
    print("   voi slot list [(10, x), (12, y)]: to tien {11, 10} chon (10, x) vi 12 khong thuoc to tien; to tien {12, 10} chon (12, y)")
    S["kho"], S["kho_khong_don"], S["kho_co_ban_chup"] = kho, kho_khong_don, kho_co_ban_chup
    return S


if __name__ == "__main__":
    print("# Mo phong ba tang luu tru cua AccountsDb: MO PHONG CUA SACH bang Python, khong goi ma Agave.")
    print("# tai khoan A, B, C la so lieu minh hoa co dinh (kich_ban.py); BankId 1..5 do sach tu gan.")
    print("# quy tac: agave:accounts-db/src/accounts_cache.rs:349-393, :403-412; agave:accounts-db/src/accounts_index.rs:273-287,")
    print("#          :416-450; agave:accounts-db/src/accounts_index/in_mem_accounts_index.rs:384-395, :756-809;")
    print("#          agave:accounts-db/src/accounts_db.rs:2611-2689, :3227-3424, :3740-3783, :3810-3825, :3861-3963, :4099-4173,")
    print("#          :4188-4258")
    print("# thu tu ban ghi trong tep (A, B, C) la quy uoc cua mo phong: Agave duyet DashMap theo thu tu bam cua tien trinh.")
    _chay()
