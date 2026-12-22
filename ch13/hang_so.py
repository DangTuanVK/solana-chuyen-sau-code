"""Hằng số của chương 13 (Firedancer và hướng phát triển), mỗi giá trị kèm chỗ đọc lại trong nguồn (tệp:dòng).

Nguồn: code-solana/firedancer (v26.11.3, de09275d), code-solana/agave (v4.5.0, 889c59a6), code-solana/solana-sdk
(từng crate ở thẻ mà Agave ghim), code-solana/solana-improvement-documents (57104715, 11/12/2026) và bản văn bản của
sách trắng Alpenglow v1.1 (refs/txt/alpenglow-v1.1.txt). Giá trị viết sẵn trong tệp này; hàm hang mở tệp nguồn, tìm
dòng khai báo bằng biểu thức chính quy, tính lại giá trị từ dòng đó và DỪNG chương trình nếu lệch. Các chương trình
khác của chương nhập hằng số từ đây. Đây là giá trị ĐỌC TỪ NGUỒN, không phải số đo.

Tiền tố: fd = firedancer, agave, sdk = solana-sdk, simd = solana-improvement-documents/proposals, wp = sách trắng.
"""
import json
import os
import re
import sys

DAY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(DAY, "..", "chung"))
from rpc import cham  # noqa: E402  (chỉ dùng hàm viết số, không gọi mạng)

GOC = os.path.join(DAY, "..", "..")
_CS = os.path.join(GOC, "code-solana")
KHO = {"fd": os.path.join(_CS, "firedancer"), "agave": os.path.join(_CS, "agave"),
       "sdk": os.path.join(_CS, "solana-sdk"),
       "simd": os.path.join(_CS, "solana-improvement-documents", "proposals"),
       "wp": os.path.join(GOC, "refs", "txt")}
SACH_TRANG = "wp:alpenglow-v1.1.txt"


def so(s):
    s = s.replace("_", "").replace(",", "").replace("UL", "").replace("U", "").strip()
    return int(s, 16) if s.startswith("0x") else int(s)


def duong_dan(tep):
    kho, ten = tep.split(":", 1)
    return os.path.join(KHO[kho], ten)


def cac_dong(tep):
    return open(duong_dan(tep), encoding="utf8").read().split("\n")


def tim(tep, mau, tu_dong=1):
    for so_dong, dong in enumerate(cac_dong(tep), start=1):
        if so_dong < tu_dong:
            continue
        m = re.search(mau, dong)
        if m:
            return m, so_dong
    raise SystemExit(f"khong tim thay mau {mau!r} trong {tep}")


_NGUON, _THU_TU, _GIA_TRI, _Y_NGHIA = {}, [], {}, {}


def _ghi(ten, gia_tri, nguon, y_nghia):
    _NGUON[ten] = nguon
    _THU_TU.append(ten)
    _GIA_TRI[ten] = gia_tri
    _Y_NGHIA[ten] = y_nghia


def hang(ten, gia_tri, tep, mau, y_nghia, tinh=lambda m: so(m.group(1)), tu_dong=1):
    m, so_dong = tim(tep, mau, tu_dong)
    doc_duoc = tinh(m)
    if doc_duoc != gia_tri:
        raise SystemExit(f"LECH: {tep}:{so_dong} cho {doc_duoc!r}, tep hang_so.py ghi {gia_tri!r} ({ten})")
    _ghi(ten, gia_tri, f"{tep}:{so_dong}", y_nghia)
    return gia_tri


def nguon(ten):
    return _NGUON[ten]


def _chuoi(m):
    return m.group(1)


# ----------------------------------------------------------------------------------------------------------------
# 1. Firedancer: giới hạn topo, link tango, LtHash, dấu khối
_TOPO = "fd:src/disco/topo/fd_topo.h"
FD_TOPO_MAX_WKSPS = hang("FD_TOPO_MAX_WKSPS", 256, _TOPO, r"#define FD_TOPO_MAX_WKSPS\s+\(\s*(\d+)UL\)",
                         "so workspace toi da cua mot topo")
FD_TOPO_MAX_LINKS = hang("FD_TOPO_MAX_LINKS", 1024, _TOPO, r"#define FD_TOPO_MAX_LINKS\s+\(\s*(\d+)UL\)",
                         "so link toi da cua mot topo")
FD_TOPO_MAX_TILES = hang("FD_TOPO_MAX_TILES", 256, _TOPO, r"#define FD_TOPO_MAX_TILES\s+\(\s*(\d+)UL\)",
                         "so tile toi da cua mot topo")
FD_TOPO_MAX_OBJS = hang("FD_TOPO_MAX_OBJS", 4096, _TOPO, r"#define FD_TOPO_MAX_OBJS\s+\(\s*(\d+)UL\)",
                        "so doi tuong (mcache, dcache, fseq, ...) toi da")
FD_TOPO_MAX_TILE_IN_LINKS = hang("FD_TOPO_MAX_TILE_IN_LINKS", 256, _TOPO,
                                 r"#define FD_TOPO_MAX_TILE_IN_LINKS\s+\(\s*(\d+)UL\)", "so link vao toi da cua mot tile")
FD_TOPO_MAX_TILE_OUT_LINKS = hang("FD_TOPO_MAX_TILE_OUT_LINKS", 64, _TOPO,
                                  r"#define FD_TOPO_MAX_TILE_OUT_LINKS\s+\(\s*(\d+)UL\)", "so link ra toi da cua mot tile")
FD_TILE_NAME_LEN = hang("fd_topo_tile.name", 7, _TOPO, r"char  name\[ (\d+)UL \];\s+/\* The name of this tile",
                        "byte cua ten tile (6 ky tu + NUL): vi vay ten tile dai toi da 6 ky tu (genesi, gossvf, execle)")
FD_LINK_NAME_LEN = hang("fd_topo_link.name", 14, _TOPO, r"char  name\[ (\d+)UL \]; /\* The name of this link",
                        "byte cua ten link (13 ky tu + NUL)")

_TANGO = "fd:src/tango/fd_tango_base.h"
FD_CHUNK_SZ = hang("FD_CHUNK_SZ", 64, _TANGO, r"#define FD_CHUNK_SZ\s+\((\d+)UL\)", "byte moi chunk cua dcache")
FD_FRAG_META_SZ = hang("FD_FRAG_META_SZ", 32, _TANGO, r"#define FD_FRAG_META_SZ\s+\((\d+)UL\)",
                       "byte cua mot muc sieu du lieu trong mcache (fd_frag_meta_t)")
FD_FRAG_META_ORIG_MAX = hang("FD_FRAG_META_ORIG_MAX", 8192, _TANGO, r"#define FD_FRAG_META_ORIG_MAX \((\d+)UL\)",
                             "so nguon (origin) toi da: id nguon 13 bit")

_LT = "fd:src/ballet/lthash/fd_lthash.h"
FD_LTHASH_LEN_BYTES = hang("FD_LTHASH_LEN_BYTES", 2048, _LT, r"#define FD_LTHASH_LEN_BYTES \((\d+)UL\)",
                           "byte cua mot gia tri LtHash")
FD_LTHASH_LEN_ELEMS = hang("FD_LTHASH_LEN_ELEMS", 1024, _LT, r"#define FD_LTHASH_LEN_ELEMS \((\d+)UL\)",
                           "so phan tu ushort cua LtHash; 1024 x 2 = 2048")

FD_FEC_SHRED_CNT = hang("FD_FEC_SHRED_CNT", 32, "fd:src/disco/shred/fd_fec_set.h", r"#define FD_FEC_SHRED_CNT (\d+)",
                        "so shred du lieu (va so shred ma) cua mot nhom FEC trong Firedancer")

_BM = "fd:src/flamenco/alpenglow/fd_block_marker.h"
_BMS = "fd:src/flamenco/alpenglow/fd_block_marker_serde.h"
FD_KIND_FOOTER = hang("FD_BLOCK_MARKER_KIND_FOOTER", 0, _BM, r"#define FD_BLOCK_MARKER_KIND_FOOTER\s+\((\d+)U\)",
                      "the bien the BlockFooter")
FD_KIND_HEADER = hang("FD_BLOCK_MARKER_KIND_HEADER", 1, _BM, r"#define FD_BLOCK_MARKER_KIND_HEADER\s+\((\d+)U\)",
                      "the bien the BlockHeader")
FD_KIND_UPDATE_PARENT = hang("FD_BLOCK_MARKER_KIND_UPDATE_PARENT", 2, _BM,
                             r"#define FD_BLOCK_MARKER_KIND_UPDATE_PARENT \((\d+)U\)", "the bien the UpdateParent")
FD_KIND_GENESIS_CERT = hang("FD_BLOCK_MARKER_KIND_GENESIS_CERT", 3, _BM,
                            r"#define FD_BLOCK_MARKER_KIND_GENESIS_CERT\s+\((\d+)U\)", "the bien the GenesisCertificate")
FD_PREAMBLE_SZ = hang("FD_BLOCK_MARKER_PREAMBLE_SZ", 13, _BMS,
                      r"FD_STATIC_ASSERT\( FD_BLOCK_MARKER_PREAMBLE_SZ\s+==\s*(\d+)UL",
                      "byte phan dau cua mot dau khoi: entry_cnt 8 + version 2 + tag 1 + length 2")
FD_HEADER_SER_SZ = hang("FD_BLOCK_HEADER_SER_SZ", 41, _BMS, r"FD_STATIC_ASSERT\( FD_BLOCK_HEADER_SER_SZ\s+==\s*(\d+)UL",
                        "byte cua BlockHeader co phien ban: 1 + 8 + 32")
FD_UPDATE_PARENT_SER_SZ = hang("FD_UPDATE_PARENT_SER_SZ", 41, _BMS,
                               r"FD_STATIC_ASSERT\( FD_UPDATE_PARENT_SER_SZ\s+==\s*(\d+)UL",
                               "byte cua UpdateParent co phien ban: 1 + 8 + 32")
FD_FOOTER_SER_MAX = hang("FD_BLOCK_FOOTER_SER_MAX", 1808, _BMS, r"FD_STATIC_ASSERT\( FD_BLOCK_FOOTER_SER_MAX\s+==\s*(\d+)UL",
                         "byte toi da cua chan khoi da tuan tu hoa (ke ca 13 byte phan dau)")

# ----------------------------------------------------------------------------------------------------------------
# 2. Agave: dấu khối, shred, Turbine, cửa sổ lãnh đạo
_BC = "agave:entry/src/block_component.rs"
ENTRY_COUNT_SIZE = hang("BlockComponent::ENTRY_COUNT_SIZE", 8, _BC, r"const ENTRY_COUNT_SIZE: usize = (\d+);",
                        "byte cua truong so muc; bang 0 nghia la thanh phan la dau khoi")


def _bien_the_block_marker():
    """Đọc enum BlockMarkerV1 của Agave: thẻ là thứ tự biến thể (tag_encoding u8, không ghi tag riêng)."""
    dong = cac_dong(_BC)
    dau = next(i for i, d in enumerate(dong, 1) if d.startswith("pub enum BlockMarkerV1"))
    if '#[wincode(tag_encoding = "u8")]' not in dong[dau - 2]:
        raise SystemExit(f"LECH: {_BC}:{dau - 1} khong con tag_encoding u8")
    kq = []
    for i in range(dau + 1, len(dong) + 1):
        if dong[i - 1].startswith("}"):
            return kq, dau, i
        if "wincode(tag" in dong[i - 1]:
            raise SystemExit(f"LECH: {_BC}:{i} co tag rieng, phai doc lai")
        m = re.match(r"    (\w+)\(LengthPrefixed<(\w+)>\),", dong[i - 1])
        if m:
            kq.append((m.group(1), len(kq), i))


_bt, _d0, _d1 = _bien_the_block_marker()
if [(t, g) for t, g, _ in _bt] != [("BlockFooter", 0), ("BlockHeader", 1), ("UpdateParent", 2), ("GenesisCertificate", 3)]:
    raise SystemExit(f"LECH: bien the BlockMarkerV1 doc duoc {_bt}")
THE_BLOCK_FOOTER, THE_BLOCK_HEADER, THE_UPDATE_PARENT, THE_GENESIS_CERT = 0, 1, 2, 3
_ghi("BlockMarkerV1 (the bien the)", "0,1,2,3", f"{_BC}:{_d0}-{_d1}",
     "BlockFooter 0, BlockHeader 1, UpdateParent 2, GenesisCertificate 3 (the u8 theo thu tu khai bao)")
THE_PHIEN_BAN_DAU = hang("VersionedBlockMarker::V1 (the)", 1, _BC, r"#\[wincode\(tag = (\d+)\)\]", "the u16 cua lop phien ban dau khoi",
                         tu_dong=next(i for i, d in enumerate(cac_dong(_BC), 1) if d.startswith("pub enum VersionedBlockMarker")))
hang("VersionedBlockMarker (tag_encoding)", "u16", _BC, r'#\[wincode\(tag_encoding = "(u16)"\)\]', "the phien ban dau khoi dai 2 byte",
     tinh=_chuoi)
THE_V1_HEADER = hang("VersionedBlockHeader::V1 (the)", 1, _BC, r"#\[wincode\(tag = (\d+)\)\]", "byte phien ban cua BlockHeader",
                     tu_dong=next(i for i, d in enumerate(cac_dong(_BC), 1) if d.startswith("pub enum VersionedBlockHeader")))
THE_V1_UPDATE = hang("VersionedUpdateParent::V1 (the)", 1, _BC, r"#\[wincode\(tag = (\d+)\)\]", "byte phien ban cua UpdateParent",
                     tu_dong=next(i for i, d in enumerate(cac_dong(_BC), 1) if d.startswith("pub enum VersionedUpdateParent")))
hang("LengthPrefixed.len", "u16", _BC, r"^    len: (u16),", "truong do dai cua lop TLV dai 2 byte", tinh=_chuoi)
hang("BlockHeaderV1.parent_slot", "Slot", _BC, r"pub parent_slot: (Slot),", "8 byte, byte thap truoc", tinh=_chuoi)
hang("BlockHeaderV1.parent_block_id", "BlockId", _BC, r"pub parent_block_id: (BlockId),", "32 byte", tinh=_chuoi)
hang("UpdateParentV1.new_parent_slot", "Slot", _BC, r"pub new_parent_slot: (Slot),", "8 byte, byte thap truoc", tinh=_chuoi)
hang("UpdateParentV1.new_parent_block_id", "BlockId", _BC, r"pub new_parent_block_id: (BlockId),", "32 byte", tinh=_chuoi)
GENESIS_CERT_MAX_BITMAP = hang("GenesisCertBlockMarker::MAX_BITMAP_SIZE", 512, _BC, r"pub const MAX_BITMAP_SIZE: usize = (\d+);",
                               "byte bitmap toi da cua dau GenesisCertificate")

SO_SHRED_DU_LIEU = hang("DATA_SHREDS_PER_FEC_BLOCK", 32, "agave:shred/wire-format/src/constants.rs",
                        r"pub const DATA_SHREDS_PER_FEC_BLOCK: u32 = (\d+);", "shred du lieu moi nhom FEC cua Agave")
DO_RONG_TURBINE = hang("DATA_PLANE_FANOUT", 200, "agave:turbine/src/cluster_nodes.rs",
                       r"const DATA_PLANE_FANOUT: usize = (\d+);", "do rong cay Turbine (chuong 7)")
SO_SLOT_CUA_SO = hang("NUM_CONSECUTIVE_LEADER_SLOTS", 4, "agave:leader-schedule/src/lib.rs",
                      r"NUM_CONSECUTIVE_LEADER_SLOTS: NonZeroUsize = NonZeroUsize::new\((\d+)\)", "slot moi cua so lanh dao")

# ----------------------------------------------------------------------------------------------------------------
# 3. Agave: hằng của các cổng chưa bật có hiệu ứng số
_EB = "agave:program-runtime/src/execution_budget.rs"
DO_SAU_NGAN_XEP = hang("MAX_INSTRUCTION_STACK_DEPTH", 5, _EB, r"pub const MAX_INSTRUCTION_STACK_DEPTH: usize = (\d+);",
                       "do sau ngan xep lenh hien hanh: 1 lenh cap giao dich + 4 tang goi cheo")
DO_SAU_NGAN_XEP_0268 = hang("MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268", 9, _EB,
                            r"pub const MAX_INSTRUCTION_STACK_DEPTH_SIMD_0268: usize = (\d+);",
                            "do sau khi cong raise_cpi_nesting_limit_to_8 bat: 1 + 8 tang goi cheo")
_FS = "agave:feature-set/src/lib.rs"


def _gia_ky_gui(ten_cong, gia_tri):
    d0 = next(i for i, d in enumerate(cac_dong(_FS), 1) if d.startswith(f"pub mod {ten_cong} {{"))
    return hang(f"{ten_cong}::LAMPORTS_PER_BYTE", gia_tri, _FS, r"pub const LAMPORTS_PER_BYTE: u64 = (\d+);",
                "lamport moi byte cua tien ky gui khi cong nay bat", tu_dong=d0)


GIA_2575 = _gia_ky_gui("set_lamports_per_byte_to_2575", 2575)   # đang áp dụng trên mạng chính (bật epoch 1110)
GIA_1322 = _gia_ky_gui("set_lamports_per_byte_to_1322", 1322)
GIA_696 = _gia_ky_gui("set_lamports_per_byte_to_696", 696)
GIA_6960 = _gia_ky_gui("set_lamports_per_byte_to_6960", 6960)
GIA_5080 = _gia_ky_gui("set_lamports_per_byte_to_5080", 5080)
KHOA_MAC_DINH = hang("DEFAULT_TX_ACCOUNT_LOCKS", 64, "agave:accounts-db/src/account_locks.rs",
                     r"pub const DEFAULT_TX_ACCOUNT_LOCKS: usize = (\d+);", "so khoa tai khoan toi da cua mot giao dich hien hanh")
KHOA_V1_0596 = hang("gioi han khoa TxV1 khi increase_tx_v1_account_lock_limit bat", 96, "agave:runtime/src/bank.rs",
                    r"^\s+(96)$", "so khoa tai khoan cua giao dich V1 sau SIMD-0596",
                    tu_dong=tim("agave:runtime/src/bank.rs", r"\.increase_tx_v1_account_lock_limit")[1])
TAPER_0550 = hang("double_disinflation_rate::TAPER", "0.30", _FS, r"pub const TAPER: f64 = ([\d.]+);",
                  "toc do giam lam phat moi nam sau SIMD-0550 (hien hanh 0,15)", tinh=_chuoi)
GIOI_HAN_KHOI_0286 = hang("MAX_BLOCK_UNITS_SIMD_0286", 100_000_000, "agave:cost-model/src/block_cost_limits.rs",
                          r"pub const MAX_BLOCK_UNITS_SIMD_0286: u64 = ([\d_]+);",
                          "gioi han khoi cua SIMD-0286 (da bat, ung voi slot 400 ms; slot 200 ms: 50.000.000)")

# Địa chỉ cổng
ID_FLH = hang("alpenglow_fast_leader_handover (ID)", "FExvq8oXh3wk3n4vDzLQUFhYWzbyiyhrKSQDmNfucoBN", _FS,
              r'declare_id!\("(\w+)"\);', "dia chi cong chuyen giao lanh dao nhanh", tinh=_chuoi,
              tu_dong=tim(_FS, r"^pub mod alpenglow_fast_leader_handover \{")[1])
ID_CPI8 = hang("raise_cpi_nesting_limit_to_8 (ID)", "5mT3JqdhEGvkwQWJo7ZhdDyBybq4tQ4paVuy88EQbXUG", _FS,
               r'declare_id!\("(\w+)"\);', "dia chi cong do sau CPI 8", tinh=_chuoi,
               tu_dong=tim(_FS, r"^pub mod raise_cpi_nesting_limit_to_8 \{")[1])
ID_CPI8_SIMD = hang("SIMD-0268 feature: (ID trong tep SIMD)", "6TkHkRmP7JZy1fdM6fg5uXn76wChQBWGokHBJzrLB3mj",
                    "simd:0268-raise-cpi-nesting-limit.md", r"^feature: (\w+)$",
                    "ID ghi trong tep SIMD, KHAC ID trong ma Agave va Firedancer", tinh=_chuoi)
CHUONG_TRINH_FEATURE = hang("chuong trinh Feature (ID)", "Feature111111111111111111111111111111111111",
                            "sdk:sdk-ids/src/lib.rs", r'declare_id!\("(Feature1\w+)"\)', "chu so huu cua tai khoan cong", tinh=_chuoi)

# ----------------------------------------------------------------------------------------------------------------
# 4. SIMD-0337 và sách trắng Alpenglow
_S337 = "simd:0337-parent-ready-update-marker.md"
SIMD_TAI_V1 = hang("SIMD-0337 payload V1", 40, _S337, r"Total payload size: (\d+) bytes", "byte: Parent Slot 8 + Parent Block ID 32")
SIMD_CO_PHIEN_BAN = hang("SIMD-0337 payload + version", 41, _S337, r"Total size with version: (\d+) bytes", "byte: 1 + 40")
SIMD_TRONG_KHOI = hang("SIMD-0337 dau khoi trong BlockComponent", 54, _S337, r"Total size: (\d+) bytes per marker",
                       "byte: 8 + 2 + 1 + 2 + 41")
SIMD_DO_DAI = hang("SIMD-0337 Length", 41, _S337, r"\| Length = (\d+)\s+\(2 bytes\)", "gia tri truong Length cua lop TLV")
SIMD_SHRED_NHOM = hang("SIMD-0337 shred du lieu moi nhom", 32, _S337, r"Each FEC set contains exactly (\d+) data shreds",
                       "nhom FEC co dinh 32 du lieu + 32 ma")

GAMMA_NHO = hang("gamma (Data shreds per slice)", 32, SACH_TRANG, r"Data shreds per slice γ\s+(\d+)",
                 "so manh du de dung lai mot slice; tham so MO PHONG cua sach trang (Bang 10)")
GAMMA_LON = hang("Gamma (Coding shreds per slice)", 64, SACH_TRANG, r"Coding shreds per slice Γ\s+(\d+)",
                 "tong so manh cua mot slice; tham so MO PHONG cua sach trang (Bang 10)")
SO_KHOI_CUA_SO_WP = hang("w (Blocks per leader window)", 4, SACH_TRANG, r"Blocks per leader window w\s+(\d+)",
                         "tham so mo phong cua sach trang")
DELTA_BLOCK_WP_MS = hang("Delta_block (Block time)", 400, SACH_TRANG, r"Block time ∆block\s+(\d+) ms",
                         "ms; tham so mo phong cua sach trang; mang chinh hien dung slot 200 ms")
N_MAX_WP = hang("n_max (Maximum nodes)", 2000, SACH_TRANG, r"Maximum nodes nmax\s+([\d,]+)", "tham so mo phong cua sach trang")
hang("Bo de 7: nguong kappa", "5/3", SACH_TRANG, r"κ = Γ/γ > (5/3)\.", "can kappa > 5/3 (du them it nhat 67%)", tinh=_chuoi)
TY_LE_LOI_WP = hang("ty le loi cua moi relay (Bo de 7)", 40, SACH_TRANG, r"failure probability of each relay is less than (\d+)%",
                    "phan tram: 20% Byzantine + 20% ngung chay")

# ----------------------------------------------------------------------------------------------------------------
# 5. feature_map.json của Firedancer
TEP_FM = "fd:src/flamenco/features/feature_map.json"
BAN_DO_CONG_FD = json.load(open(duong_dan(TEP_FM), encoding="utf8"))
SO_MUC_FD = len(BAN_DO_CONG_FD)
SO_CHUA_CAI_FD = sum(1 for x in BAN_DO_CONG_FD if x.get("implemented") == 0)
if (SO_MUC_FD, SO_CHUA_CAI_FD) != (309, 24):
    raise SystemExit(f"LECH: feature_map.json co {SO_MUC_FD} muc, {SO_CHUA_CAI_FD} muc implemented:0")
_ghi("feature_map.json: so muc", 309, TEP_FM + ":2-310", "so cong Firedancer khai bao (moi muc mot dong)")
_ghi("feature_map.json: implemented 0", 24, TEP_FM, "so muc ghi implemented: 0")


def dong_cong_fd(ten):
    """Số dòng của mục `ten` trong feature_map.json."""
    return tim(TEP_FM, r'\{"name":"' + re.escape(ten) + r'"')[1]


def in_bang():
    kq = ["# Hang so cua chuong 13, doc lai tu nguon (Firedancer v26.11.3, Agave v4.5.0, kho SIMD 57104715,",
          "# sach trang Alpenglow v1.1). Day la gia tri DOC TU NGUON, khong phai so do. Chuong trinh dung neu lech.",
          "# Moi dong: ten = gia tri   [tep:dong]   y nghia. Tien to: fd, agave, sdk, simd, wp (refs/txt)."]
    for ten in _THU_TU:
        g = _GIA_TRI[ten]
        g = cham(g) if isinstance(g, int) and g >= 10000 else g
        kq.append(f"{ten} = {g}   [{_NGUON[ten]}]   {_Y_NGHIA[ten]}")
    kq.append(f"tong: {len(_THU_TU)} gia tri, tat ca khop nguon")
    return kq


if __name__ == "__main__":
    print("\n".join(in_bang()))
