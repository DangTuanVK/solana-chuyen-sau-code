"""Mô phỏng việc khóa tài khoản cho một lô giao dịch (SIMD-0083).

ĐÂY LÀ MÔ PHỎNG CỦA SÁCH viết theo mã, không phải mã Agave chạy. Nguồn:
  agave/accounts-db/src/account_locks.rs:36-39    AccountLocks: hai bảng đếm write_locks, readonly_locks
  agave/accounts-db/src/account_locks.rs:45-63    try_lock_transaction_batch: pha kiểm, sau đó pha khóa
  agave/accounts-db/src/account_locks.rs:79-94    can_lock_accounts (lỗi AccountInUse)
  agave/accounts-db/src/account_locks.rs:116-124  can_read_lock, can_write_lock
  agave/accounts-db/src/account_locks.rs:126-162  lock_*, unlock_* (bộ đếm; xóa mục khi về 0)
  agave/accounts-db/src/account_locks.rs:166-177  validate_account_locks (TooManyAccountLocks, AccountLoadedTwice)
  agave/accounts-db/src/accounts.rs:460-482       Accounts::lock_accounts: kiểm giới hạn trước khi gọi try_lock_transaction_batch
  agave/runtime/src/bank.rs:3884-3903             giới hạn theo phiên bản: 64; V1 lên 96 khi cổng SIMD-0596 bật
  agave/runtime/src/bank.rs:3948-3962             giao dịch trùng băm message trong cùng lô: AlreadyProcessed

Không dùng mạng. Chạy: python3 khoa_lo.py > ket-qua/khoa_lo.txt"""

GIOI_HAN_MAC_DINH = 64          # DEFAULT_TX_ACCOUNT_LOCKS, account_locks.rs:14
GIOI_HAN_V1_KHI_CONG_BAT = 96   # bank.rs:3897, cổng increase_tx_v1_account_lock_limit (chưa đăng ký trên mạng chính)


class KhoaTaiKhoan:
    """Bản Python của AccountLocks: hai dict đếm."""

    def __init__(self):
        self.khoa_ghi = {}
        self.khoa_doc = {}

    # --- account_locks.rs:116-124
    def doc_duoc(self, k):
        return self.khoa_ghi.get(k, 0) == 0

    def ghi_duoc(self, k):
        return self.khoa_doc.get(k, 0) == 0 and self.khoa_ghi.get(k, 0) == 0

    # --- account_locks.rs:79-94
    def khoa_duoc(self, khoa):
        for k, ghi in khoa:
            if ghi:
                if not self.ghi_duoc(k):
                    return "AccountInUse"
            elif not self.doc_duoc(k):
                return "AccountInUse"
        return None

    # --- account_locks.rs:96-104, 126-132
    def khoa(self, khoa):
        for k, ghi in khoa:
            bang = self.khoa_ghi if ghi else self.khoa_doc
            bang[k] = bang.get(k, 0) + 1

    # --- account_locks.rs:69-77, 134-162
    def nha(self, khoa):
        for k, ghi in khoa:
            bang = self.khoa_ghi if ghi else self.khoa_doc
            bang[k] -= 1
            if bang[k] == 0:
                del bang[k]

    # --- account_locks.rs:45-63
    def thu_khoa_lo(self, lo):
        """lo: danh sách (danh sách khóa, lỗi có sẵn hoặc None). Trả danh sách kết quả 'Ok' hoặc tên lỗi."""
        # Pha 1: so từng giao dịch với các khóa ĐANG GIỮ; chưa khóa gì nên các giao dịch
        # trong cùng lô không được so với nhau.
        ket_qua = []
        for khoa, loi in lo:
            if loi is None:
                loi = self.khoa_duoc(khoa)
            ket_qua.append(loi)
        # Pha 2: khóa cho mọi giao dịch còn hợp lệ.
        for (khoa, _), loi in zip(lo, ket_qua):
            if loi is None:
                self.khoa(khoa)
        return [loi or "Ok" for loi in ket_qua]

    def trang_thai(self):
        ghi = ", ".join(f"{k}:{v}" for k, v in sorted(self.khoa_ghi.items())) or "-"
        doc = ", ".join(f"{k}:{v}" for k, v in sorted(self.khoa_doc.items())) or "-"
        return f"khoa ghi {{{ghi}}}  khoa doc {{{doc}}}"


def kiem_gioi_han(khoa, gioi_han):
    """validate_account_locks (account_locks.rs:166-177): đếm trước, kiểm trùng sau."""
    ten = [k for k, _ in khoa]
    if len(ten) > gioi_han:
        return "TooManyAccountLocks"
    if len(set(ten)) != len(ten):
        return "AccountLoadedTwice"
    return None


def gd(ghi="", doc=""):
    """Giao dịch viết gọn: gd(ghi="A B", doc="P") là danh sách [(A, True), (B, True), (P, False)]."""
    return [(k, True) for k in ghi.split()] + [(k, False) for k in doc.split()]


def mo_ta(khoa):
    if len(khoa) > 6:
        return f"{'ghi' if khoa[0][1] else 'doc'} {khoa[0][0]} .. {khoa[-1][0]} ({len(khoa)} khoa)"
    return " ".join(("ghi " if g else "doc ") + k for k, g in khoa)


def chay_lo(kh, ten_lo, giao_dich, gioi_han=GIOI_HAN_MAC_DINH):
    """Như Accounts::lock_accounts: kiểm giới hạn từng giao dịch trước khi thử khóa cả lô."""
    lo = [(khoa, kiem_gioi_han(khoa, gioi_han)) for _, khoa in giao_dich]
    kq = kh.thu_khoa_lo(lo)
    print(f"{ten_lo}:")
    for (ten, khoa), r in zip(giao_dich, kq):
        print(f"  {ten}: {mo_ta(khoa):<26} -> {r}")
    print(f"  sau lo: {kh.trang_thai()}")
    return kq


def nha_lo(kh, ten_lo, giao_dich, kq):
    """Accounts::unlock_accounts (accounts.rs:485-501): chỉ nhả khóa của giao dịch đã khóa được."""
    for (_, khoa), r in zip(giao_dich, kq):
        if r == "Ok":
            kh.nha(khoa)
    print(f"nha khoa {ten_lo}: {kh.trang_thai()}")


print("# Mo phong cua sach theo agave/accounts-db/src/account_locks.rs (Agave v4.5.0); khong phai ma Agave chay.")
print()
print("== 1. Hai giao dich cung lo cung ghi A; lo sau ghi A khi lo truoc chua nha khoa")
kh = KhoaTaiKhoan()
lo1 = [("T1", gd(ghi="A", doc="P")), ("T2", gd(ghi="A B", doc="P"))]
kq1 = chay_lo(kh, "lo 1", lo1)
assert kq1 == ["Ok", "Ok"] and kh.khoa_ghi["A"] == 2
lo2 = [("T3", gd(ghi="A")), ("T4", gd(doc="A")), ("T5", gd(ghi="C", doc="P")), ("T6", gd(ghi="P"))]
kq2 = chay_lo(kh, "lo 2 (lo 1 con giu khoa)", lo2)
assert kq2 == ["AccountInUse", "AccountInUse", "Ok", "AccountInUse"]
print("  T3: ghi-ghi voi lo 1; T4: doc-ghi voi lo 1; T5: doc-doc tren P duoc phep; T6: ghi-doc tren P")
nha_lo(kh, "lo 1", lo1, kq1)
lo3 = [("T3", gd(ghi="A")), ("T6", gd(ghi="P"))]
kq3 = chay_lo(kh, "lo 3 (lo 1 da nha, lo 2 con giu C va P)", lo3)
assert kq3 == ["Ok", "AccountInUse"]
nha_lo(kh, "lo 2", lo2, kq2)
nha_lo(kh, "lo 3", lo3, kq3)
assert not kh.khoa_ghi and not kh.khoa_doc
print()

print("== 2. Bon to hop doc/ghi: cung lo va khac lo")
print(f"{'giao dich truoc':<16} {'giao dich sau':<14} {'cung lo':<22} khac lo (lo truoc con giu khoa)")
for truoc, sau in [("doc X", "doc X"), ("doc X", "ghi X"), ("ghi X", "doc X"), ("ghi X", "ghi X")]:
    def tach(s):
        return gd(ghi="X") if s.startswith("ghi") else gd(doc="X")
    k1 = KhoaTaiKhoan()
    cung = k1.thu_khoa_lo([(tach(truoc), None), (tach(sau), None)])
    k2 = KhoaTaiKhoan()
    k2.thu_khoa_lo([(tach(truoc), None)])
    khac = k2.thu_khoa_lo([(tach(sau), None)])
    print(f"{truoc:<16} {sau:<14} {cung[0] + ', ' + cung[1]:<22} {khac[0]}")
print("Trong cung lo, moi to hop deu khoa duoc; thu tu thuc thi trong lo giu tinh dung (chuong 4).")
print()

print("== 3. Mot giao dich bi tu choi khong anh huong giao dich khac cua lo")
kh = KhoaTaiKhoan()
kq = chay_lo(kh, "lo a", [("U1", gd(ghi="A"))])
kq = chay_lo(kh, "lo b", [("U2", gd(ghi="A D")), ("U3", gd(ghi="D")), ("U4", gd(doc="D"))])
assert kq == ["AccountInUse", "Ok", "Ok"] and kh.khoa_ghi.get("D") == 1
print("  U2 bi tu choi vi A; U2 khong de lai khoa nao tren D (pha khoa chi chay cho giao dich qua pha kiem).")
print()

print("== 4. Gioi han so tai khoan va khoa trung (validate_account_locks)")
kh = KhoaTaiKhoan()
for so in (64, 65):
    khoa = [(f"K{i}", i == 0) for i in range(so)]
    loi = kiem_gioi_han(khoa, GIOI_HAN_MAC_DINH)
    print(f"giao dich {so} tai khoan, gioi han {GIOI_HAN_MAC_DINH}: {loi or 'Ok'}")
trung = gd(ghi="A", doc="B A")
print(f"giao dich lap lai mot khoa ({mo_ta(trung)}): {kiem_gioi_han(trung, GIOI_HAN_MAC_DINH)}")
trung_va_dai = [(f"K{i % 3}", False) for i in range(65)]
print(f"giao dich 65 muc co khoa trung: {kiem_gioi_han(trung_va_dai, GIOI_HAN_MAC_DINH)} (dem truoc, kiem trung sau)")
v1 = [(f"K{i}", i == 0) for i in range(80)]
print(f"giao dich V1 co 80 dia chi (qua duoc sanitize vi toi da 96): gioi han {GIOI_HAN_MAC_DINH} hien hanh -> "
      f"{kiem_gioi_han(v1, GIOI_HAN_MAC_DINH)}; gioi han {GIOI_HAN_V1_KHI_CONG_BAT} neu cong SIMD-0596 bat -> "
      f"{kiem_gioi_han(v1, GIOI_HAN_V1_KHI_CONG_BAT) or 'Ok'}")
kq = chay_lo(kh, "lo co mot giao dich vuot gioi han", [("Q1", [(f"K{i}", True) for i in range(65)]), ("Q2", gd(ghi="K0"))])
assert kq == ["TooManyAccountLocks", "Ok"]
print()

print("== 5. Bo dem: 3 giao dich cung lo cung ghi A va cung doc P")
kh = KhoaTaiKhoan()
# mỗi giao dịch ghi thêm một tài khoản riêng: ba giao dịch giống hệt nhau sẽ trùng băm message
# và bị loại bằng AlreadyProcessed trước khi tới bước khóa (bank.rs:3948-3962)
lo = [(f"W{i}", gd(ghi=f"A X{i}", doc="P")) for i in range(1, 4)]
kq = chay_lo(kh, "lo", lo)
for i, ((ten, khoa), r) in enumerate(zip(lo, kq), start=1):
    kh.nha(khoa)
    print(f"  nha {ten}: {kh.trang_thai()}")
assert not kh.khoa_ghi and not kh.khoa_doc
