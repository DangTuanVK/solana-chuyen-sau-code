"""Kích thước phiếu và chứng chỉ Alpenglow trên dây: TÍNH TAY từ định nghĩa kiểu, kiểm bằng Python.
Không tuần tự hóa bằng mã Agave; con số đo thật do dự án Rust code/ch9/votor-thu/ ghi (ket-qua/votor_thu.txt).

Định nghĩa kiểu đọc từ agave:votor-messages/src/wire.rs:
  VersionedWireConsensusMessage (dòng 338-342): thẻ phiên bản u8 = 1 (#[wincode(tag_encoding = "u8")], dòng 336)
  WireConsensusMessageV1 (dòng 266-269):        kind + shred_version: u16
  WireConsensusMessageKind (dòng 155-181):      thẻ u8 1..12 (dòng 154)
  WireBlockVoteMessage / WireSlotVoteMessage (dòng 97-107): Block {slot: u64, block_id: 32 byte} hoặc slot: u64,
                                                 kèm chữ ký BLS dạng affine 192 byte (PodBLSSignature, dòng 73-75)
  WireBlockCertMessage / WireSlotCertMessage (dòng 136-150): Block hoặc slot, chữ ký gộp 192 byte, bitmap: Vec<u8>
Bên gửi tuần tự hóa bằng wincode::serialize với cấu hình mặc định (agave:votor/src/voting_service.rs:413).

HAI GIẢ ĐỊNH CÒN PHỤ THUỘC PHÉP ĐO CỦA PHẦN RUST (đánh dấu [*] trong kết quả):
  (1) tiền tố độ dài của Vec<u8> dài 8 byte (u64, little-endian). Đọc từ mã wincode 0.6.3 (crate ngoài code-solana:
      src/config/mod.rs dòng 40-51 ghi cấu hình mặc định LengthEncoding = BincodeLen, IntEncoding = FixInt;
      src/len.rs dòng 383, 412: BincodeLen dùng u64), chưa đo;
  (2) kiểu có độ rộng cố định được ghi liền nhau, không có byte đệm.
Mọi kích thước chứng chỉ dưới đây thay đổi đúng bằng mức lệch của (1) nếu phép đo cho giá trị khác.
Kích thước bitmap không phụ thuộc hai giả định này (tính theo solana-signer-store, xem ma_bitmap.py)."""
import json
import os

from hang_so import (CHU_KY_BLS_AFFINE, CHU_KY_BLS_NEN, DELTA_BLOCK_MS, GIOI_HAN_GOI_MOI_GIAY, MTU_DATAGRAM, NUT,
                     PAYLOAD_KY_THEO_SLOT, PAYLOAD_KY_TOI_DA, RANK, SO_TRINH_XAC_THUC_TOI_DA, THE_DAY, cham, nguon)
from ma_bitmap import bitmap_base2, bitmap_base3, hex_byte, kich_thuoc_base2, kich_thuoc_base3

TIEN_TO_VEC = 8          # [*] giả định (1)
THE = 1                  # thẻ u8 của enum
SLOT = 8
KHOI = 8 + 32            # Block {slot, block_id}
SHRED_VERSION = 2

PHIEU_THEO_SLOT = THE + THE + SLOT + CHU_KY_BLS_AFFINE + SHRED_VERSION
PHIEU_THEO_KHOI = THE + THE + KHOI + CHU_KY_BLS_AFFINE + SHRED_VERSION
LOAI_PHIEU = {"NotarVote": "khoi", "NotarFallbackVote": "khoi", "GenesisVote": "khoi", "FinalizeVote": "slot",
              "SkipVote": "slot", "SkipFallbackVote": "slot"}
LOAI_CC = {"FastFinalizeCert": ("khoi", "base2"), "NotarCert": ("khoi", "base2"),
           "NotarFallbackCert": ("khoi", "base2 hoac base3"), "GenesisCert": ("khoi", "base2"),
           "FinalizeCert": ("slot", "base2"), "SkipCert": ("slot", "base2 hoac base3")}


def chung_chi(doi_tuong, bitmap):
    """Kích thước chứng chỉ trên dây với bitmap dài `bitmap` byte."""
    return THE + THE + (KHOI if doi_tuong == "khoi" else SLOT) + CHU_KY_BLS_AFFINE + TIEN_TO_VEC + bitmap + SHRED_VERSION


if __name__ == "__main__":
    print("# Kich thuoc tren day: TINH TAY tu dinh nghia kieu (agave:votor-messages/src/wire.rs), kiem bang Python.")
    print("# Khong phai so do. [*] = phu thuoc gia dinh tien to do dai Vec<u8> dai 8 byte, cho phep do cua")
    print("# code/ch9/votor-thu/ (ket-qua/votor_thu.txt) xac nhan.")
    print(f"# Nguon hang so: chu ky affine {nguon('BLS_SIGNATURE_AFFINE_SIZE')}; MTU {nguon('DATAGRAM_MTU')}; "
          f"noi dung ky {nguon('VotePayloadToSign_MAX_SERIALIZED_SIZE')}.")

    print("\n## 1. Noi dung duoc ky (VotePayloadToSign; khong di tren day, chi la dau vao cua phep ky BLS)")
    print(f"phieu theo slot (Finalize, Skip, SkipFallback):            the 1 + slot 8 + shred_version 2 = {PAYLOAD_KY_THEO_SLOT} byte")
    print(f"phieu theo khoi (Notarize, NotarizeFallback, Genesis):     the 1 + slot 8 + block_id 32 + shred_version 2 = "
          f"{PAYLOAD_KY_TOI_DA} byte")
    assert (PAYLOAD_KY_THEO_SLOT, PAYLOAD_KY_TOI_DA) == (11, 43)

    print("\n## 2. Phieu tren day (khong co truong dinh danh nguoi ky, rank hay co phan)")
    print(f"phieu theo slot: phien ban 1 + the 1 + slot 8 + chu ky {CHU_KY_BLS_AFFINE} + shred_version 2 = {PHIEU_THEO_SLOT} byte")
    print(f"phieu theo khoi: phien ban 1 + the 1 + slot 8 + block_id 32 + chu ky {CHU_KY_BLS_AFFINE} + shred_version 2 = "
          f"{PHIEU_THEO_KHOI} byte")
    for ten, kieu in LOAI_PHIEU.items():
        print(f"  the {THE_DAY[ten]:2} {ten:18} {PHIEU_THEO_KHOI if kieu == 'khoi' else PHIEU_THEO_SLOT} byte")
    assert (PHIEU_THEO_SLOT, PHIEU_THEO_KHOI) == (204, 236)

    print("\n## 3. Bitmap nguoi ky (solana-signer-store): 3 byte dau + du lieu; n = rank lon nhat da ky + 1")
    print("     n   base2 = 3 + ceil(n/8)   base3 = 3 + ceil(n/5)")
    for n in (3, 5, 100, 500, 688, 1000, 1500, SO_TRINH_XAC_THUC_TOI_DA):
        print(f"{n:6}   {kich_thuoc_base2(n):19}   {kich_thuoc_base3(n):19}")
    assert (kich_thuoc_base2(2000), kich_thuoc_base3(2000)) == (253, 403)

    print("\n## 4. Chung chi tren day [*]: phien ban 1 + the 1 + (slot 8 | khoi 40) + chu ky gop 192 + do dai 8 + bitmap + "
          "shred_version 2")
    print(f"chung chi theo slot = {chung_chi('slot', 0)} + bitmap; chung chi theo khoi = {chung_chi('khoi', 0)} + bitmap")
    print(f"{'loai (the)':24}{'doi tuong':>10}{'ma hoa':>18}" + "".join(f"{'n=' + str(n):>10}" for n in (5, 688, 1500, 2000)))
    lon_nhat = 0
    for ten, (doi, ma) in LOAI_CC.items():
        o = []
        for n in (5, 688, 1500, 2000):
            b2, b3 = chung_chi(doi, kich_thuoc_base2(n)), chung_chi(doi, kich_thuoc_base3(n))
            o.append(f"{b2}" if "base3" not in ma else f"{b2}/{b3}")
            lon_nhat = max(lon_nhat, b3 if "base3" in ma else b2)
        print(f"{ten + ' (' + str(THE_DAY[ten]) + ')':24}{doi:>10}{ma:>18}" + "".join(f"{x:>10}" for x in o))
    print(f"chung chi lon nhat voi n = 2.000: NotarFallbackCert base3 = {chung_chi('khoi', 0)} + 403 = {lon_nhat} byte "
          f"< MTU {cham(MTU_DATAGRAM)} byte cua kenh datagram")
    assert lon_nhat == 647
    n_max = max(n for n in range(1, 20000) if chung_chi("khoi", kich_thuoc_base3(n)) <= MTU_DATAGRAM)
    print(f"so trinh xac thuc lon nhat de chung chi base3 theo khoi con vua MTU: n = {cham(n_max)} "
          f"(gioi han cua giao thuc la {cham(SO_TRINH_XAC_THUC_TOI_DA)})")

    print("\n## 5. Vi du nam nut (rank 0-4): bitmap tung byte va kich thuoc chung chi [*]")
    vd = [("Notarize(b), A B C ky", "khoi", bitmap_base2({0, 1, 2})),
          ("FinalizeFast(b), A B C D ky", "khoi", bitmap_base2({0, 1, 2, 3})),
          ("Finalize(8), A B C ky", "slot", bitmap_base2({0, 1, 2})),
          ("NotarizeFallback(b), A B notarize + C du phong", "khoi", bitmap_base3({0, 1}, {2})),
          ("NotarizeFallback(b), A B notarize + D du phong", "khoi", bitmap_base3({0, 1}, {3})),
          ("Skip(8), D E skip + A B du phong", "slot", bitmap_base3({3, 4}, {0, 1})),
          ("Skip(8), A B C skip (khong co phieu du phong)", "slot", bitmap_base2({0, 1, 2}))]
    for ten, doi, bm in vd:
        print(f"{ten:48} bitmap [{hex_byte(bm)}] ({len(bm)} byte) -> chung chi {chung_chi(doi, len(bm))} byte")
    print("byte dau: 00 = base2, 01 = base3; hai byte ke: so bit (little-endian); base2 07 = 0b00000111 (rank 0, 1, 2);")
    print("base3 0x16 = 22 = 1 + 1x3 + 2x9 (rank 0, 1 ky phieu chinh, rank 2 ky phieu du phong);")
    print("base3 0x74 = 116 = 2 + 2x3 + 0x9 + 1x27 + 1x81 (rank 0, 1 du phong; rank 3, 4 phieu chinh).")
    assert RANK == {t: i for i, t in enumerate(NUT)}

    # đối chiếu chéo với pool.py: bitmap của các chứng chỉ trong ba kịch bản
    from pool import B, F, N, NF, S, SF, Cum
    c = Cum()
    for t, v in (("A", N(B)), ("B", N(B)), ("C", N(B)), ("D", N(B))):
        c.phat(t, v)
    assert [x["bitmap"] for x in c.chung_chi] == [vd[0][2], vd[1][2]]
    c = Cum()
    for t, v in (("A", N(B)), ("B", N(B)), ("C", N((8, "b'"))), ("D", S(8)), ("E", S(8)), ("C", NF(B)), ("D", NF(B)),
                 ("E", NF(B)), ("A", SF(8)), ("B", SF(8)), ("C", SF(8))):
        c.phat(t, v)
    assert [x["bitmap"] for x in c.chung_chi] == [vd[3][2], vd[5][2]]
    print("doi chieu cheo voi pool.py: bitmap cua chung chi trong kich ban 1 va 3 trung voi bang tren  DAT")

    print("\n## 6. So voi uoc luong cua sach trang (Bang 11, dong 2243-2252 cua refs/txt/alpenglow-v1.1.txt; n = 1.500)")
    print("# sach trang: chu ky BLS 96 byte (dang nen), cong 32 byte MAC va 28 byte tieu de; Agave: chu ky 192 byte trong tai")
    print("# trong ung dung, chua tinh tieu de QUIC/UDP/IP.")
    b1500 = kich_thuoc_base2(1500)
    hang = [("notar. vote", 196, PHIEU_THEO_KHOI), ("final. vote / skip vote", 164, PHIEU_THEO_SLOT),
            ("notar. cert. / fast-final. cert.", 384, chung_chi("khoi", b1500)),
            ("final. cert. / skip cert.", 352, chung_chi("slot", b1500))]
    print(f"{'thong diep':36}{'sach trang':>12}{'Agave (tai trong) [*]':>24}")
    for ten, st, ag in hang:
        print(f"{ten:36}{st:>12}{ag:>24}")
    print(f"bitmap n = 1.500: sach trang 188 byte (1500 / 8 lam tron len); signer-store base2 {b1500} byte (them 3 byte dau)")

    print("\n## 7. Luu luong phat cua mot nut trong mot slot binh thuong (UOC LUONG CUA SACH, tinh tay) [*]")
    print("# gia dinh: moi slot nut phat 2 phieu (Notarize, Finalize) va 3 chung chi moi biet (Notarize, FinalizeFast,")
    print("# Finalize) toi n - 1 peer, nhu vet binh thuong cua votor_nut.py; tai trong ung dung, chua tinh QUIC/UDP/IP.")
    try:
        n_mang = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ch7", "ket-qua",
                                             "co_phan.json")))
        n_mang = (n_mang["so_tai_khoan_current"] + n_mang["so_tai_khoan_delinquent"], n_mang["slot"], n_mang["lay_luc"])
    except (OSError, KeyError):
        n_mang = None
    ds_n = [5, 1500, SO_TRINH_XAC_THUC_TOI_DA] + ([n_mang[0]] if n_mang else [])
    for n in sorted(ds_n):
        bm = kich_thuoc_base2(n)
        moi_slot = PHIEU_THEO_KHOI + PHIEU_THEO_SLOT + 2 * chung_chi("khoi", bm) + chung_chi("slot", bm)
        mbit = moi_slot * (n - 1) * 8 / (DELTA_BLOCK_MS / 1000) / 1e6
        ghi = ""
        if n_mang and n == n_mang[0]:
            ghi = (f"   (n = so tai khoan bo phieu co co phan theo code/ch7/ket-qua/co_phan.json, slot {cham(n_mang[1])}, "
                   f"{n_mang[2]}; la chan tren cua bang rank)")
        print(f"n = {n:5}: {PHIEU_THEO_KHOI} + {PHIEU_THEO_SLOT} + 2 x {chung_chi('khoi', bm)} + {chung_chi('slot', bm)} = "
              f"{cham(moi_slot)} byte moi peer moi slot; x {n - 1} peer / {DELTA_BLOCK_MS} ms = {mbit:8.2f} Mbit/s{ghi}")
    st = (196 + 384 + 384 + 164) * 1500
    print(f"sach trang (dong 2176-2178): (196 + 384 + 384 + 164) x 1.500 = {cham(st)} byte moi slot 400 ms = "
          f"{st * 8 / 0.4 / 1e6:.2f} x 10^6 bit/s = {st * 8 / 0.4 / 2**20:.2f} Mbit/s neu 1 Mbit = 2^20 bit (sach trang ghi 32,27)")
    print(f"gioi han toc do nhan moi peer cua Agave: {GIOI_HAN_GOI_MOI_GIAY} goi/giay (votor_rate_limit_pps); "
          f"binh thuong 5 goi moi slot x 5 slot/giay = 25 goi/giay")
    print(f"\nchu ky BLS dang nen {CHU_KY_BLS_NEN} byte dung trong chung chi thuong (agave:votor-messages/src/reward_certificate.rs:38-39; "
          f"chuong 10); phieu va chung chi tren kenh Votor dung dang affine {CHU_KY_BLS_AFFINE} byte.")
