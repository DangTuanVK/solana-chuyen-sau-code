"""Chuỗi PoH thu nhỏ: Python mô phỏng của sách, chép từng phép tính của Poh::hash, Poh::record, Poh::tick
(agave:entry/src/poh.rs:69-117), next_hash_with_signatures (agave:entry/src/entry.rs:411-428),
verify_tick_hash_count (agave:entry/src/entry.rs:630-653) và hash_signatures (agave:entry/src/entry.rs:393-400,
cây Merkle của agave:merkle-tree/src/merkle_tree.rs:112-148).

Tham số thu nhỏ: hashes_per_tick = 4, ticks_per_slot = 2 (mạng chính trước chuyển đổi: 31.250 và 64).
Hạt giống: SHA-256 của chuỗi ASCII "solana chuyen sau ch8". Mixin: SHA-256 của "giao dich 1" và "giao dich 2".
Trong Agave, mixin của một entry là gốc cây Merkle dựng trên các chữ ký của lô giao dịch (hash_transactions); ở đây
mixin là giá trị cố định để tính tay được, và phần cuối tệp tính riêng hash_signatures cho hai chữ ký giả.

Không gọi mạng, không dùng số ngẫu nhiên."""
import hashlib

from hang_so import CHE_DO_TIET_KIEM, nguon

BAM_MOI_TICK = 4
TICK_MOI_SLOT = 2


def H(*manh):
    """solana_sha256_hasher::hashv: SHA-256 trên phép nối các mảnh."""
    h = hashlib.sha256()
    for m in manh:
        h.update(m)
    return h.digest()


HAT_GIONG = H(b"solana chuyen sau ch8")
MIXIN_1 = H(b"giao dich 1")
MIXIN_2 = H(b"giao dich 2")


class Poh:
    """Chép struct Poh (poh.rs:11-18) trừ hai trường thời gian."""

    def __init__(self, bam, bam_moi_tick=None):
        self.hash = bam
        self.num_hashes = 0
        self.hashes_per_tick = CHE_DO_TIET_KIEM if bam_moi_tick is None else bam_moi_tick   # poh.rs:32
        assert self.hashes_per_tick > 1                                                      # poh.rs:33
        self.remaining_hashes_until_tick = self.hashes_per_tick
        self.tick_number = 0
        self.vet = []           # mọi giá trị băm trung gian, để đối chiếu

    def bam(self, toi_da):
        """Poh::hash (poh.rs:69-80): băm tối đa remaining - 1 lần; trả True khi còn đúng một băm trước tick."""
        n = min(self.remaining_hashes_until_tick - 1, toi_da)
        for _ in range(n):
            self.hash = H(self.hash)
            self.vet.append(("bam", self.hash))
        self.num_hashes += n
        self.remaining_hashes_until_tick -= n
        assert self.remaining_hashes_until_tick > 0
        return self.remaining_hashes_until_tick == 1

    def ghi(self, mixin):
        """Poh::record (poh.rs:82-96): trả None khi còn một băm trước tick."""
        if self.remaining_hashes_until_tick == 1:
            return None
        self.hash = H(self.hash, mixin)
        self.vet.append(("ghi", self.hash))
        n = self.num_hashes + 1
        self.num_hashes = 0
        self.remaining_hashes_until_tick -= 1
        return (n, self.hash)

    def tick(self):
        """Poh::tick (poh.rs:98-117): một băm không trộn; ở chế độ tiết kiệm luôn sinh tick."""
        self.hash = H(self.hash)
        self.vet.append(("tick", self.hash))
        self.num_hashes += 1
        self.remaining_hashes_until_tick -= 1
        if self.hashes_per_tick != CHE_DO_TIET_KIEM and self.remaining_hashes_until_tick != 0:
            return None
        n = self.num_hashes
        self.remaining_hashes_until_tick = self.hashes_per_tick
        self.num_hashes = 0
        self.tick_number += 1
        return (n, self.hash)


def bam_ke(bam_dau, num_hashes, mixin):
    """next_hash_with_signatures (entry.rs:411-428); mixin = None nghĩa là entry không có giao dịch (tick)."""
    if num_hashes == 0 and mixin is None:
        return bam_dau
    poh = Poh(bam_dau, None)
    poh.bam(max(num_hashes - 1, 0))          # saturating_sub(1)
    if mixin is None:
        return poh.tick()[1]
    return poh.ghi(mixin)[1]


def kiem_chuoi(bam_dau, cac_entry):
    """EntryVerificationData::verify cho từng entry với băm của entry liền trước (entry.rs:568-595).
    Trả danh sách True/False theo entry; các phép kiểm độc lập nhau nên chạy song song được."""
    kq = []
    truoc = bam_dau
    for num_hashes, bam, mixin in cac_entry:
        kq.append(bam_ke(truoc, num_hashes, mixin) == bam)
        truoc = bam
    return kq


def kiem_so_bam_moi_tick(cac_entry, bam_moi_tick, dem=0):
    """verify_tick_hash_count (entry.rs:630-653). Trả (hợp lệ, bộ đếm còn lại)."""
    if bam_moi_tick == 0:
        return True, dem
    for num_hashes, _bam, mixin in cac_entry:
        dem += num_hashes
        if mixin is None:
            if num_hashes == 0:
                return False, dem
            if dem != bam_moi_tick:
                return False, dem
            dem = 0
    return dem < bam_moi_tick, dem


def kiem_tick_alpenglow(cac_entry):
    """Nhánh Alpenglow của verify_ticks (agave:ledger/src/blockstore_processor.rs:569-580) cộng các phép kiểm số tick
    phía trên với tick_height = max_tick_height - 1 (set_alpenglow_ticks, :2028-2040): khối đủ phải có đúng một tick,
    entry cuối là tick, mọi entry có num_hashes == 1."""
    so_tick = sum(1 for e in cac_entry if e[2] is None)
    if so_tick > 1:
        return "TooManyTicks"
    if so_tick < 1:
        return "TooFewTicks"
    if cac_entry[-1][2] is not None:
        return "TrailingEntry"
    if any(e[0] != 1 for e in cac_entry):
        return "InvalidTickHashCount"
    return "hop le"


def hx(b, n=None):
    return b.hex() if n is None else b.hex()[:n]


def in_bang(cac_entry, loai):
    print("  #  num_hashes  loai   hash")
    for i, ((n, bam, _mx), l) in enumerate(zip(cac_entry, loai), start=1):
        print(f"  {i}  {n:>10}  {l:5}  {hx(bam)}")


def sinh_slot(poh, lich_ghi):
    """Sinh một slot. lich_ghi: {k: [(mixin, tên), ...]}: sau khi slot đã thực hiện k phép băm thì thử ghi các mixin
    đó. Trả (entries, loại, nhật ký). Giữa các lần ghi, vòng lặp gọi hash(1); khi còn một băm trước tick thì gọi tick,
    như PohService::tick_producer. Khi record trả None thì tick trước và ghi lại, như PohRecorder::record
    (agave:poh/src/poh_recorder.rs:446-449)."""
    cac_entry, loai, nhat_ky = [], [], []
    da_bam = 0          # số phép băm của slot đã thực hiện (băm đệm, băm trộn và băm tick)
    so_tick = 0
    cho = {k: list(v) for k, v in lich_ghi.items()}

    def tick():
        nonlocal da_bam, so_tick
        n, bam = poh.tick()
        da_bam += 1
        so_tick += 1
        cac_entry.append((n, bam, None))
        loai.append("tick")

    while so_tick < TICK_MOI_SLOT:
        hang_doi = [x for k in sorted(cho) if k <= da_bam for x in cho.pop(k)]
        while hang_doi:
            mixin, ten = hang_doi[0]
            kq = poh.ghi(mixin)
            if kq is None:
                nhat_ky.append(f"sau {da_bam} bam: record({ten}) tra None (remaining_hashes_until_tick = 1), phai tick truoc")
                tick()
                if so_tick == TICK_MOI_SLOT:
                    nhat_ky.append(f"slot da du {TICK_MOI_SLOT} tick: {ten} khong vao slot nay")
                    return cac_entry, loai, nhat_ky
                continue
            hang_doi.pop(0)
            nhat_ky.append(f"sau {da_bam} bam: record({ten}) -> entry num_hashes = {kq[0]}")
            da_bam += 1
            cac_entry.append((kq[0], kq[1], mixin))
            loai.append(ten)
        if poh.remaining_hashes_until_tick == 1:    # hash() vừa trả True, hoặc lần ghi vừa rồi để lại đúng một băm
            tick()
        else:
            poh.bam(1)
            da_bam += 1
    return cac_entry, loai, nhat_ky


def lat_byte(b, vi_tri=0):
    return b[:vi_tri] + bytes([b[vi_tri] ^ 0x01]) + b[vi_tri + 1:]


if __name__ == "__main__":
    print("# Chuoi PoH thu nho (Python mo phong cua sach; chep Poh::hash/record/tick cua Agave v4.5.0)")
    print(f"hashes_per_tick = {BAM_MOI_TICK}, ticks_per_slot = {TICK_MOI_SLOT}; LOW_POWER_MODE = u64::MAX ({nguon('CHE_DO_TIET_KIEM')})")
    print(f'hat giong h0 = SHA-256("solana chuyen sau ch8") = {hx(HAT_GIONG)}')
    print(f'mixin m1    = SHA-256("giao dich 1")           = {hx(MIXIN_1)}')
    print(f'mixin m2    = SHA-256("giao dich 2")           = {hx(MIXIN_2)}')

    print("\n## 1. Mot slot co mot lan ghi (ghi m1 sau 1 bam)")
    poh = Poh(HAT_GIONG, BAM_MOI_TICK)
    entries, loai, nhat_ky = sinh_slot(poh, {1: [(MIXIN_1, "gd1")]})
    print("tung gia tri bam (h_i la gia tri sau phep bam thu i cua slot):")
    for i, (kieu, bam) in enumerate(poh.vet, start=1):
        phep = {"bam": f"h{i} = H(h{i - 1})", "ghi": f"h{i} = H(h{i - 1} || m1)", "tick": f"h{i} = H(h{i - 1})  [tick]"}[kieu]
        print(f"  {phep:24} = {hx(bam)}")
    for d in nhat_ky:
        print("  " + d)
    in_bang(entries, loai)
    assert [e[0] for e in entries] == [2, 2, 4] and loai == ["gd1", "tick", "tick"]
    assert sum(e[0] for e in entries) == BAM_MOI_TICK * TICK_MOI_SLOT
    print(f"tong num_hashes = {sum(e[0] for e in entries)} = hashes_per_tick x ticks_per_slot; "
          f"blockhash cua slot = hash cua tick cuoi = {hx(entries[-1][1], 16)}..")
    ENTRIES_1 = entries

    print("\n## 2. Thu tuc Kiem tren chuoi vua sinh")
    kq = kiem_chuoi(HAT_GIONG, entries)
    dem_ok, dem = kiem_so_bam_moi_tick(entries, BAM_MOI_TICK)
    print(f"kiem bam tung entry (next_hash_with_signatures): {kq}")
    print(f"kiem so bam moi tick (verify_tick_hash_count, hashes_per_tick = {BAM_MOI_TICK}): {dem_ok}, bo dem con lai {dem}")
    assert all(kq) and dem_ok and dem == 0

    print("\n## 3. Sua mot byte")
    e1, e2, e3 = entries
    print("a) lat bit thap cua byte dau trong hash cua entry 1:")
    hong = [(e1[0], lat_byte(e1[1]), e1[2]), e2, e3]
    kq = kiem_chuoi(HAT_GIONG, hong)
    print(f"   ket qua tung entry: {kq} -> entry 1 sai (bam tinh lai khac hash ghi trong entry), entry 2 sai (bat dau tu hash da sua),"
          f" entry 3 dung (chi phu thuoc hash cua entry 2)")
    assert kq == [False, False, True]
    print("b) lat bit thap cua byte dau trong mixin cua entry 1 (tuc sua chu ky giao dich):")
    hong = [(e1[0], e1[1], lat_byte(e1[2])), e2, e3]
    kq = kiem_chuoi(HAT_GIONG, hong)
    print(f"   ket qua tung entry: {kq} -> chi entry 1 sai")
    assert kq == [False, True, True]
    print("c) doi num_hashes cua entry 2 tu 2 thanh 1:")
    hong = [e1, (1, e2[1], e2[2]), e3]
    kq = kiem_chuoi(HAT_GIONG, hong)
    dem_ok, dem = kiem_so_bam_moi_tick(hong, BAM_MOI_TICK)
    print(f"   kiem bam: {kq}; kiem so bam moi tick: {dem_ok} (bo dem tai tick dau = 3, khac {BAM_MOI_TICK})")
    assert kq == [True, False, True] and not dem_ok
    print("d) bo entry 2 (tick giua slot):")
    hong = [e1, e3]
    kq = kiem_chuoi(HAT_GIONG, hong)
    print(f"   kiem bam: {kq} -> entry 3 sai vi bam bat dau khong con la hash cua entry 2")
    assert kq == [True, False]

    print("\n## 4. record tra None: con mot bam truoc tick")
    poh = Poh(HAT_GIONG, BAM_MOI_TICK)
    print(f"sau khi tao: remaining = {poh.remaining_hashes_until_tick}")
    can_tick = poh.bam(100)
    print(f"hash(100): thuc hien {poh.num_hashes} bam (toi da remaining - 1), remaining = {poh.remaining_hashes_until_tick}, tra {can_tick}")
    assert poh.num_hashes == 3 and can_tick
    print(f"record(m1) -> {poh.ghi(MIXIN_1)}")
    n, bam = poh.tick()
    print(f"tick() -> entry (num_hashes = {n}, hash = {hx(bam, 16)}..), remaining = {poh.remaining_hashes_until_tick}")
    kq = poh.ghi(MIXIN_1)
    print(f"record(m1) -> entry (num_hashes = {kq[0]}, hash = {hx(kq[1], 16)}..), remaining = {poh.remaining_hashes_until_tick}")
    assert n == 4 and kq[0] == 1
    print(f"so lan ghi toi da giua hai tick = hashes_per_tick - 1 = {BAM_MOI_TICK - 1}: ", end="")
    poh = Poh(HAT_GIONG, BAM_MOI_TICK)
    day = [poh.ghi(MIXIN_1) is not None for _ in range(BAM_MOI_TICK)]
    print(f"{BAM_MOI_TICK} lan record lien tiep -> {day}")
    assert day == [True] * (BAM_MOI_TICK - 1) + [False]

    print("\n## 5. Bai tap 1: mot slot co hai lan ghi")
    print("a) ghi m1 sau 1 bam, ghi m2 ngay sau do:")
    poh = Poh(HAT_GIONG, BAM_MOI_TICK)
    entries, loai, nhat_ky = sinh_slot(poh, {1: [(MIXIN_1, "gd1"), (MIXIN_2, "gd2")]})
    for d in nhat_ky:
        print("   " + d)
    in_bang(entries, loai)
    print(f"   sau entry 2: remaining_hashes_until_tick = 1, moi lan record tiep theo tra None cho toi khi tick")
    assert [e[0] for e in entries] == [2, 1, 1, 4] and all(kiem_chuoi(HAT_GIONG, entries))
    assert kiem_so_bam_moi_tick(entries, BAM_MOI_TICK) == (True, 0)
    print("b) ghi m1 sau 2 bam, ghi m2 ngay sau do (m2 gap truong hop None):")
    poh = Poh(HAT_GIONG, BAM_MOI_TICK)
    entries, loai, nhat_ky = sinh_slot(poh, {2: [(MIXIN_1, "gd1"), (MIXIN_2, "gd2")]})
    for d in nhat_ky:
        print("   " + d)
    in_bang(entries, loai)
    assert [e[0] for e in entries] == [3, 1, 1, 3] and loai == ["gd1", "tick", "gd2", "tick"]
    assert all(kiem_chuoi(HAT_GIONG, entries)) and kiem_so_bam_moi_tick(entries, BAM_MOI_TICK) == (True, 0)
    print(f"   tong num_hashes = {sum(e[0] for e in entries)}; kiem bam va kiem so bam moi tick deu dat")

    print("\n## 6. Che do alpentick (sau chuyen doi)")
    print("PohRecorder::enable_alpenglow goi poh.reset(current_hash, None): hashes_per_tick = u64::MAX, moi lan tick() sinh ngay mot tick")
    bat_dau = ENTRIES_1[-1][1]
    print(f"bam bat dau = blockhash cua slot o muc 1 = {hx(bat_dau)}")
    poh = Poh(bat_dau, None)
    entries, loai = [], []
    for mixin, ten in ((MIXIN_1, "gd1"), (MIXIN_2, "gd2")):
        kq = poh.ghi(mixin)
        entries.append((kq[0], kq[1], mixin))
        loai.append(ten)
    n, bam = poh.tick()
    entries.append((n, bam, None))
    loai.append("tick")
    in_bang(entries, loai)
    assert [e[0] for e in entries] == [1, 1, 1]
    print(f"ba phep bam: H(b || m1), H(. || m2), H(.) ; khong co bam dem; tong num_hashes = {sum(e[0] for e in entries)}")
    print(f"kiem bam tung entry: {kiem_chuoi(bat_dau, entries)}; kiem tick kieu Alpenglow: {kiem_tick_alpenglow(entries)}")
    assert all(kiem_chuoi(bat_dau, entries)) and kiem_tick_alpenglow(entries) == "hop le"
    print(f"khoi TowerBFT o muc 1 dua vao phep kiem Alpenglow: {kiem_tick_alpenglow(ENTRIES_1)}")
    print(f"khoi Alpenglow co them mot bam dem (entry dau num_hashes = 2): "
          f"{kiem_tick_alpenglow([(2, entries[0][1], MIXIN_1)] + entries[1:])}")
    print(f"khoi Alpenglow khong co giao dich: mot entry (1, H(b)) = {hx(Poh(bat_dau, None).tick()[1])}")

    print("\n## 7. hash_signatures: mixin that cua Agave la goc Merkle cua cac chu ky")
    ck1 = H(b"chu ky 1") + H(b"chu ky 1, nua sau")
    ck2 = H(b"chu ky 2") + H(b"chu ky 2, nua sau")
    la1, la2 = H(b"\x00", ck1), H(b"\x00", ck2)
    print('chu ky gia 64 byte: ck_i = SHA-256("chu ky i") || SHA-256("chu ky i, nua sau")')
    print(f"la_i = H(0x00 || ck_i); nut = H(0x01 || trai || phai); mot la: goc = la")
    print(f"  mot chu ky  : goc = {hx(la1)}")
    print(f"  hai chu ky  : goc = {hx(H(b'\x01', la1, la2))}")
    la3 = H(b"\x00", ck1)
    print(f"  ba chu ky (ck1, ck2, ck1): la le cuoi tang ghep voi chinh no: goc = "
          f"{hx(H(b'\x01', H(b'\x01', la1, la2), H(b'\x01', la3, la3)))}")
    print("  khong chu ky: Hash::default() (32 byte 0)")
