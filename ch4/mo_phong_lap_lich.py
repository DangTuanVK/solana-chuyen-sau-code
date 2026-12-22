"""Mô phỏng một slot của lãnh đạo: bộ lập lịch tham lam, khóa theo luồng, worker và CostTracker.

ĐÂY LÀ MÔ HÌNH CỦA SÁCH, KHÔNG PHẢI SỐ ĐO. Các quy tắc chép từ mã Agave v4.5.0; thời gian thực thi, tập
giao dịch và nhịp vòng lặp là giả định, liệt kê ở dưới và in lại ở đầu tệp kết quả.

Quy tắc chép từ mã (tệp:dòng trong agave/):
  GreedyScheduler::schedule       core/src/banking_stage/transaction_scheduler/greedy_scheduler.rs:83-240
      trừ CU đang bay khỏi ngân sách (:90-96); mục tiêu mỗi luồng = 15.000.000 / số luồng (:102); loại luồng có
      CU đang bay >= mục tiêu (:104-112); vòng lặp lấy giao dịch ưu tiên cao nhất, thử khóa, giao dịch bị kẹt
      (MultipleConflicts, ThreadNotAllowed) vào danh sách chờ và KHÔNG giữ khóa (:166-173); gửi lô của mọi
      luồng khi một lô sắp vượt byte mục tiêu, đạt 64 giao dịch hoặc đủ byte (:181-205); loại luồng đạt mục
      tiêu (:209-218); gửi các lô còn lại và trả giao dịch bị kẹt về hàng (:223-231).
  select_thread                   .../scheduler_common.rs:144-163 (xem khoa_luong.py)
  try_receive_completed           .../scheduler_common.rs:238-302: mở khóa theo luồng khi lô hoàn tất; giao dịch
      retryable quay lại hàng ngay hoặc bị giữ tới bank kế tiếp (transaction_state_container.rs:76-97).
  CostPacer::scheduling_budget    .../scheduler_controller.rs:587-605 (xem ngan_sach.py)
  CostTracker::try_add_cost       cost-model/src/cost_tracker.rs:236-302; update_cost :305-320; remove_cost :352-367
  Consumer                        core/src/banking_stage/consumer.rs:197-276: dự trữ chi phí theo CU yêu cầu, thực
      thi, ghi, cam kết, sau đó sửa chi phí về CU đã dùng; lỗi giới hạn chi phí là retryable không ngay (:303-330);
      ghi thất bại thì mọi giao dịch đã xử lý là retryable ngay và không cam kết (:468-489).
  block_timeout                   core/src/block_creation_loop.rs:465-470: slot đầu cửa sổ ngừng ghi ở 144 ms.

Giả định của mô hình (không có trong mã):
  G1. Một luồng worker thực thi V đơn vị tính toán mỗi micro giây; thời gian của một lô = tổng CU đã dùng / V.
      V = 30 là hằng COMPUTE_UNIT_TO_US_RATIO của Agave (cost-model/src/block_cost_limits.rs:8); V = 200 là một
      máy giả định nhanh hơn, đưa vào để giới hạn khối và giới hạn tài khoản có dịp chạm tới.
  G2. Dự trữ chi phí, khóa, ghi và cam kết không tốn thời gian; không có trễ kênh.
  G3. Vòng lặp của bộ lập lịch chạy mỗi 0,5 ms; bank được phát hiện tại t = 0 trùng block_timer; mô phỏng dừng
      ở t = 144 ms; lô chưa thực thi xong lúc đó không được ghi.
  G4. Hàng chờ đầy sẵn 4.000 giao dịch sinh bằng hạt cố định: 1 chữ ký; khóa ghi gồm người trả phí riêng và một
      tài khoản (tài khoản nóng X hoặc tài khoản riêng); 59 byte dữ liệu lệnh; giới hạn CU yêu cầu 100.000,
      200.000 hoặc 300.000; CU đã dùng bằng 40%-100% giới hạn; giới hạn nạp 256 KiB và nạp đủ; giá CU ngẫu nhiên
      0-100.000 micro-lamport; 400 byte mỗi giao dịch. Giao dịch thứ i ghi X khi số ngẫu nhiên riêng h_i < tỉ lệ,
      nên tập giao dịch nóng ở tỉ lệ thấp là tập con của tập ở tỉ lệ cao.
  G5. Không có giao dịch mới tới trong slot; không có lỗi thực thi; giới hạn 10 MiB byte entry không chạm tới.

Chạy: python3 mo_phong_lap_lich.py > ket-qua/mo_phong.txt   (ghi thêm ket-qua/mo_phong.csv cho pgfplots)"""
import heapq
import os
import random
import sys

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "ch3"))
from phi import chia_phi, phi_uu_tien  # noqa: E402

import hang_so as hs  # noqa: E402
from chi_phi_uu_tien import chi_phi, uu_tien  # noqa: E402
from hang_so import cham  # noqa: E402
from khoa_luong import (KhoaTheoLuong, LuongKhongChoPhep, NhieuXungDot, VI_DU, chon_luong, tap_moi)  # noqa: E402
from ngan_sach import ngan_sach, thoi_gian_rai, thoi_han  # noqa: E402

HAT = 4                                   # hạt của bộ sinh số ngẫu nhiên
SO_GD = 4_000
NHIP_US = 500                             # G3
BYTE_GD = 400                             # G4
NAP = 256 * 1024
TK_NONG = "X"
MUC_TIEU_BYTE = hs.BYTE_SHRED_DU_LIEU * hs.SHRED_MOI_LO_FEC * 15 // 100


class GioiHanKhoi(Exception):
    pass


class GioiHanTaiKhoan(Exception):
    pass


class TheoDoiChiPhi:
    """Bản Python của CostTracker (không có phần byte cấp phát: giao dịch của mô hình không cấp phát)."""

    def __init__(self, gh_tk, gh_khoi):
        self.gh_tk, self.gh_khoi = gh_tk, gh_khoi
        self.khoi = 0
        self.tk = {}

    def thu_them(self, cp, tk_ghi):
        if self.khoi + cp > self.gh_khoi:
            raise GioiHanKhoi()
        if cp > self.gh_tk:
            raise GioiHanTaiKhoan()
        da_cong = []
        for k in tk_ghi:
            moi = self.tk.get(k, 0) + cp
            if moi > self.gh_tk:
                for k2 in da_cong:                          # roll_back_applied_costs
                    self.tk[k2] -= cp
                    if self.tk[k2] == 0:
                        del self.tk[k2]
                raise GioiHanTaiKhoan()
            self.tk[k] = moi
            da_cong.append(k)
        self.khoi += cp

    def sua(self, cu, moi, tk_ghi):                         # update_cost
        self.khoi += moi - cu
        for k in tk_ghi:
            self.tk[k] += moi - cu

    def bo(self, cp, tk_ghi):                               # remove_cost
        self.sua(cp, 0, tk_ghi)
        for k in tk_ghi:
            if self.tk[k] == 0:
                del self.tk[k]


class GiaoDich:
    __slots__ = ("ma", "uu_tien", "cp_du_tru", "cp_that", "cu_dung", "khoa", "ghi", "byte", "nong")

    def __init__(self, ma, ut, cp_du_tru, cp_that, cu_dung, khoa, byte, nong):
        self.ma, self.uu_tien, self.cp_du_tru, self.cp_that, self.cu_dung = ma, ut, cp_du_tru, cp_that, cu_dung
        self.khoa, self.byte, self.nong = khoa, byte, nong
        self.ghi = [k for k, g in khoa if g]


def sinh_giao_dich(ti_le_nong, so_gd=SO_GD, hat=HAT):
    """G4. Cùng hạt cho mọi tỉ lệ: chỉ tập giao dịch ghi X thay đổi."""
    rng = random.Random(hat)
    ds = []
    for i in range(so_gd):
        gioi_han = rng.choice((100_000, 200_000, 300_000))
        cu_dung = int(gioi_han * rng.uniform(0.4, 1.0))
        gia = rng.randrange(0, 100_001)
        h = rng.random()
        nong = h < ti_le_nong
        _, cp_du_tru = chi_phi(1, 2, 59, gioi_han, NAP)
        _, cp_that = chi_phi(1, 2, 59, cu_dung, NAP)
        _, nhan = chia_phi(5_000, phi_uu_tien(gia, gioi_han))
        khoa = [(f"P{i}", True), (TK_NONG if nong else f"R{i}", True), ("ChuongTrinh", False)]
        ds.append(GiaoDich(i, uu_tien(nhan, cp_du_tru), cp_du_tru, cp_that, cu_dung, khoa, BYTE_GD, nong))
    return ds


class MoPhong:
    def __init__(self, giao_dich, so_luong, toc_do, ms_slot=200, han_us=None, in_vet=False):
        self.so_luong, self.toc_do = so_luong, toc_do
        self.gh_tk, self.gh_khoi, _ = hs.gioi_han(ms_slot, True)
        self.t_rai = thoi_gian_rai(ms_slot)[1]
        self.han_us = thoi_han(0, ms_slot) * 1000 if han_us is None else han_us
        self.muc_tieu_luong = (hs.MAX_BLOCK_UNITS // 4) // so_luong
        self.cp = TheoDoiChiPhi(self.gh_tk, self.gh_khoi)
        self.khoa = KhoaTheoLuong(so_luong)
        # hàng ưu tiên: ưu tiên cao trước, cùng ưu tiên thì đến trước (TransactionPriorityId::cmp)
        self.hang = [(-g.uu_tien, g.ma, g) for g in giao_dich]
        heapq.heapify(self.hang)
        self.lo_gom = [[] for _ in range(so_luong)]         # Batches: lô đang gom của từng luồng
        self.cu_gom = [0] * so_luong
        self.byte_gom = [hs.ENTRY_OVERHEAD] * so_luong
        self.cu_bay = [0] * so_luong                        # InFlightTracker
        self.gd_bay = [0] * so_luong
        self.kenh = [[] for _ in range(so_luong)]           # kênh tới worker: danh sách (lúc gửi, lô)
        self.dang_chay = [None] * so_luong                  # (lúc xong, lô, các giao dịch đã dự trữ, bị từ chối)
        self.ranh_tu = [0] * so_luong
        self.xong = []                                      # FinishedConsumeWork chờ bộ lập lịch nhận
        self.giu = []                                       # held_transactions: chờ bank kế tiếp
        self.cam_ket = []                                   # (lúc xong, luồng, giao dịch)
        self.dem = {"MultipleConflicts": 0, "ThreadNotAllowed": 0, "gh_khoi": 0, "gh_tk": 0,
                    "khong_kip": 0, "vong": 0, "lo": 0}
        self.cu_luong = [0] * so_luong
        self.ban_us = [0] * so_luong
        self.in_vet = in_vet

    # ---------- worker ----------
    def _su_kien_ke(self, t):
        """Sự kiện sớm nhất không muộn hơn t: (thời điểm, luồng, 'xong' | 'bat dau')."""
        tot = None
        for i in range(self.so_luong):
            if self.dang_chay[i] is not None:
                ung = (self.dang_chay[i][0], i, "xong")
            elif self.kenh[i]:
                ung = (max(self.ranh_tu[i], self.kenh[i][0][0]), i, "bat dau")
            else:
                continue
            if ung[0] <= t and (tot is None or ung < tot):
                tot = ung
        return tot

    def chay_worker(self, t):
        while True:
            sk = self._su_kien_ke(t)
            if sk is None:
                return
            luc, i, loai = sk
            if loai == "bat dau":
                _, lo = self.kenh[i].pop(0)
                nhan, tu_choi = [], []
                for g in lo:                                # select_and_accumulate_transaction_costs
                    try:
                        self.cp.thu_them(g.cp_du_tru, g.ghi)
                        nhan.append(g)
                    except GioiHanKhoi:
                        self.dem["gh_khoi"] += 1
                        tu_choi.append(g)
                    except GioiHanTaiKhoan:
                        self.dem["gh_tk"] += 1
                        tu_choi.append(g)
                thoi_gian = sum(g.cu_dung for g in nhan) // self.toc_do     # G1
                self.dang_chay[i] = (luc + thoi_gian, lo, nhan, tu_choi, luc)
            else:
                luc_xong, lo, nhan, tu_choi, luc_dau = self.dang_chay[i]
                self.dang_chay[i] = None
                self.ranh_tu[i] = luc_xong
                thu_lai = []
                if luc_xong <= self.han_us:                 # ghi được: cam kết, sửa chi phí về số thật
                    for g in nhan:
                        self.cp.sua(g.cp_du_tru, g.cp_that, g.ghi)
                        self.cam_ket.append((luc_xong, i, g))
                        self.cu_luong[i] += g.cu_dung
                    self.ban_us[i] += luc_xong - luc_dau
                else:                                       # kênh ghi đã đóng: không cam kết, trả chi phí
                    for g in nhan:
                        self.cp.bo(g.cp_du_tru, g.ghi)
                    self.dem["khong_kip"] += len(nhan)
                    thu_lai = list(nhan)
                    self.ban_us[i] += max(self.han_us - luc_dau, 0)
                self.xong.append((luc_xong, i, lo, thu_lai, tu_choi))

    # ---------- bộ lập lịch ----------
    def nhan_hoan_tat(self, t):
        con = []
        for muc in self.xong:
            luc, i, lo, thu_lai, tu_choi = muc
            if luc > t:
                con.append(muc)
                continue
            for g in lo:                                    # complete_batch: mở khóa theo luồng
                self.khoa.mo_khoa(g.khoa, i)
            self.cu_bay[i] -= sum(g.cp_du_tru for g in lo)
            self.gd_bay[i] -= len(lo)
            for g in thu_lai:                               # immediately_retryable
                heapq.heappush(self.hang, (-g.uu_tien, g.ma, g))
            self.giu.extend(tu_choi)                        # chờ bank kế tiếp
        self.xong = con

    def gui_lo(self, t):
        """send_batches: gửi lô đang gom của mọi luồng."""
        for i in range(self.so_luong):
            if not self.lo_gom[i]:
                continue
            self.kenh[i].append((t, self.lo_gom[i]))
            self.cu_bay[i] += self.cu_gom[i]
            self.gd_bay[i] += len(self.lo_gom[i])
            self.dem["lo"] += 1
            self.lo_gom[i], self.cu_gom[i], self.byte_gom[i] = [], 0, hs.ENTRY_OVERHEAD

    def lap_lich(self, t):
        t_ms = t // 1000
        _, ngan = ngan_sach(t_ms, self.gh_khoi, self.t_rai, self.cp.khoi)
        ngan = max(ngan - sum(self.cu_bay), 0)
        cho_phep = frozenset(i for i in range(self.so_luong)
                             if len(self.kenh[i]) < hs.DUNG_LUONG_KENH_WORKER and self.cu_bay[i] < self.muc_tieu_luong)
        if not cho_phep:
            return
        ket, da_quet = [], 0
        while ngan > 0 and da_quet < hs.QUET_TOI_DA and cho_phep and self.hang:
            _, _, g = heapq.heappop(self.hang)
            da_quet += 1
            try:
                i, _, _, _ = self.khoa.thu_khoa(
                    g.khoa, cho_phep,
                    lambda tap: chon_luong(tap, self.cu_gom, self.cu_bay, [len(x) for x in self.lo_gom], self.gd_bay))
            except NhieuXungDot:
                self.dem["MultipleConflicts"] += 1
                ket.append(g)
                continue
            except LuongKhongChoPhep:
                self.dem["ThreadNotAllowed"] += 1
                ket.append(g)
                continue
            if self.byte_gom[i] + g.byte > MUC_TIEU_BYTE:
                self.gui_lo(t)
            self.lo_gom[i].append(g)
            self.cu_gom[i] += g.cp_du_tru
            self.byte_gom[i] += g.byte
            ngan = max(ngan - g.cp_du_tru, 0)
            if self.in_vet:
                print(f"    t = {t / 1000:.1f} ms: giao dich {g.ma} -> luong {i}")
            if len(self.lo_gom[i]) >= hs.GD_MOI_LO or self.byte_gom[i] >= MUC_TIEU_BYTE:
                self.gui_lo(t)
            if self.cu_bay[i] + self.cu_gom[i] >= self.muc_tieu_luong:
                cho_phep = cho_phep - {i}
                if not cho_phep:
                    break
        self.gui_lo(t)
        for g in ket:                                       # push_ids_into_queue(unschedulables)
            heapq.heappush(self.hang, (-g.uu_tien, g.ma, g))

    def chay(self):
        t = 0
        while t <= self.han_us:
            self.chay_worker(t)
            self.nhan_hoan_tat(t)
            if t < self.han_us:
                self.lap_lich(t)
            self.dem["vong"] += 1
            t += NHIP_US
        self.chay_worker(self.han_us)
        # lô đang chạy lúc hết hạn không được ghi: trả phần chi phí đã dự trữ
        for i in range(self.so_luong):
            if self.dang_chay[i] is not None:
                _, _, nhan, _, luc_dau = self.dang_chay[i]
                for g in nhan:
                    self.cp.bo(g.cp_du_tru, g.ghi)
                self.dem["khong_kip"] += len(nhan)
                self.ban_us[i] += max(self.han_us - luc_dau, 0)
        return self


def tom_tat(mp, giao_dich):
    ck = [g for _, _, g in mp.cam_ket]
    ma_ck = {g.ma for g in ck}
    chua = [g for g in giao_dich if g.ma not in ma_ck]
    cao_nhat_chua = max((g.uu_tien for g in chua), default=0)
    return {
        "so_gd": len(ck),
        "so_gd_nong": sum(1 for g in ck if g.nong),
        "cu": sum(g.cu_dung for g in ck),
        "chi_phi": mp.cp.khoi,
        "chi_phi_nong": mp.cp.tk.get(TK_NONG, 0),
        "cu_luong": list(mp.cu_luong),
        "ban": [100 * b / mp.han_us for b in mp.ban_us],
        "vuot": sum(1 for g in ck if g.uu_tien < cao_nhat_chua),
        "dem": dict(mp.dem),
        "con_trong_hang": len(mp.hang), "bi_giu": len(mp.giu),
    }


def kiem_vi_du():
    """Ví dụ 5 giao dịch của chương chạy qua cùng bộ máy: 2 luồng, mỗi giao dịch 5.000 CU."""
    gd = [GiaoDich(i + 1, 100 - i, 5_000, 5_000, 5_000, khoa, 200, False) for i, (_, khoa) in enumerate(VI_DU)]
    mp = MoPhong(gd, 2, 30).chay()
    kq = {f"T{g.ma}": luong for _, luong, g in mp.cam_ket}
    thu_tu = [(luc, f"T{g.ma}", luong) for luc, luong, g in mp.cam_ket]
    assert kq == {"T1": 0, "T2": 0, "T3": 0, "T4": 0, "T5": 1}, kq
    print("kiem bo may tren vi du 5 giao dich (2 luong, 5.000 CU moi giao dich, V = 30): "
          + ", ".join(f"{ten} -> luong {luong}" for ten, luong in sorted(kq.items())))
    print("  ngan sach tai t = 0 la 0 CU nen khong giao dich nao duoc lap lich o vong dau; vong t = 1 ms co "
          f"{cham(ngan_sach(1, mp.gh_khoi, mp.t_rai)[0])} CU")
    print("  luc cam ket (ms): " + ", ".join(f"{ten} luong {luong} {luc / 1000:.3f}" for luc, ten, luong in sorted(thu_tu)))


def chinh():
    gh_tk, gh_khoi, _ = hs.gioi_han(200, True)
    print("# MO HINH CUA SACH, KHONG PHAI SO DO. Quy tac lap lich, khoa va gioi han chep tu ma Agave v4.5.0;")
    print("# thoi gian thuc thi va tap giao dich la gia dinh (G1-G5 trong docstring cua mo_phong_lap_lich.py):")
    print(f"#   G1 moi luong thuc thi V CU moi micro giay (V = 30: hang COMPUTE_UNIT_TO_US_RATIO; V = 200: may gia dinh nhanh hon)")
    print(f"#   G2 du tru, khoa, ghi, cam ket khong ton thoi gian; G3 vong lap lich moi {NHIP_US / 1000} ms, slot dau cua so, ngung ghi o {thoi_han(0, 200)} ms")
    print(f"#   G4 {cham(SO_GD)} giao dich co san, hat {HAT}: gioi han CU 100.000/200.000/300.000, dung 40-100%, {BYTE_GD} byte, mot tai khoan ghi ngoai nguoi tra phi")
    print("#   G5 khong co giao dich moi toi, khong co loi thuc thi")
    print(f"# gioi han: khoi {cham(gh_khoi)}; moi tai khoan ghi {cham(gh_tk)}; muc tieu CU dang bay {cham(hs.MAX_BLOCK_UNITS // 4)}; "
          f"T rai = {thoi_gian_rai(200)[1]} ms; byte muc tieu moi lo {cham(MUC_TIEU_BYTE)}")
    print()
    kiem_vi_du()
    print()

    goc = sinh_giao_dich(0.0)
    print("== 0. Tap giao dich (hat co dinh)")
    print(f"{cham(len(goc))} giao dich; tong chi phi du tru {cham(sum(g.cp_du_tru for g in goc))}; tong chi phi that {cham(sum(g.cp_that for g in goc))}; "
          f"CU dung trung binh {cham(sum(g.cu_dung for g in goc) // len(goc))}; uu tien tu {cham(min(g.uu_tien for g in goc))} den {cham(max(g.uu_tien for g in goc))}")
    print()

    ti_le = (0, 10, 25, 50, 75, 100)
    toc_do = (30, 200)
    so_luong = 4
    bang = {}
    for v in toc_do:
        print(f"== {toc_do.index(v) + 1}. {so_luong} luong, V = {v} CU moi micro giay "
              f"(mot luong chay het {thoi_han(0, 200)} ms thuc thi duoc {cham(v * thoi_han(0, 200) * 1000)} CU)")
        print(f"{'% nong':>6} {'gd':>5} {'gd nong':>8} {'CU da dung':>11} {'chi phi khoi':>13} {'% khoi':>7} {'chi phi X':>11} {'% tk':>6} "
              f"{'CU da dung tung luong':<44} {'% thoi gian ban':<22} {'vuot':>5}")
        for f in ti_le:
            gd = sinh_giao_dich(f / 100)
            kq = tom_tat(MoPhong(gd, so_luong, v).chay(), gd)
            bang[(v, f)] = kq
            print(f"{f:>6} {kq['so_gd']:>5} {kq['so_gd_nong']:>8} {cham(kq['cu']):>11} {cham(kq['chi_phi']):>13} "
                  f"{100 * kq['chi_phi'] / gh_khoi:>6.1f}% {cham(kq['chi_phi_nong']):>11} {100 * kq['chi_phi_nong'] / gh_tk:>5.1f}% "
                  f"{' '.join(f'{cham(c):>10}' for c in kq['cu_luong']):<44} {' '.join(f'{b:>4.0f}' for b in kq['ban']):<22} {kq['vuot']:>5}")
        print("  cot 'vuot': so giao dich da vao khoi co uu tien thap hon giao dich uu tien cao nhat con nam ngoai khoi")
        print(f"{'% nong':>6} {'MultipleConflicts':>18} {'ThreadNotAllowed':>17} {'tu choi: gh khoi':>17} {'tu choi: gh tk':>15} {'khong kip ghi':>14} {'so lo':>6} {'con trong hang':>15} {'bi giu':>7}")
        for f in ti_le:
            d = bang[(v, f)]["dem"]
            print(f"{f:>6} {cham(d['MultipleConflicts']):>18} {cham(d['ThreadNotAllowed']):>17} {d['gh_khoi']:>17} {d['gh_tk']:>15} "
                  f"{d['khong_kip']:>14} {d['lo']:>6} {bang[(v, f)]['con_trong_hang']:>15} {bang[(v, f)]['bi_giu']:>7}")
        print("  hai cot dau dem so lan thu khoa that bai, cong don qua moi vong lap lich (mot giao dich bi dem nhieu lan)")
        print()

    print("== 3. So luong worker (V = 30, 25% giao dich ghi X)")
    print(f"{'luong':>5} {'gd':>5} {'gd nong':>8} {'CU da dung':>11} {'chi phi khoi':>13} {'% khoi':>7} {'chi phi X':>11} {'muc tieu moi luong':>19}")
    gd25 = sinh_giao_dich(0.25)
    theo_luong = {}
    for n in (1, 2, 4, 8, 16):
        mp = MoPhong(gd25, n, 30).chay()
        kq = tom_tat(mp, gd25)
        theo_luong[n] = kq
        print(f"{n:>5} {kq['so_gd']:>5} {kq['so_gd_nong']:>8} {cham(kq['cu']):>11} {cham(kq['chi_phi']):>13} "
              f"{100 * kq['chi_phi'] / gh_khoi:>6.1f}% {cham(kq['chi_phi_nong']):>11} {cham(mp.muc_tieu_luong):>19}")
    print()

    duong = os.path.join(DAY, "ket-qua", "mo_phong.csv")
    with open(duong, "w", encoding="utf8") as f:
        f.write("ti_le_nong,gd_v30,gd_nong_v30,cu_v30,chi_phi_v30,chi_phi_nong_v30,gd_v200,gd_nong_v200,cu_v200,chi_phi_v200,"
                "chi_phi_nong_v200,gioi_han_khoi,gioi_han_tai_khoan\n")
        for tl in ti_le:
            a, b = bang[(30, tl)], bang[(200, tl)]
            f.write(f"{tl},{a['so_gd']},{a['so_gd_nong']},{a['cu']},{a['chi_phi']},{a['chi_phi_nong']},"
                    f"{b['so_gd']},{b['so_gd_nong']},{b['cu']},{b['chi_phi']},{b['chi_phi_nong']},{gh_khoi},{gh_tk}\n")
    print(f"da ghi ket-qua/mo_phong.csv ({len(ti_le)} dong so lieu; cot: ti le giao dich ghi X (%), so giao dich, CU da dung, chi phi khoi, chi phi cua X cho V = 30 va V = 200)")


if __name__ == "__main__":
    chinh()
