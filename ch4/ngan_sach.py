"""Ngân sách lập lịch rải theo thời gian và thời hạn của bốn slot trong một cửa sổ lãnh đạo.

Chép lại các công thức của Agave v4.5.0:
  CostPacer::scheduling_budget   agave/core/src/banking_stage/transaction_scheduler/scheduler_controller.rs:587-605
      target = L nếu t >= T; ngược lại (L / T) x t với phép chia nguyên trước, t tính bằng mili giây nguyên;
      budget = target - block_cost (bão hòa về 0). L = giới hạn khối của CostTracker, block_cost là chi phí
      đã cộng vào khối (kể cả phần đang dự trữ cho lô đang thực thi).
  thời gian rải T                scheduler_controller.rs:90-92: DEFAULT_MS_PER_SLOT - 50, với DEFAULT_MS_PER_SLOT
      của crate solana-clock 4.0.0 mà Agave biên dịch (300, không phải 200 như kho solana-sdk mới hơn);
      :278-296: nếu T lớn hơn độ dài slot của bank thì đặt lại T = ms mỗi slot - 50 và ghi cảnh báo.
  GreedyScheduler::schedule      greedy_scheduler.rs:89-112: trừ CU đang bay khỏi ngân sách; mục tiêu mỗi luồng
      = target_scheduled_cus / số luồng; :27-31: byte mục tiêu của một entry = 15% một lô shred dữ liệu.
  block_timeout                  agave/core/src/block_creation_loop.rs:465-470:
      ns_per_slot x (chỉ số slot trong cửa sổ + 1) - 6 ms - 50 ms, tính từ block_timer của cửa sổ.
  block_timer                    agave/votor/src/consensus_pool_service.rs:453-458: Instant::now() lúc dịch vụ
      kho chứng chỉ phát sự kiện ProduceWindow cho slot đầu cửa sổ.

Không dùng mạng. Chạy: python3 ngan_sach.py > ket-qua/ngan_sach.txt"""
import hang_so as hs
from hang_so import cham


def thoi_gian_rai(ms_slot):
    """Trả (T mặc định theo hằng số, T hiệu lực sau khi so với độ dài slot của bank)."""
    mac_dinh = hs.MS_SLOT_MAC_DINH_SDK - hs.MS_KHONG_RAI
    hieu_luc = mac_dinh
    if mac_dinh > ms_slot:                          # pacing_fill_time.as_nanos() > b.ns_per_slot
        hieu_luc = max(ms_slot - hs.MS_KHONG_RAI, 1)
    return mac_dinh, hieu_luc


def ngan_sach(t_ms, gioi_han_khoi, t_rai_ms, chi_phi_khoi=0):
    """CostPacer::scheduling_budget với t là số mili giây nguyên từ lúc phát hiện bank mới."""
    if t_ms >= t_rai_ms:
        muc_tieu = gioi_han_khoi
    else:
        muc_tieu = (gioi_han_khoi // t_rai_ms) * t_ms
    return muc_tieu, max(muc_tieu - chi_phi_khoi, 0)


def thoi_han(chi_so, ms_slot):
    """block_timeout cho slot có chỉ số chi_so (0..3) trong cửa sổ, đơn vị mili giây."""
    return max(ms_slot * (chi_so + 1) - hs.MS_HOAN_TAT - hs.MS_DU_PHONG, 0)


def chinh():
    print("== 0. Hang so doc lai tu ma Agave v4.5.0")
    hs.in_hang_so(lambda ten: ten.startswith(("SLOT_PARAMS_200", "DEFAULT_MS", "DEFAULT_SCHEDULER", "target_", "DEFAULT_NUM",
                                              "Data::", "DATA_", "TIME_", "BLOCK_PRODUCTION", "NUM_CONS", "ENTRY_",
                                              "TARGET_")))
    print()
    _, khoi, _ = hs.gioi_han(200, True)

    print("== 1. Thoi gian rai T")
    for ms in (400, 300, 250, 200):
        mac_dinh, hieu_luc = thoi_gian_rai(ms)
        ghi_chu = "giu nguyen" if mac_dinh == hieu_luc else f"lon hon slot {ms} ms -> dat lai = {ms} - {hs.MS_KHONG_RAI}"
        print(f"slot {ms} ms: T mac dinh = {hs.MS_SLOT_MAC_DINH_SDK} - {hs.MS_KHONG_RAI} = {mac_dinh} ms; T hieu luc = {hieu_luc} ms ({ghi_chu})")
    _, T = thoi_gian_rai(200)
    print()

    print(f"== 2. Ngan sach lap lich B(t) voi L = {cham(khoi)} CU, T = {T} ms")
    print(f"L / T (chia nguyen) = {cham(khoi // T)} CU moi mili giay; phan du bi bo: {cham(khoi - (khoi // T) * T)} CU")
    print(f"{'t (ms)':>7} {'muc tieu (CU)':>14} {'% gioi han khoi':>16}")
    for t in (0, 1, 10, 30, 75, 149, 150, 194):
        muc_tieu, _ = ngan_sach(t, khoi, T)
        print(f"{t:>7} {cham(muc_tieu):>14} {100 * muc_tieu / khoi:>15.2f}%")
    assert ngan_sach(30, khoi, T)[0] == 9_999_990            # số dàn ý dự đoán
    print("vi du co chi phi da cong vao khoi: t = 30 ms")
    for da_dung in (0, 4_000_000, 9_999_990, 12_000_000):
        muc_tieu, con = ngan_sach(30, khoi, T, da_dung)
        print(f"  block_cost = {cham(da_dung):>10} -> ngan sach = {cham(muc_tieu)} - {cham(da_dung)} = {cham(con)} (bao hoa ve 0)")
    print("GreedyScheduler::schedule con tru tiep tong CU dang bay cua moi luong truoc khi lap lich")
    print()

    print("== 3. Muc tieu CU dang bay va kich thuoc lo")
    muc_tieu_tong = hs.MAX_BLOCK_UNITS // 4
    print(f"target_scheduled_cus = MAX_BLOCK_UNITS / 4 = {cham(hs.MAX_BLOCK_UNITS)} / 4 = {cham(muc_tieu_tong)} CU "
          f"(= {100 * muc_tieu_tong / khoi:.0f}% gioi han khoi {cham(khoi)} cua mang chinh)")
    for n in (1, 2, 4, 8, 16, 64):
        print(f"  {n:>2} luong: muc tieu moi luong = {cham(muc_tieu_tong // n)} CU")
    lo_shred = hs.BYTE_SHRED_DU_LIEU * hs.SHRED_MOI_LO_FEC
    muc_tieu_byte = lo_shred * 15 // 100
    print(f"get_data_shred_bytes_per_batch_typical() = {hs.SHRED_MOI_LO_FEC} x {hs.BYTE_SHRED_DU_LIEU} = {cham(lo_shred)} byte "
          f"(agave/ledger/src/shred.rs:166-174)")
    print(f"target_entry_bytes_per_batch = {cham(lo_shred)} x 15 / 100 = {cham(muc_tieu_byte)} byte; "
          f"moi lo bat dau voi {hs.ENTRY_OVERHEAD} byte (ENTRY_OVERHEAD_BYTES)")
    for kich_thuoc in (200, 400, 800, 1232, 4096):
        so = 0
        byte = hs.ENTRY_OVERHEAD
        # greedy_scheduler.rs:181-205: gửi lô trước nếu thêm giao dịch sẽ vượt; sau khi thêm, gửi nếu đạt 64 giao dịch hoặc đủ byte
        while byte + kich_thuoc <= muc_tieu_byte and so < hs.GD_MOI_LO:
            byte += kich_thuoc
            so += 1
            if byte >= muc_tieu_byte:
                break
        so = max(so, 1)
        print(f"  giao dich {kich_thuoc:>5} byte: moi lo toi da {so} giao dich")
    print(f"ngan sach byte entry cua mot slot 200 ms: {cham(hs.BANG_SLOT[200][3])} byte")
    print()

    print("== 4. Thoi han cua bon slot trong cua so lanh dao, tinh tu block_timer")
    print(f"timeout(i) = ms_moi_slot x (i + 1) - {hs.MS_HOAN_TAT} - {hs.MS_DU_PHONG} (ms), i = chi so slot trong cua so")
    for ms in (400, 200):
        han = [thoi_han(i, ms) for i in range(hs.SLOT_MOI_CUA_SO)]
        print(f"slot {ms} ms: " + ", ".join(f"slot {i}: {h} ms" for i, h in enumerate(han))
              + f"; khoang ghi cua slot 0: {han[0]} ms, cua moi slot sau: {han[1] - han[0]} ms")
    assert [thoi_han(i, 200) for i in range(4)] == [144, 344, 544, 744]   # số dàn ý dự đoán
    han0 = thoi_han(0, 200)
    print(f"slot 200 ms: thoi han slot 0 ({han0} ms) nho hon T = {T} ms, nen muc tieu cao nhat dat duoc trong slot dau la "
          f"B({han0}) = {cham(ngan_sach(han0, khoi, T)[0])} CU = {100 * ngan_sach(han0, khoi, T)[0] / khoi:.1f}% gioi han khoi,")
    print("neu bank duoc tao dung luc block_timer bat dau; moi mili giay cho phat lai khoi cha lam giam con so nay")
    for tre in (0, 20, 50, 100):
        con = max(han0 - tre, 0)
        print(f"  bank tao tre {tre:>3} ms sau block_timer: con {con:>3} ms de ghi -> muc tieu toi da {cham(ngan_sach(con, khoi, T)[0])} CU")


if __name__ == "__main__":
    chinh()
