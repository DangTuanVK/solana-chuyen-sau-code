"""Tháp phiếu của TowerBFT: Python mô phỏng của sách, chép TowerVoteState::process_next_vote_slot,
pop_expired_votes, double_lockouts (agave:core/src/consensus/tower_vote_state.rs:36-84), Lockout::lockout,
last_locked_out_slot, is_locked_out_at_slot (sdk:vote-interface/src/state/mod.rs:80-96), Tower::is_locked_out
(agave:core/src/consensus.rs:831-860, lược phép kiểm is_recent) và credits_for_vote_at_index
(agave:programs/vote/src/vote_state/handler.rs:447-476).

Không gọi mạng, không dùng số ngẫu nhiên. Các ví dụ: phiếu 1, 2, 3, 4 và 9; bài tập 2; 32 phiếu liên tiếp;
bài toán 1 (đổi nhánh); bảng vote credit theo độ trễ; đối chiếu bảng của docs.anza.xyz."""
from hang_so import CREDIT_AN_HAN, CREDIT_TOI_DA, DO_SAU_NGUONG, KHOA_BAN_DAU, THAP_TOI_DA, nguon


class Phieu:
    """Lockout { slot, confirmation_count }."""

    def __init__(self, slot, conf=1):
        self.slot = slot
        self.conf = conf

    def khoa(self):                       # Lockout::lockout: 2^min(conf, 31)
        return KHOA_BAN_DAU ** min(self.conf, THAP_TOI_DA)

    def het_han(self):                    # Lockout::last_locked_out_slot
        return self.slot + self.khoa()

    def con_khoa_tai(self, slot):         # Lockout::is_locked_out_at_slot: het_han >= slot
        return self.het_han() >= slot


class Thap:
    """TowerVoteState { votes: VecDeque<Lockout>, root_slot }. votes[0] là phiếu cũ nhất (đáy tháp)."""

    def __init__(self):
        self.phieu = []
        self.goc = None

    def sao(self):
        t = Thap()
        t.phieu = [Phieu(p.slot, p.conf) for p in self.phieu]
        t.goc = self.goc
        return t

    def bo_phieu(self, slot):
        """process_next_vote_slot. Trả (số phiếu bị gỡ, gốc mới hoặc None, các vị trí tăng conf)."""
        if self.phieu and slot <= self.phieu[-1].slot:          # bỏ qua phiếu không mới hơn phiếu cuối
            return 0, None, []
        da_go = self.go_het_han(slot)
        goc_moi = None
        if len(self.phieu) == THAP_TOI_DA:                      # tháp đầy: phiếu đáy thành gốc
            goc_moi = self.phieu.pop(0).slot
            self.goc = goc_moi
        self.phieu.append(Phieu(slot))
        return da_go, goc_moi, self.nhan_doi()

    def go_het_han(self, slot):
        """pop_expired_votes: gỡ từ đỉnh, dừng ở phiếu đầu tiên còn khóa."""
        da_go = []
        while self.phieu and not self.phieu[-1].con_khoa_tai(slot):
            da_go.append(self.phieu.pop().slot)
        return da_go

    def nhan_doi(self):
        """double_lockouts: phiếu ở vị trí i (từ đáy) tăng conf khi độ sâu tháp > i + conf."""
        do_sau = len(self.phieu)
        tang = []
        for i, p in enumerate(self.phieu):
            if do_sau > i + p.conf:
                p.conf += 1
                tang.append(i)
        return tang

    def phieu_thu(self, vi_tri):          # nth_recent_lockout: 0 là đỉnh
        i = len(self.phieu) - (vi_tri + 1)
        return self.phieu[i] if i >= 0 else None

    def bi_khoa(self, slot, to_tien):
        """Tower::is_locked_out (không kể is_recent): thêm thử phiếu cho slot; còn phiếu nào không phải tổ tiên của slot
        thì bị khóa."""
        thu = self.sao()
        thu.bo_phieu(slot)
        return any(p.slot != slot and p.slot not in to_tien for p in thu.phieu)

    def viet(self):
        return "[" + ",".join(f"({p.slot},{p.conf})" for p in self.phieu) + "]"

    def bang(self, thut=2):
        print(" " * thut + "vi tri  slot  conf   khoa  het han")
        for i, p in enumerate(self.phieu):
            print(" " * thut + f"{i:>6}  {p.slot:>4}  {p.conf:>4}  {p.khoa():>5}  {p.het_han():>7}")


def chay(thap, cac_slot, in_bang=True):
    for s in cac_slot:
        da_go, goc_moi, tang = thap.bo_phieu(s)
        ghi = [f"go {da_go}" if da_go else "khong go phieu nao"]
        if goc_moi is not None:
            ghi.append(f"goc moi = {goc_moi}")
        ghi.append(f"tang conf o vi tri {tang}" if tang else "khong phieu nao tang conf")
        print(f"phieu {s}: {'; '.join(ghi)} -> {thap.viet()}, goc = {thap.goc}")
        if in_bang:
            thap.bang()


def credit(do_tre):
    """credits_for_vote_at_index với latency = do_tre (u8)."""
    if do_tre == 0:
        return 1
    hieu = do_tre - CREDIT_AN_HAN
    if hieu <= 0:
        return CREDIT_TOI_DA
    con = CREDIT_TOI_DA - hieu
    return con if con > 0 else 1


if __name__ == "__main__":
    print("# Thap phieu TowerBFT (Python mo phong cua sach; chep tower_vote_state.rs:36-84 cua Agave v4.5.0)")
    print(f"MAX_LOCKOUT_HISTORY = {THAP_TOI_DA} ({nguon('THAP_TOI_DA')}); INITIAL_LOCKOUT = {KHOA_BAN_DAU} ({nguon('KHOA_BAN_DAU')})")
    print("phieu viet (slot, conf); khoa = 2^conf slot; het han = slot + khoa; phieu con khoa tai slot s khi het han >= s")

    print("\n## 1. Phieu 1, 2, 3, 4 va 9")
    t = Thap()
    chay(t, [1, 2, 3, 4])
    assert t.viet() == "[(1,4),(2,3),(3,2),(4,1)]" and [p.het_han() for p in t.phieu] == [17, 10, 7, 6]
    THAP_4 = t.sao()
    chay(t, [9])
    assert t.viet() == "[(1,4),(2,3),(9,1)]" and [p.het_han() for p in t.phieu] == [17, 10, 11]
    print("giai thich phieu 9: phieu 4 het han tai 6 < 9 va phieu 3 het han tai 7 < 9 bi go; phieu 2 het han tai 10 >= 9 con lai;")
    print("  do sau 3: vi tri 0: 3 > 0 + 4 sai; vi tri 1: 3 > 1 + 3 sai; vi tri 2: 3 > 2 + 1 sai -> khong phieu nao tang conf")

    print("\n## 2. Bai tap 2: tu thap [(1,4),(2,3),(3,2),(4,1)] bo phieu 5, 6, 7, 8")
    t = THAP_4.sao()
    for s in (5, 6, 7, 8):
        chay(t, [s], in_bang=False)
        print(f"  phieu day: slot {t.phieu[0].slot}, conf {t.phieu[0].conf}, het han {t.phieu[0].het_han()}")
    assert t.viet() == "[(1,8),(2,7),(3,6),(4,5),(5,4),(6,3),(7,2),(8,1)]"
    t.bang()

    print("\n## 3. Doi chieu bang cua docs.anza.xyz (src/implemented-proposals/tower-bft.md:53-95): phieu 1, 2, 3, 4, 9, 10, 11, 18")
    t = Thap()
    for s in (1, 2, 3, 4):
        t.bo_phieu(s)
    chay(t, [9, 10, 11, 18], in_bang=False)
    assert t.viet() == "[(1,5),(2,4),(18,1)]" and [p.het_han() for p in t.phieu] == [33, 18, 20]
    print("  khop bang cuoi cua tai lieu: slot 18 khoa 2 het han 20; slot 2 khoa 16 het han 18; slot 1 khoa 32 het han 33")

    print("\n## 4. 32 phieu lien tiep")
    t = Thap()
    for s in range(1, THAP_TOI_DA + 1):
        da_go, goc_moi, _ = t.bo_phieu(s)
        assert not da_go and goc_moi is None
    print(f"sau phieu {THAP_TOI_DA}: {len(t.phieu)} phieu, goc = {t.goc}; day (slot {t.phieu[0].slot}, conf {t.phieu[0].conf}), "
          f"dinh (slot {t.phieu[-1].slot}, conf {t.phieu[-1].conf})")
    da_go, goc_moi, _ = t.bo_phieu(THAP_TOI_DA + 1)
    print(f"phieu {THAP_TOI_DA + 1}: goc moi = {goc_moi}; thap con {len(t.phieu)} phieu; day (slot {t.phieu[0].slot}, conf "
          f"{t.phieu[0].conf}, khoa 2^{min(t.phieu[0].conf, THAP_TOI_DA)} = {t.phieu[0].khoa()}), dinh (slot {t.phieu[-1].slot}, conf {t.phieu[-1].conf})")
    assert goc_moi == 1 and len(t.phieu) == THAP_TOI_DA and (t.phieu[0].slot, t.phieu[0].conf) == (2, THAP_TOI_DA)
    da_go, goc_moi, _ = t.bo_phieu(THAP_TOI_DA + 2)
    print(f"phieu {THAP_TOI_DA + 2}: goc moi = {goc_moi}; day (slot {t.phieu[0].slot}, conf {t.phieu[0].conf})")
    print(f"slot s thanh goc khi trinh xac thuc bo phieu cho slot s + {THAP_TOI_DA} (phieu thu {THAP_TOI_DA + 1} ke tu s)")
    print(f"phieu o do sau {DO_SAU_NGUONG} (nth_recent_lockout({DO_SAU_NGUONG}), dem tu 0 o dinh) cua thap nay: slot "
          f"{t.phieu_thu(DO_SAU_NGUONG).slot}, conf {t.phieu_thu(DO_SAU_NGUONG).conf}, khoa {t.phieu_thu(DO_SAU_NGUONG).khoa()} slot")

    print("\n## 5. Bai toan 1: da bo phieu 1, 2, 3, 4; nhanh khac tach tu slot 2")
    t = THAP_4.sao()
    print(f"thap: {t.viet()}; het han: {[p.het_han() for p in t.phieu]}")
    print("nhanh moi: cac khoi co to tien {1, 2}, khong chua slot 3 va 4")
    som_nhat = None
    for s in range(5, 20):
        khoa = t.bi_khoa(s, to_tien={1, 2})
        thu = t.sao()
        thu.bo_phieu(s)
        print(f"  slot {s:>2} tren nhanh moi: thap thu = {thu.viet():36} -> {'bi khoa' if khoa else 'khong bi khoa'}")
        if not khoa and som_nhat is None:
            som_nhat = s
            break
    assert som_nhat == 8
    print(f"slot som nhat duoc bo phieu tren nhanh moi: {som_nhat} (phieu 4 het han tai 6, phieu 3 het han tai 7; can slot > 7)")
    t.bo_phieu(som_nhat)
    print(f"thap sau phieu {som_nhat}: {t.viet()}; het han: {[p.het_han() for p in t.phieu]}")
    t.bang()
    assert t.viet() == "[(1,4),(2,3),(8,1)]"
    print("ghi chu: khong bi khoa moi la mot trong bon dieu kien; doi nhanh con can bang chung co hon 38% co phan bi khoa tren nhanh khac")
    print("  (make_check_switch_threshold_decision, agave:core/src/consensus.rs:963) va nguong 2/3 o do sau 8")
    print("neu nhanh moi tach tu slot 1 (to tien {1}): ", end="")
    t = THAP_4.sao()
    for s in range(5, 40):
        if not t.bi_khoa(s, to_tien={1}):
            print(f"slot som nhat = {s} (phieu 2 het han tai 10)")
            assert s == 11
            break

    print("\n## 6. Vote credit theo do tre (credits_for_vote_at_index)")
    print(f"VOTE_CREDITS_GRACE_SLOTS = {CREDIT_AN_HAN} ({nguon('CREDIT_AN_HAN')}); VOTE_CREDITS_MAXIMUM_PER_SLOT = {CREDIT_TOI_DA} ({nguon('CREDIT_TOI_DA')})")
    print("do tre = slot cua khoi chua phieu - slot duoc bo phieu, chan tren 255 (compute_vote_latency, handler.rs:691-693)")
    print("do tre | credit")
    for d in list(range(0, 21)) + [255]:
        print(f"  {d:>4} | {credit(d):>2}")
    assert [credit(d) for d in (1, 2, 3, 10, 16, 17, 18, 255)] == [16, 16, 15, 8, 2, 1, 1, 1] and credit(0) == 1
    print("do tre 0 chi co o phieu luu tu phien ban chua ghi do tre: 1 credit")
    toi_da = f"{432_000 * CREDIT_TOI_DA:,}".replace(",", ".")
    print(f"mot epoch 432.000 slot, bo phieu moi slot voi do tre 1 hoac 2: toi da {toi_da} credit")
