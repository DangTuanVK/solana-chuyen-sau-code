"""Lịch lãnh đạo có trọng số cổ phần: mô phỏng của sách (Python) của stake_weighted_slot_leaders.

Chép lại:
  stake_weighted_slot_leaders, sort_stakes   agave:leader-schedule/src/lib.rs:44-64, :66-83
  WeightedU64Index::new, ::sample            agave:random/src/weighted.rs:25-44, :46-50
  UniformU64Sampler::new_like_instance_sample, ::sample, wmul   agave:random/src/range.rs:37-41, :53-66
  ChaChaRng (rand_chacha 0.9.0 = ChaCha20, bộ đếm 64 bit, stream 0), hạt giống 32 byte = epoch viết little-endian vào 8
  byte đầu; mỗi số u64 ghép từ hai từ 32 bit liên tiếp của dòng khóa, từ thấp trước (rand_core 0.9.3, block.rs:197-219).

MỨC ĐỐI CHIẾU: trước khi in lịch của ví dụ, chương trình đọc các dòng #[test_case(...)] của hai kiểm thử có sẵn trong
agave:leader-schedule/src/lib.rs (test_stake_leader_schedule_exact_order: 17 trường hợp, so từng vị trí;
test_long_leader_schedule_hashed: 13 trường hợp, 65.536 nút, 1.000 hoặc 10.000 lần lấy mẫu, so mã băm SHA-256 của dãy
địa chỉ) và dừng nếu một trường hợp lệch. Giá trị kỳ vọng do Agave sinh ra bằng mã Rust; bản Python tái tạo đúng các giá
trị đó. Lịch 16 slot của A-E chưa có giá trị kỳ vọng trong mã Agave: phần đối chiếu trực tiếp nằm ở dự án Rust của chương (kinh-te-thu/).

Ví dụ thu nhỏ: năm tài khoản vote A-E, cổ phần 30, 25, 20, 15, 10; epoch 16 slot (4 lần lấy mẫu, mỗi lần 4 slot)."""
import bisect
import hashlib
import os
import re
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chung"))
from rpc import cham  # noqa: E402
from hang_so import SO_SLOT_MOI_CUA_SO, doc_dong, tim  # noqa: E402
from giai_ma_stake import b58  # noqa: E402

M32 = 0xFFFFFFFF
M64 = 2**64 - 1


def _xoay(x, n):
    return ((x << n) | (x >> (32 - n))) & M32


def _phan_tu(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & M32; s[d] = _xoay(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & M32; s[b] = _xoay(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b]) & M32; s[d] = _xoay(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & M32; s[b] = _xoay(s[b] ^ s[c], 7)


def khoi_chacha20(khoa, dem):
    """Một khối 64 byte của ChaCha20 (bản gốc của Bernstein: bộ đếm 64 bit ở từ 12-13, nonce 64 bit = 0 ở từ 14-15)."""
    dau = list(struct.unpack("<4I", b"expand 32-byte k")) + list(struct.unpack("<8I", khoa)) + [dem & M32, dem >> 32, 0, 0]
    s = dau[:]
    for _ in range(10):
        _phan_tu(s, 0, 4, 8, 12); _phan_tu(s, 1, 5, 9, 13); _phan_tu(s, 2, 6, 10, 14); _phan_tu(s, 3, 7, 11, 15)
        _phan_tu(s, 0, 5, 10, 15); _phan_tu(s, 1, 6, 11, 12); _phan_tu(s, 2, 7, 8, 13); _phan_tu(s, 3, 4, 9, 14)
    return [(x + y) & M32 for x, y in zip(s, dau)]


class ChaChaRng:
    """rand_chacha::ChaChaRng::from_seed: sinh lần lượt các từ 32 bit của dòng khóa; next_u64 = từ thấp | từ cao << 32."""

    def __init__(self, hat_giong):
        self.khoa, self.dem, self.bo_dem = hat_giong, 0, []
        self.so_u64 = 0

    def u32(self):
        if not self.bo_dem:
            self.bo_dem = khoi_chacha20(self.khoa, self.dem)
            self.dem += 1
        return self.bo_dem.pop(0)

    def u64(self):
        thap = self.u32()
        self.so_u64 += 1
        return thap | (self.u32() << 32)


def hat_giong_epoch(epoch):
    return struct.pack("<Q", epoch) + bytes(24)


class LayMauDeu:
    """UniformU64Sampler::new_like_instance_sample: số đều trên [0, n) bằng nhân mở rộng và loại bỏ phần lệch."""

    def __init__(self, n):
        self.n = n
        self.zone = M64 - ((M64 - n + 1) % n)

    def lay(self, rng, vet=None):
        while True:
            u = rng.u64()
            tich = u * self.n
            cao, thap = tich >> 64, tich & M64
            if vet is not None:
                vet.append((u, cao, thap, thap <= self.zone))
            if thap <= self.zone:
                return cao


class ChiSoTrongSo:
    """WeightedU64Index: tổng tiền tố (bỏ phần tử cuối), lấy x đều trên [0, tổng), trả vị trí đầu tiên có tổng tiền tố > x."""

    def __init__(self, trong_so):
        tong, self.tien_to = 0, []
        for w in trong_so:
            tong += w
            self.tien_to.append(tong)
        self.tong = tong
        self.tien_to.pop()
        self.deu = LayMauDeu(tong)

    def lay(self, rng, vet=None):
        x = self.deu.lay(rng, vet)
        return bisect.bisect_right(self.tien_to, x), x       # partition_point(|w| *w <= x)


def lich_lanh_dao(co_phan, epoch, do_dai, lap=SO_SLOT_MOI_CUA_SO, vet=None):
    """co_phan: danh sách (địa chỉ vote 32 byte, cổ phần). Trả danh sách địa chỉ, mỗi phần tử ứng với `lap` slot."""
    xep = sorted(set(co_phan), key=lambda x: (x[1], x[0]), reverse=True)     # giảm theo cổ phần, hòa thì giảm theo địa chỉ
    chi_so = ChiSoTrongSo([s for _, s in xep])
    rng = ChaChaRng(hat_giong_epoch(epoch))
    kq = []
    for _ in range(do_dai // lap):
        i, x = chi_so.lay(rng, vet)
        if vet is not None:
            vet[-1] = vet[-1] + (x, i)
        kq.append(xep[i][0])
    return kq


def dia_chi_u16(n):
    return struct.pack("<H", n) + bytes(30)


def doi_chieu_kiem_thu():
    """So với giá trị kỳ vọng của hai kiểm thử trong agave:leader-schedule/src/lib.rs. Trả (số trường hợp 1, số trường hợp 2)."""
    tep = "agave:leader-schedule/src/lib.rs"
    dau = tim(tep, r"fn pubkey_from_u16")[1]
    giua = tim(tep, r"fn test_stake_leader_schedule_exact_order")[1]
    cuoi = tim(tep, r"fn test_long_leader_schedule_hashed")[1]
    van_ban = " ".join(x.strip() for x in doc_dong(tep, dau, giua))
    n1 = 0
    for m in re.finditer(r"#\[test_case\((\d+), &\[([\d_, ]+)\], (\d+), NZ_(\d), &\[([\d, ]+)\]\)\]", van_ban):
        epoch, do_dai, lap = int(m.group(1)), int(m.group(3)), int(m.group(4))
        co_phan = [int(x.replace("_", "")) for x in m.group(2).split(",")]
        ky_vong = [int(x) for x in m.group(5).split(",")]
        # kiểm thử đặt vote_address = Pubkey::new_unique() (tăng dần theo thứ tự tạo); cổ phần trong các trường hợp đôi một khác nhau
        dc = [bytes(31) + bytes([i + 1]) for i in range(len(co_phan))]
        kq = [dc.index(x) for x in lich_lanh_dao(list(zip(dc, co_phan)), epoch, do_dai, lap)]
        if kq != ky_vong:
            raise SystemExit(f"LECH kiem thu exact_order: epoch {epoch}, co phan {co_phan}: {kq} khac {ky_vong}")
        n1 += 1
    van_ban = " ".join(x.strip() for x in doc_dong(tep, giua, cuoi))
    n2 = 0
    for m in re.finditer(r'#\[test_case\((\d+), ([\d_]+), (\d), "(\w+)"\)\]', van_ban):
        epoch, do_dai, mu, ky_vong = int(m.group(1)), int(m.group(2).replace("_", "")), int(m.group(3)), m.group(4)
        co_phan = [(dia_chi_u16(i), i ** mu) for i in range(65536)]
        bam = hashlib.sha256(b"".join(lich_lanh_dao(co_phan, epoch, do_dai, 1))).digest()
        if b58(bam) != ky_vong:
            raise SystemExit(f"LECH kiem thu hashed: epoch {epoch}, len {do_dai}, mu {mu}: {b58(bam)} khac {ky_vong}")
        n2 += 1
    if n1 != 17 or n2 != 13:
        raise SystemExit(f"doc duoc {n1} va {n2} truong hop kiem thu, cho doi 17 va 13")
    return n1, n2


TEN = "ABCDE"
CO_PHAN = [30, 25, 20, 15, 10]


def main():
    n1, n2 = doi_chieu_kiem_thu()
    print("# Lich lanh dao: MO PHONG CUA SACH (Python) cua stake_weighted_slot_leaders; so cua vi du A-E la so minh hoa.")
    print("# quy tac: agave:leader-schedule/src/lib.rs:44-64, agave:random/src/weighted.rs:46-50, agave:random/src/range.rs:37-41 va :53-66")
    print(f"# doi chieu: {n1}/17 truong hop cua test_stake_leader_schedule_exact_order (tung vi tri) va {n2}/13 truong hop cua "
          "test_long_leader_schedule_hashed (ma bam SHA-256) trong agave:leader-schedule/src/lib.rs:156-252 deu TRUNG")
    dc = [ch.encode() + bytes(31) for ch in TEN]
    co_phan = list(zip(dc, CO_PHAN))
    W = sum(CO_PHAN)
    zone = LayMauDeu(W).zone
    print(f"\n## 1. Vi du thu nho: A-E co co phan {CO_PHAN}, W = {W}; epoch 16 slot = 4 lan lay mau x {SO_SLOT_MOI_CUA_SO} slot")
    print(f"thu tu sau sort_stakes: A, B, C, D, E (giam dan theo co phan); tong tien to [30, 55, 75, 90] (bo phan tu cuoi 100)")
    print(f"zone = u64::MAX - ((2^64 - {W}) mod {W}) = {zone} = 2^64 - 1 - {M64 - zone}; so bi loai neu phan thap cua tich > zone "
          f"(xac suat {(M64 - zone)}/2^64)")
    for epoch in (0, 1, 2, 3, 1121):
        vet = []
        lich = lich_lanh_dao(co_phan, epoch, 16, vet=vet)
        print(f"\nepoch {epoch}: hat giong = {hat_giong_epoch(epoch)[:8].hex()} + 24 byte 0")
        print(f"  {'lan':>3}  {'u (u64 tu ChaCha20)':>22}  {'x = floor(u x 100 / 2^64)':>26}  {'phan thap <= zone':>18}  lanh dao  slot")
        for k, (u, cao, thap, nhan, x, i) in enumerate(vet):
            print(f"  {k + 1:>3}  {u:>22}  {x:>26}  {str(nhan):>18}  {TEN[i]:>8}  {4 * k}-{4 * k + 3}")
        print("  lich 16 slot: " + " ".join(TEN[dc.index(a)] * 4 for a in lich))
    print("\n## 2. Tan suat dai han (epoch dai 432.000 slot = 108.000 lan lay mau, epoch = 1121)")
    lich = lich_lanh_dao(co_phan, 1121, 432000)
    for ch, a, s in zip(TEN, dc, CO_PHAN):
        n = lich.count(a)
        print(f"  {ch}: {cham(n * 4)} slot = {n / len(lich) * 100:.3f}% (co phan {s}%); lech {n - len(lich) * s // 100:+d} lan lay mau "
              f"(do lech chuan sqrt(108000 x p x (1 - p)) = {(len(lich) * s / 100 * (1 - s / 100)) ** 0.5:.0f})")
    print("\n## 3. Hoa co phan: hai tai khoan cung co phan duoc xep giam dan theo dia chi (byte)")
    cp2 = [(bytes([1]) + bytes(31), 10), (bytes([2]) + bytes(31), 10), (bytes([3]) + bytes(31), 30)]
    xep = sorted(set(cp2), key=lambda x: (x[1], x[0]), reverse=True)
    print("  dau vao (dia chi byte dau, co phan): (1, 10), (2, 10), (3, 30) -> thu tu: " + ", ".join(f"({a[0]}, {s})" for a, s in xep))


if __name__ == "__main__":
    main()
