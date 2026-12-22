"""Dịch địa chỉ ảo sang offset trong vùng nhớ, cài lại theo sbpf v0.27.0 (src/memory_region.rs).

  - UnalignedMemoryMapping::initialize + construct_eytzinger_order (dòng 522-535, 481-493): sắp vùng theo địa chỉ
    đầu, kiểm không chồng nhau, xếp địa chỉ đầu vào mảng theo thứ tự Eytzinger;
  - UnalignedMemoryMapping::find_region (dòng 540-573): tra bộ đệm 4 mục, trượt thì tìm nhị phân
        index = (index << 1) + (region_addresses[index - 1] <= vm_addr)   cho tới khi index > số vùng
        index >>= trailing_zeros(index) + 1;  index == 0 thì không có vùng;
  - MemoryRegion::vm_to_host_buffer (dòng 374-405): kiểm biên trong một vùng, có hoặc không có khoảng trống;
  - MemoryMapping::map (dòng 816-835): vùng phải ghi được nếu là Store; thất bại thì
    generate_access_violation_for (dòng 1068-1096).
Bộ đệm 4 mục (MappingCache, dòng 1101-1150) chỉ tăng tốc, không đổi kết quả, nên ở đây không cài.

Chạy: python3 tra_vung.py > ket-qua/tra_vung.txt"""
import hang_so as hs
from hang_so import cham

GIB4 = hs.MM_REGION_SIZE
LIEN_TUC = 63   # vm_gap_shift của vùng không có khoảng trống (dòng 254, 265-267)


class Vung:
    def __init__(self, ten, vm_addr, do_dai, ghi_duoc, khoang_trong=0):
        self.ten, self.vm_addr, self.do_dai, self.ghi_duoc = ten, vm_addr, do_dai, ghi_duoc
        # new_internal (dòng 264-278): shift = 63 - leading_zeros(gap) khi gap > 0
        self.shift = LIEN_TUC if khoang_trong == 0 else khoang_trong.bit_length() - 1
        if khoang_trong:
            assert khoang_trong == 1 << self.shift

    def khoang_dia_chi(self):
        """vm_addr_range (dòng 334-341): vùng có khoảng trống chiếm gấp đôi không gian địa chỉ."""
        nhan = 1 if self.shift == LIEN_TUC else 2
        return self.vm_addr, self.vm_addr + self.do_dai * nhan

    def vm_to_host(self, vm_addr, len_):
        """vm_to_host_buffer: trả (offset đầu, offset cuối) trong bộ đệm máy chủ, hoặc None."""
        if vm_addr < self.vm_addr:                                  # dòng 378
            return None
        begin = vm_addr - self.vm_addr                              # dòng 382
        if self.shift == LIEN_TUC:                                  # dòng 383-389
            end = begin + len_
            return (begin, end) if end <= self.do_dai else None     # host.get(begin..end)
        trong_khoang_trong = (begin >> self.shift) & 1 == 1         # dòng 391-395
        mat_na = (-1 << self.shift) & ((1 << 64) - 1)               # dòng 396
        offset = ((begin & mat_na) >> 1) | (begin & ~mat_na & ((1 << 64) - 1))   # dòng 397-398
        end = offset + len_
        if not trong_khoang_trong and end <= self.do_dai:           # dòng 399-403
            return offset, end
        return None


class AnhXaKhongCan:
    def __init__(self, vung, co_frame=hs.CO_FRAME, so_frame=hs.SO_FRAME_TOI_DA, frame_dong=False):
        self.vung = sorted(vung, key=lambda v: v.vm_addr)           # initialize, dòng 523
        for i in range(1, len(self.vung)):
            if self.vung[i - 1].khoang_dia_chi()[1] > self.vung[i].vm_addr:
                raise ValueError(f"InvalidMemoryRegion({i})")       # dòng 528-530
        n = len(self.vung)
        self.dia_chi = [0] * n      # region_addresses: địa chỉ đầu theo thứ tự Eytzinger
        self.tra_nguoc = [0] * n    # region_index_lookup: vị trí Eytzinger -> chỉ số vùng đã sắp
        self._xep(0, 0)
        self.co_frame, self.so_frame, self.frame_dong = co_frame, so_frame, frame_dong

    def _xep(self, vao, ra):
        """construct_eytzinger_order: duyệt trung thứ tự cây nhị phân ngầm (con của ra là 2ra+1, 2ra+2)."""
        if ra >= len(self.vung):
            return vao
        vao = self._xep(vao, 2 * ra + 1)
        self.dia_chi[ra] = self.vung[vao].vm_addr
        self.tra_nguoc[ra] = vao
        return self._xep(vao + 1, 2 * ra + 2)

    def find_region(self, vm_addr, vet=None):
        index = 1
        while index <= len(self.dia_chi):                           # dòng 553-560
            so = self.dia_chi[index - 1] <= vm_addr
            if vet is not None:
                vet.append((index, self.dia_chi[index - 1], so))
            index = (index << 1) + int(so)
        so_khong_cuoi = (index & -index).bit_length() - 1           # trailing_zeros
        index >>= so_khong_cuoi + 1                                 # dòng 561
        if vet is not None:
            vet.append(("ket", so_khong_cuoi, index))
        if index == 0:                                              # dòng 562-564
            return None
        chi_so = self.tra_nguoc[index - 1]                          # dòng 568
        return chi_so, self.vung[chi_so]

    def map(self, loai, vm_addr, len_):
        """MemoryMapping::map. loai: 'Load' hoặc 'Store'. Trả ('Ok', tên vùng, offset) hoặc ('Err', mô tả)."""
        tim = self.find_region(vm_addr)
        vung = tim[1] if tim else None
        if vung is not None and (vung.ghi_duoc or loai != "Store"):   # dòng 825-826
            kq = vung.vm_to_host(vm_addr, len_)                       # dòng 828
            if kq is not None:
                return "Ok", vung.ten, kq[0]
        return "Err", self.loi(vung, loai, vm_addr, len_)             # dòng 834

    def loi(self, vung, loai, vm_addr, len_):
        """generate_access_violation_for (dòng 1068-1096)."""
        hieu = vm_addr - hs.MM_STACK_START
        frame = abs(hieu) // self.co_frame * (1 if hieu >= 0 else -1)   # phép chia i64 của Rust cắt về 0
        if not self.frame_dong and -1 <= frame < self.so_frame + 1:     # dòng 1079-1082
            return f"StackAccessViolation({loai}, {vm_addr:#x}, {len_}, {frame})"
        trong_vung = vung is not None and vung.khoang_dia_chi()[0] <= vm_addr < vung.khoang_dia_chi()[1]
        ten = "unallocated" if not trong_vung else {
            hs.MM_BYTECODE_START: "program", hs.MM_STACK_START: "stack", hs.MM_HEAP_START: "heap",
            hs.MM_INPUT_START: "input"}.get(vm_addr & ~(hs.MM_BYTECODE_START - 1), "allocated")
        return f'AccessViolation({loai}, {vm_addr:#x}, {len_}, "{ten}")'


def in_tra(ax, loai, vm_addr, len_, ghi_chu=""):
    vet = []
    ax.find_region(vm_addr, vet)
    cac_buoc = []
    for b in vet:
        if b[0] == "ket":
            cac_buoc.append(f"index >>= {b[1]} + 1 -> {b[2]}")
        else:
            cac_buoc.append(f"index {b[0]}: {b[1]:#x} <= v la {'dung' if b[2] else 'sai'} -> {(b[0] << 1) + int(b[2])}")
    kq = ax.map(loai, vm_addr, len_)
    ket = f"{kq[1]} + {kq[2]:#x}" if kq[0] == "Ok" else kq[1]
    print(f"  {loai:<5} {vm_addr:#013x} len {len_}: " + "; ".join(cac_buoc))
    print(f"        => {kq[0]}: {ket}{('   (' + ghi_chu + ')') if ghi_chu else ''}")
    return kq


if __name__ == "__main__":
    print("# Dich dia chi ao theo sbpf v0.27.0 src/memory_region.rs (anh xa khong can, tim nhi phan Eytzinger)")

    print("\n## 1. Bai toan 2: nam vung co dia chi dau 0, 1, 2, 3, 4 (don vi 4 GiB)")
    nam_vung = [
        Vung("rodata", 0 * GIB4, 64, False),
        Vung("bytecode", 1 * GIB4, 48, False),
        Vung("stack", 2 * GIB4, hs.CO_NGAN_XEP, True),
        Vung("heap", 3 * GIB4, hs.HEAP_MAC_DINH, True),
        Vung("input", 4 * GIB4, 1024, True),
    ]
    print("  (do dai vi du: rodata 64, bytecode 48, stack 262.144, heap 32.768, input 1.024 byte; vung 'bytecode' o day la gia"
          " dinh cua bai toan: chuong trinh V3 that khong co vung o 0x1_0000_0000)")
    ax = AnhXaKhongCan(nam_vung)
    print("  mang Eytzinger region_addresses (don vi 4 GiB): " + str([a // GIB4 for a in ax.dia_chi]))
    print("  region_index_lookup: " + str(ax.tra_nguoc))
    assert [a // GIB4 for a in ax.dia_chi] == [3, 1, 4, 0, 2] and ax.tra_nguoc == [3, 1, 4, 0, 2]
    kq = in_tra(ax, "Load", 0x3_0000_0040, 8)
    assert kq == ("Ok", "heap", 0x40)
    in_tra(ax, "Store", 0x3_0000_0040, 8)
    in_tra(ax, "Load", 0x0000_0010, 8)
    in_tra(ax, "Store", 0x0000_0010, 8, "rodata chi doc")
    in_tra(ax, "Load", 0x4_0000_0000, 1)
    in_tra(ax, "Load", 0x5_0000_0000, 8, "tim thay vung input nhung dia chi vuot do dai")
    in_tra(ax, "Load", 0x3_0000_7FF9, 8, "8 byte vat qua cuoi heap 32 KiB")
    in_tra(ax, "Load", 0x3_0000_7FF8, 8, "8 byte cuoi cung cua heap")

    print("\n## 2. Ngan xep lien tuc (mang chinh tu khi bat virtual_address_space_adjustments)")
    print(f"  r10 luc vao chuong trinh (V0, V3) = {hs.R10_DAU_V0_V3:#x}; frame dau la [{hs.MM_STACK_START:#x}, {hs.R10_DAU_V0_V3:#x})")
    kq = in_tra(ax, "Store", 0x2_0000_0FF8, 8, "r10 - 8 cua frame dau")
    assert kq == ("Ok", "stack", 0xFF8)
    dinh = hs.MM_STACK_START + hs.CO_NGAN_XEP
    kq = in_tra(ax, "Store", dinh - 8, 8, "8 byte cuoi cua ngan xep")
    assert kq == ("Ok", "stack", hs.CO_NGAN_XEP - 8)
    in_tra(ax, "Store", dinh - 7, 8, "vat qua cuoi ngan xep")
    in_tra(ax, "Store", dinh, 8, "ngay sau ngan xep: frame 64")
    in_tra(ax, "Load", hs.MM_STACK_START - 1, 1, "duoi ngan xep 1 byte: phep chia cat ve 0 cho frame 0")
    in_tra(ax, "Store", 0x2_0000_1000, 8, "dau frame 1: ghi duoc vi khong con khoang trong")
    print("  r10 sau k loi goi long nhau o V3 (moi loi goi cong 4.096): "
          + ", ".join(f"k={k}: {hs.R10_DAU_V0_V3 + k * hs.CO_FRAME:#x}" for k in (0, 1, 2, 62)))
    print(f"  loi goi thu 64 lam call_depth = 64 = max_call_depth -> CallDepthExceeded (interpreter.rs:171-174); "
          f"r10 lon nhat dat duoc = {hs.R10_DAU_V0_V3 + 63 * hs.CO_FRAME:#x} = dinh ngan xep")
    assert hs.R10_DAU_V0_V3 + 63 * hs.CO_FRAME == dinh

    print("\n## 3. Ngan xep co khoang trong (truoc SIMD-0460; V0 voi enable_stack_frame_gaps, khoang trong 4.096, shift = 12)")
    co_khoang = AnhXaKhongCan([Vung("stack", hs.MM_STACK_START, hs.CO_NGAN_XEP, True, khoang_trong=hs.CO_FRAME),
                               Vung("heap", hs.MM_HEAP_START, hs.HEAP_MAC_DINH, True)])
    v = co_khoang.vung[0]
    print(f"  vm_gap_shift = {v.shift}; khoang dia chi cua vung = [{v.khoang_dia_chi()[0]:#x}, {v.khoang_dia_chi()[1]:#x}) "
          f"(gap doi {cham(hs.CO_NGAN_XEP)} byte)")
    for dc, ghi_chu in ((0x2_0000_2010, "frame 1"), (0x2_0000_1010, "trong khoang trong"), (0x2_0000_0FF8, "frame 0"),
                        (0x2_0000_0FF9, "8 byte vat tu frame 0 sang khoang trong: offset 0xff9..0x1001 van nam trong bo dem")):
        begin = dc - hs.MM_STACK_START
        kq = co_khoang.map("Store", dc, 8)
        ket = f"offset may chu {kq[2]:#x}" if kq[0] == "Ok" else kq[1]
        print(f"  {dc:#x}: begin = {begin:#x}, bit {v.shift} = {(begin >> v.shift) & 1}, "
              f"(begin & mat_na) >> 1 | (begin & ~mat_na) = {((begin >> v.shift) << (v.shift - 1)) | (begin & 0xFFF):#x} -> {ket}   ({ghi_chu})")
    assert co_khoang.map("Store", 0x2_0000_2010, 8) == ("Ok", "stack", 0x1010)
    assert co_khoang.map("Store", 0x2_0000_1010, 8)[0] == "Err"
    print("  r10 o V0 co khoang trong tang 2 x 4.096 = 8.192 moi loi goi (interpreter.rs:178-187)")

    print("\n## 4. Ban do cua mot chuong trinh V3 that (khong co vung o 0x1_0000_0000)")
    v3 = AnhXaKhongCan([Vung("rodata", 0, 0, False), Vung("stack", hs.MM_STACK_START, hs.CO_NGAN_XEP, True),
                        Vung("heap", hs.MM_HEAP_START, hs.HEAP_MAC_DINH, True),
                        Vung("input", hs.MM_INPUT_START, 16, False)])
    print("  vung: rodata (0, dai 0 nhu tong_n va toi_thieu), stack, heap, input (16 byte, vi du)")
    in_tra(v3, "Load", 0x1_0000_0000, 8, "du doan theo ma: doc bytecode cua chinh minh o V3")
    in_tra(v3, "Load", 0x0, 8, "rodata rong")

    print("\n## 5. Phi heap: calculate_heap_cost (agave:program-runtime/src/vm.rs:36-47), gia 8 CU moi trang 32 KiB")
    for kib in (32, 64, 256):
        co = kib * 1024
        trang = (co + 32 * 1024 - 1) // (32 * 1024)
        print(f"  heap {kib:>3} KiB = {cham(co):>7} byte: ({trang} - 1) x {hs.GIA_HEAP} = {hs.phi_heap(co):>2} CU")
    assert [hs.phi_heap(k * 1024) for k in (32, 64, 256)] == [0, 8, 56]
