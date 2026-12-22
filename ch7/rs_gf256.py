"""Mã xóa Reed-Solomon trên GF(2^8), cài lại theo đúng crate reed-solomon-erasure 6.0.0 mà Agave dùng
(agave:ledger/src/shred/merkle.rs:42: ReedSolomon::new(32, 32) của mô-đun galois_8).

Ba điều chép từ crate (đường dẫn trong registry của cargo, thư mục reed-solomon-erasure-6.0.0/):
  1. Trường: GENERATING_POLYNOMIAL = 29 (build.rs:11), tức x^8 = x^4 + x^3 + x^2 + 1 (đa thức 0x11d), phần tử sinh 2;
     bảng log/exp dựng như gen_log_table, gen_exp_table (build.rs:13-41).
  2. Ma trận Vandermonde V có total hàng, k cột, V[r][c] = r^c với r là phần tử thứ r của trường (nth_internal(n) = n,
     src/galois_8.rs:37-39; exp(a, 0) = 1, exp(0, n) = 0, src/galois_8.rs:90-103; Matrix::vandermonde, src/matrix.rs:263-276).
  3. Ma trận mã hóa M = V * inv(V[0..k]) (build_matrix, src/core.rs:430-436): k hàng đầu là ma trận đơn vị (mã hệ thống),
     các hàng k..total sinh mảnh mã. Khôi phục: lấy k mảnh có mặt ĐẦU TIÊN theo chỉ số, nghịch đảo ma trận con
     (get_data_decode_matrix, src/core.rs:697-731; reconstruct_internal, src/core.rs:733-...).

Đây là mã Python của sách để tính tay và đối chiếu; phần Rust (code/ch7/shred-thu) gọi chính crate và so từng byte.
Dữ liệu tất định của các ví dụ được in kèm công thức để phía Rust dựng lại."""
import hashlib
import itertools
import random
import sys

import hang_so as H

DA_THUC = H.DA_THUC_GF256        # 29 = 0x1d

# --- Trường GF(2^8): bảng log và exp như build.rs ---
LOG = [0] * 256
EXP = [0] * 510
_b = 1
for _log in range(255):
    LOG[_b] = _log
    _b <<= 1
    if _b >= 256:
        _b = (_b - 256) ^ DA_THUC
for _i in range(1, 256):
    EXP[LOG[_i]] = _i
    EXP[LOG[_i] + 255] = _i


def nhan(a, b):
    return 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]


def chia(a, b):
    if b == 0:
        raise ZeroDivisionError
    return 0 if a == 0 else EXP[(LOG[a] - LOG[b]) % 255]


def luy_thua(a, n):
    """exp(a, n) của src/galois_8.rs:90-103."""
    if n == 0:
        return 1
    if a == 0:
        return 0
    return EXP[(LOG[a] * n) % 255]


def nhan_cham(a, b):
    """Nhân không dùng bảng (dịch và cộng, khử theo 0x11d) để kiểm bảng log/exp."""
    kq = 0
    while b:
        if b & 1:
            kq ^= a
        a <<= 1
        if a & 0x100:
            a ^= 0x100 | DA_THUC
        b >>= 1
    return kq


# --- Ma trận ---
def nhan_ma_tran(a, b):
    return [[_tong(nhan(a[i][t], b[t][j]) for t in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def _tong(day):
    kq = 0
    for x in day:
        kq ^= x
    return kq


def nghich_dao(m):
    """Khử Gauss-Jordan trên GF(2^8); báo lỗi nếu ma trận suy biến."""
    n = len(m)
    a = [list(h) + [1 if i == j else 0 for j in range(n)] for i, h in enumerate(m)]
    for c in range(n):
        tru = next((r for r in range(c, n) if a[r][c]), None)
        if tru is None:
            raise ValueError("ma tran suy bien")
        a[c], a[tru] = a[tru], a[c]
        nd = chia(1, a[c][c])
        a[c] = [nhan(x, nd) for x in a[c]]
        for r in range(n):
            if r != c and a[r][c]:
                hs = a[r][c]
                a[r] = [x ^ nhan(hs, y) for x, y in zip(a[r], a[c])]
    return [h[n:] for h in a]


def ma_tran_ma_hoa(k, tong):
    v = [[luy_thua(r, c) for c in range(k)] for r in range(tong)]
    return nhan_ma_tran(v, nghich_dao(v[:k])), v


class ReedSolomon:
    def __init__(self, so_du_lieu, so_ma):
        self.k, self.n = so_du_lieu, so_du_lieu + so_ma
        self.m, self.v = ma_tran_ma_hoa(self.k, self.n)
        for i in range(self.k):                      # k hàng đầu là ma trận đơn vị
            assert self.m[i] == [1 if i == j else 0 for j in range(self.k)]

    def ma_hoa(self, du_lieu):
        """du_lieu: k mảnh cùng độ dài. Trả n - k mảnh mã."""
        dai = len(du_lieu[0])
        return [bytes(_tong(nhan(self.m[r][c], du_lieu[c][j]) for c in range(self.k)) for j in range(dai))
                for r in range(self.k, self.n)]

    def khoi_phuc(self, manh):
        """manh: danh sách n phần tử, None ở chỗ mất. Trả (n mảnh đầy đủ, chỉ số k mảnh đã dùng, ma trận giải mã)."""
        co = [i for i, x in enumerate(manh) if x is not None]
        if len(co) < self.k:
            raise ValueError("TooFewShardsPresent")
        dung = co[:self.k]
        giai = nghich_dao([self.m[i] for i in dung])
        dai = len(manh[dung[0]])
        du_lieu = [bytes(_tong(nhan(giai[r][t], manh[dung[t]][j]) for t in range(self.k)) for j in range(dai))
                   for r in range(self.k)]
        return du_lieu + self.ma_hoa(du_lieu), dung, giai


def hex_(b):
    return " ".join(f"{x:02x}" for x in b)


def in_ma_tran(m, thut="  "):
    for h in m:
        print(thut + " ".join(f"{x:02x}" for x in h))


def vi_du_4_2():
    print("# Reed-Solomon (Gamma, gamma) = (4, 2) tren GF(2^8): 2 manh du lieu, 2 manh ma")
    print(f"truong: x^8 = x^4 + x^3 + x^2 + 1 (GENERATING_POLYNOMIAL = {DA_THUC} = {DA_THUC:#x}, da thuc {0x100 | DA_THUC:#x}), "
          f"phan tu sinh 2   ({H.nguon('DA_THUC_GF256')})")
    for a in range(256):                              # kiểm bảng log/exp bằng phép nhân dịch-cộng
        for b in range(256):
            assert nhan(a, b) == nhan_cham(a, b)
    print("bang log/exp khop phep nhan dich-cong tren ca 65.536 cap (a, b)")
    rs = ReedSolomon(2, 2)
    print("\nma tran Vandermonde V[r][c] = r^c (r = 0..3, c = 0..1):")
    in_ma_tran(rs.v)
    print("nghich dao cua hai hang dau inv(V[0..2]):")
    in_ma_tran(nghich_dao(rs.v[:2]))
    print(f"ma tran ma hoa M = V * inv(V[0..2])   ({H.nguon('MA_TRAN_RS')}):")
    in_ma_tran(rs.m)
    print("  => c0 = 03*d0 + 02*d1 ;  c1 = 02*d0 + 03*d1   (cong la XOR, nhan trong GF(2^8))")
    d = [bytes([0x01, 0x02, 0x80, 0xff]), bytes([0x05, 0x06, 0x53, 0xca])]
    c = rs.ma_hoa(d)
    print("\ndu lieu co dinh cua vi du (4 byte moi manh):")
    for i, x in enumerate(d):
        print(f"  d{i} = {hex_(x)}")
    for i, x in enumerate(c):
        print(f"  c{i} = {hex_(x)}")
    print("\nchay tay tung byte (cot j): c0[j] = 3*d0[j] ^ 2*d1[j], c1[j] = 2*d0[j] ^ 3*d1[j]")
    for j in range(4):
        a, b = d[0][j], d[1][j]
        print(f"  j={j}: d0={a:02x} d1={b:02x} | 2*d0={nhan(2, a):02x} 3*d0={nhan(3, a):02x} 2*d1={nhan(2, b):02x} "
              f"3*d1={nhan(3, b):02x} | c0={nhan(3, a):02x}^{nhan(2, b):02x}={c[0][j]:02x}  "
              f"c1={nhan(2, a):02x}^{nhan(3, b):02x}={c[1][j]:02x}")
    print("  phep nhan voi 2 la dich trai 1 bit; neu tran bit 8 thi XOR 0x11d: 2*80 = 100 ^ 11d = 1d; "
          "2*ff = 1fe ^ 11d = e3; 2*ca = 194 ^ 11d = 89")
    print("  phep nhan voi 3: 3*x = 2*x ^ x")
    assert nhan(2, 0x80) == 0x1d and nhan(2, 0xff) == 0xe3 and nhan(2, 0xca) == 0x89
    print("\nbang nghich dao can cho viec giai tay: " + ", ".join(f"1/{x:02x} = {chia(1, x):02x}" for x in (1, 2, 3)))
    print("\nkhoi phuc khi mat 2 manh bat ky (6 to hop); thu tu manh: 0 = d0, 1 = d1, 2 = c0, 3 = c1")
    day_du = d + c
    for mat in itertools.combinations(range(4), 2):
        manh = [None if i in mat else day_du[i] for i in range(4)]
        kq, dung, giai = rs.khoi_phuc(manh)
        assert kq == day_du
        print(f"  mat {mat}: dung manh {tuple(dung)}; ma tran giai ma = [{' '.join(f'{x:02x}' for x in giai[0])}] "
              f"[{' '.join(f'{x:02x}' for x in giai[1])}] -> d0 = {hex_(kq[0])}, d1 = {hex_(kq[1])}: dung")
    for mat in itertools.combinations(range(4), 3):
        manh = [None if i in mat else day_du[i] for i in range(4)]
        try:
            rs.khoi_phuc(manh)
            raise SystemExit("khong duoc phep khoi phuc tu 1 manh")
        except ValueError as loi:
            thong_bao = str(loi)
    print(f"  mat 3 manh (4 to hop): that bai ({thong_bao})")


def du_lieu_tat_dinh(so_manh, dai):
    """Mảnh i, byte j = (131*i + 7*j + 1) mod 256."""
    return [bytes((131 * i + 7 * j + 1) % 256 for j in range(dai)) for i in range(so_manh)]


def vi_du_64_32():
    print("# Reed-Solomon (Gamma, gamma) = (64, 32) tren GF(2^8): tham so cua nhom FEC tren mang chinh")
    rs = ReedSolomon(32, 32)
    print(f"ma tran ma hoa 64 x 32; 32 hang dau la ma tran don vi; hang 32 (manh ma dau tien):")
    print("  " + " ".join(f"{x:02x}" for x in rs.m[32]))
    print(f"sha256 cua 32 hang ma (hang 32..63, moi hang 32 byte, noi lien) = "
          f"{hashlib.sha256(b''.join(bytes(h) for h in rs.m[32:])).hexdigest()}")
    for dai in (16, H.CO_MANH_MA_XOA):
        d = du_lieu_tat_dinh(32, dai)
        c = rs.ma_hoa(d)
        print(f"\ndu lieu tat dinh: 32 manh, moi manh {dai} byte, manh i byte j = (131*i + 7*j + 1) mod 256")
        print(f"  d0[0..8]  = {hex_(d[0][:8])}")
        print(f"  d31[0..8] = {hex_(d[31][:8])}")
        print(f"  c0[0..16]  = {hex_(c[0][:16])}")
        print(f"  c31[0..16] = {hex_(c[31][:16])}")
        print(f"  sha256(c0 || c1 || ... || c31) = {hashlib.sha256(b''.join(c)).hexdigest()}")
        if dai != 16:
            continue
        day_du = d + c
        cac_truong_hop = [
            ("mat ca 32 manh du lieu", set(range(32))),
            ("mat ca 32 manh ma", set(range(32, 64))),
            ("mat 32 manh chi so chan", set(range(0, 64, 2))),
            ("mat 16 manh du lieu dau va 16 manh ma cuoi", set(range(16)) | set(range(48, 64))),
        ]
        ngau_nhien = random.Random(7)
        for lan in range(3):
            cac_truong_hop.append((f"mat 32 manh ngau nhien (hat 7, lan {lan})", set(ngau_nhien.sample(range(64), 32))))
        for ten, mat in cac_truong_hop:
            manh = [None if i in mat else day_du[i] for i in range(64)]
            kq, dung, _ = rs.khoi_phuc(manh)
            assert kq == day_du
            print(f"  {ten}: khoi phuc dung ca 64 manh (dung manh {dung[0]}..{dung[-1]})")
        mat = set(ngau_nhien.sample(range(64), 33))
        manh = [None if i in mat else day_du[i] for i in range(64)]
        try:
            rs.khoi_phuc(manh)
            raise SystemExit("khong duoc phep khoi phuc tu 31 manh")
        except ValueError as loi:
            print(f"  mat 33 manh ngau nhien: that bai ({loi}): con 31 manh < 32")
    # mọi ma trận con 32 x 32 lấy từ 64 hàng đều khả nghịch (tính chất MDS): thử 200 tập ngẫu nhiên
    ngau_nhien = random.Random(11)
    for _ in range(200):
        nghich_dao([rs.m[i] for i in sorted(ngau_nhien.sample(range(64), 32))])
    print("\n200 tap 32 hang ngau nhien (hat 11) cua ma tran ma hoa deu kha nghich")


def vi_du_96_32():
    print("\n# Bai tap 4: ma (96, 32), cung du lieu tat dinh 16 byte moi manh")
    rs = ReedSolomon(32, 64)
    d = du_lieu_tat_dinh(32, 16)
    c = rs.ma_hoa(d)
    day_du = d + c
    ngau_nhien = random.Random(13)
    mat = set(ngau_nhien.sample(range(96), 64))
    kq, _, _ = rs.khoi_phuc([None if i in mat else day_du[i] for i in range(96)])
    assert kq == day_du
    print("  mat 64 trong 96 manh (hat 13): khoi phuc dung; ti le mo rong 96/32 = 3 (bang thong gap 1,5 lan ma (64, 32))")
    print(f"  sha256(c0 || ... || c63) = {hashlib.sha256(b''.join(c)).hexdigest()}")


if __name__ == "__main__":
    che_do = sys.argv[1] if len(sys.argv) > 1 else "4_2"
    if che_do == "4_2":
        vi_du_4_2()
    else:
        vi_du_64_32()
        vi_du_96_32()
