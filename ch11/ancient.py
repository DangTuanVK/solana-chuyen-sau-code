"""Ngưỡng slot "ancient" và kích thước lý tưởng của tệp gộp. TÍNH TAY kiểm bằng Python theo công thức của mã.

Quy tắc: get_oldest_non_ancient_slot_from_slot (agave:accounts-db/src/accounts_db.rs:1164-1178) và apply_offset_to_slot
(accounts_db.rs:3673-3679, cộng trừ bão hòa):
    oldest_non_ancient = min(max_root, max_root + offset - (slots_per_epoch - 1)),  offset mặc định 100.000.
Slot nhỏ hơn giá trị này là ancient; get_sorted_potential_ancient_slots (accounts_db.rs:2210-2229) còn chặn trên bởi
max_cleaned_root + 1. Kích thước lý tưởng của tệp gộp (collect_sort_filter_ancient_slots,
agave:accounts-db/src/ancient_append_vecs.rs:361-373): max(2 x tổng byte sống của các tệp ancient / số tệp ancient hướng
tới, DEFAULT_ANCIENT_STORAGE_IDEAL_SIZE). max_root = 480.893.299 là số do sách tự đặt; tổng byte sống ở mục 3 là số minh họa.
Chạy: python3 ancient.py >> ket-qua/thu_nho.txt"""
import hang_so as H

U64 = (1 << 64) - 1


def ap_lech(slot, lech):
    return min(slot + lech, U64) if lech > 0 else max(slot - (-lech), 0)


def oldest_non_ancient(max_root, slot_moi_epoch=H.SLOT_MOI_EPOCH, lech=H.LECH_ANCIENT):
    kq = max_root
    if lech is not None:
        kq = ap_lech(kq, lech)
    kq = ap_lech(kq, -(slot_moi_epoch - 1))
    return min(kq, max_root)


def kich_thuoc_ly_tuong(tong_byte_song, so_tep_toi_da=H.SO_TEP_ANCIENT, toi_thieu=H.ANCIENT_LY_TUONG_TOI_THIEU):
    return max(tong_byte_song * 2 // max(so_tep_toi_da, 1), toi_thieu)


MAX_ROOT_VI_DU = 480_893_299

if __name__ == "__main__":
    c = H.cham
    print("\n# ===== ancient.py =====")
    print("# Nguong ancient: TINH TAY kiem bang Python theo cong thuc cua ma; max_root la so do sach tu dat (vi du minh hoa).")
    print(f"# quy tac: agave:accounts-db/src/accounts_db.rs:1164-1178, :3673-3679, :2210-2229; do lech {c(H.LECH_ANCIENT)} "
          f"[{H.nguon('ANCIENT_APPEND_VEC_DEFAULT_OFFSET')}]; {c(H.SLOT_MOI_EPOCH)} slot moi epoch [{H.nguon('DEFAULT_SLOTS_PER_EPOCH')}]")
    print("\n## 1. Vi du cua chuong")
    o = oldest_non_ancient(MAX_ROOT_VI_DU)
    print(f"max_root = {c(MAX_ROOT_VI_DU)}: {c(MAX_ROOT_VI_DU)} + {c(H.LECH_ANCIENT)} - {c(H.SLOT_MOI_EPOCH - 1)} = {c(o)}")
    assert o == 480_561_300
    print(f"oldest_non_ancient = {c(o)}; slot nho hon {c(o)} la ancient, tuc cu hon max_root tu {c(MAX_ROOT_VI_DU - o + 1)} slot tro len")
    print(f"khoang khong ancient = max_root - oldest_non_ancient = {c(MAX_ROOT_VI_DU - o)} slot = "
          f"{(MAX_ROOT_VI_DU - o) * H.NS_MOI_SLOT / 1e9 / 3600:.2f} gio voi slot {H.NS_MOI_SLOT // 10**6} ms")
    print("\n## 2. Cac truong hop bien")
    for mr, lech, ten in ((MAX_ROOT_VI_DU, None, "tat do lech (None)"), (MAX_ROOT_VI_DU, 0, "do lech 0"),
                          (MAX_ROOT_VI_DU, 500_000, "do lech 500.000 > mot epoch"), (100_000, H.LECH_ANCIENT, "max_root nho")):
        print(f"max_root {c(mr)}, {ten}: oldest_non_ancient = {c(oldest_non_ancient(mr, lech=lech))}")
    print("(do lech lon hon mot epoch: ket qua bi chan boi max_root, nguong bi chan boi max_root, moi slot nho hon max_root deu la ancient;")
    print(" max_root nho: phep tru bao hoa ve 0, chua co slot ancient)")
    print("\n## 3. Kich thuoc ly tuong cua tep gop (tong byte song la SO MINH HOA)")
    print(f"gia tri khoi dau trong ma: {c(H.DUNG_LUONG_ANCIENT)} byte = 128 MiB [{H.nguon('get_ancient_append_vec_capacity')}], "
          f"bi tinh lai moi luot")
    for tong in (10**9, 10**11, 5 * 10**11):
        kt = kich_thuoc_ly_tuong(tong)
        print(f"tong byte song cua tep ancient = {c(tong)}: max({c(tong)} x 2 / {c(H.SO_TEP_ANCIENT)}, {c(H.ANCIENT_LY_TUONG_TOI_THIEU)}) "
              f"= {c(kt)} byte; tep da dat 80% = {c(kt * 80 // 100)} byte va khong can thu nho thi duoc bo qua")
    print(f"DEFAULT_ANCIENT_STORAGE_IDEAL_SIZE = {c(H.ANCIENT_LY_TUONG_TOI_THIEU)} la BYTE (can duoi), khong phai so slot")
