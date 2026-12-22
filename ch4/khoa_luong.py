"""Mô phỏng khóa tài khoản theo luồng của bộ lập lịch và hàm chọn luồng, trên ví dụ 5 giao dịch của chương 4.

ĐÂY LÀ MÔ PHỎNG CỦA SÁCH viết theo mã, không phải mã Agave chạy (bản chạy mã thật: khoa_luong.rs). Nguồn:
  agave/scheduling-utils/src/thread_aware_account_locks.rs
    :20, :377-436   ThreadSet(u64): tập bit luồng; any, only, only_one_contained, contained_threads_iter
    :438-           ThreadSetIterator: duyệt bit từ thấp lên cao (trailing_zeros), tức chỉ số luồng tăng dần
    :23-43          AccountWriteLocks {thread_id, lock_count}, AccountReadLocks {thread_set, lock_counts}
    :89-106         try_lock_accounts: giao tập luồng của mọi tài khoản, giao với allowed_threads,
                    gọi thread_selector, sau đó khóa
    :123-139        accounts_schedulable_threads: dừng ngay khi giao rỗng (lỗi MultipleConflicts)
    :177-213        schedulable_threads: bốn trạng thái khóa x (đọc, ghi)
    :217-340        write_lock_account, write_unlock_account, read_lock_account, read_unlock_account
  agave/core/src/banking_stage/transaction_scheduler/scheduler_common.rs
    :144-163        select_thread: min_by theo (CU đang gom + CU đang bay, số giao dịch đang gom + đang bay);
                    Iterator::min_by của Rust trả phần tử ĐẦU TIÊN khi hòa, nên hòa thì lấy luồng chỉ số nhỏ nhất
  agave/core/src/banking_stage/transaction_scheduler/greedy_scheduler.rs
    :251-294        try_schedule_transaction: danh sách khóa gồm mọi khóa của giao dịch (ghi hay đọc theo
                    is_writable) cộng các khóa đọc ngầm (implicit_read_locks)
    :384            TEST_TRANSACTION_COST = 5.000 (chi phí mỗi giao dịch trong kiểm thử, dùng lại ở đây)

Ví dụ của chương dùng tên tài khoản trừu tượng A, B, C, D và lược bỏ người trả phí (một khóa ghi riêng của
từng giao dịch) cùng địa chỉ chương trình (khóa đọc); biến thể 2 thêm lại hai loại khóa này để cho thấy
kết quả không đổi. Không dùng mạng.

Chạy: python3 khoa_luong.py > ket-qua/khoa_luong_mo_phong.txt"""

SO_LUONG_TOI_DA = 64            # MAX_THREADS = u64::BITS, thread_aware_account_locks.rs:11
CHI_PHI_VI_DU = 5_000           # TEST_TRANSACTION_COST, greedy_scheduler.rs:384


class NhieuXungDot(Exception):
    """TryLockError::MultipleConflicts: giao các tập luồng của các tài khoản là rỗng."""


class LuongKhongChoPhep(Exception):
    """TryLockError::ThreadNotAllowed: tập luồng khóa được không giao với allowed_threads."""


def tap_moi(so_luong):
    return frozenset(range(so_luong))


class KhoaTheoLuong:
    """Bản Python của ThreadAwareAccountLocks. Tập luồng biểu diễn bằng frozenset thay cho bit."""

    def __init__(self, so_luong):
        assert 0 < so_luong <= SO_LUONG_TOI_DA
        self.so_luong = so_luong
        self.ghi = {}       # tài khoản -> [luồng, số khóa ghi]
        self.doc = {}       # tài khoản -> {luồng: số khóa đọc}

    def luong_khoa_duoc(self, tk, ghi):
        """schedulable_threads::<WRITE>(account)."""
        kg, kd = self.ghi.get(tk), self.doc.get(tk)
        if kg is None and kd is None:                       # chưa khóa
            return tap_moi(self.so_luong)
        if kg is None:                                      # chỉ có khóa đọc
            if not ghi:
                return tap_moi(self.so_luong)
            return frozenset(kd) if len(kd) == 1 else frozenset()
        if kd is None:                                      # chỉ có khóa ghi
            return frozenset([kg[0]])
        assert list(kd) == [kg[0]]                          # vừa ghi vừa đọc: cùng một luồng
        return frozenset(kd)

    def giao(self, khoa):
        """accounts_schedulable_threads: trả (tập giao, chi tiết từng tài khoản); None nếu giao rỗng."""
        tap = tap_moi(self.so_luong)
        chi_tiet = []
        for tk, ghi in khoa:
            rieng = self.luong_khoa_duoc(tk, ghi)
            tap &= rieng
            chi_tiet.append((tk, ghi, rieng))
            if not tap:
                return None, chi_tiet
        return tap, chi_tiet

    def thu_khoa(self, khoa, cho_phep, chon_luong):
        """try_lock_accounts. Trả (luồng, chi tiết, tập khóa được, tập sau khi giao với cho_phep)."""
        tap, chi_tiet = self.giao(khoa)
        if tap is None:
            raise NhieuXungDot(chi_tiet)
        tap2 = tap & cho_phep
        if not tap2:
            raise LuongKhongChoPhep((chi_tiet, tap))
        luong = chon_luong(tap2)
        for tk, ghi in khoa:
            if ghi:
                if tk in self.doc:
                    assert list(self.doc[tk]) == [luong]
                if tk in self.ghi:
                    assert self.ghi[tk][0] == luong
                    self.ghi[tk][1] += 1
                else:
                    self.ghi[tk] = [luong, 1]
            else:
                if tk in self.ghi:
                    assert self.ghi[tk][0] == luong
                d = self.doc.setdefault(tk, {})
                d[luong] = d.get(luong, 0) + 1
        return luong, chi_tiet, tap, tap2

    def mo_khoa(self, khoa, luong):
        """unlock_accounts: giảm bộ đếm, xóa mục khi về 0."""
        for tk, ghi in khoa:
            if ghi:
                assert self.ghi[tk][0] == luong
                self.ghi[tk][1] -= 1
                if self.ghi[tk][1] == 0:
                    del self.ghi[tk]
            else:
                self.doc[tk][luong] -= 1
                if self.doc[tk][luong] == 0:
                    del self.doc[tk][luong]
                    if not self.doc[tk]:
                        del self.doc[tk]

    def bang(self):
        dong = []
        for tk in sorted(set(self.ghi) | set(self.doc)):
            phan = []
            if tk in self.ghi:
                phan.append(f"ghi: luong {self.ghi[tk][0]} x{self.ghi[tk][1]}")
            if tk in self.doc:
                phan.append("doc: " + ", ".join(f"luong {t} x{n}" for t, n in sorted(self.doc[tk].items())))
            dong.append(f"{tk} [{'; '.join(phan)}]")
        return "  ".join(dong) if dong else "(khong co khoa)"


def chon_luong(tap, cu_dang_gom, cu_dang_bay, gd_dang_gom, gd_dang_bay):
    """select_thread: duyệt luồng theo chỉ số tăng dần, lấy luồng có (CU, số giao dịch) nhỏ nhất;
    hòa cả hai thì giữ luồng gặp trước. min() của Python cũng trả phần tử đầu tiên khi hòa."""
    return min(sorted(tap), key=lambda t: (cu_dang_gom[t] + cu_dang_bay[t], gd_dang_gom[t] + gd_dang_bay[t]))


def viet_tap(tap):
    return "{" + ", ".join(str(t) for t in sorted(tap)) + "}" if tap else "{}"


def viet_khoa(khoa):
    ghi = ", ".join(tk for tk, g in khoa if g)
    doc = ", ".join(tk for tk, g in khoa if not g)
    return " ".join(x for x in (f"ghi {ghi}" if ghi else "", f"doc {doc}" if doc else "") if x)


def gd(ghi="", doc=""):
    tach = lambda s: [x for x in s.replace(",", " ").split() if x]  # noqa: E731
    return [(tk, True) for tk in tach(ghi)] + [(tk, False) for tk in tach(doc)]


def chay(ten, so_luong, giao_dich, muc_tieu_cu_moi_luong=None, chi_phi=CHI_PHI_VI_DU):
    """Một lượt lập lịch trên hàng đã xếp theo ưu tiên giảm dần. Mọi giao dịch nằm trong lô đang gom
    (chưa gửi cho worker), nên CU đang bay bằng 0. muc_tieu_cu_moi_luong: luồng đạt mức này bị loại khỏi
    tập luồng cho phép (greedy_scheduler.rs:209-218); None nghĩa là không bao giờ đạt."""
    print(f"-- {ten}: {so_luong} luong, moi giao dich {chi_phi} CU"
          + (f", muc tieu {muc_tieu_cu_moi_luong} CU moi luong" if muc_tieu_cu_moi_luong else ""))
    kh = KhoaTheoLuong(so_luong)
    cu = [0] * so_luong
    so_gd = [0] * so_luong
    bay = [0] * so_luong
    cho_phep = tap_moi(so_luong)
    ket_qua = {}
    ket = []
    for ten_gd, khoa in giao_dich:
        if not cho_phep:
            print(f"{ten_gd}: khong con luong nao cho phep, vong lap dung")
            break
        try:
            luong, chi_tiet, tap, tap2 = kh.thu_khoa(
                khoa, cho_phep, lambda t: chon_luong(t, cu, bay, so_gd, bay))
        except NhieuXungDot as loi:
            chi_tiet = loi.args[0]
            print(f"{ten_gd} ({viet_khoa(khoa)}): "
                  + "; ".join(f"{tk} {'ghi' if g else 'doc'} -> {viet_tap(r)}" for tk, g, r in chi_tiet)
                  + " | giao = {} -> MultipleConflicts, giao dich o lai hang")
            ket_qua[ten_gd] = "MultipleConflicts"
            ket.append(ten_gd)
            continue
        except LuongKhongChoPhep as loi:
            chi_tiet, tap = loi.args[0]
            print(f"{ten_gd} ({viet_khoa(khoa)}): "
                  + "; ".join(f"{tk} {'ghi' if g else 'doc'} -> {viet_tap(r)}" for tk, g, r in chi_tiet)
                  + f" | giao = {viet_tap(tap)}, cho phep = {viet_tap(cho_phep)} -> ThreadNotAllowed, giao dich o lai hang")
            ket_qua[ten_gd] = "ThreadNotAllowed"
            ket.append(ten_gd)
            continue
        ung_vien = ", ".join(f"luong {t}: ({cu[t]} CU, {so_gd[t]} gd)" for t in sorted(tap2))
        cu[luong] += chi_phi
        so_gd[luong] += 1
        ket_qua[ten_gd] = luong
        print(f"{ten_gd} ({viet_khoa(khoa)}): "
              + "; ".join(f"{tk} {'ghi' if g else 'doc'} -> {viet_tap(r)}" for tk, g, r in chi_tiet)
              + f" | giao = {viet_tap(tap)}, cho phep = {viet_tap(cho_phep)} | {ung_vien} -> luong {luong}")
        print(f"    bang khoa: {kh.bang()}")
        print(f"    CU dang gom: {cu}")
        if muc_tieu_cu_moi_luong is not None and cu[luong] >= muc_tieu_cu_moi_luong:
            cho_phep = cho_phep - {luong}
            print(f"    luong {luong} dat muc tieu {muc_tieu_cu_moi_luong} CU: loai khoi tap cho phep, con {viet_tap(cho_phep)}")
    print("ket qua: " + ", ".join(f"{k} -> {'luong ' + str(v) if isinstance(v, int) else v}" for k, v in ket_qua.items()))
    if ket:
        print(f"bi ket, day lai vao hang cho vong sau: {', '.join(ket)}")
    print()
    return kh, ket_qua


VI_DU = [("T1", gd("A")), ("T2", gd("A B")), ("T3", gd("B C")), ("T4", gd(doc="C")), ("T5", gd("D"))]


def chinh():
    print("# mo phong cua sach theo ma Agave v4.5.0 (thread_aware_account_locks.rs, scheduler_common.rs:144-163); khong phai ma Agave chay")
    print()
    print("== 1. Bang tap luong khoa duoc theo trang thai cua mot tai khoan (2 luong; luong dang giu khoa la luong 1)")
    truong_hop = [
        ("chua khoa", lambda k: None),
        ("chi khoa doc, mot luong (1)", lambda k: k.thu_khoa(gd(doc="X"), frozenset([1]), min)),
        ("chi khoa doc, hai luong (0, 1)", lambda k: (k.thu_khoa(gd(doc="X"), frozenset([0]), min),
                                                     k.thu_khoa(gd(doc="X"), frozenset([1]), min))),
        ("khoa ghi boi luong 1", lambda k: k.thu_khoa(gd("X"), frozenset([1]), min)),
        ("khoa ghi va khoa doc boi luong 1", lambda k: (k.thu_khoa(gd("X"), frozenset([1]), min),
                                                       k.thu_khoa(gd(doc="X"), frozenset([1]), min))),
    ]
    print(f"{'trang thai cua tai khoan X':<36} {'xin doc':<10} {'xin ghi':<10}")
    for ten, dung in truong_hop:
        k = KhoaTheoLuong(2)
        dung(k)
        print(f"{ten:<36} {viet_tap(k.luong_khoa_duoc('X', False)):<10} {viet_tap(k.luong_khoa_duoc('X', True)):<10}")
    print()

    print("== 2. Vi du xuyen suot: 5 giao dich theo uu tien giam dan")
    kh, kq = chay("vi du chinh", 2, VI_DU)
    assert kq == {"T1": 0, "T2": 0, "T3": 0, "T4": 0, "T5": 1}
    print("mo khoa khi lo cua luong 0 (T1-T4) hoan tat (SchedulingCommon::complete_batch, scheduler_common.rs:306-322):")
    for ten_gd, khoa in VI_DU[:4]:
        kh.mo_khoa(khoa, 0)
    print(f"    bang khoa: {kh.bang()}")
    print()

    print("== 3. Bien the")
    day_du = [(ten, [(f"P{i}", True)] + khoa + [("ChuongTrinh", False)]) for i, (ten, khoa) in enumerate(VI_DU, 1)]
    _, kq2 = chay("bien the 1: them nguoi tra phi rieng P1..P5 (khoa ghi) va dia chi chuong trinh chung (khoa doc)", 2, day_du)
    assert kq2 == kq
    chay("bien the 2: T4 ghi D thay vi doc C", 2,
         [VI_DU[0], VI_DU[1], VI_DU[2], ("T4", gd("D")), VI_DU[4]])
    _, kq4 = chay("bien the 3: vi du chinh voi 4 luong", 4, VI_DU)
    assert kq4 == {"T1": 0, "T2": 0, "T3": 0, "T4": 0, "T5": 1}
    chay("bien the 4: MultipleConflicts do hai khoa ghi nam o hai luong", 2,
         [("U1", gd("A")), ("U2", gd("B")), ("U3", gd("A B")), ("U4", gd("C"))])
    chay("bien the 5: MultipleConflicts do khoa doc nam o hai luong", 2,
         [("V1", gd("A", "C")), ("V2", gd("B", "C")), ("V3", gd("C")), ("V4", gd(doc="C"))])
    chay("bien the 6: ThreadNotAllowed khi luong 0 da dat muc tieu CU", 2, VI_DU, muc_tieu_cu_moi_luong=10_000)
    chay("bien the 7: T1 va T5 doi cho (T5 uu tien cao nhat)", 2,
         [VI_DU[4], VI_DU[0], VI_DU[1], VI_DU[2], VI_DU[3]])


if __name__ == "__main__":
    chinh()
