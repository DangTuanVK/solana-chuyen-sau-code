"""Bố cục byte của shred dữ liệu và shred mã, số nhóm FEC của một khối, và byte variant.

Mọi kích thước lấy từ hang_so.py (đọc lại từ agave:shred/wire-format/src/constants.rs). Công thức vùng của một shred
chép từ sections_with_proof_entries (constants.rs:219-276); công thức số nhóm FEC chép từ make_shreds_from_data
(agave:ledger/src/shred/merkle.rs:1235): max(1, ceil(len / 30.816)) cho MỖI lần gọi, tức mỗi BlockComponent."""
import hang_so as H
from hang_so import cham


def vung(loai, so_muc_proof=H.SO_MUC_PROOF, ky_lai=False):
    """Trả {tên vùng: (đầu, cuối)} của shred loại 'du_lieu' hoặc 'ma' (sections_with_proof_entries)."""
    co_payload = H.CO_SHRED_DU_LIEU if loai == "du_lieu" else H.CO_SHRED_MA
    cuoi_header = H.CO_HEADER_DU_LIEU if loai == "du_lieu" else H.CO_HEADER_MA
    dau_manh = H.CO_CHU_KY if loai == "du_lieu" else H.CO_HEADER_MA          # ERASURE_SHARD_START (kind.rs:54, 65)
    co_proof = so_muc_proof * H.CO_MUC_PROOF
    co_duoi = H.CO_GOC_MERKLE + co_proof + (H.CO_CHU_KY if ky_lai else 0)
    cuoi_than = co_payload - co_duoi
    if cuoi_than < cuoi_header:
        return None
    kq = {
        "chu ky cua lanh dao": (0, H.CO_CHU_KY),
        "header (chung + rieng)": (H.CO_CHU_KY, cuoi_header),
        "than (body)": (cuoi_header, cuoi_than),
        "chained merkle root": (cuoi_than, cuoi_than + H.CO_GOC_MERKLE),
        "merkle proof": (cuoi_than + H.CO_GOC_MERKLE, cuoi_than + H.CO_GOC_MERKLE + co_proof),
    }
    if ky_lai:
        kq["chu ky retransmitter"] = (cuoi_than + H.CO_GOC_MERKLE + co_proof, co_payload)
    kq["=> la Merkle (merkle_leaf)"] = (H.CO_CHU_KY, cuoi_than + H.CO_GOC_MERKLE)
    kq["=> manh ma xoa (erasure_shard)"] = (dau_manh, cuoi_than)
    return kq


def so_nhom(so_byte):
    """Số nhóm FEC của một lần gọi make_shreds_from_data trên so_byte byte (merkle.rs:1235)."""
    return max(1, -(-so_byte // H.DU_LIEU_MOI_NHOM))


def giai_ma_variant(b):
    """TryFrom<u8> for ShredVariant (agave:ledger/src/shred.rs:850-880)."""
    if b in (H.LOAI_MA, H.LOAI_DU_LIEU):
        return None
    cao, thap = b & 0xF0, b & 0x0F
    bang = {H.VARIANT_MA: ("ma", False), H.VARIANT_MA_KY_LAI: ("ma", True),
            H.VARIANT_DU_LIEU: ("du_lieu", False), H.VARIANT_DU_LIEU_KY_LAI: ("du_lieu", True)}
    if cao not in bang:
        return None
    return bang[cao] + (thap,)


if __name__ == "__main__":
    print("# Bo cuc shred (Agave v4.5.0; kich thuoc doc tu agave:shred/wire-format/src/constants.rs)")
    for loai, ten in (("du_lieu", "SHRED DU LIEU (variant 0x96)"), ("ma", "SHRED MA (variant 0x66)")):
        v = vung(loai)
        print(f"\n{ten}: {cham(v['merkle proof'][1])} byte")
        for t, (a, b) in v.items():
            print(f"  {t:32} byte {a:5}..{b:5}  ({cham(b - a):>5} byte)")
    d, m = vung("du_lieu"), vung("ma")
    assert d["merkle proof"][1] == H.CO_SHRED_DU_LIEU == 1203 and m["merkle proof"][1] == H.CO_SHRED_MA == 1228
    assert d["than (body)"][1] - d["than (body)"][0] == H.CO_THAN_DU_LIEU == 963
    assert m["than (body)"][1] - m["than (body)"][0] == H.CO_THAN_MA == 987
    manh_d = d["=> manh ma xoa (erasure_shard)"]
    manh_m = m["=> manh ma xoa (erasure_shard)"]
    assert manh_d[1] - manh_d[0] == manh_m[1] - manh_m[0] == 987
    print(f"\nphep cong: {H.CO_CHU_KY} + {H.CO_HEADER_CHUNG} + 5 + {H.CO_THAN_DU_LIEU} + {H.CO_GOC_MERKLE} + {H.CO_PROOF} = "
          f"{cham(H.CO_CHU_KY + H.CO_HEADER_CHUNG + 5 + H.CO_THAN_DU_LIEU + H.CO_GOC_MERKLE + H.CO_PROOF)} (du lieu)")
    print(f"phep cong: {H.CO_CHU_KY} + {H.CO_HEADER_CHUNG} + 6 + {H.CO_THAN_MA} + {H.CO_GOC_MERKLE} + {H.CO_PROOF} = "
          f"{cham(H.CO_CHU_KY + H.CO_HEADER_CHUNG + 6 + H.CO_THAN_MA + H.CO_GOC_MERKLE + H.CO_PROOF)} (ma)")
    print(f"shred ma = PACKET_DATA_SIZE - nonce = {cham(H.PACKET_DATA_SIZE)} - {H.CO_NONCE} = {cham(H.PACKET_DATA_SIZE - H.CO_NONCE)}")
    print(f"shred du lieu = shred ma - header ma + chu ky = {cham(H.CO_SHRED_MA)} - {H.CO_HEADER_MA} + {H.CO_CHU_KY} = "
          f"{cham(H.CO_SHRED_MA - H.CO_HEADER_MA + H.CO_CHU_KY)}   (constants.rs:84-85)")
    print(f"manh ma xoa: du lieu = (header khong ke chu ky) {H.CO_HEADER_DU_LIEU - H.CO_CHU_KY} + than {H.CO_THAN_DU_LIEU} = "
          f"{manh_d[1] - manh_d[0]}; ma = than {H.CO_THAN_MA} = {manh_m[1] - manh_m[0]}")
    print(f"la Merkle: du lieu bam {d['=> la Merkle (merkle_leaf)'][1] - 64} byte (64..{d['=> la Merkle (merkle_leaf)'][1]}), "
          f"ma bam {m['=> la Merkle (merkle_leaf)'][1] - 64} byte (64..{m['=> la Merkle (merkle_leaf)'][1]}); "
          f"ca hai cong them tien to {len(H.TIEN_TO_LA)} byte")
    print(f"truong size cua shred du lieu: tu {H.CO_HEADER_DU_LIEU} (shred dem, khong co du lieu) toi "
          f"{H.CO_HEADER_DU_LIEU + H.CO_THAN_DU_LIEU} (shred day)")

    print("\n# Bien the ky lai (resigned, 0xb6 va 0x76): con trong bo cuc, lanh dao khong con tao")
    for loai in ("du_lieu", "ma"):
        v = vung(loai, ky_lai=True)
        a, b = v["than (body)"]
        print(f"  {loai:8} than {b - a} byte; chu ky retransmitter o byte {v['chu ky retransmitter'][0]}..{v['chu ky retransmitter'][1]}")

    print("\n# Than cua shred du lieu theo so muc proof (proof_size); mang chinh chi nhan 6")
    for p in range(0, 16):
        v = vung("du_lieu", so_muc_proof=p)
        print(f"  proof_size {p:2}: than {v['than (body)'][1] - v['than (body)'][0]:4} byte" + ("   <- hop le" if p == 6 else ""))
    print("  ghi chu: 995 = than khi proof_size = 6 va KHONG co chained root (1.203 - 88 - 120), con so cua SIMD-0317")
    assert H.CO_SHRED_DU_LIEU - H.CO_HEADER_DU_LIEU - H.CO_PROOF == 995

    print("\n# Nhom FEC va tran cua slot (slot 200 ms)")
    print(f"du lieu moi nhom = {H.SO_SHRED_DU_LIEU_MOI_NHOM} x {H.CO_THAN_DU_LIEU} = {cham(H.DU_LIEU_MOI_NHOM)} byte")
    tren_day = H.SO_SHRED_DU_LIEU_MOI_NHOM * H.CO_SHRED_DU_LIEU + H.SO_SHRED_MA_MOI_NHOM * H.CO_SHRED_MA
    print(f"byte tren day moi nhom = 32 x {cham(H.CO_SHRED_DU_LIEU)} + 32 x {cham(H.CO_SHRED_MA)} = {cham(tren_day)} byte; "
          f"ti le so voi du lieu = {tren_day / H.DU_LIEU_MOI_NHOM:.4f}")
    print(f"so nhom toi da = {cham(H.TRAN_SHRED_DU_LIEU)} / 32 = {H.SO_NHOM_TOI_DA}; du lieu toi da = {H.SO_NHOM_TOI_DA} x "
          f"{cham(H.DU_LIEU_MOI_NHOM)} = {cham(H.SO_NHOM_TOI_DA * H.DU_LIEU_MOI_NHOM)} byte")
    print(f"ngan sach byte entry moi slot = {cham(H.NGAN_SACH_ENTRY)} byte = "
          f"{H.NGAN_SACH_ENTRY / (H.SO_NHOM_TOI_DA * H.DU_LIEU_MOI_NHOM):.4f} cua du lieu toi da; "
          f"can it nhat {so_nhom(H.NGAN_SACH_ENTRY)} nhom neu cat lien mot mach")
    print(f"byte tren day toi da moi slot = {H.SO_NHOM_TOI_DA} x {cham(tren_day)} = {cham(H.SO_NHOM_TOI_DA * tren_day)} byte "
          f"= {H.SO_NHOM_TOI_DA * tren_day * 8 / (H.NS_MOI_SLOT / 1e9) / 1e6:.1f} Mbit/s trong {H.NS_MOI_SLOT // 1_000_000} ms")

    print("\n# Bai toan 1: khoi co D = 1.000.000 byte entry")
    D = 1_000_000
    n = so_nhom(D)
    dem = n * H.DU_LIEU_MOI_NHOM - D
    print(f"(a) neu ca D byte la MOT BlockComponent: so nhom = max(1, ceil({cham(D)} / {cham(H.DU_LIEU_MOI_NHOM)})) = {n}")
    print(f"    shred du lieu = {n} x 32 = {cham(n * 32)}; shred ma = {cham(n * 32)}; tong = {cham(n * 64)}")
    print(f"    dem = {n} x {cham(H.DU_LIEU_MOI_NHOM)} - {cham(D)} = {cham(dem)} byte ({dem / (n * H.DU_LIEU_MOI_NHOM):.2%} dung luong)")
    day, du = divmod(D - (n - 1) * H.DU_LIEU_MOI_NHOM, H.CO_THAN_DU_LIEU)
    print(f"    nhom cuoi chua {cham(D - (n - 1) * H.DU_LIEU_MOI_NHOM)} byte: {day} shred day, 1 shred {du} byte "
          f"(size = {H.CO_HEADER_DU_LIEU + du}), {32 - day - 1} shred dem (size = {H.CO_HEADER_DU_LIEU})")
    print(f"    byte tren day = {n} x {cham(tren_day)} = {cham(n * tren_day)}; ti le so voi D = {n * tren_day / D:.3f}")
    print(f"    so voi tran: {cham(n * 32)} / {cham(H.TRAN_SHRED_DU_LIEU)} shred du lieu = {n * 32 / H.TRAN_SHRED_DU_LIEU:.1%}")
    them = 3
    print(f"(b) khoi Alpenglow them it nhat {them} nhom: block header, block footer, alpentick (moi thanh phan mot lan goi,")
    print(f"    moi lan goi it nhat mot nhom): tong it nhat {n + them} nhom = {cham((n + them) * 64)} shred;")
    print("    so nhom that con phu thuoc cach BroadcastStage gom entry thanh tung lo (recv_slot_components,")
    print("    broadcast_utils.rs:104-228: dung gom sau 50 ms, khi lo dat max(2 nhom, boi nhom ke cua entry dau),")
    print("    hoac khi phan dem con lai duoi 5% mot nhom); moi lo la mot BlockComponent va dem rieng nhom cuoi,")
    print("    nen con so (a) la can duoi.")

    print("\n# Bai tap 1: giai ma byte variant")
    for b in (0x96, 0x66, 0xb6, 0xa5, 0x76, 0x95, 0x5a, 0x86):
        gm = giai_ma_variant(b)
        if gm is None:
            ly_do = "trung ShredType (shred legacy)" if b in (H.LOAI_DU_LIEU, H.LOAI_MA) else "4 bit cao khong thuoc {6,7,9,b}"
            print(f"  {b:#04x} = {b:08b}: InvalidShredVariant ({ly_do})")
            continue
        loai, ky_lai, p = gm
        v = vung(loai, so_muc_proof=p, ky_lai=ky_lai)
        than = v["than (body)"][1] - v["than (body)"][0]
        print(f"  {b:#04x} = {b:08b}: shred {loai:7} ky_lai={str(ky_lai):5} proof_size={p}  than {than} byte"
              + ("" if p == H.SO_MUC_PROOF else "   -> proof_size != 6: bi loai khi enforce_correct_proof_size co hieu luc"))
