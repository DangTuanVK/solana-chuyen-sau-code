"""Chọn tệp để thu nhỏ theo tổng dung lượng: chép lại select_candidates_by_total_usage. MÔ PHỎNG CỦA SÁCH, số f64.

Quy tắc (agave:accounts-db/src/accounts_db.rs:2127-2206), ngưỡng mặc định 0,80 (accounts_db.rs:275):
  1. với mỗi tệp ứng viên tính tỉ lệ sống riêng = byte sống sau thu nhỏ / byte đã lưu; cộng tổng byte sống S và tổng byte T;
  2. sắp các tệp theo tỉ lệ riêng tăng dần;
  3. duyệt: nếu S / T > ngưỡng thì đã đạt mục tiêu: tệp có tỉ lệ riêng < ngưỡng được hoãn sang lượt sau, tệp đầu tiên có
     tỉ lệ riêng >= ngưỡng làm vòng lặp dừng; ngược lại chọn tệp và trừ (byte đã lưu - byte sống) khỏi T. S không đổi.
Một tệp chỉ thành ứng viên khi byte sống < byte đã lưu (is_candidate_for_shrink, accounts_db.rs:3849-3858, kiểu TotalSpace).
Ba tệp (stored, alive) của ví dụ là số do sách tự đặt.
Chạy: python3 thu_nho.py > ket-qua/thu_nho.txt (chay.sh nối thêm kết quả của ancient.py vào cùng tệp)"""
import hang_so as H


def chon(cac_tep, nguong=H.TI_LE_THU_NHO):
    """cac_tep: danh sách (tên, byte đã lưu, byte sống sau thu nhỏ). Trả (chọn, hoãn, vết từng bước)."""
    S = sum(song for _, _, song in cac_tep)
    T = sum(luu for _, luu, _ in cac_tep)
    sap = sorted(cac_tep, key=lambda x: x[2] / x[1])       # sort ổn định như sort_by với partial_cmp
    da_chon, hoan, vet = [], [], []
    for ten, luu, song in sap:
        ti_le = S / T
        rieng = song / luu
        if ti_le > nguong:
            if rieng < nguong:
                hoan.append(ten)
                vet.append((ten, S, T, ti_le, rieng, "da dat muc tieu; hoan sang luot sau"))
            else:
                vet.append((ten, S, T, ti_le, rieng, "da dat muc tieu; dung"))
                break
        else:
            T -= max(luu - song, 0)
            da_chon.append(ten)
            vet.append((ten, S, T, ti_le, rieng, f"chon; T con {T}"))
    return da_chon, hoan, vet


VI_DU = [("tep 1", 100, 10), ("tep 2", 100, 60), ("tep 3", 100, 95)]


def in_vet(cac_tep, nguong=H.TI_LE_THU_NHO):
    da_chon, hoan, vet = chon(cac_tep, nguong)
    for ten, S, T, ti_le, rieng, ghi in vet:
        print(f"   xet {ten} (ti le rieng {rieng:.4f}): S / T truoc buoc = {ti_le:.4f} -> {ghi}")
    print(f"   chon: {da_chon}; hoan: {hoan}")
    return da_chon, hoan, vet


if __name__ == "__main__":
    print("# Chon tep de thu nho: MO PHONG CUA SACH chep lai thuat toan cua Agave; ba tep la so do sach tu dat (vi du minh hoa).")
    print(f"# quy tac: agave:accounts-db/src/accounts_db.rs:2127-2206; nguong {H.TI_LE_THU_NHO} [{H.nguon('DEFAULT_ACCOUNTS_SHRINK_RATIO')}]; "
          f"dieu kien ung vien: agave:accounts-db/src/accounts_db.rs:3849-3858")
    print("\n## 1. Vi du cua chuong: (stored, alive) = (100, 10), (100, 60), (100, 95), nguong 0,80 (bai toan co loi giai 1)")
    da_chon, hoan, vet = in_vet(VI_DU)
    print("   day ti le S / T: " + " -> ".join(f"{v[3]:.4f}" for v in vet))
    print(f"   165 / 300 = {165 / 300:.4f}; 165 / 210 = {165 / 210:.4f}; 165 / 170 = {165 / 170:.4f}")
    assert da_chon == ["tep 1", "tep 2"] and [round(v[3], 4) for v in vet] == [0.55, 0.7857, 0.9706]
    print(f"   byte thu hoi = (100 - 10) + (100 - 60) = {90 + 40}; byte con tren dia sau thu nho = 10 + 60 + 100 = {170}")
    print("\n## 2. Thu tu dau vao khong anh huong (thuat toan sap lai)")
    in_vet(list(reversed(VI_DU)))
    print("\n## 3. Nhanh hoan: dat muc tieu som, tep ke tiep co ti le rieng duoi nguong")
    in_vet([("tep a", 1000, 0), ("tep b", 100, 70), ("tep c", 100, 79), ("tep d", 1000, 990)])
    print("\n## 4. So sanh ngat: S / T dung bang nguong thi van chon tiep")
    in_vet([("tep e", 100, 60), ("tep f", 100, 100)], nguong=0.80)
    print(f"   (160 / 200 = {160 / 200} khong lon hon 0.8 nen tep e duoc chon)")
    print("\n## 5. Nguong khac")
    for ng in (0.5, 0.9, 1.0):
        c, h, v = chon(VI_DU, ng)
        print(f"   nguong {ng}: chon {c}, hoan {h}")
