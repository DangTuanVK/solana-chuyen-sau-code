"""Thưởng bỏ phiếu mỗi slot dưới Alpenglow, thưởng của tài khoản stake và phép chia hoa hồng: tính tay, kiểm bằng Python
(số nguyên, đúng từng phép làm tròn của mã). Mọi số trong tệp này là số MINH HỌA; số của mạng chính ở
thuong_epoch_rpc.txt và kinh_te_rpc.txt.

Quy tắc đọc từ mã:
  calculate_reward                      agave:runtime/src/block_component_processor/vote_reward.rs:484-507
  update_accounts (cộng phần lãnh đạo)  vote_reward.rs:371-422;  increment_credits  :530-594
  calculate_alpenglow_points            agave:runtime/src/inflation_rewards/points.rs:228-294 (phép chia ở :282)
  commission_split_preserve_lamports    agave:runtime/src/inflation_rewards/mod.rs:399-419;  commission_split  :365-392
Ví dụ thu nhỏ: năm tài khoản vote A-E có 30, 25, 20, 15, 10 phần trăm của W = 400 triệu SOL; ngân sách epoch
I = 50.376.959.280.913 lamport (cung 600 triệu SOL, t = 5,9; xem lam_phat.txt)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
import hang_so as H  # noqa: E402

I = int(H.ti_le_lam_phat(5.9) * float(600_000_000 * H.LAMPORT_MOI_SOL) * (H.SLOT_MOI_EPOCH / float(H.SLOT_MOI_NAM)))
W = 400_000_000 * H.LAMPORT_MOI_SOL
N = H.SLOT_MOI_EPOCH
TEN = "ABCDE"
PHAN_TRAM = [30, 25, 20, 15, 10]


def tang_credits(epoch_credits, epoch_chuyen_doi, epoch, moi):
    """increment_credits (vote_reward.rs:530-594), không gồm giới hạn 64 mục."""
    if epoch == epoch_chuyen_doi and H.MOC_CHUYEN_DOI not in epoch_credits:
        epoch_credits.append(H.MOC_CHUYEN_DOI)
    if not epoch_credits:
        epoch_credits.append((epoch, moi, 0))
        return
    cuoi = epoch_credits[-1]
    if cuoi == H.MOC_CHUYEN_DOI:
        truoc = epoch_credits[-2][1] if len(epoch_credits) >= 2 else 0
        epoch_credits.append((epoch, moi + truoc, truoc))
        return
    e, f, i = cuoi
    if e == epoch:
        epoch_credits[-1] = (e, f + moi, i)
    elif f == i:                                   # epoch cũ không kiếm được gì: dùng lại mục
        epoch_credits[-1] = (epoch, f + moi, i)
    else:
        epoch_credits.append((epoch, f + moi, f))


def main():
    assert I == 50_376_959_280_913
    print("# Thuong moi slot, thuong tai khoan stake, chia hoa hong: TINH TAY, kiem bang Python (so nguyen). Moi so la so MINH HOA.")
    print(f"# quy tac: agave:runtime/src/block_component_processor/vote_reward.rs:484-507 ({H.nguon('THUONG_CHIA_DOI')}), "
          "agave:runtime/src/inflation_rewards/points.rs:282, agave:runtime/src/inflation_rewards/mod.rs:399-419")
    print(f"# I = {cham(I)} lamport; W = {cham(W)} lamport (400 trieu SOL); n_E = {cham(N)} slot")

    print("\n## 1. Mot trinh xac thuc giu 1% co phan")
    sig = W // 100
    thuong = I * sig // (N * W)
    vb, ld = H.thuong_slot(I, sig, W)
    print(f"reward = floor(I x sigma / (n_E x W)) = floor({cham(I)} x {cham(sig)} / ({cham(N)} x {cham(W)})) = {cham(thuong)} lamport moi slot")
    print(f"nguoi bo phieu: floor(reward / 2) = {cham(vb)}; lanh dao: reward - floor(reward / 2) = {cham(ld)}")
    print(f"bo phieu du ca epoch: {cham(vb)} x {cham(N)} = {cham(vb * N)} lamport = {vb * N / 1e9:.2f} SOL (phan nguoi bo phieu)")
    print(f"gia tri chinh xac I x 1% / 2 = {I / 200 / 1e9:.5f} SOL; mat do lam tron: {cham(I // 200 - vb * N)} lamport")

    print("\n## 2. Vi du A-E (30, 25, 20, 15, 10 phan tram cua W): moi slot")
    print(f"{'tk':>3}{'sigma (SOL)':>14}{'reward':>12}{'nguoi bo phieu':>16}{'phan lanh dao':>15}")
    rw = {}
    for ten, pt in zip(TEN, PHAN_TRAM):
        s = W * pt // 100
        v, l = H.thuong_slot(I, s, W)
        rw[ten] = (s, v, l)
        print(f"{ten:>3}{s / 1e9:>14,.0f}{cham(v + l):>12}{cham(v):>16}{cham(l):>15}")
    tong_ld = sum(x[2] for x in rw.values())
    tong_vb = sum(x[1] for x in rw.values())
    print(f"mot khoi co chung chi thuong day du: nguoi bo phieu nhan tong {cham(tong_vb)}, lanh dao nhan tong {cham(tong_ld)}; "
          f"tong {cham(tong_vb + tong_ld)}; I / n_E = {I / N:,.3f}")
    print(f"ca epoch neu moi khoi day du: {cham((tong_vb + tong_ld) * N)} lamport; khong duoc duc do lam tron: {cham(I - (tong_vb + tong_ld) * N)} lamport")
    print("neu D vang mat trong mot slot: phan cua D (" + cham(rw['D'][1]) + ") va phan lanh dao ung voi D (" + cham(rw['D'][2])
          + f") khong duoc ghi; khoi do chi ghi {cham(tong_vb + tong_ld - rw['D'][1] - rw['D'][2])} lamport")

    print("\n## 3. Bai toan 2: thu nhap mot epoch cua trinh xac thuc E (10% co phan), bo phieu du, lam lanh dao dung ti le")
    sE, vE, lE = rw["E"]
    so_slot_ld = N * 10 // 100
    phieu = vE * N
    lanh_dao = tong_ld * so_slot_ld
    print(f"phan bo phieu: {cham(vE)} x {cham(N)} = {cham(phieu)} lamport = {phieu / 1e9:,.3f} SOL")
    print(f"phan lanh dao: E dan {cham(so_slot_ld)} slot (10%), moi khoi nhan {cham(tong_ld)} = {cham(lanh_dao)} lamport = {lanh_dao / 1e9:,.3f} SOL")
    earned = phieu + lanh_dao
    print(f"earned cua tai khoan vote E (ghi vao epoch_credits): {cham(earned)} lamport = {earned / 1e9:,.3f} SOL; I x 10% = {I / 10 / 1e9:,.3f} SOL")
    for bps in (750, 10000):
        voter, staker = H.chia_hoa_hong(earned, bps)
        print(f"  hoa hong {bps} bps (ap len tong earned, xap xi vi ma chia theo tung tai khoan stake): trinh xac thuc {voter / 1e9:,.3f} SOL, "
              f"nguoi uy quyen {staker / 1e9:,.3f} SOL; tru VAT {H.VAT / 1e9} SOL con {(voter - H.VAT) / 1e9:,.3f} SOL")
    print(f"muc co phan hoa von trong mang minh hoa: sigma = VAT x W / (c x I)")
    for bps in (10000, 750):
        sg = H.VAT * W * 10000 // (bps * I)
        print(f"  c = {bps} bps: {sg / 1e9:,.0f} SOL ({sg / W * 100:.5f}% cua W)")
    print("epoch thu nho 16 slot voi lich 'CCCC BBBB BBBB CCCC' (lich_16_slot.txt, epoch 1): E khong dan slot nao, chi nhan phan bo phieu;")
    print(f"  ngan sach 16 slot = floor(I x 16 / n_E) = {cham(I * 16 // N)}; E nhan 16 x {cham(vE)} = {cham(16 * vE)}; "
          f"C nhan 16 x {cham(rw['C'][1])} + 8 x {cham(tong_ld)} = {cham(16 * rw['C'][1] + 8 * tong_ld)}")

    print("\n## 4. Thuong cua mot tai khoan stake uy quyen cho E va phep chia hoa hong")
    stake = 1_000 * H.LAMPORT_MOI_SOL
    thuong_stake = earned * stake // sE
    print(f"stake = 1000 SOL, total = sigma_E = {sE / 1e9:,.0f} SOL: thuong = floor(earned x stake / total) = floor({cham(earned)} x {cham(stake)} / {cham(sE)}) "
          f"= {cham(thuong_stake)} lamport")
    voter, staker = H.chia_hoa_hong(thuong_stake, 750)
    print(f"hoa hong 750 bps: staker = floor({cham(thuong_stake)} x 9250 / 10000) = {cham(staker)}; voter = {cham(voter)}; tong {cham(voter + staker)}")
    print(f"loi suat mot epoch cua nguoi uy quyen: {staker / stake * 100:.6f}%; x 365,2422 epoch = {staker / stake * 365.2422 * 100:.3f}% moi nam (chua lai kep)")
    on = 1_000_003
    v1, s1 = H.chia_hoa_hong(on, 750)
    v0, s0 = H.chia_hoa_hong_tower(on, 750)
    print(f"vi du lam tron: thuong {cham(on)} lamport, 750 bps: ban giu lamport (voter, staker) = ({cham(v1)}; {cham(s1)}), tong {cham(v1 + s1)}; "
          f"ban TowerBFT = ({cham(v0)}; {cham(s0)}), tong {cham(v0 + s0)}, mat {on - v0 - s0} lamport")
    for bps in (0, 10000):
        print(f"  {bps} bps: {H.chia_hoa_hong(on, bps)}")

    print("\n## 5. epoch_credits qua epoch chuyen doi (increment_credits), so minh hoa")
    ec = [(1062, 2_000_000, 1_990_000), (1063, 2_010_000, 2_000_000)]
    buoc = [(1064, None, "TowerBFT: epoch chuyen doi, 500 credit truoc slot G (them qua chuong trinh vote, khong qua ham nay)"),
            (1064, 583_066, "phieu Alpenglow dau tien cua epoch chuyen doi"),
            (1064, 583_066, "slot ke"), (1065, 583_066, "epoch Alpenglow thuan dau tien"), (1065, 583_067 * 5, "phan lanh dao")]
    for epoch, moi, ghi_chu in buoc:
        if moi is None:
            ec.append((1064, 2_010_500, 2_010_000))
        else:
            tang_credits(ec, 1064, epoch, moi)
        print(f"  {ghi_chu}: " + ", ".join("MOC" if e == H.MOC_CHUYEN_DOI else str(e) for e in ec[-4:]))
    print("  muc (1064, ., .) dau la credit TowerBFT, muc sau MOC la lamport; tong cuoi cua muc lamport bat dau tu tong cuoi cua muc TowerBFT")


if __name__ == "__main__":
    main()
