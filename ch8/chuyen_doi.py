"""Máy trạng thái chuyển đổi TowerBFT -> Alpenglow: Python mô phỏng của sách, chép enum MigrationPhase, các vị từ
theo pha và các hàm chuyển pha của MigrationStatus (agave:votor-messages/src/migration.rs:102-301, 389-430, 480-736).

In bảng vị từ cho các slot quanh migration_slot và khối genesis G: một kịch bản với số MINH HỌA (cổng kích hoạt ở
slot 1.000) và, nếu ket-qua/genesis_cert.json có sẵn (do genesis_cert_rpc.py ghi), kịch bản với số của mạng chính.
Không gọi mạng."""
import json
import os

from hang_so import KHOANG_CHUYEN_DOI, SLOT_MOI_EPOCH, SO_SLOT_MOI_CUA_SO, cham, nguon, slot_alpenglow

PHA = ["PreFeatureActivation", "Migration", "ReadyToEnable", "AlpenglowEnabled", "FullAlpenglowEpoch"]


class Hoang(Exception):
    """panic!/assert!/unreachable! trong mã."""


class TrangThai:
    """MigrationStatus thu gọn: pha và dữ liệu của pha; shutdown_poh và migration_wait là hai cờ."""

    def __init__(self):
        self.pha = "PreFeatureActivation"
        self.migration_slot = None      # chỉ có ở pha Migration
        self.genesis_block = None       # (slot, block_id) nút tự tìm được, pha Migration
        self.genesis_cert = None        # (slot, block_id) trong chứng chỉ
        self.full_epoch = None
        self.shutdown_poh = False
        self.da_bat = False             # migration_wait.0

    # --- khởi tạo từ Bank gốc (initialize, :389-430) ---
    @staticmethod
    def khoi_tao(epoch_goc, slot_kich_hoat, chung_chi):
        t = TrangThai()
        if chung_chi is None and slot_kich_hoat is None:
            return t
        if chung_chi is None:
            t.pha, t.migration_slot = "Migration", slot_kich_hoat + KHOANG_CHUYEN_DOI
            return t
        if slot_kich_hoat is None:
            raise Hoang("unreachable: co chung chi genesis truoc khi cong kich hoat")
        epoch_chuyen_doi = (slot_kich_hoat + KHOANG_CHUYEN_DOI) // SLOT_MOI_EPOCH
        t.genesis_cert = chung_chi
        t.shutdown_poh = t.da_bat = True            # MigrationStatus::new, :343-352
        if epoch_goc > epoch_chuyen_doi:
            t.pha, t.full_epoch = "FullAlpenglowEpoch", epoch_chuyen_doi + 1
        else:
            t.pha = "AlpenglowEnabled"
        return t

    # --- vị từ (MigrationPhase, :145-301) ---
    def is_alpenglow_block(self, s):
        if self.pha == "AlpenglowEnabled":
            return s > self.genesis_cert[0]
        return self.pha == "FullAlpenglowEpoch"

    def qualifies_for_genesis_discovery(self, s):
        return self.pha == "Migration" and self.genesis_block is None and s > self.migration_slot

    def should_bank_be_vote_only(self, s):
        if self.pha == "Migration":
            return s >= self.migration_slot
        return self.pha == "ReadyToEnable"

    def should_report_commitment_or_root(self, s):
        if self.pha == "PreFeatureActivation":
            return True
        return self.pha == "Migration" and s < self.migration_slot

    def should_root_during_startup(self, s):
        if self.pha == "Migration":
            return s < self.migration_slot
        return True

    def should_publish_epoch_slots(self, s):
        if self.pha == "AlpenglowEnabled":
            return s <= self.genesis_cert[0]
        return self.pha != "FullAlpenglowEpoch"

    def should_send_first_shred(self, s):
        dau_sau_g = self.pha == "AlpenglowEnabled" and self.genesis_cert[0] + 1 == s
        return self.is_alpenglow_block(s) and (s % SO_SLOT_MOI_CUA_SO == 0 or dau_sau_g)

    # should_send_votor_event, should_have_alpenglow_ticks, should_allow_block_markers,
    # should_use_double_merkle_block_id đều gọi is_alpenglow_block (:259-300);
    # should_respond_to_ancestor_hashes_requests gọi should_publish_epoch_slots (:281-284).

    # --- chuyển pha ---
    def record_feature_activation(self, slot):          # :480-497
        if self.pha != "PreFeatureActivation":
            raise Hoang("assert: chi goi o PreFeatureActivation")
        self.pha, self.migration_slot = "Migration", slot + KHOANG_CHUYEN_DOI
        return self.migration_slot

    def set_genesis_block(self, khoi):                  # :525-580
        if self.pha == "PreFeatureActivation":
            raise Hoang("unreachable: dat khoi genesis truoc khi cong kich hoat")
        if self.pha != "Migration":
            return
        if self.genesis_block is not None and self.genesis_block != khoi:
            raise Hoang("assert_eq: tim thay hai khoi genesis khac nhau")
        if not khoi[0] < self.migration_slot:
            raise Hoang("assert: khoi genesis phai co slot < migration_slot")
        self.genesis_block = khoi
        if self.genesis_cert is None:
            return
        if khoi != self.genesis_cert:
            raise Hoang("panic: khoi genesis cuc bo khac khoi trong chung chi")
        self.pha = "ReadyToEnable"

    def set_genesis_certificate(self, chung_chi):       # :586-632
        if self.pha == "PreFeatureActivation":
            raise Hoang("unreachable: dat chung chi genesis truoc khi cong kich hoat")
        if self.pha != "Migration":
            return
        if not chung_chi[0] < self.migration_slot:
            raise Hoang("assert: chung chi genesis phai co slot < migration_slot")
        self.genesis_cert = chung_chi
        if self.genesis_block is None:
            return
        if self.genesis_block != chung_chi:
            raise Hoang("panic: da bo phieu Genesis cho khoi khac khoi trong chung chi")
        self.pha = "ReadyToEnable"

    def enable_alpenglow(self):                         # :640-657, do ReplayStage gọi
        if self.pha != "ReadyToEnable":
            raise Hoang("assert: chi goi o ReadyToEnable")
        self.shutdown_poh = True                        # sau đó chờ migration_wait

    def poh_service_is_shutting_down(self):             # :662-675, do luồng PohService gọi
        if self.pha != "ReadyToEnable":
            raise Hoang("unreachable: PohService dung truoc ReadyToEnable")
        self.pha = "AlpenglowEnabled"
        self.da_bat = True                              # notify_all

    def alpenglow_rooted_new_epoch(self, epoch):        # :717-736
        if self.pha != "AlpenglowEnabled":
            raise Hoang("unreachable: Alpenglow dat goc truoc khi duoc bat")
        self.pha, self.full_epoch = "FullAlpenglowEpoch", epoch

    def mo_ta(self):
        chi_tiet = []
        if self.migration_slot is not None and self.pha == "Migration":
            chi_tiet.append(f"migration_slot = {cham(self.migration_slot)}")
            chi_tiet.append(f"genesis_block = {self.genesis_block[0] if self.genesis_block else None}")
            chi_tiet.append(f"genesis_cert = {self.genesis_cert[0] if self.genesis_cert else None}")
        elif self.genesis_cert is not None:
            chi_tiet.append(f"G = {cham(self.genesis_cert[0])}")
        if self.full_epoch is not None:
            chi_tiet.append(f"full_alpenglow_epoch = {self.full_epoch}")
        return f"{self.pha}" + (f" ({', '.join(chi_tiet)})" if chi_tiet else "")


VI_TU = ["is_alpenglow_block", "should_bank_be_vote_only", "should_report_commitment_or_root",
         "should_root_during_startup", "should_publish_epoch_slots", "should_send_first_shred"]
VIET_TAT = ["khoi AG", "chi phieu", "bao goc", "goc khi KD", "EpochSlots", "FirstShred"]


def in_bang(t, cac_slot):
    print("    " + f"{'slot':>13}  " + "  ".join(f"{v:>10}" for v in VIET_TAT))
    for s in cac_slot:
        print("    " + f"{cham(s):>13}  " + "  ".join(f"{'dung' if getattr(t, v)(s) else 'sai':>10}" for v in VI_TU))


def kich_ban(x, g, khoi_soc, epoch_ke, nhan, cac_slot):
    """Chạy đủ năm pha: cổng kích hoạt ở slot x; khoi_soc là Bank có cha là khối super-OC; g là slot khối genesis."""
    s = x + KHOANG_CHUYEN_DOI
    print(f"\n## {nhan}")
    print(f"slot kich hoat X = {cham(x)}; migration_slot S = X + {cham(KHOANG_CHUYEN_DOI)} = {cham(s)}; G = {cham(g)}; "
          f"S - 1 - G = {s - 1 - g} slot bi bo trong giua G va S")
    t = TrangThai()
    print(f"pha 1: {t.mo_ta()}")
    in_bang(t, cac_slot)
    t.record_feature_activation(x)
    print(f"Bank goc co cong alpenglow -> record_feature_activation({cham(x)}) -> pha 2: {t.mo_ta()}")
    in_bang(t, cac_slot)
    print(f"  qualifies_for_genesis_discovery: slot S = {t.qualifies_for_genesis_discovery(s)}, slot S + 1 = "
          f"{t.qualifies_for_genesis_discovery(s + 1)} (can slot > S)")
    assert t.qualifies_for_genesis_discovery(khoi_soc)
    t.set_genesis_block((g, "id_G"))
    print(f"Bank {cham(khoi_soc)} co cha super-OC -> set_genesis_block(G = {cham(g)}): {t.mo_ta()}; "
          f"qualifies_for_genesis_discovery(S + 1) = {t.qualifies_for_genesis_discovery(s + 1)}")
    t.set_genesis_certificate((g, "id_G"))
    print(f"chung chi Genesis (>= 82%) -> set_genesis_certificate -> pha 3: {t.mo_ta()}")
    in_bang(t, cac_slot)
    t.enable_alpenglow()
    print(f"ReplayStage::enable_alpenglow -> shutdown_poh = {t.shutdown_poh}; pha van la {t.pha} cho toi khi PohService dung")
    t.poh_service_is_shutting_down()
    print(f"PohService goi poh_service_is_shutting_down -> pha 4: {t.mo_ta()}")
    in_bang(t, cac_slot)
    t.alpenglow_rooted_new_epoch(epoch_ke)
    print(f"Votor dat goc o epoch {epoch_ke} -> alpenglow_rooted_new_epoch -> pha 5: {t.mo_ta()}")
    in_bang(t, cac_slot)
    return t


if __name__ == "__main__":
    print("# May trang thai chuyen doi (Python mo phong cua sach; chep migration.rs cua Agave v4.5.0)")
    print(f"MIGRATION_SLOT_OFFSET = {cham(KHOANG_CHUYEN_DOI)} ({nguon('KHOANG_CHUYEN_DOI')}); "
          f"NUM_CONSECUTIVE_LEADER_SLOTS = {SO_SLOT_MOI_CUA_SO} ({nguon('SO_SLOT_MOI_CUA_SO')})")
    print("cot: khoi AG = is_alpenglow_block (cung la should_send_votor_event, should_have_alpenglow_ticks, should_allow_block_markers,")
    print("     should_use_double_merkle_block_id); chi phieu = should_bank_be_vote_only; bao goc = should_report_commitment_or_root;")
    print("     goc khi KD = should_root_during_startup; EpochSlots = should_publish_epoch_slots (cung la")
    print("     should_respond_to_ancestor_hashes_requests); FirstShred = should_send_first_shred")

    # Số minh họa: X = 1.000, S = 6.000; khối 5.999 bị bỏ trống, G = 5.998; khối 6.003 đạt super-OC trong Bank 6.004.
    kich_ban(1000, 5998, 6004, 1, "Kich ban minh hoa (so khong phai cua mang chinh): X = 1.000, khoi 5.999 bi bo trong",
             [999, 1000, 5997, 5998, 5999, 6000, 6001, 6004, 432_000])

    tep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "genesis_cert.json")
    x, ep = slot_alpenglow()
    G_THAT = None
    if os.path.exists(tep) and json.load(open(tep)).get("slot_genesis") is not None:
        d = json.load(open(tep))
        g = d["slot_genesis"]
        G_THAT = g
        sau_g = [k for k in (d.get("slot_co_khoi") or []) if k > g]
        dau = sau_g[0] if sau_g else g + 1
        kich_ban(x, g, x + KHOANG_CHUYEN_DOI + 2, ep + 1,
                 f"Mang chinh: G doc tu tai khoan chung chi genesis (RPC, slot {cham(d['slot_lay'])}, {d['lay_luc']}); "
                 f"khoi dau tien sau G trong so cai: slot {cham(dau)}; slot cua Bank phat hien super-OC la gia dinh (S + 2)",
                 sorted({x - 1, x, g - 1, g, g + 1, g + 2, dau, dau + 1, dau + 4, (ep + 1) * SLOT_MOI_EPOCH}))
    else:
        print("\n## Mang chinh: chua co ket-qua/genesis_cert.json (chay genesis_cert_rpc.py truoc); bo qua")

    print("\n## Bai tap 4: pha AlpenglowEnabled voi G = 100")
    t = TrangThai.khoi_tao(epoch_goc=0, slot_kich_hoat=0, chung_chi=(100, "id_G"))
    assert t.pha == "AlpenglowEnabled"
    print("slot | FirstShred | Merkle kep lam block id | ly do")
    for s, ly_do in ((100, "slot = G: khong phai khoi Alpenglow"), (101, "slot = G + 1: slot dau sau khoi genesis"),
                     (102, "khoi Alpenglow, 102 khong chia het cho 4"), (104, "khoi Alpenglow, 104 chia het cho 4")):
        print(f" {s} | {'co' if t.should_send_first_shred(s) else 'khong':>5}      | {'co' if t.is_alpenglow_block(s) else 'khong':>5}"
              f"                   | {ly_do}")
    assert [t.should_send_first_shred(s) for s in (100, 101, 102, 104)] == [False, True, False, True]
    assert [t.is_alpenglow_block(s) for s in (100, 101, 104)] == [False, True, True]

    print("\n## Khoi tao tu Bank goc khi khoi dong (MigrationStatus::initialize)")
    g_vd = G_THAT if G_THAT is not None else x + KHOANG_CHUYEN_DOI - 1
    print(f"X = {cham(x)}; G = {cham(g_vd)} ({'doc tu genesis_cert.json' if G_THAT is not None else 'gia dinh S - 1'})")
    for epoch_goc, kh, cc, ghi in ((1063, None, None, "chua co cong, chua co chung chi"),
                                   (1064, x, None, "co cong, tai khoan chung chi rong"),
                                   (1064, x, (g_vd, "id"), "co cong va chung chi, goc con o epoch chuyen doi"),
                                   (1065, x, (g_vd, "id"), "co cong va chung chi, goc o epoch sau")):
        t = TrangThai.khoi_tao(epoch_goc, kh, cc)
        print(f"  epoch goc {epoch_goc}, {ghi}: {t.mo_ta()}; shutdown_poh = {t.shutdown_poh}")

    print("\n## Cac truong hop ma dung chuong trinh")
    def thu(ten, ham):
        try:
            ham()
            print(f"  {ten}: khong loi")
        except Hoang as e:
            print(f"  {ten}: {e}")

    def hai_khoi():
        t = TrangThai()
        t.record_feature_activation(1000)
        t.set_genesis_block((5998, "id_G"))
        t.set_genesis_certificate((5998, "id_khac"))

    def g_sau_s():
        t = TrangThai()
        t.record_feature_activation(1000)
        t.set_genesis_block((6010, "id"))

    def chung_chi_truoc():
        t = TrangThai()
        t.record_feature_activation(1000)
        t.set_genesis_certificate((5998, "id_G"))
        assert t.pha == "Migration"
        t.set_genesis_block((5998, "id_G"))
        assert t.pha == "ReadyToEnable"

    thu("chung chi cho khoi khac khoi da bo phieu Genesis", hai_khoi)
    thu("khoi genesis co slot 6.010 >= migration_slot 6.000", g_sau_s)
    thu("chung chi toi truoc, khoi genesis tim thay sau (cung khoi)", chung_chi_truoc)
    thu("poh_service_is_shutting_down khi con o pha Migration", lambda: TrangThai.khoi_tao(1064, 1000, None).poh_service_is_shutting_down())
