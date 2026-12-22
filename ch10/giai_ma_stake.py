"""Giải mã các tài khoản của chương 10 bằng struct.unpack: tài khoản stake (StakeStateV2, 200 byte), tài khoản vote
(VoteStateV4, 3.762 byte), sysvar StakeHistory và EpochRewards, hai tài khoản PDA của phần thưởng Alpenglow.

Bố cục đọc từ mã (không phải suy đoán từ dữ liệu):
  StakeStateV2     stake:interface/src/state.rs:200 (enum, thẻ u32), Meta :497, Authorized :405, Lockup :362,
                   Delegation :570, Stake :1033; StakeFlags stake:interface/src/stake_flags.rs
  VoteStateV4      sdk:vote-interface/src/state/vote_state_v4.rs:35-76 (thẻ phiên bản u32 = 3 đứng trước)
  StakeHistory     sdk:stake-history/src/lib.rs: Vec<(Epoch, StakeHistoryEntry)>, độ dài u64, mỗi mục 32 byte
  EpochRewards     sdk:epoch-rewards/src/lib.rs:27-59 (81 byte dữ liệu bincode)
  EpochInflationAccountState   agave:runtime/src/block_component_processor/vote_reward/epoch_inflation_account_state.rs:37-89
  RewardEpochDelegatedStakesAccount   agave:runtime/src/alpenglow_epoch_type.rs:23-33
Mọi số nguyên là little-endian; Vec và VecDeque có tiền tố độ dài u64; Option có một byte thẻ (bincode và wincode cấu
hình mặc định cho cùng dạng byte với các kiểu này).

Chạy trực tiếp: đọc ket-qua/thuong_epoch_rpc.json (do thuong_epoch_rpc.py ghi, chứa dữ liệu thô base64 của tài khoản
stake và tài khoản vote được chọn) và in bảng trường, offset, kích thước, giá trị. Chương trình này không gọi mạng."""
import base64
import hashlib
import json
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
from hang_so import (KICH_THUOC_STAKE, KICH_THUOC_VOTE, TIEN_GIU_CHO_GIA, KICH_THUOC_KHOA_BLS, SO_MUC_LICH_SU,  # noqa: E402
                     MOC_CHUYEN_DOI, tien_giu_cho)

U64_MAX = 2**64 - 1
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b):
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = _B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def b58_giai(s):
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\0" * (len(s) - len(s.lstrip("1"))) + b


# --- Địa chỉ dẫn xuất (PDA): sha256(hạt giống ‖ bump ‖ program_id ‖ "ProgramDerivedAddress"), lấy bump lớn nhất cho điểm
#     KHÔNG nằm trên đường cong Ed25519 (chương 2). Kiểm "trên đường cong" bằng cách giải nén điểm.
_P = 2**255 - 19
_D = (-121665 * pow(121666, _P - 2, _P)) % _P


def _tren_duong_cong(b):
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= _P:
        return False
    u, v = (y * y - 1) % _P, (_D * y * y + 1) % _P
    x2 = u * pow(v, _P - 2, _P) % _P
    if x2 == 0:
        return True
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * pow(2, (_P - 1) // 4, _P) % _P
    return (x * x - x2) % _P == 0


def pda(cac_hat, chuong_trinh_b58):
    """Pubkey::find_program_address: trả (địa chỉ base58, bump)."""
    pid = b58_giai(chuong_trinh_b58).rjust(32, b"\0")
    for bump in range(255, -1, -1):
        h = hashlib.sha256(b"".join(cac_hat) + bytes([bump]) + pid + b"ProgramDerivedAddress").digest()
        if not _tren_duong_cong(h):
            return b58(h), bump
    raise ValueError("khong tim duoc bump")


# --- Tài khoản stake ---
BO_CUC_STAKE = [  # (trường, offset, kích thước, kiểu)
    ("the (bien the cua StakeStateV2)", 0, 4, "u32"),
    ("meta.rent_exempt_reserve", 4, 8, "u64"),
    ("meta.authorized.staker", 12, 32, "pubkey"),
    ("meta.authorized.withdrawer", 44, 32, "pubkey"),
    ("meta.lockup.unix_timestamp", 76, 8, "i64"),
    ("meta.lockup.epoch", 84, 8, "u64"),
    ("meta.lockup.custodian", 92, 32, "pubkey"),
    ("stake.delegation.voter_pubkey", 124, 32, "pubkey"),
    ("stake.delegation.stake", 156, 8, "u64"),
    ("stake.delegation.activation_epoch", 164, 8, "u64"),
    ("stake.delegation.deactivation_epoch", 172, 8, "u64"),
    ("stake.delegation._reserved", 180, 8, "bytes"),
    ("stake.credits_observed", 188, 8, "u64"),
    ("stake_flags.bits", 196, 1, "u8"),
    ("(khong dung)", 197, 3, "bytes"),
]
TEN_BIEN_THE = {0: "Uninitialized", 1: "Initialized", 2: "Stake", 3: "RewardsPool"}
_KIEU = {"u32": "<I", "u64": "<Q", "i64": "<q", "u8": "<B"}


def _doc(d, off, kt, kieu):
    if kieu == "pubkey":
        return b58(d[off:off + kt])
    if kieu == "bytes":
        return d[off:off + kt].hex()
    return struct.unpack_from(_KIEU[kieu], d, off)[0]


def giai_ma_stake(d):
    """Trả dict các trường; biến thể 0 và 3 chỉ có thẻ, biến thể 1 chỉ có Meta."""
    the = struct.unpack_from("<I", d, 0)[0]
    kq = {"the": the, "bien_the": TEN_BIEN_THE.get(the, "?")}
    gioi_han = {0: 4, 1: 124, 2: 200, 3: 4}.get(the, 4)
    for ten, off, kt, kieu in BO_CUC_STAKE[1:]:
        if off + kt <= gioi_han and len(d) >= off + kt:
            kq[ten] = _doc(d, off, kt, kieu)
    return kq


# --- Tài khoản vote (VoteStateV4) ---
def giai_ma_vote(d):
    """Trả dict; ghi kèm offset của từng trường để lập bảng. Chỉ nhận phiên bản 3 (VoteStateV4)."""
    off = 0
    kq, vi_tri = {}, {}

    def lay(ten, dinh_dang, kt):
        nonlocal off
        vi_tri[ten] = (off, kt)
        gt = struct.unpack_from(dinh_dang, d, off)[0] if dinh_dang else d[off:off + kt]
        off += kt
        return gt

    kq["phien_ban"] = lay("phien_ban", "<I", 4)
    if kq["phien_ban"] != 3:
        raise ValueError(f"khong phai VoteStateV4 (the {kq['phien_ban']})")
    for ten in ("node_pubkey", "authorized_withdrawer", "inflation_rewards_collector", "block_revenue_collector"):
        kq[ten] = b58(lay(ten, None, 32))
    kq["inflation_rewards_commission_bps"] = lay("inflation_rewards_commission_bps", "<H", 2)
    kq["block_revenue_commission_bps"] = lay("block_revenue_commission_bps", "<H", 2)
    kq["pending_delegator_rewards"] = lay("pending_delegator_rewards", "<Q", 8)
    co_bls = lay("bls_pubkey_compressed (the Option)", "<B", 1)
    kq["bls_pubkey_compressed"] = lay("bls_pubkey_compressed", None, KICH_THUOC_KHOA_BLS).hex() if co_bls else None
    n = lay("votes (do dai)", "<Q", 8)
    kq["votes"] = []
    vi_tri["votes"] = (off, 13 * n)
    for _ in range(n):
        tre, slot, dem = struct.unpack_from("<BQI", d, off)
        kq["votes"].append({"latency": tre, "slot": slot, "confirmation_count": dem})
        off += 13
    co_goc = lay("root_slot (the Option)", "<B", 1)
    kq["root_slot"] = lay("root_slot", "<Q", 8) if co_goc else None
    n = lay("authorized_voters (do dai)", "<Q", 8)
    kq["authorized_voters"] = []
    vi_tri["authorized_voters"] = (off, 40 * n)
    for _ in range(n):
        kq["authorized_voters"].append((struct.unpack_from("<Q", d, off)[0], b58(d[off + 8:off + 40])))
        off += 40
    n = lay("epoch_credits (do dai)", "<Q", 8)
    kq["epoch_credits"] = []
    vi_tri["epoch_credits"] = (off, 24 * n)
    for _ in range(n):
        kq["epoch_credits"].append(struct.unpack_from("<QQQ", d, off))
        off += 24
    kq["last_timestamp"] = {"slot": lay("last_timestamp.slot", "<Q", 8), "timestamp": lay("last_timestamp.timestamp", "<q", 8)}
    kq["_da_dung"] = off
    kq["_vi_tri"] = vi_tri
    return kq


def giai_ma_stake_history(d):
    n = struct.unpack_from("<Q", d, 0)[0]
    return [struct.unpack_from("<QQQQ", d, 8 + 32 * i) for i in range(n)]     # (epoch, effective, activating, deactivating)


def giai_ma_epoch_rewards(d):
    h, p = struct.unpack_from("<QQ", d, 0)
    diem_thap, diem_cao, tong, da_chia, hd = struct.unpack_from("<QQQQB", d, 48)
    return {"distribution_starting_block_height": h, "num_partitions": p, "parent_blockhash": b58(d[16:48]),
            "total_points": diem_thap + (diem_cao << 64), "total_rewards": tong, "distributed_rewards": da_chia,
            "active": bool(hd)}


def giai_ma_tk_thuong(d):
    """EpochInflationAccountState: current (3 x u64), sau đó Option<prev>."""
    hien = dict(zip(("max_possible_validator_reward", "slots_per_epoch", "epoch"), struct.unpack_from("<QQQ", d, 0)))
    truoc = None
    if d[24] == 1:
        truoc = dict(zip(("max_possible_validator_reward", "slots_per_epoch", "epoch"), struct.unpack_from("<QQQ", d, 25)))
    return {"current": hien, "prev": truoc}


def giai_ma_tk_co_phan(d):
    """RewardEpochDelegatedStakesAccount: epoch u64, độ dài u64, mỗi mục 32 byte địa chỉ + u64."""
    epoch, n = struct.unpack_from("<QQ", d, 0)
    return epoch, {b58(d[16 + 40 * i:48 + 40 * i]): struct.unpack_from("<Q", d, 48 + 40 * i)[0] for i in range(n)}


def _so(v):
    if isinstance(v, int):
        return "u64::MAX" if v == U64_MAX else cham(v)
    return str(v)


def main():
    tep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "thuong_epoch_rpc.json")
    du_lieu = json.load(open(tep, encoding="utf8"))
    print("# Giai ma tai khoan that cua mang chinh bang struct.unpack. SO DO (du lieu RPC da luu), khong phai mo phong.")
    print(f"# du lieu: ket-qua/thuong_epoch_rpc.json ({du_lieu['dau_trang']})")
    print("# bo cuc: stake:interface/src/state.rs:200, :497, :570, :1033; sdk:vote-interface/src/state/vote_state_v4.rs:35-76")
    tk = du_lieu["tai_khoan_chinh"]
    d = base64.b64decode(tk["stake_du_lieu"])
    print(f"\n## 1. Tai khoan stake {tk['stake']} (slot doc {cham(tk['slot_doc'])}): {len(d)} byte, {cham(tk['stake_lamports'])} lamport")
    assert len(d) == KICH_THUOC_STAKE
    print(f"{'truong':<38}{'offset':>7}{'byte':>6}  gia tri")
    for ten, off, kt, kieu in BO_CUC_STAKE:
        gt = _doc(d, off, kt, kieu)
        if ten.startswith("the"):
            gt = f"{gt} ({TEN_BIEN_THE[gt]})"
        print(f"{ten:<38}{off:>7}{kt:>6}  {_so(gt)}")
    s = giai_ma_stake(d)
    print(f"tong kich thuoc dung: 4 + 120 + 72 + 1 = 197 byte, 3 byte cuoi khong dung")
    print(f"meta.rent_exempt_reserve = {cham(s['meta.rent_exempt_reserve'])} "
          f"(hang PSEUDO_RENT_EXEMPT_RESERVE = {cham(TIEN_GIU_CHO_GIA)}: {'trung' if s['meta.rent_exempt_reserve'] == TIEN_GIU_CHO_GIA else 'KHAC'}); "
          f"tien giu cho thuc theo sysvar Rent hien nay = {cham(tien_giu_cho(KICH_THUOC_STAKE))}")
    du = tk["stake_lamports"] - s["stake.delegation.stake"]
    print(f"so du - delegation.stake = {cham(du)} lamport (tien giu cho va phan chua uy quyen)")

    v = base64.b64decode(tk["vote_du_lieu"])
    g = giai_ma_vote(v)
    print(f"\n## 2. Tai khoan vote {tk['vote']}: {len(v)} byte (VoteStateV4::size_of = {KICH_THUOC_VOTE}), "
          f"du lieu co nghia {g['_da_dung']} byte, phan con lai la byte 0: {not any(v[g['_da_dung']:])}")
    print(f"{'truong':<38}{'offset':>7}{'byte':>6}  gia tri")
    for ten, (off, kt) in g["_vi_tri"].items():
        khoa = ten.split(" ")[0]
        gt = g.get(khoa, "")
        if "(" in ten:
            gt = v[off] if kt == 1 else struct.unpack_from("<Q", v, off)[0]
        elif isinstance(gt, list):
            gt = f"{len(gt)} muc"
        elif isinstance(gt, dict):
            gt = ""
        elif ten.startswith("last_timestamp"):
            gt = g["last_timestamp"][ten.split(".")[1]]
        elif khoa == "bls_pubkey_compressed" and gt:
            gt = gt[:24] + "... (48 byte)"
        print(f"{ten:<38}{off:>7}{kt:>6}  {_so(gt)}")
    print("epoch_credits (5 muc cuoi; don vi la lamport ke tu epoch chuyen doi): (epoch, tong cuoi, tong dau)")
    for e in g["epoch_credits"][-5:]:
        print("   ", "MOC CHUYEN DOI (u64::MAX x 3)" if tuple(e) == MOC_CHUYEN_DOI else f"({e[0]}, {cham(e[1])}, {cham(e[2])})  hieu = {cham(e[1] - e[2])}")
    co_moc = [i for i, e in enumerate(g["epoch_credits"]) if tuple(e) == MOC_CHUYEN_DOI]
    print(f"so muc epoch_credits: {len(g['epoch_credits'])} (toi da 64); vi tri moc chuyen doi AG_MIGRATION_EPOCH_CREDIT: "
          f"{co_moc if co_moc else 'khong con trong 64 muc'}")
    if co_moc:
        i = co_moc[0]
        truoc, sau = g["epoch_credits"][i - 1] if i else None, g["epoch_credits"][i + 1] if i + 1 < len(g["epoch_credits"]) else None
        print(f"   muc truoc moc (credit TowerBFT): {truoc}; muc sau moc (lamport): {sau}")
    print(f"votes: {g['votes']} (duoi Alpenglow chi con mot phan tu, agave:runtime/src/block_component_processor/vote_reward.rs:138-141)")

    sh = du_lieu.get("stake_history")
    if sh:
        print(f"\n## 3. Sysvar StakeHistory: {cham(du_lieu['stake_history_kich_thuoc'])} byte, {du_lieu['stake_history_so_muc']} muc "
              f"(toi da {SO_MUC_LICH_SU}); ba muc moi nhat (epoch, effective, activating, deactivating), don vi lamport:")
        for e, a, b, c in sh[:3]:
            print(f"    {e}: {cham(a)}  {cham(b)}  {cham(c)}   (activating/effective = {b / a * 100:.4f}%, deactivating/effective = {c / a * 100:.4f}%)")
    er = du_lieu.get("epoch_rewards")
    if er:
        print(f"\n## 4. Sysvar EpochRewards (81 byte du lieu): " + ", ".join(f"{k} = {_so(x)}" for k, x in er.items()))


if __name__ == "__main__":
    main()
