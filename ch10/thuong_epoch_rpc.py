"""Bài toán có lời giải 1 của chương 10: tính lại phần thưởng lạm phát của một tài khoản stake trên mạng chính cho epoch
Alpenglow vừa kết thúc và so với getInflationReward từng lamport. Đây là SỐ ĐO qua RPC công khai (chỉ đọc), tại một
điểm RPC và một thời điểm; chạy lại ở epoch khác sẽ cho số khác.

Gọi E là epoch vừa kết thúc (epoch hiện tại trừ 1). Quy tắc áp dụng, theo mã Agave v4.5.0:
  earned  = tổng cuối - tổng đầu của mục epoch_credits (E, ., .) trong tài khoản vote, đơn vị lamport
            (calc_earned_credits, agave:runtime/src/inflation_rewards/points.rs:146-169)
  thưởng  = floor(earned x stake / total), total = cổ phần ủy quyền của vote account trong epoch E, đọc từ tài khoản
            PDA ["reward_epoch_delegated_stakes"] (calculate_alpenglow_points, points.rs:228-294, phép chia ở :282)
  staker  = floor(thưởng x (10000 - bps) / 10000), voter = thưởng - staker
            (commission_split_preserve_lamports, agave:runtime/src/inflation_rewards/mod.rs:399-419)
stake là delegation.stake của tài khoản TRONG epoch E. RPC chỉ trả trạng thái hiện tại, trong đó thưởng của E đã được
cộng vào delegation.stake (mod.rs:153), nên chương trình lấy stake = delegation.stake hiện tại - thưởng của E và ghi rõ
giả định: tài khoản không bị tách, gộp hay ủy quyền lại từ đầu epoch hiện tại.

Ngoài ra chương trình:
  - đọc và giải mã hai tài khoản PDA ["vote_reward_account"], ["reward_epoch_delegated_stakes"] của khóa cổng alpenglow,
    sysvar EpochRewards và StakeHistory;
  - đếm các mục thưởng theo loại (VATDebit, Voting, Staking, ...) ở khối đầu epoch và ở khối chia thưởng kế tiếp;
  - đo mức tăng epoch_credits của hai tài khoản vote trong epoch hiện tại qua một khoảng slot và so với công thức
    calculate_reward (agave:runtime/src/block_component_processor/vote_reward.rs:484-507);
  - kiểm ở khối đầu các epoch 1063, 1064, 1065 xem có mục VATDebit hay không.

Cách dùng:
  python3 thuong_epoch_rpc.py            gọi RPC (khoảng 25 lời gọi, có nghỉ, mất khoảng 100 giây), ghi ket-qua/thuong_epoch_rpc.json, in bản tóm tắt
  python3 thuong_epoch_rpc.py --doc-lai  không gọi mạng, đọc tệp JSON đã lưu và in lại
Đổi điểm RPC bằng biến môi trường SOLANA_RPC. Không gửi thông tin nào ngoài các lời gọi chỉ đọc."""
import base64
import collections
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import URL, cham, rpc  # noqa: E402
import hang_so as H  # noqa: E402
import giai_ma_stake as G  # noqa: E402

TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "thuong_epoch_rpc.json")
NGHI = 1.5                      # giây nghỉ giữa hai lời gọi
SO_UNG_VIEN = 60                # số tài khoản stake xét ở khối chia thưởng (một lời gọi getMultipleAccounts)
SO_TAI_KHOAN = 6                # số tài khoản stake đem so từng lamport
KHOANG_DO_GIAY = 45             # khoảng thời gian giữa hai lần đọc epoch_credits
SO_DIA_CHI_PHAN_VUNG = 250      # số địa chỉ mỗi khối chia thưởng được lưu lại cho phan_vung.py
SYSVAR_EPOCH_REWARDS = "SysvarEpochRewards1111111111111111111111111"
SYSVAR_STAKE_HISTORY = "SysvarStakeHistory1111111111111111111111111"
EPOCH_KIEM_VAT = (1063, 1064, 1065)


def gio():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")


def goi(phuong_thuc, tham_so=None, thu_lai=4):
    kq = rpc(phuong_thuc, tham_so, thu_lai)
    time.sleep(NGHI)
    return kq


def khoi_dau_tien(slot, toi_da=12):
    """Khối đầu tiên có ở slot, slot+1, ... (slot không có khối thì RPC báo lỗi). Trả (slot, khối) hoặc (None, lỗi)."""
    loi = None
    for s in range(slot, slot + toi_da):
        try:
            return s, goi("getBlock", [s, {"encoding": "json", "transactionDetails": "none", "rewards": True,
                                             "maxSupportedTransactionVersion": 1}], thu_lai=2)
        except Exception as e:  # noqa: BLE001
            loi = str(e)
            time.sleep(NGHI)
    return None, loi


def tom_tat_khoi(slot, b):
    dem, tong = collections.Counter(), collections.Counter()
    for r in b["rewards"]:
        dem[r["rewardType"]] += 1
        tong[r["rewardType"]] += r["lamports"]
    return {"slot": slot, "blockHeight": b["blockHeight"], "blockTime": b["blockTime"], "parentSlot": b["parentSlot"],
            "numRewardPartitions": b.get("numRewardPartitions"), "khoa": sorted(k for k in b if k != "rewards"),
            "dem": dict(dem), "tong": dict(tong)}


def du_lieu_tk(v):
    return base64.b64decode(v["data"][0])


def thu_thap():
    D = {"rpc": URL, "gio_bat_dau": gio()}
    ei = goi("getEpochInfo", [{"commitment": "finalized"}])
    D["epoch_info"] = ei
    E_nay = ei["epoch"]
    E = E_nay - 1
    D["E"] = E
    D["phien_ban"] = goi("getVersion")["solana-core"]

    # 1. Hai tài khoản PDA và hai sysvar
    dc_thuong, bump1 = G.pda([H.HAT_PDA_THUONG], H.CONG_ALPENGLOW)
    dc_co_phan, bump2 = G.pda([H.HAT_PDA_CO_PHAN], H.CONG_ALPENGLOW)
    kq = goi("getMultipleAccounts", [[dc_thuong, dc_co_phan, SYSVAR_EPOCH_REWARDS, SYSVAR_STAKE_HISTORY],
                                     {"encoding": "base64", "commitment": "finalized"}])
    D["slot_pda"] = kq["context"]["slot"]
    v1, v2, v3, v4 = kq["value"]
    D["tk_thuong"] = {"dia_chi": dc_thuong, "bump": bump1, "owner": v1["owner"], "lamports": v1["lamports"],
                      "kich_thuoc": len(du_lieu_tk(v1)), "noi_dung": G.giai_ma_tk_thuong(du_lieu_tk(v1))}
    ep_cp, co_phan = G.giai_ma_tk_co_phan(du_lieu_tk(v2))
    D["tk_co_phan"] = {"dia_chi": dc_co_phan, "bump": bump2, "owner": v2["owner"], "lamports": v2["lamports"],
                       "kich_thuoc": len(du_lieu_tk(v2)), "epoch": ep_cp, "co_phan": co_phan}
    D["epoch_rewards"] = G.giai_ma_epoch_rewards(du_lieu_tk(v3))
    D["epoch_rewards_lamports"] = v3["lamports"]
    sh = G.giai_ma_stake_history(du_lieu_tk(v4))
    D["stake_history"] = sh[:6]
    D["stake_history_so_muc"] = len(sh)
    D["stake_history_kich_thuoc"] = len(du_lieu_tk(v4))

    # 2. Khối đầu epoch hiện tại (trả hoa hồng của E, trừ VAT cho quyền tham gia epoch E_nay + 1) và khối chia thưởng kế
    s0, b0 = khoi_dau_tien(E_nay * H.SLOT_MOI_EPOCH)
    D["khoi_dau"] = tom_tat_khoi(s0, b0)
    D["vat_dau"] = sorted(r["pubkey"] for r in b0["rewards"] if r["rewardType"] == "VATDebit")
    D["vat_mau"] = [r for r in b0["rewards"] if r["rewardType"] == "VATDebit"][:2]
    D["voting_dau"] = {r["pubkey"]: r["lamports"] for r in b0["rewards"] if r["rewardType"] == "Voting"}
    D["voting_mau"] = [r for r in b0["rewards"] if r["rewardType"] == "Voting"][:2]
    s1, b1 = khoi_dau_tien(s0 + 1)
    D["khoi_chia"] = tom_tat_khoi(s1, b1)
    ung_vien = sorted((r for r in b1["rewards"] if r["rewardType"] == "Staking"), key=lambda r: -r["lamports"])[:SO_UNG_VIEN]
    D["mau_deactivated"] = [r for r in b1["rewards"] if r["rewardType"] == "DeactivatedStake"][:2]
    # địa chỉ nhận thưởng của hai khối chia thưởng đầu (phân vùng 0 và 1), để phan_vung.py kiểm hàm băm phân vùng
    s2, b2 = khoi_dau_tien(s1 + 1)
    D["khoi_chia_2"] = tom_tat_khoi(s2, b2)
    D["phan_vung"] = [{"slot": s, "blockHeight": b["blockHeight"],
                       "dia_chi": [r["pubkey"] for r in b["rewards"] if r["rewardType"] in ("Staking", "DeactivatedStake")][:SO_DIA_CHI_PHAN_VUNG]}
                      for s, b in ((s1, b1), (s2, b2))]

    # 3. Khối đầu epoch E (VAT cho quyền tham gia epoch hiện tại; hoa hồng của E - 1): dùng để dựng lại trọng số của epoch này
    sp, bp = khoi_dau_tien(E * H.SLOT_MOI_EPOCH)
    D["khoi_dau_truoc"] = tom_tat_khoi(sp, bp)
    D["vat_truoc"] = sorted(r["pubkey"] for r in bp["rewards"] if r["rewardType"] == "VATDebit")
    D["voting_truoc"] = {r["pubkey"]: r["lamports"] for r in bp["rewards"] if r["rewardType"] == "Voting"}

    # 4. Mọi tài khoản vote (một lời gọi): epochCredits của 5 epoch gần nhất, hoa hồng, cổ phần hiện tại
    va = goi("getVoteAccounts", [{"commitment": "finalized"}])
    D["so_vote_current"], D["so_vote_delinquent"] = len(va["current"]), len(va["delinquent"])
    D["vote"] = {v["votePubkey"]: {"node": v["nodePubkey"], "activatedStake": v["activatedStake"],
                                   "bps": v.get("inflationRewardsCommissionBps", v["commission"] * 100),
                                   "epochCredits": v["epochCredits"]} for v in va["current"] + va["delinquent"]}

    # 5. Ứng viên: các tài khoản stake nhận thưởng lớn nhất trong khối chia thưởng
    kq = goi("getMultipleAccounts", [[r["pubkey"] for r in ung_vien], {"encoding": "base64", "commitment": "finalized"}])
    slot_doc = kq["context"]["slot"]
    ds = []
    for r, v in zip(ung_vien, kq["value"]):
        if v is None or v["owner"] != "Stake11111111111111111111111111111111111111":
            continue
        d = du_lieu_tk(v)
        s = G.giai_ma_stake(d)
        if s["the"] != 2 or s["stake.delegation.voter_pubkey"] not in co_phan:
            continue
        ds.append({"stake": r["pubkey"], "thuong_khoi": r["lamports"], "postBalance_khoi": r["postBalance"],
                   "stake_lamports": v["lamports"], "stake_du_lieu": base64.b64encode(d).decode(),
                   "vote": s["stake.delegation.voter_pubkey"], "slot_doc": slot_doc})
    # chọn: tài khoản ủy quyền cho vote account lớn nhất, sau đó ưu tiên vote account khác nhau có hoa hồng khác 0
    ds.sort(key=lambda x: -co_phan[x["vote"]])
    chon, da_co = [ds[0]], {ds[0]["vote"]}
    for uu_tien in (True, False):
        for x in ds:
            if len(chon) >= SO_TAI_KHOAN:
                break
            co_hh = D["vote"].get(x["vote"], {}).get("bps", 0) not in (0, 10000)
            if x["vote"] not in da_co and (co_hh or not uu_tien):
                chon.append(x)
                da_co.add(x["vote"])
    ir = goi("getInflationReward", [[x["stake"] for x in chon], {"epoch": E, "commitment": "finalized"}])
    for x, r in zip(chon, ir):
        x["inflation_reward"] = r
    kq = goi("getMultipleAccounts", [[x["vote"] for x in chon], {"encoding": "base64", "commitment": "finalized"}])
    for x, v in zip(chon, kq["value"]):
        d = du_lieu_tk(v)
        g = G.giai_ma_vote(d)
        x["vote_lamports"] = v["lamports"]
        x["vote_bps_tk"] = g["inflation_rewards_commission_bps"]
        x["vote_collector"] = g["inflation_rewards_collector"]
        x["vote_epoch_credits_cuoi"] = [list(e) for e in g["epoch_credits"][-3:]]
        x["vote_du_lieu"] = base64.b64encode(d).decode()
    for x in chon[1:]:
        x.pop("vote_du_lieu", None)        # chỉ giữ dữ liệu thô của tài khoản vote đầu tiên (cho giai_ma_stake.py)
    D["tai_khoan_chinh"] = chon[0]
    D["tai_khoan"] = chon

    # 6. Thưởng mỗi slot của epoch hiện tại: đọc epoch_credits của hai tài khoản vote hai lần
    theo_cp = sorted(co_phan.items(), key=lambda kv: -kv[1])
    do = [theo_cp[2][0], theo_cp[len(theo_cp) // 5][0], theo_cp[len(theo_cp) // 2][0]]
    lan = []
    for i in range(2):
        kq = rpc("getMultipleAccounts", [do, {"encoding": "base64", "commitment": "finalized"}])
        lan.append({"slot": kq["context"]["slot"], "gio": gio(),
                    "credits": [list(G.giai_ma_vote(du_lieu_tk(v))["epoch_credits"][-1]) for v in kq["value"]]})
        if i == 0:
            time.sleep(KHOANG_DO_GIAY)
    time.sleep(NGHI)
    s_a, s_b = lan[0]["slot"], lan[1]["slot"]
    lanh_dao = goi("getSlotLeaders", [s_a + 1, s_b - s_a])
    D["do_slot"] = {"vote": do, "lan": lan, "lanh_dao": dict(collections.Counter(lanh_dao)),
                    "so_slot_lanh_dao": [sum(1 for x in lanh_dao if x == D["vote"][v]["node"]) for v in do]}

    # 7. VATDebit ở khối đầu các epoch quanh lúc chuyển đổi
    D["vat_lich_su"] = []
    for ep in EPOCH_KIEM_VAT:
        s, b = khoi_dau_tien(ep * H.SLOT_MOI_EPOCH, toi_da=6)
        D["vat_lich_su"].append({"epoch": ep, "loi": b} if s is None else dict(tom_tat_khoi(s, b), epoch=ep))
    D["gio_ket_thuc"] = gio()
    D["dau_trang"] = (f"nguon: {URL}; slot {ei['absoluteSlot']}; epoch {E_nay} (slot thu {cham(ei['slotIndex'])} trong "
                      f"{cham(ei['slotsInEpoch'])}); lay tu {D['gio_bat_dau']} den {D['gio_ket_thuc']}")
    return D


def earned(D, vote, epoch):
    for e, cuoi, dau in D["vote"].get(vote, {}).get("epochCredits", []):
        if e == epoch:
            return cuoi - dau, cuoi, dau
    return 0, None, None


def in_ra(D):
    E = D["E"]
    cp = D["tk_co_phan"]["co_phan"]
    print("# SO DO tu RPC cong khai cua mang chinh (chi doc), khong phai mo phong. Mot diem RPC, mot thoi diem.")
    print(f"# {D['dau_trang']}")
    print(f"# phien ban nut RPC: {D['phien_ban']}; epoch duoc thuong E = {E} (epoch chuyen doi la {H.MC_EPOCH_CHUYEN_DOI}: "
          f"E {'la epoch Alpenglow thuan' if E > H.MC_EPOCH_CHUYEN_DOI else 'KHONG phai epoch Alpenglow thuan'})")
    print("# quy tac: agave:runtime/src/inflation_rewards/points.rs:146-169, :228-294; mod.rs:399-419; "
          "agave:runtime/src/block_component_processor/vote_reward.rs:484-507")

    t = D["tk_thuong"]
    print(f"\n## 1. Tai khoan PDA [\"vote_reward_account\"] cua khoa cong alpenglow (slot doc {cham(D['slot_pda'])})")
    print(f"dia chi {t['dia_chi']} (bump {t['bump']}); chu so huu {t['owner']}; {t['kich_thuoc']} byte; {cham(t['lamports'])} lamport "
          f"(tien giu cho cua {t['kich_thuoc']} byte = {cham(H.tien_giu_cho(t['kich_thuoc']))})")
    for ten in ("current", "prev"):
        x = t["noi_dung"][ten]
        if x:
            print(f"  {ten:<8}: epoch {x['epoch']}, slots_per_epoch {cham(x['slots_per_epoch'])}, max_possible_validator_reward "
                  f"{cham(x['max_possible_validator_reward'])} lamport (= {x['max_possible_validator_reward'] / 1e9:,.3f} SOL)")
    I_nay = t["noi_dung"]["current"]["max_possible_validator_reward"]
    I_E = t["noi_dung"]["prev"]["max_possible_validator_reward"] if t["noi_dung"]["prev"] else None

    c = D["tk_co_phan"]
    W_pda = sum(cp.values())
    print(f"\n## 2. Tai khoan PDA [\"reward_epoch_delegated_stakes\"]")
    print(f"dia chi {c['dia_chi']} (bump {c['bump']}); chu so huu {c['owner']}; {cham(c['kich_thuoc'])} byte "
          f"(= 16 + 40 x {len(cp)}); {cham(c['lamports'])} lamport")
    print(f"  epoch {c['epoch']}; {len(cp)} tai khoan vote; tong co phan {cham(W_pda)} lamport (= {W_pda / 1e9:,.0f} SOL); "
          f"so muc co phan bang 0: {sum(1 for x in cp.values() if x == 0)}")
    print(f"  kich thuoc toi da cua tai khoan (2.000 muc) = 16 + 40 x 2000 = {cham(16 + 40 * 2000)} byte; tien giu cho cua kich thuoc do = "
          f"{cham(H.tien_giu_cho(16 + 40 * 2000))} lamport (so du doc duoc: {cham(c['lamports'])})")
    lon = sorted(cp.items(), key=lambda kv: -kv[1])
    print("  nam tai khoan vote lon nhat: " + "; ".join(f"{k[:8]}.. {v / 1e9:,.0f} SOL ({v / W_pda * 100:.2f}%)" for k, v in lon[:5]))

    er = D["epoch_rewards"]
    print(f"\n## 3. Sysvar EpochRewards va StakeHistory")
    print("  EpochRewards: " + ", ".join(f"{k} = {cham(v) if isinstance(v, int) and not isinstance(v, bool) else v}" for k, v in er.items()))
    print(f"  StakeHistory: {cham(D['stake_history_kich_thuoc'])} byte, {D['stake_history_so_muc']} muc; muc moi nhat (epoch, effective, "
          f"activating, deactivating):")
    for e, a, b, dd in D["stake_history"][:3]:
        print(f"    {e}: {cham(a)}  {cham(b)}  {cham(dd)}")

    k0, k1 = D["khoi_dau"], D["khoi_chia"]
    print(f"\n## 4. Khoi dau epoch {E + 1} (slot {cham(k0['slot'])}, chieu cao {cham(k0['blockHeight'])}, "
          f"{datetime.datetime.fromtimestamp(k0['blockTime'], datetime.timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC')})")
    print(f"  cac khoa getBlock tra ve: {k0['khoa']}; numRewardPartitions = {k0['numRewardPartitions']}")
    for loai in sorted(k0["dem"]):
        print(f"  {loai:<18}{k0['dem'][loai]:>6} muc, tong {cham(k0['tong'][loai])} lamport (= {k0['tong'][loai] / 1e9:,.3f} SOL)")
    n_vat = k0["dem"].get("VATDebit", 0)
    print(f"  VATDebit: {n_vat} muc x {cham(H.VAT)} = {cham(n_vat * H.VAT)}; tong doc duoc {cham(-k0['tong'].get('VATDebit', 0))}: "
          f"{'khop' if n_vat * H.VAT == -k0['tong'].get('VATDebit', 0) else 'LECH'}")
    print(f"  vi du muc VATDebit: {D['vat_mau'][0] if D['vat_mau'] else None}")
    print(f"  vi du muc Voting  : {D['voting_mau'][0] if D['voting_mau'] else None}")
    print(f"  tap dia chi VATDebit trung voi tap khoa cua tai khoan PDA co phan: {set(D['vat_dau']) == set(cp)} "
          f"({len(D['vat_dau'])} va {len(cp)})")
    print(f"  khoi chia thuong dau tien (slot {cham(k1['slot'])}, chieu cao {cham(k1['blockHeight'])}; "
          f"distribution_starting_block_height = {cham(er['distribution_starting_block_height'])}):")
    for loai in sorted(k1["dem"]):
        print(f"    {loai:<18}{k1['dem'][loai]:>6} muc, tong {cham(k1['tong'][loai])} lamport")
    if D.get("mau_deactivated"):
        print(f"  vi du muc DeactivatedStake: {D['mau_deactivated'][0]}")
    print("  (chi phan thuong khac 0 duoc ghi vao danh sach rewards cua khoi: agave:runtime/src/bank/partitioned_epoch_rewards/distribution.rs:228-241)")
    P = er["num_partitions"]
    n_khoi = k1["dem"].get("Staking", 0) + k1["dem"].get("DeactivatedStake", 0)
    print(f"  so phan vung P = {P}: so phan thuong N thoa ceil(N / {H.GHI_MOI_KHOI}) = P nam trong ({cham((P - 1) * H.GHI_MOI_KHOI)}; "
          f"{cham(P * H.GHI_MOI_KHOI)}]; phan vung dau co {n_khoi} tai khoan (trung binh ky vong N / P <= {H.GHI_MOI_KHOI}); "
          f"thoi gian chia = {P} khoi x 0,2 s = {P * 0.2:.0f} s neu khong co slot trong")

    print(f"\n## 5. Bai toan 1: tinh lai thuong epoch {E} cua {len(D['tai_khoan'])} tai khoan stake va so voi getInflationReward")
    print("  stake_E = delegation.stake hien tai - thuong E (gia dinh tai khoan khong doi tu dau epoch hien tai);")
    print("  thuong = floor(earned x stake_E / total); staker = floor(thuong x (10000 - bps) / 10000)")
    khop = 0
    for i, x in enumerate(D["tai_khoan"]):
        s = G.giai_ma_stake(base64.b64decode(x["stake_du_lieu"]))
        ern, cuoi, dau = earned(D, x["vote"], E)
        bps = D["vote"][x["vote"]]["bps"]
        ir = x["inflation_reward"]
        amount = ir["amount"] if ir else 0
        stake_nay = s["stake.delegation.stake"]
        stake_E = stake_nay - amount
        total = cp[x["vote"]]
        thuong = ern * stake_E // total
        voter, staker = H.chia_hoa_hong(thuong, bps)
        lech = staker - amount
        khop += lech == 0
        print(f"  [{i + 1}] stake {x['stake']}")
        print(f"      vote {x['vote']} (co phan epoch {E}: {cham(total)} lamport, hang {1 + sum(1 for v in cp.values() if v > total)}/{len(cp)}); "
              f"hoa hong {bps} bps (trong tai khoan vote: {x['vote_bps_tk']}); noi nhan hoa hong "
              f"{'chinh tai khoan vote' if x['vote_collector'] == x['vote'] else x['vote_collector']}")
        print(f"      epoch_credits ({E}, {cham(cuoi)}, {cham(dau)}): earned = {cham(ern)} lamport")
        print(f"      delegation.stake hien tai {cham(stake_nay)}; activation_epoch {s['stake.delegation.activation_epoch']}; "
              f"deactivation_epoch {G._so(s['stake.delegation.deactivation_epoch'])}; credits_observed {cham(s['stake.credits_observed'])} "
              f"({'= tong cuoi cua E' if s['stake.credits_observed'] == cuoi else 'KHAC tong cuoi cua E'})")
        print(f"      stake_E = {cham(stake_E)}; thuong = floor({cham(ern)} x {cham(stake_E)} / {cham(total)}) = {cham(thuong)}; "
              f"chia: voter {cham(voter)}, staker {cham(staker)}")
        print(f"      getInflationReward: amount {cham(amount)}, effectiveSlot {ir and ir['effectiveSlot']}, postBalance {ir and cham(ir['postBalance'])}, "
              f"commission {ir and ir.get('commission')}; muc Staking trong khoi: {cham(x['thuong_khoi'])}")
        print(f"      => du doan - so tren chuoi = {lech} lamport ({'KHOP tung lamport' if lech == 0 else 'LECH'})")
        print(f"      neu dung nham delegation.stake hien tai (da gom thuong) thi ra {cham(ern * stake_nay // total)}, lech {cham(ern * stake_nay // total - thuong)} lamport")
    print(f"  ket qua: {khop}/{len(D['tai_khoan'])} tai khoan khop tung lamport")

    print(f"\n## 6. Tong hop epoch {E}")
    tong_earned = sum(earned(D, v, E)[0] for v in cp)
    co_muc = sum(1 for v in cp if earned(D, v, E)[1] is not None)
    tong_voting = k0["tong"].get("Voting", 0)
    print(f"  ngan sach I cua epoch {E} (muc prev cua vote_reward_account): {cham(I_E) if I_E else '?'} lamport")
    print(f"  tong earned cua {co_muc}/{len(cp)} tai khoan vote co muc epoch_credits cua {E}: {cham(tong_earned)} lamport"
          + (f" = {tong_earned / I_E * 100:.3f}% ngan sach" if I_E else ""))
    print(f"  hoa hong tra o khoi dau epoch (Voting): {cham(tong_voting)} lamport = {tong_voting / tong_earned * 100:.3f}% cua tong earned")
    print(f"  EpochRewards.total_rewards = {cham(er['total_rewards'])} ({'bang' if er['total_rewards'] == I_E else 'khac'} ngan sach I); "
          f"distributed_rewards = {cham(er['distributed_rewards'])}; total_points = {er['total_points']}")
    print(f"  distributed_rewards / tong earned = {er['distributed_rewards'] / tong_earned * 100:.4f}%; phan khong duoc duc so voi ngan sach: "
          + (f"{cham(I_E - er['distributed_rewards'])} lamport ({(I_E - er['distributed_rewards']) / I_E * 100:.3f}%)" if I_E else "?"))
    print(f"  loi suat tho cua nguoi uy quyen trong epoch {E}: tong earned / tong co phan = {tong_earned / W_pda * 100:.5f}% moi epoch "
          f"(~ {tong_earned / W_pda / (H.SLOT_MOI_EPOCH / float(H.SLOT_MOI_NAM)) * 100:.3f}% moi nam, chua tru hoa hong, chua tinh lai kep)")

    print(f"\n## 7. Thuong moi slot trong epoch {E + 1}: muc tang epoch_credits qua mot khoang slot")
    do = D["do_slot"]
    s_a, s_b = do["lan"][0]["slot"], do["lan"][1]["slot"]
    print(f"  hai lan doc (getMultipleAccounts, finalized): slot {cham(s_a)} ({do['lan'][0]['gio']}) va slot {cham(s_b)} ({do['lan'][1]['gio']}); "
          f"khoang {s_b - s_a} slot")
    # dựng lại trọng số của epoch E + 1 (epoch_stakes[E + 1], chụp ở đầu epoch E): cổ phần epoch E trừ phần thưởng của E - 1 đã cộng dồn
    vat_truoc = set(D["vat_truoc"])
    sigma = {}
    for v in vat_truoc:
        goc = cp.get(v, D["vote"].get(v, {}).get("activatedStake", 0))
        sigma[v] = goc - (earned(D, v, E - 1)[0] - D["voting_truoc"].get(v, 0))
    W = sum(sigma.values())
    thieu = vat_truoc - set(cp)
    print(f"  tap tai khoan vote cua epoch {E + 1} = {len(vat_truoc)} dia chi co muc VATDebit o khoi dau epoch {E} (slot {cham(D['khoi_dau_truoc']['slot'])}); "
          f"{len(thieu)} dia chi khong con trong tai khoan PDA (dung activatedStake hien tai)")
    print(f"  trong so sigma_v cua epoch {E + 1} khong doc duoc qua RPC; dung lai GAN DUNG: co phan epoch {E} (PDA) tru thuong epoch {E - 1} "
          f"cua nguoi uy quyen (earned - hoa hong)")
    print(f"  W dung lai = {cham(W)} lamport (tong PDA: {cham(W_pda)}); I cua epoch {E + 1} = {cham(I_nay)}")
    for i, v in enumerate(do["vote"]):
        c0, c1 = do["lan"][0]["credits"][i], do["lan"][1]["credits"][i]
        delta = c1[1] - c0[1]
        vb, ld = H.thuong_slot(I_nay, sigma.get(v, cp[v]), W)
        vb_pda, _ = H.thuong_slot(I_nay, cp[v], W_pda)
        k = s_b - s_a
        print(f"  vote {v[:8]}.. (co phan {cp[v] / W_pda * 100:.3f}%): tang {cham(delta)} lamport trong {k} slot; so slot lam lanh dao trong khoang: "
              f"{do['so_slot_lanh_dao'][i]}")
        print(f"      tang / so slot = {delta / k:.3f}; chia het cho so slot: {delta % k == 0}; du doan floor(floor(I sigma / (n W)) / 2) = {cham(vb)} "
              f"(theo trong so dung lai), {cham(vb_pda)} (theo PDA khong hieu chinh)")
        if delta % k == 0:
            print(f"      => moi slot cong dung {cham(delta // k)} lamport; lech so voi du doan: {delta // k - vb} lamport")
    print("  ghi chu: slot khong co khoi thi chung chi thuong cua slot truoc do 8 slot khong duoc nop; lanh dao con nhan them phan lanh dao.")

    print(f"\n## 8. Muc VATDebit o khoi dau cac epoch quanh luc bat cong alpenglow (slot {cham(H.MC_SLOT_ALPENGLOW)})")
    for x in D["vat_lich_su"]:
        if "loi" in x:
            print(f"  epoch {x['epoch']}: khong lay duoc khoi ({x['loi'][:120]})")
        else:
            print(f"  epoch {x['epoch']} (slot {cham(x['slot'])}): " + ", ".join(f"{k} {v} muc / {cham(x['tong'][k])} lamport" for k, v in sorted(x["dem"].items()))
                  + f"; numRewardPartitions = {x['numRewardPartitions']}")


def main():
    if "--doc-lai" in sys.argv:
        D = json.load(open(TEP, encoding="utf8"))
    else:
        D = thu_thap()
        json.dump(D, open(TEP, "w", encoding="utf8"), separators=(",", ":"))
    in_ra(D)


if __name__ == "__main__":
    main()
