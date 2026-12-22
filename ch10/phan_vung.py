"""Chia thưởng theo nhiều khối: số khối chia và hàm băm phân vùng. Mô phỏng của sách (Python).

Chép lại:
  get_reward_distribution_num_blocks   agave:runtime/src/bank/partitioned_epoch_rewards/mod.rs:422-441
  EpochRewardsHasher, hash_to_partition   sdk:epoch-rewards-hasher/src/lib.rs:10-40 (SipHash-1-3, khóa (0, 0); nạp
                                          parent_blockhash 32 byte, sau đó địa chỉ tài khoản stake 32 byte)
  hash_rewards_into_partitions         agave:runtime/src/bank/partitioned_epoch_rewards/epoch_rewards_hasher.rs:6-24
Ba mức đối chiếu, chương trình dừng nếu lệch:
  (1) hash_to_partition: chạy lại các assert_eq! của kiểm thử test_hash_to_partitions (sdk:epoch-rewards-hasher/src/lib.rs:59-69),
      giá trị kỳ vọng đọc từ tệp mã;
  (2) SipHash-1-3: 25 vectơ (độ dài 0..19 và 59..63) của kiểm thử test_siphash_1_3 trong crate siphasher 0.3.11
      (src/tests.rs:58-124; khóa 00..0f, thông điệp 0, 1, ..., i - 1), chép vào tệp này vì crate nằm ngoài thư mục mã nguồn của sách; crate
      solana-epoch-rewards-hasher không có vectơ SipHash với đầu vào cố định (kiểm thử test_hasher_copy dùng giá trị ngẫu nhiên);
  (3) số đo mạng chính: với parent_blockhash và num_partitions đọc từ sysvar EpochRewards, mọi địa chỉ nhận thưởng trong
      khối chia thưởng có chiều cao h phải rơi vào phân vùng h - distribution_starting_block_height
      (dữ liệu: ket-qua/thuong_epoch_rpc.json; bỏ qua nếu chưa có tệp)."""
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
import hang_so as H  # noqa: E402
from giai_ma_stake import b58_giai  # noqa: E402

M = 2**64 - 1


def _xoay(x, b):
    return ((x << b) | (x >> (64 - b))) & M


def siphash13(du_lieu, k0=0, k1=0):
    """SipHash-1-3: 1 vòng nén cho mỗi khối 8 byte, 3 vòng kết thúc; trả u64."""
    v0, v1 = k0 ^ 0x736F6D6570736575, k1 ^ 0x646F72616E646F6D
    v2, v3 = k0 ^ 0x6C7967656E657261, k1 ^ 0x7465646279746573

    def vong():
        nonlocal v0, v1, v2, v3
        v0 = (v0 + v1) & M; v1 = _xoay(v1, 13); v1 ^= v0; v0 = _xoay(v0, 32)
        v2 = (v2 + v3) & M; v3 = _xoay(v3, 16); v3 ^= v2
        v0 = (v0 + v3) & M; v3 = _xoay(v3, 21); v3 ^= v0
        v2 = (v2 + v1) & M; v1 = _xoay(v1, 17); v1 ^= v2; v2 = _xoay(v2, 32)

    n = len(du_lieu)
    for i in range(0, n - n % 8, 8):
        m = struct.unpack_from("<Q", du_lieu, i)[0]
        v3 ^= m
        vong()
        v0 ^= m
    b = ((n & 0xFF) << 56) | int.from_bytes(du_lieu[n - n % 8:], "little")
    v3 ^= b
    vong()
    v0 ^= b
    v2 ^= 0xFF
    vong(); vong(); vong()
    return v0 ^ v1 ^ v2 ^ v3


def phan_vung(bam, so_phan_vung):
    """hash_to_partition: floor(p x h / 2^64)."""
    return so_phan_vung * bam >> 64


def phan_vung_dia_chi(parent_blockhash, dia_chi, so_phan_vung):
    return phan_vung(siphash13(parent_blockhash + dia_chi), so_phan_vung)


VECTO_SIPHASH13 = {  # độ dài thông điệp -> 8 byte little-endian; siphasher-0.3.11/src/tests.rs:60-79 (0..19) và :119-123 (59..63)
    0: "dcc40f055801acab", 1: "93ca577df39bf4c9", 2: "4dd4c74d029bcb82", 3: "fbf7dde7b80af88b", 4: "2883d388605775cf",
    5: "673b53492fd5f9de", 6: "a7229fc5502b0dc5", 7: "4011b19b987d92d3", 8: "8e9a298d11959036", 9: "e43d066cb38ea425",
    10: "7f09ff92ee85de79", 11: "52c34df9c118c170", 12: "a2d9b457b184a378", 13: "a7ff29120c766f30", 14: "345df9c011a15a60",
    15: "5699512a6dd820d3", 16: "668b907d1add4fcc", 17: "0cd8db639068f29c", 18: "3ee673b49c38fc8f", 19: "1c7d298de59d1ff2",
    59: "48f1e8b7e5d09cd8", 60: "ee44a6f7bce6f4f6", 61: "f237180fd89ac5ae", 62: "e094664b15f6b2c3", 63: "a8b3bbb76290199d"}


def doi_chieu():
    k0, k1 = 0x0706050403020100, 0x0F0E0D0C0B0A0908
    for i, hx in VECTO_SIPHASH13.items():
        if siphash13(bytes(range(i)), k0, k1) != int.from_bytes(bytes.fromhex(hx), "little"):
            raise SystemExit(f"LECH vecto SipHash-1-3 thu {i}")
    tep = "sdk:epoch-rewards-hasher/src/lib.rs"
    dau = H.tim(tep, r"fn test_hash_to_partitions\(\)")[1]
    n = 0
    for dong in H.doc_dong(tep, dau, dau + 10):
        m = re.search(r"assert_eq!\(hash_to_partition\((.+), partitions\), (.+)\);", dong)
        if m:
            moi_truong = {"u64": type("u64", (), {"MAX": M}), "partitions": 16}
            bam = eval(m.group(1).replace("u64::MAX", "u64.MAX").replace("/", "//"), moi_truong)   # biểu thức số học trong tệp mã
            ky_vong = eval(m.group(2), moi_truong)
            if phan_vung(bam, 16) != ky_vong:
                raise SystemExit(f"LECH hash_to_partition: {dong.strip()}")
            n += 1
    if n != 7:
        raise SystemExit(f"doc duoc {n} dong assert_eq!, cho doi 7")
    return len(VECTO_SIPHASH13), n


def main():
    n_sip, n_htp = doi_chieu()
    print("# Chia thuong theo nhieu khoi: MO PHONG CUA SACH (Python) cua so khoi chia va ham bam phan vung.")
    print(f"# quy tac: agave:runtime/src/bank/partitioned_epoch_rewards/mod.rs:422-441 ({H.nguon('MAX_FACTOR_OF_REWARD_BLOCKS_IN_EPOCH')}), "
          f"sdk:epoch-rewards-hasher/src/lib.rs:10-40, {H.nguon('stores_per_block_200')}")
    print(f"# doi chieu: {n_sip}/25 vecto SipHash-1-3 cua crate siphasher 0.3.11 va {n_htp}/7 dong assert_eq! cua test_hash_to_partitions deu TRUNG")

    print(f"\n## 1. So khoi chia = clamp(ceil(N / {cham(H.GHI_MOI_KHOI)}), 1, {cham(H.SLOT_MOI_EPOCH // H.HE_SO_TRAN_KHOI_CHIA)})")
    for n in (0, 1, 2048, 2049, 100_000, 1_000_000, 1_057_000, 88_473_600, 88_473_601, 200_000_000):
        k = H.so_khoi_chia(n)
        print(f"  N = {cham(n):>12}: {cham(k):>6} khoi (~ {k * 0.2:,.1f} s o slot 200 ms)")
    print(f"  tran {cham(H.SLOT_MOI_EPOCH // H.HE_SO_TRAN_KHOI_CHIA)} khoi dat khi N > {cham((H.SLOT_MOI_EPOCH // H.HE_SO_TRAN_KHOI_CHIA - 1) * H.GHI_MOI_KHOI)}")
    for ms in (400, 350, 300, 250):
        g = H.THAM_SO_SLOT[ms]["ghi_moi_khoi"]
        k = H.so_khoi_chia(1_000_000, g)
        print(f"  slot {ms} ms ({cham(g)} tai khoan moi khoi): N = 1.000.000 -> {k} khoi (~ {k * ms / 1000:.1f} s)")
    print(f"  khoi dau epoch chi tinh va tra hoa hong ({H.nguon('REWARD_CALCULATION_NUM_BLOCKS')}); phan vung i duoc tra o khoi co chieu cao "
          "distribution_starting_block_height + i")

    print("\n## 2. Anh xa bam sang phan vung: floor(p x h / 2^64)")
    for p in (2, 3, 16, 517):
        print(f"  p = {p}: h = 0 -> {phan_vung(0, p)}; h = 2^63 -> {phan_vung(2**63, p)}; h = 2^64 - 1 -> {phan_vung(M, p)}; "
              f"do rong phan vung = floor(2^64 / p) hoac nho hon 1: {(1 << 64) // p}")
    bh = bytes(range(32))
    dem = [0] * 8
    for i in range(80_000):
        dem[phan_vung_dia_chi(bh, struct.pack("<Q", i) + bytes(24), 8)] += 1
    print(f"  80.000 dia chi gia (so thu tu viet vao 8 byte dau), 8 phan vung, parent_blockhash = 00..1f: {dem} "
          f"(ky vong 10.000 moi phan vung, do lech chuan ~ 94)")

    tep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ket-qua", "thuong_epoch_rpc.json")
    print("\n## 3. Doi chieu voi mang chinh (SO DO da luu trong ket-qua/thuong_epoch_rpc.json)")
    if not os.path.exists(tep):
        print("  chua co tep thuong_epoch_rpc.json: bo qua")
        return
    D = json.load(open(tep, encoding="utf8"))
    er = D["epoch_rewards"]
    bh = b58_giai(er["parent_blockhash"]).rjust(32, b"\0")
    P, h0 = er["num_partitions"], er["distribution_starting_block_height"]
    print(f"  {D['dau_trang']}")
    print(f"  sysvar EpochRewards: parent_blockhash = {er['parent_blockhash']}, num_partitions = {P}, distribution_starting_block_height = {cham(h0)}")
    for k in D.get("phan_vung", []):
        mong_doi = k["blockHeight"] - h0
        kq = [phan_vung_dia_chi(bh, b58_giai(a).rjust(32, b"\0"), P) for a in k["dia_chi"]]
        dung = sum(1 for x in kq if x == mong_doi)
        print(f"  khoi slot {cham(k['slot'])} (chieu cao {cham(k['blockHeight'])}, phan vung mong doi {mong_doi}): {dung}/{len(kq)} dia chi "
              f"co floor({P} x SipHash13(parent_blockhash || dia chi) / 2^64) = {mong_doi}")
        if dung != len(kq):
            raise SystemExit("LECH phan vung tren du lieu mang chinh")
    for x in D["tai_khoan"][:3]:
        a = b58_giai(x["stake"]).rjust(32, b"\0")
        h = siphash13(bh + a)
        print(f"  {x['stake']}: h = {h}, phan vung {phan_vung(h, P)}, effectiveSlot {x['inflation_reward']['effectiveSlot']}")
    print(f"  xac suat mot dia chi roi dung phan vung mot cach ngau nhien la 1/{P}: ket qua tren xac nhan thu tu nap (blockhash truoc, dia chi sau) va khoa (0, 0)")


if __name__ == "__main__":
    main()
