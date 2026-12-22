"""Năm nút Votor A-E với hàng đợi sự kiện có độ trễ: MÔ PHỎNG CỦA SÁCH, viết theo Thuật toán 1-2 của sách trắng
Alpenglow v1.1 như Agave v4.5.0 cài đặt. Không chạy mã Agave, không ký BLS, không có mạng thật; thời gian là thời gian
mô phỏng (ms), tất định (không dùng số ngẫu nhiên: mọi độ trễ là hằng số ghi ở đầu mỗi vết).

Chỗ chép trong mã:
  VoteHistory                       agave:votor/src/vote_history.rs:49-309
  xu_ly_su_kien (handle_event)      agave:votor/src/event_handler.rs:277-589 (should_ignore: event.rs:81-115)
  try_notar / try_final / try_skip_window / check_pending_blocks   event_handler.rs:768, 856, 887, 823
  check_rootable... / set_root      event_handler.rs:954-1017; root_utils.rs:37-89
  bộ hẹn giờ                        agave:votor/src/timer_manager/timers.rs:19-160 (hệ số 1,05^w, trần 3.600 s)
  dịch vụ pool                      agave:votor/src/consensus_pool_service.rs:269-544 (standstill, ProduceWindow,
                                    pending safe-to-notar)
  hàng đợi phát lại khi đứng yên    agave:votor/src/voting_service.rs:187-404
  Pool, bộ lọc phiếu mâu thuẫn      pool.py; parent-ready: parent_ready.py

Điều mô phỏng đơn giản hóa (ghi lại ở đầu tệp kết quả): thời gian xử lý bằng 0; mỗi thông điệp tới pool là một lần
lặp của vòng dịch vụ pool (mã thật gom tới 128 thông điệp mỗi lần); vòng pool phát hiện đứng yên đúng 10.000 ms sau lần
chốt cuối (mã thật kiểm ở mỗi lần lặp, chậm nhất 1 s sau đó); khối do lãnh đạo "gửi" là lịch cho trước; sửa chữa khối
là một độ trễ cố định; không mô phỏng add_missing_parent_ready, đổi danh tính, chuyển nhánh của ReplayStage.

Cách dùng: python3 votor_nut.py lanh-dao-hong | hai-khoi | chia-doi | d-cham | binh-thuong | bai-toan-2"""
import heapq
import sys

from hang_so import (CO_PHAN, DELTA_BLOCK_MS, DELTA_STANDSTILL_MS, DELTA_TIMEOUT_MS, HE_SO_GIAN, LO_PHAT_LAI, NUT,
                     SO_SLOT_MOI_CUA_SO, TRAN_TIMEOUT_S, han_lanh_dao_ms, HOAN_TAT_PHAT_KHOI_MS, CHU_KY_PHAT_LAI_S)
from pool import F, N, NF, S, SF, BoLocMauThuan, ConsensusPool, viet_cc, viet_phieu

P = (7, "p")


class VoteHistory:
    def __init__(self, root):
        self.voted = set()
        self.voted_notar = {}
        self.voted_notar_fallback = {}
        self.voted_skip_fallback = set()
        self.skipped = set()
        self.its_over = set()
        self.votes_cast = {}
        self.notarized_blocks = set()
        self.parent_ready_slots = {}
        self.root = root

    def da_bo(self, slot):                                                   # voted, dòng 101-104
        assert slot >= self.root
        return slot in self.voted

    def bad_window(self, slot):                                              # dòng 182-187
        return slot in self.skipped or slot in self.voted_notar_fallback or slot in self.voted_skip_fallback

    def is_parent_ready(self, slot, parent):                                 # dòng 193-197
        return parent in self.parent_ready_slots.get(slot, ())

    def add_vote(self, vote):                                                # dòng 205-253; assert = bất biến của mã
        loai, slot = vote[0], vote[1]
        assert slot >= self.root
        if loai == "Notarize":
            assert slot not in self.voted
            self.voted.add(slot)
            assert slot not in self.voted_notar
            self.voted_notar[slot] = vote[2]
        elif loai == "Finalize":
            assert slot not in self.skipped
            self.its_over.add(slot)
        elif loai == "Skip":
            self.voted.add(slot)
            self.skipped.add(slot)
        elif loai == "NotarizeFallback":
            assert slot in self.voted and slot not in self.its_over
            self.skipped.add(slot)
            self.voted_notar_fallback.setdefault(slot, set()).add(vote[2])
        elif loai == "SkipFallback":
            assert slot in self.voted and slot not in self.its_over
            self.skipped.add(slot)
            self.voted_skip_fallback.add(slot)
        self.votes_cast.setdefault(slot, []).append(vote)

    def add_parent_ready(self, slot, parent):                                # dòng 266-280
        if slot < self.root:
            return
        self.parent_ready_slots.setdefault(slot, set()).add(parent)

    def votes_cast_since(self, slot):                                        # dòng 168-176
        return [v for s in sorted(self.votes_cast) if s > slot for v in self.votes_cast[s]]

    def set_root(self, root):                                                # dòng 298-309
        self.root = root
        for tap in (self.voted, self.voted_skip_fallback, self.skipped, self.its_over):
            tap.intersection_update({s for s in tap if s >= root})
        for tu_dien in (self.voted_notar, self.voted_notar_fallback, self.votes_cast, self.parent_ready_slots):
            for s in [s for s in tu_dien if s < root]:
                del tu_dien[s]
        self.notarized_blocks = {b for b in self.notarized_blocks if b[0] >= root}


def dau_cua_so(slot):
    return slot // SO_SLOT_MOI_CUA_SO * SO_SLOT_MOI_CUA_SO


class Nut:
    def __init__(self, ten, mp):
        self.ten, self.mp = ten, mp
        self.vh = VoteHistory(P[0])
        self.pool = ConsensusPool(P, (8, P))
        self.pending_blocks = {}
        self.received_shred = set()
        self.finalized_blocks = set()
        self.standstill_slot = None
        self.root = P[0]
        self.loc = {}
        self.hen_gio = {}                       # slot đầu cửa sổ -> (thời điểm đặt, delta_timeout đã nhân hệ số)
        self.ngan_hang = {P: None}              # khối đã phát lại xong (Bank đóng băng) -> khối cha
        self.blockstore = {P: None}             # khối đã có đủ trong blockstore -> khối cha
        self.moc_chot = 0.0                     # standstill_timer của vòng pool
        self.parent_ready_cao_nhat = P[0]       # highest_parent_ready của main_loop (consensus_pool_service.rs:278)
        self.dang_cho_sua = set()
        self.hang_doi = {}                      # StandstillRefreshQueue: slot -> danh sách thông điệp
        self.con_tro = 0
        self.dem_trung = 0

    # ------------------------------------------------------------------ vòng sự kiện (EventHandler) ----------------
    def bo_phieu(self, vote, ly_do):
        self.vh.add_vote(vote)                                               # voting_utils.rs:293
        mp = self.mp
        mp.ghi(self.ten, f"bo {viet_phieu(vote, mp.ten_khoi)}", ly_do)
        mp.phieu_da_bo.append((mp.t, self.ten, vote))
        mp.dat(mp.t, "pool_phieu", self.ten, self.ten, vote, True)           # kênh own_votes
        mp.phat(self.ten, "pool_phieu", self.ten, vote, False)               # BLSOp::PushVote -> mọi peer

    def try_notar(self, khoi, cha, ly_do):                                   # event_handler.rs:768-819
        slot = khoi[0]
        if self.vh.da_bo(slot):
            return False
        if slot % SO_SLOT_MOI_CUA_SO == 0 or slot == 1:
            if not self.vh.is_parent_ready(slot, cha):
                return False
        else:
            if cha[0] + 1 != slot:
                return False
            if self.vh.voted_notar.get(cha[0]) != cha[1]:
                return False
        self.bo_phieu(N(khoi), ly_do)
        self.mp.ghi(self.ten, f"commitment processed = slot {slot}", "", an=True)
        self.pending_blocks.pop(slot, None)
        self.try_final(khoi, "try_notar -> try_final")
        return True

    def check_pending_blocks(self, ly_do):                                   # dòng 823-846
        for khoi, cha in [x for s in sorted(self.pending_blocks) for x in self.pending_blocks[s]]:
            self.try_notar(khoi, cha, ly_do)

    def try_final(self, khoi, ly_do):                                        # dòng 856-885
        slot = khoi[0]
        if khoi not in self.vh.notarized_blocks or slot in self.vh.its_over or self.vh.bad_window(slot):
            return False
        if self.vh.voted_notar.get(slot) != khoi[1]:
            return False
        self.bo_phieu(F(slot), ly_do)
        return True

    def try_skip_window(self, slot, ly_do):                                  # dòng 887-915
        dau = max(dau_cua_so(slot), self.vh.root, self.root)
        for s in range(dau, dau_cua_so(slot) + SO_SLOT_MOI_CUA_SO):
            if self.vh.da_bo(s):
                continue
            self.bo_phieu(S(s), ly_do)
            self.pending_blocks.pop(s, None)

    def check_rootable(self):                                                # dòng 954-1017
        ung_vien = [b for b in self.finalized_blocks
                    if b[0] > self.root and self.vh.da_bo(b[0]) and b in self.ngan_hang]
        if not ung_vien:
            return
        goc = max(ung_vien)
        self.vh.set_root(goc[0])                                             # root_utils.rs:50-56
        self.root = goc[0]
        self.pending_blocks = {s: v for s, v in self.pending_blocks.items() if s >= goc[0]}
        self.finalized_blocks = {b for b in self.finalized_blocks if b[0] >= goc[0]}
        self.received_shred = {s for s in self.received_shred if s >= goc[0]}
        self.pool.tracker.set_root(goc[0])                                   # maybe_prune, consensus_pool.rs:536
        self.mp.ghi(self.ten, f"dat goc = {self.mp.ten_khoi.get(goc, goc)} (slot {goc[0]}); ReplayStage ap goc: "
                              f"confirmed = finalized = slot {goc[0]}", "check_rootable -> set_root")
        self.mp.goc[self.ten] = goc

    def xu_ly_su_kien(self, sk):                                             # handle_event
        loai = sk[0]
        mp = self.mp
        slot = sk[1][0] if isinstance(sk[1], tuple) else sk[1]
        if loai == "Standstill":
            if slot < self.root:
                return
        elif slot <= self.root:                                              # should_ignore, event.rs:81-115
            return
        if loai == "Block":
            khoi, cha = sk[1], sk[2]
            self.ngan_hang[khoi] = cha
            self.blockstore[khoi] = cha
            if self.try_notar(khoi, cha, f"Block({mp.ten_khoi.get(khoi, khoi)})"):
                self.check_pending_blocks("check_pending_blocks")
            elif not self.vh.da_bo(khoi[0]):
                self.pending_blocks.setdefault(khoi[0], []).append((khoi, cha))
                mp.ghi(self.ten, f"Block({mp.ten_khoi.get(khoi, khoi)}) chua bo phieu duoc -> pending_blocks[{khoi[0]}]", "")
            self.check_rootable()
        elif loai == "BlockNotarized":
            self.vh.notarized_blocks.add(sk[1])
            self.try_final(sk[1], f"BlockNotarized({mp.ten_khoi.get(sk[1], sk[1])})")
            mp.yeu_cau_sua(self, sk[1])
        elif loai == "BlockNotarFallback":
            mp.yeu_cau_sua(self, sk[1])
        elif loai == "FirstShred":
            self.received_shred.add(slot)
        elif loai == "ParentReady":
            cha = sk[2]
            self.vh.add_parent_ready(slot, cha)
            self.check_pending_blocks(f"ParentReady{{{slot}, {mp.ten_khoi.get(cha, cha)}}}")
            self.dat_hen_gio(slot, cha)
        elif loai == "TimeoutCrashedLeader":
            if self.vh.da_bo(slot) or slot in self.received_shred:
                if slot in self.received_shred and not self.vh.da_bo(slot):
                    mp.ghi(self.ten, f"TimeoutCrashedLeader({slot}) bi chan: da nhan shred dau cua slot {slot}", "")
                return
            self.try_skip_window(slot, f"TimeoutCrashedLeader({slot})")
        elif loai == "Timeout":
            if self.vh.da_bo(slot):
                return
            self.try_skip_window(slot, f"Timeout({slot})")
        elif loai == "SafeToNotar":
            khoi = sk[1]
            ly_do = f"SafeToNotar({mp.ten_khoi.get(khoi, khoi)})"
            self.try_skip_window(slot, ly_do + " -> try_skip_window")
            if slot in self.vh.its_over or khoi[1] in self.vh.voted_notar_fallback.get(slot, ()):
                return
            self.bo_phieu(NF(khoi), ly_do)
        elif loai == "SafeToSkip":
            self.try_skip_window(slot, f"SafeToSkip({slot}) -> try_skip_window")
            if slot in self.vh.its_over or slot in self.vh.voted_skip_fallback:
                return
            self.bo_phieu(SF(slot), f"SafeToSkip({slot})")
        elif loai == "ProduceWindow":
            mp.ghi(self.ten, f"ProduceWindow{{{slot}-{slot + SO_SLOT_MOI_CUA_SO - 1}, cha = "
                             f"{mp.ten_khoi.get(sk[2], sk[2])}}} -> kenh leader_window_info", "lanh dao cua cua so")
            mp.cua_so_san_xuat.append((mp.t, self.ten, slot, sk[2]))
        elif loai == "Finalized":
            khoi = sk[1]
            self.finalized_blocks.add(khoi)
            mp.yeu_cau_sua(self, khoi)
            self.check_rootable()
            if self.standstill_slot is not None and slot > self.standstill_slot:
                mp.ghi(self.ten, f"het dung yen (khoi chot o slot {slot} > {self.standstill_slot})", "")
                self.standstill_slot = None
        elif loai == "Standstill":
            if self.standstill_slot is None:
                self.standstill_slot = slot
            phieu = self.vh.votes_cast_since(slot)                           # refresh_votes, dòng 918-940
            for v in phieu:
                self.xep_hang(("phieu", v))
            mp.ghi(self.ten, f"Standstill({slot}): standstill_slot = {self.standstill_slot}; xep {len(phieu)} phieu "
                             f"da bo (slot > {slot}) vao hang doi phat lai", "")

    def dat_hen_gio(self, slot, cha):                                        # handle_parent_ready_event + timers.rs
        if slot in self.hen_gio:                                             # timers.rs:214-221: không đặt lại
            self.mp.ghi(self.ten, f"ParentReady{{{slot}, {self.mp.ten_khoi.get(cha, cha)}}}: them ung vien cha; hen gio "
                                  f"cua slot {slot} da dat, khong dat lai", "")
            return
        he_so = 1.0
        if self.standstill_slot is not None:
            he_so = float(HE_SO_GIAN) ** (max(slot - self.standstill_slot, 0) // SO_SLOT_MOI_CUA_SO)
        dt = min(DELTA_TIMEOUT_MS * he_so, TRAN_TIMEOUT_S * 1000.0)
        mp = self.mp
        self.hen_gio[slot] = (mp.t, dt)
        mp.dat(mp.t + dt + DELTA_BLOCK_MS, "votor", self.ten, ("TimeoutCrashedLeader", slot))
        for i in range(SO_SLOT_MOI_CUA_SO):
            mp.dat(mp.t + dt + DELTA_BLOCK_MS * (i + 1), "votor", self.ten, ("Timeout", slot + i))
        han = ", ".join(f"{mp.t + dt + DELTA_BLOCK_MS * (i + 1):.0f}" for i in range(SO_SLOT_MOI_CUA_SO))
        w = "" if self.standstill_slot is None else \
            f", w = ({slot} - {self.standstill_slot}) div 4 = {max(slot - self.standstill_slot, 0) // SO_SLOT_MOI_CUA_SO}"
        mp.ghi(self.ten, f"ParentReady{{{slot}, {mp.ten_khoi.get(cha, cha)}}}: dat hen gio, delta_timeout = {dt:.1f} ms{w}; "
                         f"Timeout({slot}..{slot + 3}) tai {han} ms", "")

    # ------------------------------------------------------------------ vòng pool (ConsensusPoolService) -----------
    def pool_nhan_phieu(self, nguoi, vote, cua_minh):
        if vote[1] < self.root:
            return
        if not cua_minh:                                                     # bls_sigverifier.rs:514-550
            kq = self.loc.setdefault((vote[1], nguoi), BoLocMauThuan()).try_add_vote(vote)
            if kq == "Duplicate":
                self.dem_trung += 1
                return
            if kq == "Invalid":
                self.mp.ghi(self.ten, f"phieu {viet_phieu(vote, self.mp.ten_khoi)} cua {nguoi} bi danh Invalid -> cam "
                                      f"ket noi 10 s", "bo loc mau thuan")
                return
        sk, cert = self.pool.add_vote(vote, nguoi, cua_minh=cua_minh)
        self.sau_pool(sk, [cert] if cert else [], tu_dung=True)

    def pool_nhan_cc(self, cert):
        if cert["loai"][1] < self.root if not isinstance(cert["loai"][1], tuple) else cert["loai"][1][0] < self.root:
            return
        sk, moi = self.pool.add_cert(cert)
        if moi:
            self.sau_pool(sk, [cert], tu_dung=False)

    def sau_pool(self, sk, cert_moi, tu_dung):
        mp = self.mp
        for c in cert_moi:
            mp.ghi(self.ten, f"pool: chung chi {viet_cc(c['loai'], mp.ten_khoi)} "
                             + ("(tu dung)" if tu_dung else "(nhan tu nut khac)"), "")
            mp.chung_chi.setdefault(c["loai"], (mp.t, self.ten, c["co_phan"]))
            mp.phat(self.ten, "pool_cc", c)                                  # send_certs: phát một lần khi mới biết
            if self.standstill_slot is not None or self.hang_doi:
                pass
        chot_moi = [x for x in sk if x[0] == "Finalized"]
        if chot_moi and self.pool.highest_finalized and self.pool.highest_finalized[0] > getattr(self, "_chot", P[0]):
            self._chot = self.pool.highest_finalized[0]
            self.moc_chot = mp.t                                             # handle_new_finalized, dòng 195-211
            mp.dat(mp.t + DELTA_STANDSTILL_MS, "dung_yen", self.ten, mp.t)
        # add_produce_block_event, dòng 388-462
        pr = [x[1] for x in sk if x[0] == "ParentReady"]
        if pr and max(pr) > self.parent_ready_cao_nhat:
            self.parent_ready_cao_nhat = max(pr)
            if mp.lanh_dao.get(self.parent_ready_cao_nhat) == self.ten:
                cha = self.pool.tracker.block_production_parent(self.parent_ready_cao_nhat)
                if cha[0] == "Parent":
                    sk = sk + [("ProduceWindow", self.parent_ready_cao_nhat, cha[1])]
        # process_pending_safe_to_notar, dòng 472-544
        for khoi in self.pool.pending_safe_to_notar:
            mp.yeu_cau_sua(self, khoi)
        sk = sk + self.pool.xu_ly_pending_safe_to_notar(lambda k: self.blockstore.get(k))
        for x in sk:
            if x[0] in ("SafeToNotar", "SafeToSkip", "Finalized", "BlockNotarized"):
                mp.ghi(self.ten, f"pool -> {mp.viet_sk(x)}", mp.ly_do_sk(self, x))
            mp.dat(mp.t, "votor", self.ten, x)

    def kiem_dung_yen(self, moc):                                            # main_loop, dòng 311-326
        mp = self.mp
        if moc != self.moc_chot:
            return
        slot = self.pool.highest_finalized[0] if self.pool.highest_finalized else self.root
        cc = [c for loai, c in self.pool.completed.items()
              if (loai[1][0] if isinstance(loai[1], tuple) else loai[1]) > (self.pool.highest_finalized[0]
                                                                              if self.pool.highest_finalized else 0)]
        mp.ghi(self.ten, f"pool: {DELTA_STANDSTILL_MS / 1000:.0f} s khong co chot moi -> Standstill({slot}); xep "
                         f"{len(cc)} chung chi vao hang doi phat lai", "")
        for c in cc:
            self.xep_hang(("cc", c))
        self.moc_chot = mp.t
        mp.dat(mp.t + DELTA_STANDSTILL_MS, "dung_yen", self.ten, mp.t)
        mp.dat(mp.t, "votor", self.ten, ("Standstill", slot))

    def xep_hang(self, tin):
        slot = tin[1][1] if tin[0] == "phieu" else (tin[1]["loai"][1][0] if isinstance(tin[1]["loai"][1], tuple)
                                                    else tin[1]["loai"][1])
        ds = self.hang_doi.setdefault(slot, [])
        khoa = tin[1] if tin[0] == "phieu" else tin[1]["loai"]
        if all((x[1] if x[0] == "phieu" else x[1]["loai"]) != khoa for x in ds):
            ds.append(tin)

    def phat_lai(self):                                                      # maybe_handle_standstill_queue, 359-404
        mp = self.mp
        if not self.hang_doi:
            return
        chot = self.pool.highest_finalized[0] if self.pool.highest_finalized else None
        ngan_sach = LO_PHAT_LAI
        if chot is not None:
            self.hang_doi = {s: v for s, v in self.hang_doi.items() if s > chot}
            self.con_tro = max(self.con_tro, chot)
            ngan_sach -= sum(1 for loai in self.pool.completed
                             if loai[0] in ("FinalizeFast", "Finalize", "Notarize")
                             and (loai[1][0] if isinstance(loai[1], tuple) else loai[1]) == chot)
        gui = []
        for vong in (0, 1):
            cac_slot = [s for s in sorted(self.hang_doi) if (s > self.con_tro if vong == 0 else s <= dau)]
            if vong == 0:
                dau = self.con_tro
            for s in cac_slot:
                if ngan_sach - len(gui) < len(self.hang_doi[s]) and gui:
                    break
                gui += self.hang_doi[s]
                self.con_tro = s
            else:
                if vong == 0 and len(gui) < ngan_sach and dau != 0:
                    self.con_tro = 0
                    continue
            break
        for loai, tin in gui:
            if loai == "phieu":
                mp.phat(self.ten, "pool_phieu", self.ten, tin, False)
            else:
                mp.phat(self.ten, "pool_cc", tin)
        if gui:
            mp.dem_phat_lai[self.ten] = mp.dem_phat_lai.get(self.ten, 0) + len(gui)
            mp.ghi(self.ten, f"VotingService: phat lai {len(gui)} thong diep tu hang doi dung yen", "", gop="phat-lai")


class MoPhong:
    def __init__(self, tre=50.0, ngung=(), lanh_dao=None, ten_khoi=None, tre_sua=100.0):
        self.t = 0.0
        self.tre = tre
        self.tre_sua = tre_sua
        self.ngung = set(ngung)
        self.lanh_dao = lanh_dao or {}
        self.ten_khoi = {P: "p"}
        self.ten_khoi.update(ten_khoi or {})
        self.hang = []
        self.seq = 0
        self.nhat_ky = []
        self.nut = {t: Nut(t, self) for t in NUT}
        self.vach = []                # [(từ t, tới t, [tập nút, tập nút])]: các nhóm không liên lạc được với nhau
        self.chung_chi = {}
        self.phieu_da_bo = []
        self.cua_so_san_xuat = []
        self.goc = {}
        self.dem_phat_lai = {}
        self.kho_khoi = {}            # khối -> khối cha (mọi khối lãnh đạo đã phát, dùng cho sửa chữa)
        self.nguon_khoi = {}          # khối -> các nút đã có khối
        for t in NUT:
            if t not in self.ngung:
                self.dat(0.0, "votor", t, ("ParentReady", 8, P))             # consensus_pool_service.rs:295-298
                self.dat(DELTA_STANDSTILL_MS, "dung_yen", t, 0.0)

    def dat(self, t, loai, *tham_so):
        self.seq += 1
        heapq.heappush(self.hang, (t, self.seq, loai, tham_so))

    def lien_lac(self, a, b):
        for dau, cuoi, nhom in self.vach:
            if dau <= self.t < cuoi and not any(a in g and b in g for g in nhom):
                return False
        return True

    def phat(self, tu, loai, *tham_so):
        for den in NUT:
            if den == tu or den in self.ngung or not self.lien_lac(tu, den):
                continue
            self.dat(self.t + self.tre, loai, den, *tham_so)

    def khoi(self, t, cac_nut, khoi, cha, shred_dau=None):
        """Lịch của lãnh đạo: các nút nhận đủ và phát lại xong khối tại t; shred đầu tới lúc shred_dau (nếu có)."""
        self.kho_khoi[khoi] = cha
        for n in cac_nut:
            if shred_dau is not None and khoi[0] % SO_SLOT_MOI_CUA_SO == 0:
                self.dat(shred_dau, "votor", n, ("FirstShred", khoi[0]))
            self.dat(t, "khoi", n, khoi, cha)

    def yeu_cau_sua(self, nut, khoi):
        """RepairEvent::FetchBlock: nếu nút chưa có khối và có nút liên lạc được đang giữ khối, khối tới sau tre_sua."""
        if khoi in nut.blockstore or khoi in nut.dang_cho_sua or khoi not in self.kho_khoi:
            return
        nut.dang_cho_sua.add(khoi)
        self.dat(self.t + self.tre_sua, "sua_chua", nut.ten, khoi)

    def ghi(self, nut, viec, ly_do, an=False, gop=None):
        if not an:
            self.nhat_ky.append((self.t, nut, viec, ly_do, gop))

    def viet_sk(self, e):
        tk = self.ten_khoi
        if e[0] == "ParentReady":
            return f"ParentReady{{{e[1]}, {tk.get(e[2], e[2])}}}"
        if e[0] == "Finalized":
            return f"Finalized({tk.get(e[1], e[1])}, {'nhanh' if e[2] else 'cham'})"
        if isinstance(e[1], tuple):
            return f"{e[0]}({tk.get(e[1], e[1])})"
        return f"{e[0]}({e[1]})"

    def ly_do_sk(self, nut, x):
        if x[0] == "SafeToNotar":
            d = nut.pool.counters[x[1][0]]
            st = d.notarize_entry_total[x[1][1]]
            i, _ii = d.dieu_kien_notar(x[1][1])
            return f"notar = {st}, skip = {d.skip_total}: " + (f"{st} >= 40" if i else f"{st} >= 20 va {d.skip_total + st} >= 60")
        if x[0] == "SafeToSkip":
            d = nut.pool.counters[x[1]]
            return f"{d.skip_total} + {d.notarize_total} - {d.top_notarized_stake} = {d.gia_tri_skip()} >= 40"
        return ""

    def chay(self, den):
        tick = CHU_KY_PHAT_LAI_S * 1000.0
        k = 1
        while k * tick <= den:
            self.dat(k * tick, "tick")
            k += 1
        while self.hang and self.hang[0][0] <= den:
            self.t, _seq, loai, ts = heapq.heappop(self.hang)
            if loai == "tick":
                for t in NUT:
                    if t not in self.ngung:
                        self.nut[t].phat_lai()
                continue
            nut = self.nut[ts[0]]
            if nut.ten in self.ngung:
                continue
            if loai == "votor":
                nut.xu_ly_su_kien(ts[1])
            elif loai == "pool_phieu":
                nut.pool_nhan_phieu(ts[1], ts[2], ts[3])
            elif loai == "pool_cc":
                nut.pool_nhan_cc(ts[1])
            elif loai == "khoi":
                self.nguon_khoi.setdefault(ts[1], set()).add(nut.ten)
                nut.xu_ly_su_kien(("Block", ts[1], ts[2]))
            elif loai == "dung_yen":
                nut.kiem_dung_yen(ts[1])
            elif loai == "sua_chua":
                khoi = ts[1]
                nut.dang_cho_sua.discard(khoi)
                if any(self.lien_lac(nut.ten, n) for n in self.nguon_khoi.get(khoi, ()) if n not in self.ngung):
                    nut.blockstore[khoi] = self.kho_khoi[khoi]
                    self.nguon_khoi[khoi].add(nut.ten)
                    self.ghi(nut.ten, f"sua chua: da co khoi {self.ten_khoi.get(khoi, khoi)} trong blockstore", "")
                    nut.sau_pool([], [], True)
                else:
                    self.dat(self.t + self.tre_sua, "sua_chua", nut.ten, khoi)
                    nut.dang_cho_sua.add(khoi)
        self.t = den

    def in_nhat_ky(self, tu=0.0, den=1e18):
        """Gộp các dòng cùng thời điểm, cùng nội dung của nhiều nút thành một dòng."""
        dong, i, nk = [], 0, [x for x in self.nhat_ky if tu <= x[0] <= den]
        gop = {}
        thu_tu = []
        for t, nut, viec, ly_do, loai_gop in nk:
            khoa = (t, viec if loai_gop is None else loai_gop, ly_do)
            if khoa not in gop:
                gop[khoa] = [[], viec]
                thu_tu.append(khoa)
            if nut not in gop[khoa][0]:
                gop[khoa][0].append(nut)
        for khoa in thu_tu:
            t, _v, ly_do = khoa
            cac_nut, viec = gop[khoa]
            dong.append(f"{t:9.1f}  {','.join(sorted(cac_nut)):9}  {viec}" + (f"   [{ly_do}]" if ly_do else ""))
        return dong

    def tong_ket(self):
        kq = ["", "chung chi (loai, thoi diem dau tien xuat hien, nut dung dau tien, co phan luc dung):"]
        for loai, (t, nut, cp) in sorted(self.chung_chi.items(), key=lambda x: (x[1][0], str(x[0]))):
            kq.append(f"  {viet_cc(loai, self.ten_khoi):24} t = {t:8.1f} ms  nut {nut}  co phan {cp}")
        if not self.chung_chi:
            kq.append("  (khong co chung chi nao)")
        dem = {}
        for _t, nut, v in self.phieu_da_bo:
            dem.setdefault(nut, {}).setdefault(v[0], []).append(v[1])
        kq.append("phieu da bo (loai: cac slot):")
        for nut in NUT:
            if nut in dem:
                kq.append(f"  {nut}: " + "; ".join(f"{loai} {sorted(s)}" for loai, s in dem[nut].items()))
            else:
                kq.append(f"  {nut}: khong bo phieu nao" + (" (ngung chay)" if nut in self.ngung else ""))
        kq.append("goc cuoi cung: " + ", ".join(
            f"{n}: {self.ten_khoi.get(self.nut[n].root and self.goc.get(n, P), P)}" for n in NUT if n not in self.ngung))
        return kq


DAU_VET = ["# MO PHONG CUA SACH (Python), khong phai so do tren mang va khong chay ma Agave. Thoi gian la thoi gian mo phong.",
           "# Quy tac: Thuat toan 1-2 cua sach trang Alpenglow v1.1 theo cai dat Agave v4.5.0:",
           "#   agave:votor/src/event_handler.rs:277-589, 768-915, 954-1017; timer_manager/timers.rs:19-160;",
           "#   consensus_pool_service.rs:269-544; voting_service.rs:187-404; Pool: xem pool.py va parent_ready.py.",
           "# Vi du: A=30, B=25, C=20, D=15, E=10 (W = 100); goc va khoi cha p o slot 7; cua so slot 8-11;",
           "# ParentReady{8, p} tai T = 0 o moi nut; DELTA_TIMEOUT = 400 ms, delta_block = delta_first_fec_set = 200 ms.",
           "# Don gian hoa: thoi gian xu ly = 0; do tre mang giua hai nut la hang so; moi thong diep toi pool la mot lan lap",
           "# cua vong pool; phat hien dung yen dung 10.000 ms sau lan chot cuoi (ma that: cham nhat them 1 s).",
           "# Cot: thoi diem (ms) | nut | viec [nguyen nhan]"]


def khoi_cua_so(dau=8, tien_to="b"):
    return [(dau + i, f"{tien_to}{dau + i}") for i in range(SO_SLOT_MOI_CUA_SO)]


def lich_lanh_dao_dung(mp, lanh_dao, nguoi_nhan, t0=0.0, dau=8, cha=P, tre_rieng=None):
    """Lãnh đạo đúng: khối thứ i xong tại t0 + hạn(i) + 6 ms ở lãnh đạo, tới nút khác sau độ trễ mạng."""
    ks = khoi_cua_so(dau)
    for i, k in enumerate(ks):
        mp.ten_khoi[k] = k[1]
        xong = t0 + han_lanh_dao_ms(i) + HOAN_TAT_PHAT_KHOI_MS
        mp.khoi(xong, [lanh_dao], k, cha)
        for n in nguoi_nhan:
            tre = (tre_rieng or {}).get(n, mp.tre)
            mp.khoi(xong + tre, [n], k, cha, shred_dau=t0 + tre)
        cha = k
    return ks


def vet_binh_thuong():
    kq = DAU_VET + ["", "## Vet 0: binh thuong. Lanh dao A dung, ca nam nut chay, do tre mang 50 ms.",
                    "# Khoi thu i cua cua so xong o lanh dao tai 150, 350, 550, 750 ms (han 144, 344, 544, 744 + 6 ms)."]
    mp = MoPhong(lanh_dao={8: "A", 12: "B"})
    lich_lanh_dao_dung(mp, "A", "BCDE")
    mp.chay(1000.0)
    kq += mp.in_nhat_ky() + mp.tong_ket()
    assert all(("FinalizeFast", k) in mp.chung_chi for k in khoi_cua_so())
    assert all(mp.goc[n] == (11, "b11") for n in NUT)
    t_ff = mp.chung_chi[("FinalizeFast", (8, "b8"))][0]
    kq += ["", f"KET QUA: bon khoi deu co FinalizeFast (100 >= 80 khi du nam phieu; chung chi dung o nguong 80 dau tien);",
           f"         FinalizeFast(b8) xuat hien tai {t_ff:.0f} ms = 150 (khoi xong) + 50 (khoi toi) + 50 (phieu toi);",
           f"         ParentReady{{12, b11}} va ProduceWindow cua B: {[(f'{t:.0f} ms', n, s, mp.ten_khoi[c]) for t, n, s, c in mp.cua_so_san_xuat]}."]
    return kq, mp


def vet_lanh_dao_hong():
    kq = DAU_VET + ["", "## Vet 1: lanh dao hong. E la lanh dao cua cua so 8-11 va da ngung chay; A, B, C, D chay (90).",
                    "# Do tre mang 50 ms. Lanh dao cua cua so 12-15 la A."]
    mp = MoPhong(ngung="E", lanh_dao={8: "E", 12: "A"})
    mp.chay(900.0)
    kq += mp.in_nhat_ky() + mp.tong_ket()
    bo = {(n, v[1]): t for t, n, v in mp.phieu_da_bo if v[0] == "Skip"}
    assert all(bo[(n, s)] == 600.0 for n in "ABCD" for s in (8, 9, 10, 11))
    assert all(mp.chung_chi[("Skip", s)][0] == 650.0 for s in (8, 9, 10, 11))
    assert mp.cua_so_san_xuat == [(650.0, "A", 12, P)]
    kq += ["", "KET QUA: khong co shred nao nen TimeoutCrashedLeader(8) tai 600 ms (= 400 + 200) khien A, B, C, D bo",
           "         Skip(8..11) cung luc; chung chi Skip(8..11) tai 650 ms (phieu cua minh 30 + hai phieu den dau tien",
           "         >= 60); ParentReady{12, p} tai 650 ms; A (lanh dao cua so 12) nhan ProduceWindow voi cha p."]
    return kq, mp


def vet_hai_khoi():
    b, b2 = (8, "b"), (8, "b'")
    kq = DAU_VET + ["", "## Vet 2: lanh dao gui hai khoi (kich ban 3). E la lanh dao cua cua so 8-11, co phan 10 < 20.",
                    "# E gui khoi b cho A va B, khoi b' cho C, khong gui gi cho D; cac nut phat lai xong tai 200 ms.",
                    "# Phan bo phieu cua E chay dung Votor (E khong nhan khoi nao qua Turbine nen het gio va skip).",
                    "# E khong san xuat slot 9-11. Do tre mang 50 ms. Lanh dao cua cua so 12-15 la A."]
    mp = MoPhong(lanh_dao={8: "E", 12: "A"}, ten_khoi={b: "b", b2: "b'"})
    mp.khoi(200.0, "AB", b, P, shred_dau=50.0)
    mp.khoi(200.0, "C", b2, P, shred_dau=50.0)
    mp.chay(1000.0)
    kq += mp.in_nhat_ky() + mp.tong_ket()
    assert set(x[0] for x in mp.chung_chi) == {"NotarizeFallback", "Skip"}
    assert ("NotarizeFallback", b) in mp.chung_chi and ("NotarizeFallback", b2) not in mp.chung_chi
    assert not any(v[0] == "Finalize" for _t, _n, v in mp.phieu_da_bo)
    for n in NUT:
        tr = mp.nut[n].pool.tracker
        assert tr.parent_ready(12, b) and tr.parent_ready(12, P) and tr.block_production_parent(12) == ("Parent", P)
    from pool import DU_PHONG_KB3, VONG_MOT_KB3                              # kiểm chéo với pool.py, kịch bản 3
    assert {(n, v) for _t, n, v in mp.phieu_da_bo if v[1] == 8} == set(VONG_MOT_KB3 + DU_PHONG_KB3)
    t_ps, n_ps, s_ps, cha_ps = mp.cua_so_san_xuat[0]
    kq += ["", "KET QUA: khong co chung chi Notarize, FinalizeFast, Finalize; co NotarizeFallback(b) va Skip(8..11);",
           "         moi pool cuoi cung co hai ung vien cha cho slot 12: b (slot 8) va p (slot 7);",
           "         block_production_parent(12) tinh sau khi du chung chi tra ve p.",
           f"         Trong vet nay su kien ParentReady dau tien cua slot 12 tai A la ParentReady{{12, {mp.ten_khoi[cha_ps]}}} "
           f"(t = {t_ps:.0f} ms):",
           f"         luc do pool cua A chua co chung chi Skip(8), nen ProduceWindow cua A dung cha {mp.ten_khoi[cha_ps]}; "
           "ParentReady{12, p} den sau",
           "         khong tao ProduceWindow thu hai (consensus_pool_service.rs:407). Khoi cha lanh dao chon phu thuoc thu tu",
           "         chung chi den pool cua lanh dao.",
           "Kiem cheo: tap phieu cua slot 8 trong vet trung voi 11 phieu cua kich ban 3 trong pool.py  DAT"]
    return kq, mp


def vet_d_cham():
    kq = DAU_VET + ["", "## Vet 3 (bai tap 1, kich ban 2): E ngung chay; lanh dao A dung; D nhan shred va khoi cham 650 ms.",
                    "# Do tre mang cua phieu va chung chi 50 ms (ca voi D). Lanh dao cua cua so 12-15 la B."]
    mp = MoPhong(ngung="E", lanh_dao={8: "A", 12: "B"})
    ks = lich_lanh_dao_dung(mp, "A", "BCD", tre_rieng={"D": 650.0})
    mp.chay(1440.0)
    kq += mp.in_nhat_ky() + mp.tong_ket()
    assert all(("Finalize", s) in mp.chung_chi and ("Notarize", k) in mp.chung_chi for s, k in zip((8, 9, 10, 11), ks))
    assert not any(x[0] in ("FinalizeFast", "NotarizeFallback", "Skip") for x in mp.chung_chi)
    d = {}
    for _t, n, v in mp.phieu_da_bo:
        if n == "D":
            d.setdefault(v[0], []).append(v[1])
    assert d == {"Skip": [8, 9, 10, 11], "NotarizeFallback": [8]}, d
    assert all(mp.goc[n] == (11, "b11") for n in "ABCD")
    kq += ["", "KET QUA: D het gio tai 600 ms va bo Skip(8..11). Pool cua D da co notar(b8) = 75 >= 40 nen phat SafeToNotar(b8)",
           "         ngay sau phieu Skip(8) cua chinh D; D bo NotarizeFallback(b8), khong bo Finalize (bad_window).",
           "         Voi slot 9-11 (giua cua so) khoi vao pending_safe_to_notar; khi vong pool xet thi slot da duoc chot",
           "         (slot <= slot chot cao nhat) nen muc bi loai, D khong bo phieu du phong (consensus_pool_service.rs:510).",
           "         Bon khoi duoc chot cham nho A, B, C (Notarize 75, Finalize 75); khong co FinalizeFast vi notar toi da",
           "         75 < 80. Phieu NotarizeFallback(b8) cua D khong sinh chung chi vi Notarize(b8) da co.",
           "         D dat goc khi phat lai xong tung khoi (800, 1.000, 1.200, 1.400 ms): dieu kien 'da bo phieu o slot do'",
           "         thoa nho phieu Skip."]
    return kq, mp


def vet_chia_doi():
    kq = DAU_VET + ["", "## Vet 4: mang chia doi 55/45. Nhom {A, B} (55) va nhom {C, D, E} (45) khong lien lac duoc voi nhau",
                    "# tu T = 0 toi 12.300 ms. Lanh dao A dung, chi B nhan duoc khoi. Do tre mang trong moi nhom 50 ms.",
                    "# Sau 12.300 ms mang noi lai; sua chua khoi mat 100 ms. Lanh dao cua cua so 12-15 la B (vet dung truoc",
                    "# khi B san xuat: khong mo phong cua so 12)."]
    mp = MoPhong(lanh_dao={8: "A", 12: "B"})
    mp.vach.append((0.0, 12300.0, [set("AB"), set("CDE")]))
    ks = lich_lanh_dao_dung(mp, "A", "B")
    mp.chay(12299.0)
    kq += ["", "### Giai doan 1: 0 - 12.300 ms (mang chia doi)"] + mp.in_nhat_ky(0.0, 12299.0)
    assert not mp.chung_chi
    kq += ["    -> den 12.300 ms: khong chung chi nao (notar = 55 < 60 o nhom AB; skip = 45 < 60 o nhom CDE)."]
    mp.chay(13600.0)
    kq += ["", "### Giai doan 2: mang noi lai tai 12.300 ms"] + mp.in_nhat_ky(12300.0, 13600.0) + mp.tong_ket()
    assert all(("Skip", s) in mp.chung_chi for s in (8, 9, 10, 11))
    assert all(("NotarizeFallback", k) in mp.chung_chi for k in ks)
    assert not any(x[0] in ("Notarize", "Finalize", "FinalizeFast") for x in mp.chung_chi)
    hg = {n: mp.nut[n].hen_gio.get(12) for n in NUT}
    kq += ["", "KET QUA: trong luc chia doi khong nhom nao dat 60 nen khong co chung chi va khong nut nao bo phieu sai;",
           "         sau 10.000 ms moi nut vao trang thai dung yen (standstill_slot = 7) va phat lai phieu moi giay;",
           "         khi mang noi lai, lan phat lai ke tiep (13.000 ms) dua phieu sang nhom kia: CDE nhan SafeToNotar,",
           "         AB nhan SafeToSkip; moi slot 8-11 co ca chung chi Skip va NotarizeFallback, khong khoi nao duoc chot;",
           f"         cua so 12 bat dau voi delta_timeout = {hg['A'][1]:.1f} ms (w = 1). Tap ung vien cha cua slot 12 tai A: "
           f"{sorted(mp.ten_khoi[x] for x in mp.nut['A'].pool.tracker.slot_statuses[12].parents_ready)};",
           f"         ProduceWindow: {[(f'{t:.0f} ms', n, s, mp.ten_khoi[c]) for t, n, s, c in mp.cua_so_san_xuat]}; so phieu trung bi bo loc: "
           f"{ {n: mp.nut[n].dem_trung for n in NUT} }."]
    return kq, mp


def vet_bai_toan_2(so_cua_so=24):
    """Lãnh đạo của mọi cửa sổ gửi shred đầu nhưng không hoàn thành khối nào; năm nút đều chạy và bỏ phiếu."""
    kq = DAU_VET + ["", "## Bai toan 2: lanh dao gui shred dau cua slot dau cua so (toi cac nut sau 50 ms) nhung khong hoan thanh",
                    "# khoi nao, lap lai o moi cua so. Nam nut deu chay. Do tre mang 50 ms. Lan chot cuoi: p (slot 7), T = 0."]
    mp = MoPhong()
    da_len_lich = set()
    dong = []
    t_den = 0.0
    while len(da_len_lich) < so_cua_so:
        # lên lịch shred đầu cho các cửa sổ đã có ParentReady
        for s, (t0, dt) in sorted(mp.nut["A"].hen_gio.items()):
            if s not in da_len_lich:
                da_len_lich.add(s)
                for n in NUT:
                    mp.dat(mp.nut[n].hen_gio.get(s, (t0, dt))[0] + mp.tre, "votor", n, ("FirstShred", s))
        t_den += 50.0
        mp.chay(t_den)
    mp.chay(t_den + 100.0)
    kq.append("cua so  slot dau  ParentReady (ms)  standstill_slot    w  delta_timeout (ms)   Skip (ms)   chung chi Skip (ms)")
    bang = []
    for k, s in enumerate(sorted(mp.nut["A"].hen_gio)[:so_cua_so], start=1):
        t0, dt = mp.nut["A"].hen_gio[s]
        bo = [t for t, n, v in mp.phieu_da_bo if n == "A" and v == S(s)]
        cc = mp.chung_chi.get(("Skip", s + 3))
        ss = next((x for x in [None] if t0 < DELTA_STANDSTILL_MS), 7)
        w = "-" if ss is None else (s - ss) // 4
        bang.append((k, s, t0, dt, bo[0] if bo else None, cc[0] if cc else None))
        kq.append(f"{k:6}  {s:8}  {t0:16.1f}  {'-' if ss is None else ss:>15}  {w:>3}  {dt:18.3f}  "
                  f"{bo[0] if bo else float('nan'):10.1f}  {cc[0] if cc else float('nan'):19.1f}")
    chan = [x for x in mp.nhat_ky if "bi chan" in x[2]]
    kq += ["", f"TimeoutCrashedLeader bi chan boi shred dau: {len(chan)} lan (moi nut, moi cua so mot lan); Skip do Timeout(slot dau).",
           "dong nhat ky quanh luc phat hien dung yen:"]
    kq += [x for x in mp.in_nhat_ky(9990.0, 10010.0) if "Standstill" in x or "dung yen" in x]
    k1 = bang[0]
    k17 = next(x for x in bang if x[2] >= DELTA_STANDSTILL_MS)
    k21 = bang[20]
    kq += ["", f"LOI GIAI: (a) cua so 1: moi nut bo Skip(8..11) tai {k1[4]:.0f} ms (Timeout(8) = T + 400 + 200); voi do tre 50 ms,",
           f"          chung chi Skip va ParentReady{{12, p}} som nhat tai {k1[5]:.0f} ms.",
           f"          (b) truoc khi phat hien dung yen (10.000 ms) moi cua so dai 650 ms; cua so dau tien dat hen gio sau",
           f"          moc do la cua so {k17[0]} (slot {k17[1]}, ParentReady tai {k17[2]:.1f} ms): w = ({k17[1]} - 7) div 4 = "
           f"{(k17[1] - 7) // 4}, delta_timeout = 400 x 1,05^{(k17[1] - 7) // 4} = {k17[3]:.3f} ms.",
           f"          (c) cua so 21 (slot {k21[1]}): w = ({k21[1]} - 7) div 4 = {(k21[1] - 7) // 4}, delta_timeout = "
           f"400 x 1,05^20 = {k21[3]:.3f} ms; Timeout cua bon slot sau ParentReady {k21[3] + 200:.1f}, {k21[3] + 400:.1f}, "
           f"{k21[3] + 600:.1f}, {k21[3] + 800:.1f} ms;",
           f"          ParentReady cua cua so 21 tai {k21[2]:.1f} ms."]
    return kq, mp, bang


VET = {"binh-thuong": vet_binh_thuong, "lanh-dao-hong": vet_lanh_dao_hong, "hai-khoi": vet_hai_khoi,
       "d-cham": vet_d_cham, "chia-doi": vet_chia_doi, "bai-toan-2": vet_bai_toan_2}

if __name__ == "__main__":
    ten = sys.argv[1] if len(sys.argv) > 1 else "lanh-dao-hong"
    print("\n".join(VET[ten]()[0]))
