"""Pool của Votor trên ví dụ năm trình xác thực A-E (cổ phần 30, 25, 20, 15, 10; rank 0-4): MÔ PHỎNG CỦA SÁCH,
chép thứ tự xử lý của Agave v4.5.0, không chạy mã Agave và không ký BLS.

Các lớp và chỗ chép:
  BoLocMauThuan      agave:bls-sigverify/src/vote_pool.rs:44-153     SlotEntry::try_add_vote (lọc phiếu mâu thuẫn)
  BoTichLuy          agave:votor/src/aggregate_accumulator.rs:39-179  AggregateAccumulator (tập rank, cổ phần cộng dồn)
  VotePool           agave:votor/src/consensus_pool/vote_pool.rs:41-170  try_produce_cert, add_pool_vote
  BoDemCoPhan        agave:votor/src/consensus_pool/slot_stake_counters.rs:53-160  add_vote, is_safe_to_notar, is_safe_to_skip
  ConsensusPool      agave:votor/src/consensus_pool.rs:136-370       insert_certificate, add_pool_vote, add_certs
  ParentReadyTracker parent_ready.py (agave:votor/src/consensus_pool/parent_ready_tracker.rs)
So sánh ngưỡng bằng fractions.Fraction với phép >=, như Fraction của Agave (votor-messages/src/fraction.rs:47-58).

Điều mô phỏng lược bỏ: chữ ký BLS (bộ tích lũy rỗng được coi là phần tử đơn vị; trường hợp các chữ ký triệt tiêu nhau ở
aggregate_accumulator.rs:129-139 không xảy ra); kiểm khoảng slot và bảng rank theo epoch; cắt tỉa theo gốc.

Cách dùng:  python3 pool.py 1 | 2 | 3      in kịch bản 1, 2, 3 của chương
            python3 pool.py bai-tap        bảng phiếu mâu thuẫn, bài tập 1-4, bảng giao quorum"""
import itertools
import sys
from fractions import Fraction

from hang_so import (AN_TOAN_NOTAR_20, AN_TOAN_NOTAR_40, AN_TOAN_NOTAR_60, AN_TOAN_SKIP_40, CO_PHAN, NGUONG_CHUNG_CHI,
                     NUT, RANK, SO_PHIEU_NOTAR_FALLBACK_TOI_DA, SO_SLOT_MOI_CUA_SO, TONG_CO_PHAN)
from ma_bitmap import bitmap_base2, bitmap_base3, hex_byte
from parent_ready import ParentReadyTracker

# Phiếu: ("Notarize", slot, id) | ("NotarizeFallback", slot, id) | ("Skip", slot) | ("SkipFallback", slot)
#        | ("Finalize", slot) | ("Genesis", slot, id).  Khối: (slot, id).  Loại chứng chỉ: (tên, khối hoặc slot).


def N(b):
    return ("Notarize", b[0], b[1])


def NF(b):
    return ("NotarizeFallback", b[0], b[1])


def S(s):
    return ("Skip", s)


def SF(s):
    return ("SkipFallback", s)


def F(s):
    return ("Finalize", s)


def khoi_cua(vote):
    return (vote[1], vote[2])


def viet_phieu(vote, ten=None):
    if len(vote) == 3:
        k = (vote[1], vote[2])
        return f"{vote[0]}({ten[k] if ten and k in ten else vote[2]})"
    return f"{vote[0]}({vote[1]})"


def viet_cc(loai, ten=None):
    doi = loai[1]
    if isinstance(doi, tuple):
        doi = ten[doi] if ten and doi in ten else doi[1]
    return f"{loai[0]}({doi})"


# ----------------------------------------------------------------------------------------------------------------------
class BoLocMauThuan:
    """Một SlotEntry cho một (slot, rank): bls-sigverify/src/vote_pool.rs:23-153. Trả 'nhan', 'Duplicate', 'Invalid'."""

    def __init__(self):
        self.skip = self.skip_fallback = self.finalize = False
        self.genesis = None
        self.notar = None
        self.notar_fallback = []

    def try_add_vote(self, vote):
        loai = vote[0]
        if loai == "Skip":                                                   # dòng 52-65
            if self.notar is not None or self.finalize or self.skip_fallback or self.genesis is not None:
                return "Invalid"
            if self.skip:
                return "Duplicate"
            self.skip = True
            return "nhan"
        if loai == "SkipFallback":                                           # dòng 66-75
            if self.finalize or self.skip or self.genesis is not None:
                return "Invalid"
            if self.skip_fallback:
                return "Duplicate"
            self.skip_fallback = True
            return "nhan"
        if loai == "Finalize":                                               # dòng 76-89
            if self.skip or self.skip_fallback or self.notar_fallback or self.genesis is not None:
                return "Invalid"
            if self.finalize:
                return "Duplicate"
            self.finalize = True
            return "nhan"
        if loai == "Genesis":                                                # dòng 90-112
            if self.skip or self.skip_fallback or self.finalize or self.notar is not None or self.notar_fallback:
                return "Invalid"
            if self.genesis is None:
                self.genesis = vote[2]
                return "nhan"
            return "Duplicate" if self.genesis == vote[2] else "Invalid"
        if loai == "Notarize":                                               # dòng 113-133
            if self.skip or self.genesis is not None or vote[2] in self.notar_fallback:
                return "Invalid"
            if self.notar is None:
                self.notar = vote[2]
                return "nhan"
            return "Duplicate" if self.notar == vote[2] else "Invalid"
        if loai == "NotarizeFallback":                                       # dòng 134-151
            if vote[2] in self.notar_fallback:
                return "Duplicate"
            if self.finalize or self.genesis is not None \
                    or len(self.notar_fallback) >= SO_PHIEU_NOTAR_FALLBACK_TOI_DA:
                return "Invalid"
            if self.notar is not None and self.notar == vote[2]:
                return "Invalid"
            self.notar_fallback.append(vote[2])
            return "nhan"
        raise ValueError(vote)


class BoTichLuy:
    """AggregateAccumulator không có chữ ký: tập rank đã ký và cổ phần cộng dồn."""

    def __init__(self):
        self.ranks = set()
        self.stake = 0

    def add(self, ranks, stake, cua_minh):
        if cua_minh and ranks & self.ranks:                                  # add_own_vote_message, dòng 89-91
            raise KeyError("Duplicate")
        self.ranks |= ranks                                                  # add_aggregate, dòng 73-74
        self.stake += stake
        return self.stake

    def la_don_vi(self):
        return not self.ranks

    def base2(self, loai, tong):                                             # try_build_base2_cert, dòng 98-117
        if Fraction(self.stake, tong) < NGUONG_CHUNG_CHI[loai[0]]:
            return None
        return {"loai": loai, "ma_hoa": "base2", "chinh": frozenset(self.ranks), "du_phong": frozenset(),
                "co_phan": self.stake, "bitmap": bitmap_base2(self.ranks)}


def base3(loai, tong, chinh, du_phong):                                      # try_build_base3_cert, dòng 123-179
    if chinh is not None and chinh.la_don_vi():
        chinh = None
    if du_phong.la_don_vi():
        return chinh.base2(loai, tong) if chinh is not None else None
    co_phan = du_phong.stake + (chinh.stake if chinh is not None else 0)
    if Fraction(co_phan, tong) < NGUONG_CHUNG_CHI[loai[0]]:
        return None
    rc = frozenset(chinh.ranks) if chinh is not None else frozenset()
    return {"loai": loai, "ma_hoa": "base3", "chinh": rc, "du_phong": frozenset(du_phong.ranks),
            "co_phan": co_phan, "bitmap": bitmap_base3(rc, du_phong.ranks)}


class VotePool:
    """Pool phiếu của một slot (consensus_pool/vote_pool.rs:28-171)."""

    def __init__(self):
        self.acc = {}

    def try_produce_cert(self, tong, vote, da_co, acc):                      # dòng 41-145
        loai = vote[0]
        if loai == "Notarize":
            b = khoi_cua(vote)
            for ct in (("FinalizeFast", b), ("Notarize", b)):                # 80% trước, 60% sau
                if ct in da_co:
                    return None
                c = acc.base2(ct, tong)
                if c:
                    return c
            if ("NotarizeFallback", b) in da_co:
                return None
            du_phong = self.acc.get(NF(b))
            if du_phong is None:
                return None
            return base3(("NotarizeFallback", b), tong, acc, du_phong)
        if loai == "NotarizeFallback":
            b = khoi_cua(vote)
            for ct in (("FinalizeFast", b), ("Notarize", b), ("NotarizeFallback", b)):
                if ct in da_co:
                    return None
            return base3(("NotarizeFallback", b), tong, self.acc.get(N(b)), acc)
        if loai == "Finalize":
            ct = ("Finalize", vote[1])
            return None if ct in da_co else acc.base2(ct, tong)
        if loai == "Skip":
            ct = ("Skip", vote[1])
            if ct in da_co:
                return None
            du_phong = self.acc.get(SF(vote[1]))
            return acc.base2(ct, tong) if du_phong is None else base3(ct, tong, acc, du_phong)
        if loai == "SkipFallback":
            ct = ("Skip", vote[1])
            if ct in da_co:
                return None
            return base3(ct, tong, self.acc.get(S(vote[1])), acc)
        raise ValueError(vote)                                               # Genesis: chương 8

    def add_pool_vote(self, tong, vote, ranks, stake, cua_minh, da_co):      # dòng 148-170
        acc = self.acc.setdefault(vote, BoTichLuy())
        co_phan = acc.add(ranks, stake, cua_minh)
        return co_phan, self.try_produce_cert(tong, vote, da_co, acc)


class BoDemCoPhan:
    """SlotStakeCounters (slot_stake_counters.rs:21-161). Chỉ phiếu Notarize và Skip được đếm."""

    def __init__(self, tong):
        self.my_first_vote = None
        self.total_stake = tong
        self.skip_total = 0
        self.notarize_total = 0
        self.notarize_entry_total = {}       # block_id -> cổ phần; dict của Python giữ thứ tự chèn (HashMap thì không)
        self.top_notarized_stake = 0
        self.safe_to_notar_sent = []
        self.safe_to_skip_sent = False

    def add_vote(self, vote, entry_stake, cua_minh, events, pending_safe_to_notar):     # dòng 53-114
        if vote[0] == "Skip":
            self.skip_total = entry_stake
        elif vote[0] == "Notarize":
            cu = self.notarize_entry_total.get(vote[2], 0)
            self.notarize_entry_total[vote[2]] = entry_stake
            self.notarize_total += entry_stake - cu
            self.top_notarized_stake = max(self.top_notarized_stake, entry_stake)
        else:
            return
        if self.my_first_vote is None and cua_minh:
            self.my_first_vote = vote
        if self.my_first_vote is None:
            return
        slot = vote[1]
        dau_cua_so = slot % SO_SLOT_MOI_CUA_SO == 0 or slot == 1
        for block_id, stake in self.notarize_entry_total.items():
            if block_id not in self.safe_to_notar_sent and self.is_safe_to_notar(block_id, stake):
                self.safe_to_notar_sent.append(block_id)
                if dau_cua_so:
                    events.append(("SafeToNotar", (slot, block_id)))
                else:
                    pending_safe_to_notar.append((slot, block_id))
        if not self.safe_to_skip_sent and self.is_safe_to_skip():
            events.append(("SafeToSkip", slot))
            self.safe_to_skip_sent = True

    def is_safe_to_notar(self, block_id, stake):                             # dòng 116-137
        if self.my_first_vote[0] == "Notarize" and self.my_first_vote[2] == block_id:
            return False
        notar = Fraction(stake, self.total_stake)
        notar_va_skip = Fraction(self.skip_total + stake, self.total_stake)
        return notar >= AN_TOAN_NOTAR_40 or (notar >= AN_TOAN_NOTAR_20 and notar_va_skip >= AN_TOAN_NOTAR_60)

    def dieu_kien_notar(self, block_id):
        """Điều kiện nào của Định nghĩa 16 thỏa: (i) 40%, (ii) 20% và 60%."""
        stake = self.notarize_entry_total.get(block_id, 0)
        notar = Fraction(stake, self.total_stake)
        return (notar >= AN_TOAN_NOTAR_40,
                notar >= AN_TOAN_NOTAR_20 and Fraction(self.skip_total + stake, self.total_stake) >= AN_TOAN_NOTAR_60)

    def gia_tri_skip(self):
        return self.skip_total + self.notarize_total - self.top_notarized_stake

    def is_safe_to_skip(self):                                               # dòng 139-160
        if self.my_first_vote[0] != "Notarize":
            return False
        return Fraction(self.gia_tri_skip(), self.total_stake) >= AN_TOAN_SKIP_40


class ConsensusPool:
    """Pool của một nút (consensus_pool.rs). root_block là gốc; parent_ready là cặp (slot, khối cha) lúc khởi động."""

    def __init__(self, root_block, parent_ready, co_phan=None):
        self.co_phan = co_phan or CO_PHAN
        self.tong = sum(self.co_phan.values())
        self.rank = {t: i for i, t in enumerate(sorted(self.co_phan, key=lambda t: (-self.co_phan[t], t)))}
        self.vote_pools = {}
        self.completed = {}
        self.tracker = ParentReadyTracker(root_block[0], parent_ready)
        self.counters = {}
        self.pending_safe_to_notar = []
        self.highest_finalized = None          # (slot, nhanh?) như FinalizedSlot: cùng slot thì Fast > Slow
        self.generated = []

    # --- insert_certificate, dòng 136-244 ---
    def insert_certificate(self, cert, events):
        loai, doi = cert["loai"]
        self.completed[cert["loai"]] = cert
        if loai == "NotarizeFallback":
            events.append(("BlockNotarFallback", doi))
            self.tracker.add_new_notar_fallback_or_stronger(doi, events)
        elif loai == "Skip":
            self.tracker.add_new_skip(doi, events)
        elif loai == "Notarize":
            events.append(("BlockNotarized", doi))
            self.tracker.add_new_notar_fallback_or_stronger(doi, events)
            if ("Finalize", doi[0]) in self.completed:
                events.append(("Finalized", doi, False))
                self._chot(doi[0], False)
        elif loai == "Finalize":
            b = next((c[1] for c in self.completed if c[0] == "Notarize" and c[1][0] == doi), None)
            if b is not None:
                events.append(("Finalized", b, False))
                self._chot(doi, False)
        elif loai == "FinalizeFast":
            events.append(("Finalized", doi, True))
            self.tracker.add_new_notar_fallback_or_stronger(doi, events)
            self._chot(doi[0], True)
        else:
            raise ValueError(cert)

    def _chot(self, slot, nhanh):
        if self.highest_finalized is None or self.highest_finalized < (slot, nhanh):
            self.highest_finalized = (slot, nhanh)

    # --- add_pool_vote, dòng 296-338: (1) cộng phiếu và thử dựng chứng chỉ, (2) bộ đếm cổ phần phát SafeToNotar /
    #     SafeToSkip, (3) chèn chứng chỉ mới và phát sự kiện của chứng chỉ ---
    def add_vote(self, vote, nguoi_bo, cua_minh=False):
        """nguoi_bo: một tên hoặc danh sách tên (một VoteAggregate gồm nhiều phiếu giống nhau). Trả (sự kiện, chứng chỉ)."""
        if isinstance(nguoi_bo, str):
            nguoi_bo = [nguoi_bo]
        events = []
        ranks = {self.rank[t] for t in nguoi_bo}
        stake = sum(self.co_phan[t] for t in nguoi_bo)
        slot = vote[1]
        entry_stake, cert = self.vote_pools.setdefault(slot, VotePool()).add_pool_vote(
            self.tong, vote, ranks, stake, cua_minh, self.completed)
        self.counters.setdefault(slot, BoDemCoPhan(self.tong)).add_vote(
            vote, entry_stake, cua_minh, events, self.pending_safe_to_notar)
        if cert:
            self.insert_certificate(cert, events)
            self.generated.append(cert["loai"])
        return events, cert

    def add_cert(self, cert):                                                # add_certs, dòng 340-370
        """Chứng chỉ nhận từ nút khác. Trả (sự kiện, có mới hay không)."""
        if cert["loai"] in self.completed:
            return [], False
        events = []
        self.insert_certificate(cert, events)
        return events, True

    def xu_ly_pending_safe_to_notar(self, cha_cua_khoi):
        """process_pending_safe_to_notar (consensus_pool_service.rs:472-544), bỏ phần gửi yêu cầu sửa chữa.
        cha_cua_khoi(khối) trả khối cha nếu blockstore đã có đủ khối, None nếu chưa."""
        events, con_lai = [], []
        chot = self.highest_finalized[0] if self.highest_finalized else 0
        for khoi in self.pending_safe_to_notar:
            if khoi[0] <= chot:
                continue
            cha = cha_cua_khoi(khoi)
            if cha is not None and self.tracker.has_notar_fallback_or_stronger(cha):
                events.append(("SafeToNotar", khoi))
            else:
                con_lai.append(khoi)
        self.pending_safe_to_notar = con_lai
        return events


# ----------------------------------------------------------------------------------------------------------------------
P, B, B2 = (7, "p"), (8, "b"), (8, "b'")
TEN = {P: "p", B: "b", B2: "b'"}


def viet_sk(e):
    if e[0] == "ParentReady":
        return f"ParentReady{{{e[1]}, {TEN.get(e[2], e[2])}}}"
    if e[0] == "Finalized":
        return f"Finalized({TEN.get(e[1], e[1])}, {'nhanh' if e[2] else 'cham'})"
    if isinstance(e[1], tuple):
        return f"{e[0]}({TEN.get(e[1], e[1])})"
    return f"{e[0]}({e[1]})"


def viet_cert(c):
    ten_rank = {RANK[t]: t for t in NUT}
    nguoi = "".join(ten_rank[r] for r in sorted(c["chinh"]))
    if c["du_phong"]:
        nguoi += " + du phong " + "".join(ten_rank[r] for r in sorted(c["du_phong"]))
    return (f"{viet_cc(c['loai'], TEN)}: co phan {c['co_phan']} >= {int(NGUONG_CHUNG_CHI[c['loai'][0]] * 100)}, "
            f"nguoi ky {nguoi}, {c['ma_hoa']}, bitmap [{hex_byte(c['bitmap'])}]")


class Cum:
    """Năm pool, một pool cho mỗi nút. Mỗi phiếu được phát tới mọi nút đang chạy theo cùng một thứ tự (độ trễ bằng 0);
    pool của người bỏ nhận phiếu qua kênh own_votes (cua_minh = True), các pool khác lọc qua BoLocMauThuan trước."""

    def __init__(self, ngung=()):
        self.ngung = set(ngung)
        self.pool = {t: ConsensusPool(P, (8, P)) for t in NUT}
        self.loc = {t: {} for t in NUT}                  # nút nhận -> (slot, người bỏ) -> BoLocMauThuan
        self.da_thay = {t: [] for t in NUT}              # sự kiện từng nút đã nhận
        self.chung_chi = []                              # theo thứ tự xuất hiện (trên pool đầu tiên dựng được)
        self.buoc = 0

    def phat(self, nguoi, vote, can=None, ghi=""):
        """nguoi: tên hoặc xâu nhiều tên (một lô phiếu giống nhau đến cùng lúc). can: sự kiện phải có trước ở người bỏ."""
        self.buoc += 1
        ds = list(nguoi)
        if can is not None:
            for t in ds:
                assert can in self.da_thay[t], f"{t} chua nhan {can}"
        dong = [f"{self.buoc:2}. {'+'.join(ds)} bo {viet_phieu(vote, TEN)}" + (f"   [{ghi}]" if ghi else "")]
        moi = {}
        sk_theo_nut = {}
        for nhan in NUT:
            if nhan in self.ngung:
                continue
            ngoai = [t for t in ds if t != nhan]
            giu = []
            for t in ngoai:
                kq = self.loc[nhan].setdefault((vote[1], t), BoLocMauThuan()).try_add_vote(vote)
                if kq == "nhan":
                    giu.append(t)
                else:
                    dong.append(f"      pool {nhan}: phieu cua {t} bi loc ({kq})")
            sk = []
            if nhan in ds:
                e, c = self.pool[nhan].add_vote(vote, nhan, cua_minh=True)
                sk += e
                if c:
                    moi.setdefault(c["loai"], (c, []))[1].append(nhan)
            if giu:
                e, c = self.pool[nhan].add_vote(vote, giu)
                sk += e
                if c:
                    moi.setdefault(c["loai"], (c, []))[1].append(nhan)
            self.da_thay[nhan] += sk
            sk_theo_nut[nhan] = sk
            rieng = [x for x in sk if x[0] in ("SafeToNotar", "SafeToSkip")]
            if rieng:
                dem = self.pool[nhan].counters[vote[1]]
                dong.append(f"      pool {nhan}: " + ", ".join(viet_sk(x) for x in rieng) + "   " + self._ly_do(dem, rieng))
        for loai, (c, noi) in moi.items():
            self.chung_chi.append(c)
            dong.append(f"      CHUNG CHI {viet_cert(c)}   (pool {''.join(noi)})")
            sk_cc = [x for x in sk_theo_nut[noi[0]] if x[0] not in ("SafeToNotar", "SafeToSkip")]
            dong.append("      su kien: " + (", ".join(viet_sk(x) for x in sk_cc) or "(khong co)"))
        return dong

    @staticmethod
    def _ly_do(dem, sk):
        kq = []
        for x in sk:
            if x[0] == "SafeToNotar":
                st = dem.notarize_entry_total[x[1][1]]
                i, ii = dem.dieu_kien_notar(x[1][1])
                kq.append(f"notar({TEN[x[1]]}) = {st}, skip = {dem.skip_total}: "
                          + ("(i) " + f"{st} >= 40" if i else f"(ii) {st} >= 20 va {dem.skip_total} + {st} >= 60"))
            else:
                kq.append(f"skip + tong notar - notar lon nhat = {dem.skip_total} + {dem.notarize_total} - "
                          f"{dem.top_notarized_stake} = {dem.gia_tri_skip()} >= 40")
        return "(" + "; ".join(kq) + ")"

    def tong_ket(self):
        kq = ["chung chi theo thu tu dung:"]
        kq += [f"  {viet_cert(c)}" for c in self.chung_chi] or ["  (khong co)"]
        nut = next(t for t in NUT if t not in self.ngung)
        pool = self.pool[nut]
        hf = pool.highest_finalized
        kq.append("slot chot cao nhat: " + (f"{hf[0]} ({'nhanh' if hf[1] else 'cham'})" if hf else "khong co"))
        for slot in sorted(pool.counters):
            d = pool.counters[slot]
            notar = ", ".join(f"notar({TEN.get((slot, k), k)}) = {v}" for k, v in d.notarize_entry_total.items())
            kq.append(f"bo dem vong mot cua slot {slot}: {notar or 'khong co phieu notarize'}; skip({slot}) = {d.skip_total}")
        return kq


DAU = ["# MO PHONG CUA SACH (Python), khong phai so do tren mang va khong chay ma Agave.",
       "# Quy tac chep tu: agave:votor/src/consensus_pool.rs:296-338 (thu tu: cong phieu -> thu dung chung chi ->",
       "# SafeToNotar/SafeToSkip -> chen chung chi), consensus_pool/vote_pool.rs:41-145 (thu tu thu chung chi),",
       "# consensus_pool/slot_stake_counters.rs:116-160 (Dinh nghia 16), bls-sigverify/src/vote_pool.rs:44-153.",
       "# Vi du: A=30, B=25, C=20, D=15, E=10 (rank 0-4), W = 100; khoi cha p o slot 7; b, b' o slot 8.",
       "# Moi phieu den moi pool cung luc va theo dung thu tu ghi; khong co do tre mang (vet co do tre: votor_nut.py)."]


def kich_ban_1():
    kq = DAU + ["", "## Kich ban 1a: A, B, C, D notarize b, phieu den lan luot"]
    c = Cum()
    for t in "ABCD":
        kq += c.phat(t, N(B))
    kq += c.tong_ket()
    assert [x["loai"] for x in c.chung_chi] == [("Notarize", B), ("FinalizeFast", B)]
    assert c.chung_chi[1]["co_phan"] == 90 and c.pool["A"].highest_finalized == (8, True)

    kq += ["", "## Kich ban 1a': bon phieu notarize den pool cua E trong mot lo (mot VoteAggregate)"]
    p = ConsensusPool(P, (8, P))
    e, cert = p.add_vote(N(B), list("ABCD"))
    kq.append(f" 1. pool E nhan Notarize(b) cua A+B+C+D (co phan 90) trong mot lan goi add_pool_vote")
    kq.append(f"      CHUNG CHI {viet_cert(cert)}")
    kq.append(f"      su kien: {', '.join(viet_sk(x) for x in e)}")
    kq.append(f"      chung chi trong pool: {[viet_cc(x, TEN) for x in p.completed]}; khong co Notarize(b) vi try_produce_cert")
    kq.append("      thu FinalizeFast truoc va tra ve ngay (vote_pool.rs:50-59); khong co su kien BlockNotarized")
    assert list(p.completed) == [("FinalizeFast", B)] and ("BlockNotarized", B) not in e

    kq += ["", "## Kich ban 1b: chi A, B, C notarize b; sau do A, B, C bo Finalize(8)"]
    c = Cum()
    for t in "ABC":
        kq += c.phat(t, N(B))
    for t in "ABC":
        kq += c.phat(t, F(8), can=("BlockNotarized", B), ghi="sau BlockNotarized(b): try_final")
    kq += c.tong_ket()
    assert [x["loai"] for x in c.chung_chi] == [("Notarize", B), ("Finalize", 8)]
    assert all(x["co_phan"] == 75 for x in c.chung_chi) and c.pool["A"].highest_finalized == (8, False)
    kq += ["", "KET QUA: 1a: Notarize(b) o 75, FinalizeFast(b) o 90 >= 80 -> chot nhanh; 1b: Notarize(b) 75 va Finalize(8) 75",
           "         -> chot cham; 75 < 80 nen khong co FinalizeFast."]
    return kq


def kich_ban_2():
    kq = DAU + ["", "## Kich ban 2: E ngung chay; D het gio truoc khi nhan khoi nen bo Skip(8); A, B, C notarize b"]
    c = Cum(ngung="E")
    kq += c.phat("D", S(8), ghi="Timeout(8) tai D")
    kq += c.phat("A", N(B))
    kq += c.phat("B", N(B))
    kq += c.phat("D", NF(B), can=("SafeToNotar", B), ghi="D xu ly SafeToNotar(b)")
    kq += c.phat("C", N(B))
    for t in "ABC":
        kq += c.phat(t, F(8), can=("BlockNotarized", B), ghi="try_final")
    kq += c.tong_ket()
    loai = [x["loai"] for x in c.chung_chi]
    assert loai == [("NotarizeFallback", B), ("Notarize", B), ("Finalize", 8)], loai
    assert c.pool["A"].highest_finalized == (8, False)
    assert ("SafeToSkip", 8) not in c.da_thay["A"]
    d = c.pool["A"].counters[8]
    kq += ["", f"A, B, C khong nhan SafeToSkip: skip + tong notar - notar lon nhat = {d.skip_total} + {d.notarize_total} - "
               f"{d.top_notarized_stake} = {d.gia_tri_skip()} < 40.",
           "D da bo Skip(8) va NotarizeFallback(b) nen bad_window(8) dung: D khong bo Finalize(8).",
           "KET QUA: D nhan SafeToNotar(b) ngay khi notar(b) = 55 >= 40 (sau phieu cua B, truoc phieu cua C); khoi b duoc",
           "         chot cham nho A, B, C (Notarize 75, Finalize 75). Chung chi NotarizeFallback(b) (70) xuat hien truoc",
           "         Notarize(b) vi phieu du phong cua D den truoc phieu cua C."]

    kq += ["", "## Kich ban 2': nhu tren nhung phieu cua C den truoc phieu du phong cua D"]
    c = Cum(ngung="E")
    for t, v in (("D", S(8)), ("A", N(B)), ("B", N(B)), ("C", N(B))):
        kq += c.phat(t, v)
    kq += c.phat("D", NF(B), can=("SafeToNotar", B))
    kq += c.tong_ket()
    assert [x["loai"] for x in c.chung_chi] == [("Notarize", B)]
    kq.append("KET QUA: khi Notarize(b) da co, phieu NotarizeFallback(b) khong sinh chung chi moi (vote_pool.rs:79-87).")
    return kq


# Phiếu của kịch bản 3 (votor_nut.py so tập phiếu slot 8 của vết "hai khối" với hai danh sách này)
VONG_MOT_KB3 = [("A", N(B)), ("B", N(B)), ("C", N(B2)), ("D", S(8)), ("E", S(8))]
DU_PHONG_KB3 = [("C", NF(B)), ("D", NF(B)), ("E", NF(B)), ("A", SF(8)), ("B", SF(8)), ("C", SF(8))]


def kich_ban_3():
    kq = DAU + ["", "## Kich ban 3: lanh dao gui hai khoi b va b' o slot 8; A, B notarize b; C notarize b'; D, E skip"]
    c = Cum()
    for t, v in VONG_MOT_KB3:
        kq += c.phat(t, v)
    kq.append("    -- het vong mot: notar(b) = 55, notar(b') = 20, skip(8) = 25; khong chung chi nao (55 < 60, 25 < 60)")
    assert not c.chung_chi
    for t in "CDE":
        kq += c.phat(t, NF(B), can=("SafeToNotar", B), ghi=f"{t} xu ly SafeToNotar(b)")
    for t in "ABC":
        kq += c.phat(t, SF(8), can=("SafeToSkip", 8), ghi=f"{t} xu ly SafeToSkip(8)")
    kq += c.tong_ket()
    loai = [x["loai"] for x in c.chung_chi]
    assert loai == [("NotarizeFallback", B), ("Skip", 8)], loai
    assert [x["co_phan"] for x in c.chung_chi] == [75, 80]
    for t in NUT:
        assert ("BlockNotarized", B) not in c.da_thay[t] and ("BlockNotarized", B2) not in c.da_thay[t]
    for t in "DE":
        assert ("SafeToNotar", B2) not in c.da_thay[t]
    pool = c.pool["A"]
    kq += ["", "tong phieu cuoi cung: Notarize(b) 55 + NotarizeFallback(b) 45 = 100; Skip(8) 25 + SkipFallback(8) 75 = 100.",
           "Chung chi duoc dung ngay khi tong vuot nguong va chi dung mot lan, nen co phan ghi trong chung chi la 75 va 80,",
           "khong phai 100 (vote_pool.rs:79-87, 107-110, 124-127: da co chung chi thi tra None).",
           f"notar(b') = 20: dieu kien (i) 20 < 40; dieu kien (ii) can skip + notar(b') = 25 + 20 = 45 < 60 -> khong co",
           "SafeToNotar(b').",
           "Khong co BlockNotarized nen khong nut nao bo Finalize; moi nut deu o trang thai bad_window(8)."]
    # cửa sổ còn lại bị bỏ qua
    ev = []
    for s in (9, 10, 11):
        pool.tracker.add_new_skip(s, ev)
    cha = pool.tracker.block_production_parent(12)
    kq += [f"Neu slot 9, 10, 11 cung co chung chi skip: su kien {', '.join(viet_sk(x) for x in ev)};",
           f"block_production_parent(12) = {TEN[cha[1]]} (phan tu nho nhat theo slot, parent_ready_tracker.rs:277).",
           "", "KET QUA: dong thoi co NotarizeFallback(b) va Skip(8); khong co Notarize, FinalizeFast hay Finalize;",
           "         cua so ke tiep xay tren p (slot 7), bo qua b."]
    assert cha == ("Parent", P) and [x[2] for x in ev] == [B, P]

    kq += ["", "## Kich ban 3': cung cac phieu, phieu du phong den theo thu tu khac (D, E, C va C, B, A)"]
    c2 = Cum()
    for t, v in (("A", N(B)), ("B", N(B)), ("C", N(B2)), ("D", S(8)), ("E", S(8))):
        c2.phat(t, v)
    for t in "DEC":
        kq += c2.phat(t, NF(B), can=("SafeToNotar", B))
    for t in "CBA":
        kq += c2.phat(t, SF(8), can=("SafeToSkip", 8))
    kq += c2.tong_ket()
    assert [x["co_phan"] for x in c2.chung_chi] == [70, 70]
    kq.append("KET QUA: loai chung chi khong doi; tap nguoi ky va co phan trong chung chi phu thuoc thu tu den (70 va 70).")
    return kq


# ----------------------------------------------------------------------------------------------------------------------
def bang_mau_thuan():
    kq = ["## Bang phieu mau thuan (bls-sigverify/src/vote_pool.rs:44-153), doc bang cach chay BoLocMauThuan",
          "# hang: phieu da co cua cung mot nut trong slot; cot: phieu den. nhan = duoc giu; Dup = Duplicate (bo, khong cam);",
          "# INV = Invalid (bo va cam ket noi 10 giay, bls_sigverifier.rs:541-548). b, b', b1..b3 la cac khoi khac nhau."]
    b, b2 = (8, "b"), (8, "b'")
    den = [("Notarize(b)", N(b)), ("NotarFb(b)", NF(b)), ("Skip", S(8)), ("SkipFb", SF(8)), ("Finalize", F(8))]
    da_co = [("(chua co phieu)", []), ("Notarize(b)", [N(b)]), ("Notarize(b')", [N(b2)]), ("NotarizeFallback(b)", [NF(b)]),
             ("NotarizeFallback(b')", [NF(b2)]), ("3 NotarizeFallback(b1..b3)", [NF((8, f"b{i}")) for i in (1, 2, 3)]),
             ("Skip", [S(8)]), ("SkipFallback", [SF(8)]), ("Finalize", [F(8)]),
             ("Notarize(b) + Finalize", [N(b), F(8)]), ("Notarize(b) + SkipFallback", [N(b), SF(8)]),
             ("Skip + NotarizeFallback(b)", [S(8), NF(b)]), ("Genesis(g)", [("Genesis", 8, "g")])]
    kq.append(f"{'da co':30}" + "".join(f"{t:>13}" for t, _ in den))
    bang = {}
    for ten, truoc in da_co:
        o = []
        for ten_den, v in den:
            loc = BoLocMauThuan()
            assert all(loc.try_add_vote(x) == "nhan" for x in truoc), (ten, truoc)
            r = loc.try_add_vote(v)
            bang[(ten, ten_den)] = r
            o.append({"nhan": "nhan", "Duplicate": "Dup", "Invalid": "INV"}[r])
        kq.append(f"{ten:30}" + "".join(f"{x:>13}" for x in o))
    # tính đối xứng theo thứ tự đến trên mọi cặp phiếu đơn
    don = [N(b), N(b2), NF(b), NF(b2), S(8), SF(8), F(8)]
    lech = []
    for x, y in itertools.permutations(don, 2):
        l1 = BoLocMauThuan()
        l1.try_add_vote(x)
        r1 = l1.try_add_vote(y)
        l2 = BoLocMauThuan()
        l2.try_add_vote(y)
        r2 = l2.try_add_vote(x)
        if r1 != r2:
            lech.append((x, y, r1, r2))
    kq.append(f"cap phieu don (x truoc y) va (y truoc x) cho ket qua khac nhau: {len(lech)} cap tren "
              f"{len(don) * (len(don) - 1)} cap co thu tu" + ("" if lech else " -> voi hai phieu, ket qua khong phu thuoc thu tu den"))
    cap_hop_le = [(viet_phieu(x), viet_phieu(y)) for x, y in itertools.combinations(don, 2)
                  if (lambda l: (l.try_add_vote(x), l.try_add_vote(y)))(BoLocMauThuan())[1] == "nhan"]
    kq.append(f"cap phieu cung ton tai duoc ({len(cap_hop_le)} cap): " + "; ".join(f"{x} + {y}" for x, y in cap_hop_le))
    return kq, bang


def bai_tap():
    kq = ["# MO PHONG CUA SACH (Python): bang va loi giai kiem bang chuong trinh, chep quy tac tu ma Agave v4.5.0.",
          "# Vi du: A=30, B=25, C=20, D=15, E=10, W = 100.", ""]
    bang_kq, bang = bang_mau_thuan()
    kq += bang_kq

    kq += ["", "## Bai tap 1 (kich ban 2): xem ket-qua/kich_ban_2.txt",
           "D bo Skip(8) truoc; khi notar(b) = 55 >= 40, pool cua D phat SafeToNotar(b); D bo NotarizeFallback(b);",
           "b duoc chot cham bang Notarize(b) 75 va Finalize(8) 75 cua A, B, C. D khong bo Finalize (bad_window)."]

    kq += ["", "## Bai tap 2: phan bo phieu vong mot de SafeToNotar(b) thoa nho dieu kien (ii) ma khong thoa (i)",
           "# moi nut chon mot trong: N = Notarize(b), N' = Notarize(b'), S = Skip, - = chua bo phieu"]
    b, b2 = (8, "b"), (8, "b'")
    lua_chon = {"N": N(b), "N'": N(b2), "S": S(8), "-": None}
    thoa = []
    for to_hop in itertools.product(lua_chon, repeat=5):
        notar = sum(CO_PHAN[t] for t, x in zip(NUT, to_hop) if x == "N")
        skip = sum(CO_PHAN[t] for t, x in zip(NUT, to_hop) if x == "S")
        nhan = [t for t, x in zip(NUT, to_hop) if x in ("N'", "S")]         # đã bỏ phiếu, không notarize b
        i = Fraction(notar, TONG_CO_PHAN) >= AN_TOAN_NOTAR_40
        ii = Fraction(notar, TONG_CO_PHAN) >= AN_TOAN_NOTAR_20 and Fraction(notar + skip, TONG_CO_PHAN) >= AN_TOAN_NOTAR_60
        if ii and not i and nhan:
            # kiểm lại bằng lớp BoDemCoPhan trên pool của nút nhận đầu tiên
            p = ConsensusPool(P, (8, P))
            sk = []
            thu_tu = [nhan[0]] + [t for t in NUT if t != nhan[0]]
            for t in thu_tu:
                v = lua_chon[to_hop[NUT.index(t)]]
                if v is not None:
                    sk += p.add_vote(v, t, cua_minh=(t == nhan[0]))[0]
            assert ("SafeToNotar", b) in sk, to_hop
            thoa.append((to_hop, notar, skip, nhan))
    kq.append(f"so phan bo thoa (tren 4^5 = 1024): {len(thoa)}; notar(b) nhan cac gia tri "
              f"{sorted({x[1] for x in thoa})}")
    for to_hop, notar, skip, nhan in [x for x in thoa if "-" not in x[0] and "N'" not in x[0]][:6]:
        kq.append("  " + ", ".join(f"{t}:{x}" for t, x in zip(NUT, to_hop))
                  + f" -> notar(b) = {notar} (>= 20, < 40), skip = {skip}, tong {notar + skip} >= 60; nut nhan su kien: "
                  + "".join(nhan))
    vd = next(x for x in thoa if x[0] == ("S", "N", "S", "S", "S"))
    kq.append(f"loi giai dua vao sach: B notarize b (25); A, C, D, E skip (75): 25 >= 20, 25 < 40, 25 + 75 = 100 >= 60.")

    kq += ["", "## Bai tap 3: NotarizeFallback(b) va Notarize(b) cua cung mot nut, hai thu tu",
           f"NotarizeFallback(b) truoc, Notarize(b) sau: phieu sau la {bang[('NotarizeFallback(b)', 'Notarize(b)')]} "
           "(vote_pool.rs:116)",
           f"Notarize(b) truoc, NotarizeFallback(b) sau: phieu sau la {bang[('Notarize(b)', 'NotarFb(b)')]} "
           "(vote_pool.rs:144-148)",
           "Hai thu tu cho cung ket qua: phieu den sau bi danh Invalid, nguoi gui bi cam ket noi 10 giay; phieu den truoc",
           "van duoc giu. Khac nhau chi o phieu nao duoc dem: thu tu thu nhat giu phieu du phong, thu tu thu hai giu phieu",
           "notarize (duoc tinh vao notar(b) va vao chung chi Notarize/FinalizeFast).",
           f"So sanh: Notarize(b') roi NotarizeFallback(b): {bang[(chr(78) + 'otarize(b' + chr(39) + ')', 'NotarFb(b)')]}; "
           f"phieu NotarizeFallback thu tu: {bang[('3 NotarizeFallback(b1..b3)', 'NotarFb(b)')]}."]

    kq += ["", "## Bai tap 4: neu b co chung chi chot nhanh thi khong khoi b' khac cung slot co chung chi notar-fallback",
           "# kiem bang liet ke tren vi du: tap Byzantine F co co phan < 20 (nut Byzantine bo moi loai phieu, ke ca hai",
           "# phieu notarize); moi nut dung bo dung mot phieu vong mot (Bo de 20) trong N(b), N(b'), Skip."]
    tap_f = [f for r in range(0, 3) for f in itertools.combinations(NUT, r) if sum(CO_PHAN[t] for t in f) < 20]
    xau_nhat = None
    dem_cau_hinh = 0
    for f in tap_f:
        dung = [t for t in NUT if t not in f]
        cp_f = sum(CO_PHAN[t] for t in f)
        for to_hop in itertools.product(("N", "N'", "S"), repeat=len(dung)):
            notar_b = cp_f + sum(CO_PHAN[t] for t, x in zip(dung, to_hop) if x == "N")
            if Fraction(notar_b, TONG_CO_PHAN) < NGUONG_CHUNG_CHI["FinalizeFast"]:
                continue
            dem_cau_hinh += 1
            notar_b2 = cp_f + sum(CO_PHAN[t] for t, x in zip(dung, to_hop) if x == "N'")
            skip = cp_f + sum(CO_PHAN[t] for t, x in zip(dung, to_hop) if x == "S")
            an_toan = (Fraction(notar_b2, TONG_CO_PHAN) >= AN_TOAN_NOTAR_40
                       or (Fraction(notar_b2, TONG_CO_PHAN) >= AN_TOAN_NOTAR_20
                           and Fraction(notar_b2 + skip, TONG_CO_PHAN) >= AN_TOAN_NOTAR_60))
            # nút đúng chỉ bỏ NotarizeFallback(b') khi SafeToNotar(b'); nếu không, phiếu cho b' chỉ gồm notar(b') và F
            tong_b2 = notar_b2 if not an_toan else TONG_CO_PHAN
            ung_vien = (tong_b2, notar_b2, skip, f, to_hop, an_toan)
            if xau_nhat is None or ung_vien[:3] > xau_nhat[:3]:
                xau_nhat = ung_vien
    tong_b2, notar_b2, skip, f, to_hop, an_toan = xau_nhat
    kq.append(f"tap F xet: {[''.join(x) or '(rong)' for x in tap_f]} (co phan {[sum(CO_PHAN[t] for t in x) for x in tap_f]})")
    kq.append(f"so cau hinh co notar(b) >= 80: {dem_cau_hinh}; truong hop xau nhat: F = {''.join(f) or '(rong)'}, "
              f"notar(b') = {notar_b2}, skip = {skip}, SafeToNotar(b') = {'co' if an_toan else 'khong'}; "
              f"co phan toi da cho chung chi NotarizeFallback(b') = {tong_b2} < 60")
    assert not an_toan and tong_b2 < 60
    kq += ["Lap luan tong quat (sach trang, Bo de 21): notar(b) >= 80 va f < 20 nen cac nut dung da notarize b giu hon 60;",
           "phan con lai (ke ca Byzantine) duoi 40, nen notar(b') < 40 va skip + notar(b') < 40 < 60: SafeToNotar(b') khong",
           "the phat o nut dung; phieu cho b' chi con notar(b') va phieu cua Byzantine, tong duoi 40 < 60."]

    kq += ["", "## Bang giao quorum: co phan giao toi thieu cua hai chung chi",
           "# cong thuc: |Q1 giao Q2| >= t1 + t2 - 100; cot 'vi du' la gia tri nho nhat tren moi cap tap con cua A-E dat nguong.",
           "# Co phan Byzantine < 20; trong vi du, tap Byzantine lon nhat la {D} = 15.",
           f"{'cap chung chi':44}{'t1+t2-100':>10}{'vi du':>7}  ket luan"]
    tap_con = [frozenset(x) for r in range(1, 6) for x in itertools.combinations(NUT, r)]

    def cp(s):
        return sum(CO_PHAN[t] for t in s)

    def giao_nho_nhat(t1, t2):
        return min(cp(q1 & q2) for q1 in tap_con if cp(q1) >= t1 for q2 in tap_con if cp(q2) >= t2)

    hang = [("FinalizeFast(b) va Notarize(b')", 80, 60,
             "giao >= 40 > 20: co nut dung bo hai phieu notarize -> trai Bo de 20; khong the cung ton tai"),
            ("FinalizeFast(b) va Skip(s)", 80, 60,
             "phieu skip/skip-fallback can 60 trong khi ngoai nhom dung da notarize b chi con < 40; nut dung da notarize b\n"
             + " " * 63 + "chi bo skip-fallback khi SafeToSkip, ma gia tri do < 40 (Bo de 21.iii)"),
            ("FinalizeFast(b) va NotarizeFallback(b')", 80, 60, "khong the: bai tap 4 (Bo de 21.ii)"),
            ("Notarize(b) va Notarize(b')", 60, 60,
             "giao >= 20 > co phan Byzantine: co nut dung bo hai phieu notarize -> khong the (Bo de 23, 24)"),
            ("Finalize(s) va Skip(s)", 60, 60,
             "giao >= 20: co nut dung vua finalize vua skip/skip-fallback -> trai Bo de 20, 22 (Bo de 26.iii)"),
            ("Finalize(s) va NotarizeFallback(b')", 60, 60,
             "nut dung da finalize da notarize b va khong bo notar-fallback (Bo de 22, 26.ii) -> khong the"),
            ("Notarize(b) va Skip(s)", 60, 60,
             "cung ton tai duoc: nut dung notarize b roi skip-fallback la hop le; khi do khong ai finalize"),
            ("NotarizeFallback(b) va Skip(s)", 60, 60, "cung ton tai duoc (kich ban 3: 75 va 80)"),
            ("NotarizeFallback(b) va NotarizeFallback(b')", 60, 60,
             "cung ton tai duoc; MAX_NOTAR_FALLBACK_BLOCKS = 4 gioi han so khoi nhu vay trong mot slot")]
    for ten, t1, t2, ket_luan in hang:
        kq.append(f"{ten:44}{t1 + t2 - 100:>10}{giao_nho_nhat(t1, t2):>7}  {ket_luan}")
    kq.append(f"vi du giao nho nhat 80/60: ABDE (80) va ACE (60) giao AE = {cp(frozenset('ABDE') & frozenset('ACE'))}; "
              f"60/60: ACE (60) va BCD (60) giao C = {cp(frozenset('ACE') & frozenset('BCD'))}")
    return kq


if __name__ == "__main__":
    che_do = sys.argv[1] if len(sys.argv) > 1 else "1"
    ham = {"1": kich_ban_1, "2": kich_ban_2, "3": kich_ban_3, "bai-tap": bai_tap}[che_do]
    print("\n".join(ham()))
