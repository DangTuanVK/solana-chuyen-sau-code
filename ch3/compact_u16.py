"""Mã hóa và giải mã compact-u16 (ShortU16) như trong định dạng giao dịch legacy và V0.

Quy tắc lấy từ bản crate mà Agave v4.5.0 biên dịch (registry của cargo):
  solana-short-vec-3.3.0/src/lib.rs:27-33   mô tả: 1 đến 3 byte, mỗi byte 7 bit giá trị, bit cao là cờ "còn nữa"
  solana-short-vec-3.3.0/src/lib.rs:45-56   vòng lặp mã hóa
  solana-short-vec-3.3.0/src/lib.rs:103-133 visit_byte: các lý do từ chối khi giải mã
  solana-short-vec-3.3.0/src/lib.rs:317-372 véc-tơ kiểm thử dùng để đối chiếu ở cuối tệp này
Đường chính của Agave đọc giao dịch bằng agave-transaction-view-10.1.0/src/bytes.rs:
  :68-93   read_compressed_u16 (đủ 3 byte)
  :110-132 optimized_read_compressed_u16 (chỉ đọc tối đa 2 byte, tức giá trị <= 0x3fff)

Không dùng mạng. Chạy: python3 compact_u16.py > ket-qua/compact_u16.txt"""

DAI_TOI_DA = 3  # MAX_ENCODING_LENGTH, lib.rs:103


def ma_hoa(n):
    """Mỗi byte mang 7 bit thấp của phần còn lại; bit 0x80 bật khi còn byte phía sau (lib.rs:45-56)."""
    assert 0 <= n <= 0xFFFF
    kq = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n == 0:
            kq.append(b)
            return bytes(kq)
        kq.append(b | 0x80)


def giai_ma(byte):
    """Trả (giá trị, số byte đã đọc) hoặc ném ValueError với tên lỗi như enum VisitError (lib.rs:68-74)."""
    gia_tri = 0
    for thu, b in enumerate(byte):
        if b == 0 and thu != 0:                      # lib.rs:105-107
            raise ValueError("Alias")
        if thu >= DAI_TOI_DA:                        # lib.rs:114-115
            raise ValueError("TooLong")
        xong = (b & 0x80) == 0
        if thu == DAI_TOI_DA - 1 and not xong:       # lib.rs:116-118
            raise ValueError("ByteThreeContinues")
        gia_tri |= (b & 0x7F) << (7 * thu)
        if gia_tri > 0xFFFF:                         # lib.rs:126
            raise ValueError("Overflow")
        if xong:
            return gia_tri, thu + 1
    raise ValueError("TooShort")                     # hết byte mà chưa gặp byte kết thúc


def doc_toi_uu(byte):
    """Bản chỉ đọc 2 byte của agave-transaction-view (bytes.rs:110-132); lỗi trả 'ParseError'."""
    if len(byte) < 1:
        raise ValueError("ParseError")
    b1 = byte[0]
    if b1 & 0x80 == 0:
        return b1 & 0x7F, 1
    if len(byte) < 2:
        raise ValueError("ParseError")
    b2 = byte[1]
    if b2 == 0 or b2 & 0x80:                          # bytes.rs:125-127
        raise ValueError("ParseError")
    return (b1 & 0x7F) | ((b2 & 0x7F) << 7), 2


def hex_cach(b):
    return " ".join(f"{x:02x}" for x in b)


def chinh():
    print("== 1. Ma hoa cac gia tri bien")
    print(f"{'gia tri':>8} {'thap phan':>9}  {'ma hoa':<9} {'so byte':>7}  giai ma lai")
    for n in [0, 1, 0x7F, 0x80, 0xFF, 0x100, 0x3FFF, 0x4000, 0x7FFF, 0xFFFF]:
        m = ma_hoa(n)
        lai, dai = giai_ma(m)
        assert lai == n and dai == len(m)
        print(f"{n:#8x} {n:>9}  {hex_cach(m):<9} {len(m):>7}  {lai:#x}")

    print()
    print("== 2. Khoang gia tri theo so byte")
    for dai, (thap, cao) in enumerate([(0, 0x7F), (0x80, 0x3FFF), (0x4000, 0xFFFF)], start=1):
        assert len(ma_hoa(thap)) == dai and len(ma_hoa(cao)) == dai
        print(f"{dai} byte: tu {thap} ({thap:#x}) den {cao} ({cao:#x})")
    dem = [0, 0, 0, 0]
    for n in range(0x10000):
        m = ma_hoa(n)
        assert giai_ma(m) == (n, len(m))
        dem[len(m)] += 1
    print("ma hoa roi giai ma lai ca 65536 gia tri: khop; so gia tri theo do dai 1/2/3 byte:", dem[1], dem[2], dem[3])

    print()
    print("== 3. Day byte bi tu choi khi giai ma (ten loi theo VisitError)")
    tu_choi = [
        ([0x80, 0x00], "bi danh cua 0x0000 (00)"),
        ([0x80, 0x80, 0x00], "bi danh cua 0x0000 (00)"),
        ([0xFF, 0x00], "bi danh cua 0x007f (7f)"),
        ([0xFF, 0x80, 0x00], "bi danh cua 0x007f (7f)"),
        ([0x80, 0x81, 0x00], "bi danh cua 0x0080 (80 01)"),
        ([0xFF, 0xFF, 0x00], "bi danh cua 0x3fff (ff 7f)"),
        ([], "khong co byte nao"),
        ([0x80], "byte dau bao con nua nhung het du lieu"),
        ([0x80, 0x80, 0x80, 0x00], "byte thu ba van bao con nua"),
        ([0x80, 0x80, 0x04], "byte thu ba co bit ngoai 2 bit thap: gia tri 0x10000"),
        ([0xFF, 0xFF, 0x7F], "gia tri 0x1fffff vuot u16"),
    ]
    for byte, ghi_chu in tu_choi:
        try:
            giai_ma(bytes(byte))
            raise SystemExit(f"LOI: {byte} dang le phai bi tu choi")
        except ValueError as e:
            print(f"{hex_cach(byte) or '(rong)':<12} -> {str(e):<19} {ghi_chu}")

    print()
    print("== 4. Ban doc toi da 2 byte cua agave-transaction-view (optimized_read_compressed_u16)")
    for n in [0, 0x7F, 0x80, 1232, 0x3FFF, 0x4000, 0xFFFF]:
        m = ma_hoa(n)
        try:
            kq = f"{doc_toi_uu(m)[0]:#x}"
        except ValueError as e:
            kq = f"tu choi ({e})"
        print(f"{n:#8x} = {hex_cach(m):<9} -> {kq}")
    for byte in ([0x80, 0x00], [0xFF, 0x00]):
        try:
            doc_toi_uu(bytes(byte))
            raise SystemExit("LOI: bi danh phai bi tu choi")
        except ValueError as e:
            print(f"{hex_cach(byte):<19} -> tu choi ({e}): bi danh")
    khop = sum(1 for n in range(0x4000) if doc_toi_uu(ma_hoa(n)) == (n, len(ma_hoa(n))))
    print(f"voi {0x4000} gia tri tu 0 den 0x3fff: {khop} gia tri doc ra khop ban day du")
    print("1232 (kich thuoc toi da cua goi legacy/V0) ma hoa thanh", hex_cach(ma_hoa(1232)), "- 2 byte")

    print()
    print("== 5. Doi chieu vec-to kiem thu cua solana-short-vec 3.3.0 (lib.rs:319-325, 338-371)")
    ma_hoa_dung = [(0x0, [0x0]), (0x7F, [0x7F]), (0x80, [0x80, 0x01]), (0xFF, [0xFF, 0x01]),
                   (0x100, [0x80, 0x02]), (0x7FFF, [0xFF, 0xFF, 0x01]), (0xFFFF, [0xFF, 0xFF, 0x03])]
    giai_ma_dung = ma_hoa_dung[:5] + [(0x07FF, [0xFF, 0x0F]), (0x3FFF, [0xFF, 0x7F]),
                                      (0x4000, [0x80, 0x80, 0x01]), (0xFFFF, [0xFF, 0xFF, 0x03])]
    phai_tu_choi = [[0x80, 0x00], [0x80, 0x80, 0x00], [0xFF, 0x00], [0xFF, 0x80, 0x00], [0x80, 0x81, 0x00],
                    [0xFF, 0x81, 0x00], [0x80, 0x82, 0x00], [0xFF, 0x8F, 0x00], [0xFF, 0xFF, 0x00],
                    [], [0x80], [0x80, 0x80, 0x80, 0x00]]
    for n, b in ma_hoa_dung:
        assert ma_hoa(n) == bytes(b), (n, b)
    for n, b in giai_ma_dung:
        assert giai_ma(bytes(b)) == (n, len(b)), (n, b)
    so_tu_choi = 0
    for b in phai_tu_choi:
        try:
            giai_ma(bytes(b))
        except ValueError:
            so_tu_choi += 1
    assert so_tu_choi == len(phai_tu_choi)
    print(f"{len(ma_hoa_dung)} vec-to ma hoa, {len(giai_ma_dung)} vec-to giai ma, {so_tu_choi} day byte bi tu choi: deu khop")


if __name__ == "__main__":
    chinh()
