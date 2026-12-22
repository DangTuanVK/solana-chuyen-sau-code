"""Điều kiện khối cha sẵn sàng (parent-ready): mô phỏng của sách, chép theo ParentReadyTracker của Agave v4.5.0
(agave:votor/src/consensus_pool/parent_ready_tracker.rs: new 66-109, add_notar_fallback_or_stronger 133-170,
add_new_skip 173-237, block_production_parent 263-282, set_root 297-300).

Chương trình không chạy mã Agave. Phần đối chiếu lấy các kiểm thử có sẵn trong chính tệp Rust đó (mod tests, dòng
303-543): mỗi bước của kiểm thử được chép sang Python kèm nguyên văn dòng Rust và số dòng; trước khi chạy, chương trình
mở tệp Rust và so từng dòng, lệch thì dừng. Các phép assert của kiểm thử Rust được chạy trên lớp Python.

Một khối là cặp (slot, block_id); Python so sánh bộ theo slot trước, block_id sau, giống thứ tự Ord suy dẫn của
struct Block (agave:votor-messages/src/consensus_message.rs:89-110)."""
import itertools

from hang_so import SO_KHOI_NOTAR_FALLBACK_TOI_DA, SO_SLOT_MOI_CUA_SO, doc_dong

TEP = "agave:votor/src/consensus_pool/parent_ready_tracker.rs"
KHOI_MAC_DINH = (0, "")          # Block::default(): slot 0, block_id toàn byte 0


class TrangThai:
    """ParentReadyStatus (dòng 48-62)."""

    def __init__(self, skip=False, notar_fallbacks=None, parents_ready=None):
        self.skip = skip
        self.notar_fallbacks = list(notar_fallbacks or [])
        self.parents_ready = list(parents_ready or [])


class ParentReadyTracker:
    def __init__(self, root, parent_ready):                                  # new, dòng 66-109
        slot, parent_block = parent_ready
        assert parent_block[0] < slot
        self.slot_statuses = {parent_block[0]: TrangThai(notar_fallbacks=[parent_block])}
        for s in range(parent_block[0] + 1, slot):
            self.slot_statuses[s] = TrangThai(skip=True, parents_ready=[parent_block])
        self.slot_statuses[slot] = TrangThai(parents_ready=[parent_block])
        self.root = min(parent_block[0], root)
        self.highest_with_parent_ready = max(slot, root)

    def _tt(self, slot):
        return self.slot_statuses.setdefault(slot, TrangThai())

    def add_new_notar_fallback_or_stronger(self, block, events):             # dòng 114-124
        if block[0] <= self.root:
            return
        self.add_notar_fallback_or_stronger(block, events)

    def add_genesis(self, block, events):                                    # dòng 129-131
        self.add_notar_fallback_or_stronger(block, events)

    def add_notar_fallback_or_stronger(self, block, events):                 # dòng 133-170
        status = self._tt(block[0])
        if block in status.notar_fallbacks:
            return
        status.notar_fallbacks.append(block)
        assert len(status.notar_fallbacks) <= SO_KHOI_NOTAR_FALLBACK_TOI_DA, \
            "status.notar_fallbacks.len() <= MAX_NOTAR_FALLBACK_BLOCKS"
        s = block[0] + 1
        while True:                                                          # for s in block.slot + 1 ..
            status = self._tt(s)
            if block not in status.parents_ready:
                status.parents_ready.append(block)
                if s % SO_SLOT_MOI_CUA_SO == 0:
                    events.append(("ParentReady", s, block))
                self.highest_with_parent_ready = max(s, self.highest_with_parent_ready)
            if not status.skip:
                break
            s += 1

    def add_new_skip(self, slot, events):                                    # dòng 173-237
        if slot <= self.root:
            return
        self._tt(slot).skip = True
        future_slots = []
        s = slot + 1
        while True:
            future_slots.append(s)
            if not (s in self.slot_statuses and self.slot_statuses[s].skip):
                break
            s += 1
        truoc = self.slot_statuses.get(max(slot - 1, 0))
        if truoc is None:
            return
        potential_parents = list(truoc.notar_fallbacks)
        if truoc.skip:
            potential_parents += truoc.parents_ready
        if not potential_parents:
            return
        for s in future_slots:
            status = self._tt(s)
            for block in potential_parents:
                if block in status.parents_ready:
                    continue
                status.parents_ready.append(block)
                if s % SO_SLOT_MOI_CUA_SO == 0:
                    events.append(("ParentReady", s, block))
            self.highest_with_parent_ready = max(s, self.highest_with_parent_ready)

    def parent_ready(self, slot, parent):                                    # dòng 240-244 (chỉ có trong kiểm thử)
        return slot in self.slot_statuses and parent in self.slot_statuses[slot].parents_ready

    def block_production_parent(self, slot):                                 # dòng 263-282
        if self.highest_with_parent_ready > slot:
            return ("MissedWindow",)
        ss = self.slot_statuses.get(slot)
        if ss is None or not ss.parents_ready:
            return ("ParentNotReady",)
        return ("Parent", min(ss.parents_ready))

    def has_notar_fallback_or_stronger(self, block):                         # dòng 287-291
        return block[0] in self.slot_statuses and block in self.slot_statuses[block[0]].notar_fallbacks

    def highest_parent_ready(self):                                          # dòng 293-295
        return self.highest_with_parent_ready

    def set_root(self, root):                                                # dòng 297-300
        self.root = root
        self.slot_statuses = {s: v for s, v in self.slot_statuses.items() if s >= root}


# ----------------------------------------------------------------------------------------------------------------------
# Kiểm thử của tệp Rust, chép từng bước: (số dòng, nguyên văn dòng Rust đã bỏ thụt lề, câu lệnh Python tương ứng).
# Ký hiệu trong câu lệnh Python: t = tracker, ev = events, moi(s) = Block::new_unique(s), G = Block::default().
_dem = itertools.count(1)


def moi(slot):
    """Block::new_unique(slot): block_id khác nhau ở mỗi lần gọi."""
    return (slot, f"u{next(_dem):03d}")


def tracker_moi(root_block):
    """new_tracker của mod tests (dòng 311-313): root = slot của khối gốc, parent-ready ban đầu = (slot + 1, khối gốc)."""
    return ParentReadyTracker(root_block[0], (root_block[0] + 1, root_block))


KIEM_THU = {
    "basic": (316, 328, [
        (318, "let genesis = Block::default();", "genesis = G"),
        (319, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (320, "let mut events = vec![];", "ev = []"),
        (322, "for i in 1..2 * NUM_CONSECUTIVE_LEADER_SLOTS.get() as Slot {",
         "for i in range(1, 2 * 4):\n"
         "    block = moi(i)\n"
         "    t.add_new_notar_fallback_or_stronger(block, ev)\n"
         "    assert t.highest_parent_ready() == i + 1\n"
         "    assert t.parent_ready(i + 1, block)"),
        (323, "let block = Block::new_unique(i);", ""),
        (324, "tracker.add_new_notar_fallback_or_stronger(block, &mut events);", ""),
        (325, "assert_eq!(tracker.highest_parent_ready(), i + 1);", ""),
        (326, "assert!(tracker.parent_ready(i + 1, block));", ""),
    ]),
    "skips": (345, 360, [
        (347, "let genesis = Block::default();", "genesis = G"),
        (348, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (349, "let mut events = vec![];", "ev = []"),
        (350, "let block = Block::new_unique(1);", "block = moi(1)"),
        (352, "tracker.add_new_notar_fallback_or_stronger(block, &mut events);",
         "t.add_new_notar_fallback_or_stronger(block, ev)"),
        (353, "tracker.add_new_skip(1, &mut events);", "t.add_new_skip(1, ev)"),
        (354, "tracker.add_new_skip(2, &mut events);", "t.add_new_skip(2, ev)"),
        (355, "tracker.add_new_skip(3, &mut events);", "t.add_new_skip(3, ev)"),
        (357, "assert!(tracker.parent_ready(4, block));", "assert t.parent_ready(4, block)"),
        (358, "assert!(tracker.parent_ready(4, genesis));", "assert t.parent_ready(4, genesis)"),
        (359, "assert_eq!(tracker.highest_parent_ready(), 4);", "assert t.highest_parent_ready() == 4"),
    ]),
    "out_of_order": (363, 380, [
        (365, "let genesis = Block::default();", "genesis = G"),
        (366, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (367, "let mut events = vec![];", "ev = []"),
        (368, "let block = Block::new_unique(1);", "block = moi(1)"),
        (370, "tracker.add_new_skip(3, &mut events);", "t.add_new_skip(3, ev)"),
        (371, "tracker.add_new_skip(2, &mut events);", "t.add_new_skip(2, ev)"),
        (373, "tracker.add_new_notar_fallback_or_stronger(block, &mut events);",
         "t.add_new_notar_fallback_or_stronger(block, ev)"),
        (374, "assert!(tracker.parent_ready(4, block));", "assert t.parent_ready(4, block)"),
        (375, "assert!(!tracker.parent_ready(4, genesis));", "assert not t.parent_ready(4, genesis)"),
        (377, "tracker.add_new_skip(1, &mut events);", "t.add_new_skip(1, ev)"),
        (378, "assert!(tracker.parent_ready(4, block));", "assert t.parent_ready(4, block)"),
        (379, "assert!(tracker.parent_ready(4, genesis));", "assert t.parent_ready(4, genesis)"),
    ]),
    "snapshot_wfsm": (383, 409, [
        (385, "let root_slot = 2147;", "root_slot = 2147"),
        (386, "let root_block = Block::new_unique(root_slot);", "root_block = moi(root_slot)"),
        (387, "let mut tracker = new_tracker(cluster_info, root_block);", "t = tracker_moi(root_block)"),
        (388, "let mut events = vec![];", "ev = []"),
        (390, "assert!(tracker.parent_ready(root_slot + 1, root_block));", "assert t.parent_ready(root_slot + 1, root_block)"),
        (391, "assert_eq!(tracker.highest_parent_ready(), root_slot + 1);", "assert t.highest_parent_ready() == root_slot + 1"),
        (394, "tracker.add_new_skip(root_slot, &mut events);", "t.add_new_skip(root_slot, ev)"),
        (395, "assert!(tracker.parent_ready(root_slot + 1, root_block));", "assert t.parent_ready(root_slot + 1, root_block)"),
        (396, "assert_eq!(tracker.highest_parent_ready(), root_slot + 1);", "assert t.highest_parent_ready() == root_slot + 1"),
        (399, "tracker.add_new_skip(root_slot + 1, &mut events);", "t.add_new_skip(root_slot + 1, ev)"),
        (400, "tracker.add_new_skip(root_slot + 2, &mut events);", "t.add_new_skip(root_slot + 2, ev)"),
        (401, "assert!(tracker.parent_ready(root_slot + 3, root_block));", "assert t.parent_ready(root_slot + 3, root_block)"),
        (402, "assert_eq!(tracker.highest_parent_ready(), root_slot + 3);", "assert t.highest_parent_ready() == root_slot + 3"),
        (404, "let block = Block::new_unique(root_slot + 4);", "block = moi(root_slot + 4)"),
        (405, "tracker.add_new_notar_fallback_or_stronger(block, &mut events);",
         "t.add_new_notar_fallback_or_stronger(block, ev)"),
        (406, "assert!(tracker.parent_ready(root_slot + 3, root_block));", "assert t.parent_ready(root_slot + 3, root_block)"),
        (407, "assert!(tracker.parent_ready(root_slot + 5, block));", "assert t.parent_ready(root_slot + 5, block)"),
        (408, "assert_eq!(tracker.highest_parent_ready(), root_slot + 5);", "assert t.highest_parent_ready() == root_slot + 5"),
    ]),
    "root_notar_fallback_seeds_parent_ready": (412, 440, [
        (414, "let startup_root = Block::default();", "startup_root = G"),
        (415, "let root_slot = 63;", "root_slot = 63"),
        (416, "let migration_genesis = Block::new_unique(root_slot);", "mg = moi(root_slot)"),
        (417, "let mut tracker = new_tracker(cluster_info, startup_root);", "t = tracker_moi(startup_root)"),
        (418, "let mut events = vec![];", "ev = []"),
        (420, "tracker.set_root(root_slot);", "t.set_root(root_slot)"),
        (421, "assert_eq!(", "assert t.block_production_parent(root_slot + 1) == ('ParentNotReady',)"),
        (426, "tracker.add_new_notar_fallback_or_stronger(migration_genesis, &mut events);",
         "t.add_new_notar_fallback_or_stronger(mg, ev)"),
        (427, "assert!(events.is_empty());", "assert ev == []"),
        (428, "assert_eq!(", "assert t.block_production_parent(root_slot + 1) == ('ParentNotReady',)"),
        (433, "tracker.add_genesis(migration_genesis, &mut vec![]);", "t.add_genesis(mg, [])"),
        (434, "assert!(tracker.parent_ready(root_slot + 1, migration_genesis));", "assert t.parent_ready(root_slot + 1, mg)"),
        (435, "assert_eq!(tracker.highest_parent_ready(), root_slot + 1);", "assert t.highest_parent_ready() == root_slot + 1"),
        (436, "assert_eq!(", "assert t.block_production_parent(root_slot + 1) == ('Parent', mg)"),
    ]),
    "restored_parent_ready": (443, 455, [
        (445, "let root_slot = 4;", "root_slot = 4"),
        (446, "let restored = Block::new_unique(13);", "restored = moi(13)"),
        (447, "let tracker = ParentReadyTracker::new(cluster_info, root_slot, (16, restored));",
         "t = ParentReadyTracker(root_slot, (16, restored))"),
        (449, "assert!(tracker.parent_ready(16, restored));", "assert t.parent_ready(16, restored)"),
        (450, "assert_eq!(tracker.highest_parent_ready(), 16);", "assert t.highest_parent_ready() == 16"),
        (451, "assert_eq!(", "assert t.block_production_parent(16) == ('Parent', restored)"),
    ]),
    "highest_parent_ready_out_of_order": (458, 478, [
        (460, "let genesis = Block::default();", "genesis = G"),
        (461, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (462, "let mut events = vec![];", "ev = []"),
        (463, "assert_eq!(tracker.highest_parent_ready(), 1);", "assert t.highest_parent_ready() == 1"),
        (465, "tracker.add_new_skip(2, &mut events);", "t.add_new_skip(2, ev)"),
        (466, "assert_eq!(tracker.highest_parent_ready(), 1);", "assert t.highest_parent_ready() == 1"),
        (468, "tracker.add_new_skip(3, &mut events);", "t.add_new_skip(3, ev)"),
        (469, "assert_eq!(tracker.highest_parent_ready(), 1);", "assert t.highest_parent_ready() == 1"),
        (471, "tracker.add_new_skip(1, &mut events);", "t.add_new_skip(1, ev)"),
        (472, "assert!(tracker.parent_ready(4, genesis));", "assert t.parent_ready(4, genesis)"),
        (473, "assert_eq!(tracker.highest_parent_ready(), 4);", "assert t.highest_parent_ready() == 4"),
        (474, "assert_eq!(", "assert t.block_production_parent(4) == ('Parent', genesis)"),
    ]),
    "missed_window": (481, 509, [
        (483, "let genesis = Block::default();", "genesis = G"),
        (484, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (485, "let mut events = vec![];", "ev = []"),
        (486, "assert_eq!(tracker.highest_parent_ready(), 1);", "assert t.highest_parent_ready() == 1"),
        (487, "assert_eq!(", "assert t.block_production_parent(4) == ('ParentNotReady',)"),
        (492, "tracker.add_new_notar_fallback_or_stronger(Block::new_unique(4), &mut events);",
         "t.add_new_notar_fallback_or_stronger(moi(4), ev)"),
        (493, "assert_eq!(tracker.highest_parent_ready(), 5);", "assert t.highest_parent_ready() == 5"),
        (494, "assert_eq!(", "assert t.block_production_parent(4) == ('MissedWindow',)"),
        (499, "assert_eq!(", "assert t.block_production_parent(8) == ('ParentNotReady',)"),
        (503, "tracker.add_new_notar_fallback_or_stronger(Block::new_unique(64), &mut events);",
         "t.add_new_notar_fallback_or_stronger(moi(64), ev)"),
        (504, "assert_eq!(tracker.highest_parent_ready(), 65);", "assert t.highest_parent_ready() == 65"),
        (505, "assert_eq!(", "assert t.block_production_parent(8) == ('MissedWindow',)"),
    ]),
    "pick_more_skips": (512, 542, [
        (514, "let genesis = Block::default();", "genesis = G"),
        (515, "let mut tracker = new_tracker(cluster_info, genesis);", "t = tracker_moi(genesis)"),
        (516, "let mut events = vec![];", "ev = []"),
        (518, "for i in 1..=10 {",
         "for i in range(1, 11):\n"
         "    t.add_new_skip(i, [])\n"
         "    t.add_new_notar_fallback_or_stronger(moi(i), [])"),
        (519, "tracker.add_new_skip(i, &mut vec![]);", ""),
        (520, "tracker.add_new_notar_fallback_or_stronger(Block::new_unique(i), &mut vec![]);", ""),
        (523, "tracker.add_new_skip(11, &mut events);", "t.add_new_skip(11, ev)"),
        (525, "assert_eq!(12, tracker.highest_parent_ready(),);", "assert t.highest_parent_ready() == 12"),
        (530, "assert!(slot == 12);", "assert all(e[0] == 'ParentReady' and e[1] == 12 for e in ev)"),
        (537, "assert_eq!(parent_readys, (0..=10).collect::<Vec<Slot>>());",
         "assert sorted(e[2][0] for e in ev) == list(range(0, 11))"),
        (538, "assert_eq!(", "assert t.block_production_parent(12) == ('Parent', genesis)"),
    ]),
}
# Kiểm thử mong đợi panic (dòng 330-342): thêm 5 khối khác nhau vào cùng slot 1.
KIEM_THU_PANIC = ("test_too_many_notar_fallback_blocks", 334, 342, [
    (332, 'expected = "assertion failed: status.notar_fallbacks.len() <= MAX_NOTAR_FALLBACK_BLOCKS"', ""),
    (336, "let mut tracker = new_tracker(cluster_info, Block::default());", "t = tracker_moi(G)"),
    (337, "let mut events = vec![];", "ev = []"),
    (339, "for _ in 0..=MAX_NOTAR_FALLBACK_BLOCKS {",
     "for _ in range(0, 4 + 1):\n    t.add_new_notar_fallback_or_stronger(moi(1), ev)"),
    (340, "tracker.add_new_notar_fallback_or_stronger(Block::new_unique(1), &mut events);", ""),
])


def _so_dong_rust(buoc):
    for so_dong, rust, _ in buoc:
        that = doc_dong(TEP, so_dong, so_dong)[0].strip()
        if that != rust:
            raise SystemExit(f"LECH: {TEP}:{so_dong} la {that!r}, chuong trinh chep {rust!r}")


def _viet_khoi(b, ten=None):
    if ten and b in ten:
        return ten[b]
    return f"({b[0]},{b[1] or 'mac-dinh'})"


def chay_kiem_thu(ten, dau, cuoi, buoc):
    dong_fn = doc_dong(TEP, dau, dau)[0].strip()
    if dong_fn != f"fn {ten}() {{":
        raise SystemExit(f"LECH: {TEP}:{dau} la {dong_fn!r}, mong doi fn {ten}()")
    _so_dong_rust(buoc)
    mt = {"G": KHOI_MAC_DINH, "moi": moi, "tracker_moi": tracker_moi, "ParentReadyTracker": ParentReadyTracker}
    so_assert = 0
    for _so_dong, rust, py in buoc:
        if py:
            exec(py, mt)                                         # noqa: S102 (mã do chính tệp này viết)
        so_assert += rust.startswith("assert")
    return mt, so_assert


def in_su_kien(ev, ten_khoi=None):
    return ", ".join(f"ParentReady{{{e[1]}, {_viet_khoi(e[2], ten_khoi)}}}" for e in ev) or "(khong co)"


def vi_du_chuong():
    """Ví dụ của chương: gốc và khối cha p ở slot 7, cửa sổ 8-11, cửa sổ kế tiếp bắt đầu ở slot 12."""
    p, b = (7, "p"), (8, "b")
    ten = {p: "p", b: "b"}
    kq = []

    def tracker():
        return ParentReadyTracker(7, (8, p))

    # (i) cả cửa sổ bị bỏ qua: chứng chỉ skip cho 8, 9, 10, 11 đến theo thứ tự
    t, ev = tracker(), []
    for s in (8, 9, 10, 11):
        t.add_new_skip(s, ev)
    kq.append(("lanh dao hong: Skip(8), Skip(9), Skip(10), Skip(11)", in_su_kien(ev, ten),
               t.block_production_parent(12), t.highest_parent_ready()))
    # (ii) như (i) nhưng chứng chỉ đến ngược thứ tự
    t, ev = tracker(), []
    for s in (11, 10, 9, 8):
        t.add_new_skip(s, ev)
    kq.append(("nhu tren, thu tu den 11, 10, 9, 8", in_su_kien(ev, ten), t.block_production_parent(12),
               t.highest_parent_ready()))
    # (iii) kịch bản 3: notar-fallback cho b ở slot 8, sau đó skip 8, 9, 10, 11
    t, ev = tracker(), []
    t.add_new_notar_fallback_or_stronger(b, ev)
    for s in (8, 9, 10, 11):
        t.add_new_skip(s, ev)
    kq.append(("kich ban 3: NotarizeFallback(b), Skip(8), Skip(9), Skip(10), Skip(11)", in_su_kien(ev, ten),
               t.block_production_parent(12), t.highest_parent_ready()))
    # (iv) như (iii) nhưng không có chứng chỉ skip cho slot 8
    t, ev = tracker(), []
    t.add_new_notar_fallback_or_stronger(b, ev)
    for s in (9, 10, 11):
        t.add_new_skip(s, ev)
    kq.append(("NotarizeFallback(b), Skip(9), Skip(10), Skip(11); khong co Skip(8)", in_su_kien(ev, ten),
               t.block_production_parent(12), t.highest_parent_ready()))
    # (v) bốn khối b8..b11 đều có chứng chỉ notarize: ParentReady{12, b11} ngay khi b11 có chứng chỉ
    t, ev = tracker(), []
    khoi = [(s, f"b{s}") for s in (8, 9, 10, 11)]
    ten.update({k: k[1] for k in khoi})
    for k in khoi:
        t.add_new_notar_fallback_or_stronger(k, ev)
    kq.append(("binh thuong: Notarize(b8), Notarize(b9), Notarize(b10), Notarize(b11)", in_su_kien(ev, ten),
               t.block_production_parent(12), t.highest_parent_ready()))
    # (vi) khối 8 và 9 có chứng chỉ, slot 10 và 11 bị bỏ qua
    t, ev = tracker(), []
    for k in khoi[:2]:
        t.add_new_notar_fallback_or_stronger(k, ev)
    for s in (10, 11):
        t.add_new_skip(s, ev)
    kq.append(("Notarize(b8), Notarize(b9), Skip(10), Skip(11)", in_su_kien(ev, ten),
               t.block_production_parent(12), t.highest_parent_ready()))
    return kq, ten


if __name__ == "__main__":
    print("# Parent-ready: MO PHONG CUA SACH (Python), chep theo agave:votor/src/consensus_pool/parent_ready_tracker.rs")
    print("# (add_notar_fallback_or_stronger 133-170, add_new_skip 173-237, block_production_parent 263-282).")
    print("# Khong chay ma Agave. Cac kiem thu duoi day doc tu mod tests cua chinh tep do: moi buoc duoc so nguyen van")
    print("# voi dong Rust truoc khi chay; phep assert cua Rust duoc chay tren lop Python.")
    print("\n## 1. Kiem thu co san trong tep Rust (ten, dong, so buoc da so, so assert dat)")
    for ten, (dau, cuoi, buoc) in KIEM_THU.items():
        mt, so_assert = chay_kiem_thu(ten, dau, cuoi, buoc)
        print(f"{ten:42} {TEP.split('/')[-1]}:{dau}-{cuoi}  {len(buoc):2} dong da so, {so_assert:2} assert  DAT")
        if ten in ("skips", "out_of_order", "pick_more_skips", "highest_parent_ready_out_of_order"):
            tk = {KHOI_MAC_DINH: "genesis"}
            if "block" in mt:
                tk[mt["block"]] = "block"
            print(f"    su kien: {in_su_kien(mt['ev'], tk) if len(mt['ev']) <= 4 else str(len(mt['ev'])) + ' su kien ParentReady{12, khoi o slot 0..10}'}")
            if ten == "pick_more_skips":
                print(f"    slot cua khoi cha trong 11 su kien: {sorted(e[2][0] for e in mt['ev'])}; "
                      f"block_production_parent(12) = khoi o slot {mt['t'].block_production_parent(12)[1][0]} (nho nhat)")
    ten, dau, cuoi, buoc = KIEM_THU_PANIC
    try:
        chay_kiem_thu(ten, dau, cuoi, buoc)
        raise SystemExit("LECH: kiem thu should_panic khong dung")
    except AssertionError as loi:
        print(f"{ten:42} {TEP.split('/')[-1]}:{dau}-{cuoi}  {len(buoc):2} dong da so, dung o khoi thu 5 cua slot 1  DAT")
        print(f"    assert! that bai nhu mong doi: {loi}")
    print(f"tong: {len(KIEM_THU) + 1} kiem thu cua tep Rust chay lai tren lop Python, tat ca dat")

    print("\n## 2. Vi du cua chuong (goc va khoi cha p o slot 7; ParentReady{8, p} co san; cua so 8-11)")
    kq, ten = vi_du_chuong()
    for mo_ta, su_kien, cha, cao_nhat in kq:
        print(f"- {mo_ta}")
        print(f"    su kien phat ra: {su_kien}")
        cha_viet = cha[0] if len(cha) == 1 else f"Parent({_viet_khoi(cha[1], ten)})"
        print(f"    block_production_parent(12) = {cha_viet}; highest_with_parent_ready = {cao_nhat}")
    print("\nGhi chu: su kien ParentReady chi phat cho slot chia het cho 4 (dong 156, 227). Khi slot 12 co hai ung vien cha")
    print("(b o slot 8 va p o slot 7), block_production_parent lay phan tu nho nhat theo (slot, block_id), tuc p (dong 277).")
