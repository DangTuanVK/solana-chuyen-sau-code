"""Đọc header ELF của chương trình mẫu toi-thieu bằng struct và đối chiếu từng phép kiểm của bộ phân tích chặt.

Các phép kiểm chép theo đúng thứ tự của Executable::load và load_with_strict_parser
(sbpf v0.27.0, src/elf.rs:478-492 và 495-630); đặc tả tương ứng là SIMD-0189.

Tệp .so tìm ở thư mục biên dịch chung của các chương trình mẫu:
  $SOLANA_TOOLS/target-sbf/sbpfv3-solana-solana/release/toi_thieu.so   (code/svm-thu/chay.sh tạo ra)
Có thể chỉ tệp khác bằng tham số dòng lệnh. Nếu không có tệp nào, đọc ELF mẫu simple_transfer_program.so của Agave
và ghi rõ điều đó ở đầu kết quả.

Chạy: python3 doc_elf.py > ket-qua/toi_thieu_elf.txt"""
import os
import struct
import sys

import hang_so as hs
from hang_so import cham
from ma_hoa import dich_nguoc, in_byte

EHDR = struct.Struct("<4sBBBBB7sHHIQQQIHHHHHH")     # Elf64Ehdr, 64 byte
PHDR = struct.Struct("<IIQQQQQQ")                   # Elf64Phdr, 56 byte
SHDR = struct.Struct("<IIQQQQIIQQ")                 # Elf64Shdr, 64 byte
PT_LOAD, PF_X, PF_W, PF_R = 1, 1, 2, 4
EM_BPF = 247
TEN_CO = {PF_R: "PF_R", PF_X: "PF_X", PF_W: "PF_W"}


def tim_tep():
    if len(sys.argv) > 1:
        return sys.argv[1], "tham so dong lenh"
    goc_tools = os.environ.get("SOLANA_TOOLS") or os.path.join(hs.GOC, "..", "solana-tools")
    tep = os.path.join(goc_tools, "target-sbf", "sbpfv3-solana-solana", "release", "toi_thieu.so")
    if os.path.exists(tep):
        return tep, "$SOLANA_TOOLS/target-sbf/sbpfv3-solana-solana/release/toi_thieu.so (ma nguon: code/chuong-trinh/toi-thieu)"
    du_phong = os.path.join(hs.AGAVE, "svm", "tests", "example-programs", "simple-transfer", "simple_transfer_program.so")
    return du_phong, "KHONG tim thay toi_thieu.so; doc ELF mau agave:svm/tests/example-programs/simple-transfer/simple_transfer_program.so"


def co(p_flags):
    return "|".join(t for bit, t in TEN_CO.items() if p_flags & bit) or "0"


def kiem(mo_ta, dung, ket_qua):
    ket_qua.append(dung)
    print(f"  [{'dat' if dung else 'SAI'}] {mo_ta}")


if __name__ == "__main__":
    tep, nguon_tep = tim_tep()
    elf = open(tep, "rb").read()
    print(f"# ELF: {nguon_tep}")
    print(f"kich thuoc tep: {cham(len(elf))} byte")

    (mag, ei_class, ei_data, ei_version, ei_osabi, ei_abiversion, ei_pad, e_type, e_machine, e_version, e_entry,
     e_phoff, e_shoff, e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx) = EHDR.unpack_from(elf, 0)
    print("\n## Header tep (Elf64Ehdr, 64 byte)")
    print(f"  e_ident: mag = {mag!r}, class = {ei_class}, data = {ei_data}, version = {ei_version}, osabi = {ei_osabi}, "
          f"abiversion = {ei_abiversion}, pad = {ei_pad.hex()}")
    print(f"  e_type = {e_type}, e_machine = {e_machine} ({e_machine:#06x}), e_version = {e_version}")
    print(f"  e_entry = {e_entry:#x}, e_phoff = {e_phoff}, e_shoff = {e_shoff}, e_flags = {e_flags}")
    print(f"  e_ehsize = {e_ehsize}, e_phentsize = {e_phentsize}, e_phnum = {e_phnum}, e_shentsize = {e_shentsize}, "
          f"e_shnum = {e_shnum}, e_shstrndx = {e_shstrndx}")
    print(f"  16 byte dau: {in_byte(elf[:16])}")
    print(f"  byte 48-51 (e_flags): {in_byte(elf[48:52])}")

    print("\n## Program header (Elf64Phdr, 56 byte moi muc)")
    phdr = []
    for k in range(e_phnum):
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = PHDR.unpack_from(elf, e_phoff + k * e_phentsize)
        phdr.append(dict(p_type=p_type, p_flags=p_flags, p_offset=p_offset, p_vaddr=p_vaddr, p_paddr=p_paddr,
                         p_filesz=p_filesz, p_memsz=p_memsz, p_align=p_align))
        print(f"  [{k}] p_type = {p_type}{' (PT_LOAD)' if p_type == PT_LOAD else ''}, p_flags = {p_flags} ({co(p_flags)}), "
              f"p_offset = {p_offset}, p_vaddr = {p_vaddr:#x}, p_paddr = {p_paddr:#x}, p_filesz = {p_filesz}, "
              f"p_memsz = {p_memsz}, p_align = {p_align}")

    print("\n## Section header (bo phan tich chat khong doc; chi de doi chieu)")
    shdr = [SHDR.unpack_from(elf, e_shoff + k * e_shentsize) for k in range(e_shnum)] if e_shoff else []
    if shdr:
        bang_ten = shdr[e_shstrndx]
        chuoi = elf[bang_ten[4]:bang_ten[4] + bang_ten[5]]
        for k, (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, *_khac) in enumerate(shdr):
            ten = chuoi[sh_name:chuoi.index(b"\0", sh_name)].decode()
            print(f"  [{k}] {ten or '(rong)':<12} sh_type = {sh_type}, sh_flags = {sh_flags:#x}, sh_addr = {sh_addr:#x}, "
                  f"sh_offset = {sh_offset}, sh_size = {sh_size}")
    cuoi_phdr = 64 + 56 * e_phnum
    print(f"  bo cuc tep: header 0-63; bang program header 64-{cuoi_phdr - 1}; "
          + "; ".join(f"doan {k} {p['p_offset']}-{p['p_offset'] + p['p_filesz'] - 1}" if p["p_filesz"] else
                      f"doan {k} rong tai {p['p_offset']}" for k, p in enumerate(phdr))
          + (f"; bang section header {e_shoff}-{e_shoff + e_shentsize * e_shnum - 1}" if shdr else ""))

    print("\n## Doi chieu voi Executable::load (src/elf.rs:478-492)")
    kq = []
    phien_ban = e_flags if e_flags <= 4 else "Reserved"
    print(f"  get_sbpf_version: e_flags = {e_flags} -> V{phien_ban}" if e_flags <= 4 else "  get_sbpf_version: Reserved")
    kiem("phien ban thuoc enabled_sbpf_versions: thuc thi V0..=V3; trien khai V3..=V3 (sai -> UnsupportedSBPFVersion)",
         e_flags == 3, kq)
    print(f"  enable_stricter_elf_headers() = {e_flags in (3, 4)} -> "
          f"{'load_with_strict_parser' if e_flags in (3, 4) else 'load_with_lenient_parser'}")

    print("\n## Doi chieu voi load_with_strict_parser (src/elf.rs:495-630), theo thu tu trong ma")
    print(" Header tep (dong 509-532; sai -> InvalidFileHeader):")
    kiem("tep du 64 byte (parse_file_header; thieu -> OutOfBounds)", len(elf) >= 64, kq)
    kiem("ei_mag = 7f 45 4c 46", mag == b"\x7fELF", kq)
    kiem("ei_class = ELFCLASS64 (2)", ei_class == 2, kq)
    kiem("ei_data = ELFDATA2LSB (1)", ei_data == 1, kq)
    kiem("ei_version = EV_CURRENT (1)", ei_version == 1, kq)
    kiem("ei_osabi = ELFOSABI_NONE (0)", ei_osabi == 0, kq)
    kiem("ei_abiversion = 0", ei_abiversion == 0, kq)
    kiem("ei_pad = 7 byte 0", ei_pad == bytes(7), kq)
    kiem("e_machine = EM_BPF (247)", e_machine == EM_BPF, kq)
    kiem("e_version = EV_CURRENT (1)", e_version == 1, kq)
    kiem("e_phoff = 64", e_phoff == 64, kq)
    kiem("e_ehsize = 64", e_ehsize == 64, kq)
    kiem("e_phentsize = 56", e_phentsize == 56, kq)
    kiem("e_phnum != 0", e_phnum != 0, kq)
    kiem(f"bang program header ket thuc trong tep: 64 + 56 x {e_phnum} = {cuoi_phdr} <= {len(elf)}", cuoi_phdr <= len(elf), kq)
    print("  (khong kiem: e_type, e_shoff, e_shentsize, e_shnum, e_shstrndx; e_entry kiem o duoi; e_flags da doc o load)")

    mong_doi = [(PF_R, hs.MM_RODATA_START, "rodata"), (PF_X, hs.MM_BYTECODE_START, "bytecode")]
    bo_rodata = phdr[0]["p_flags"] != PF_R
    print(f" Program header (dong 534-570; sai -> InvalidProgramHeader); header dau {'khong ' if bo_rodata else ''}la PF_R"
          f"{' -> chi doi mot header bytecode' if bo_rodata else ' -> doi hai header'}:")
    if bo_rodata:
        mong_doi = mong_doi[1:]
    else:
        kiem("co rodata thi e_phnum >= 2 (dong 547-549; sai -> InvalidFileHeader)", e_phnum >= 2, kq)
    offset_mong_doi = cuoi_phdr
    for p, (co_md, vaddr_md, ten) in zip(phdr, mong_doi):
        print(f"  doan {ten}:")
        kiem("  p_type = PT_LOAD", p["p_type"] == PT_LOAD, kq)
        kiem(f"  p_flags = {co(co_md)}", p["p_flags"] == co_md, kq)
        kiem(f"  p_offset = {offset_mong_doi} (noi tiep phan truoc)", p["p_offset"] == offset_mong_doi, kq)
        kiem(f"  p_offset < kich thuoc tep ({p['p_offset']} < {len(elf)})", p["p_offset"] < len(elf), kq)
        kiem("  p_offset chia het cho 8", p["p_offset"] % 8 == 0, kq)
        kiem(f"  p_vaddr = {vaddr_md:#x}", p["p_vaddr"] == vaddr_md, kq)
        kiem(f"  p_paddr = {vaddr_md:#x}", p["p_paddr"] == vaddr_md, kq)
        kiem("  p_filesz = p_memsz", p["p_filesz"] == p["p_memsz"], kq)
        kiem(f"  p_filesz <= kich thuoc tep - p_offset ({p['p_filesz']} <= {len(elf) - p['p_offset']})",
             p["p_filesz"] <= len(elf) - p["p_offset"], kq)
        kiem("  p_filesz chia het cho 8", p["p_filesz"] % 8 == 0, kq)
        kiem("  p_memsz < 1 << 32", p["p_memsz"] < hs.MM_REGION_SIZE, kq)
        offset_mong_doi += p["p_filesz"]
    ma = phdr[0] if bo_rodata else phdr[1]
    ro = None if bo_rodata else phdr[0]
    print(" Diem vao (dong 587-600; sai -> InvalidFileHeader):")
    kiem(f"e_entry + 7 nam trong [p_vaddr, p_vaddr + p_memsz) cua doan bytecode "
         f"({e_entry + 7:#x} trong [{ma['p_vaddr']:#x}, {ma['p_vaddr'] + ma['p_memsz']:#x}))",
         ma["p_vaddr"] <= e_entry + 7 < ma["p_vaddr"] + ma["p_memsz"], kq)
    kiem("e_entry chia het cho 8", e_entry % 8 == 0, kq)
    entry_pc = (e_entry - ma["p_vaddr"]) // 8
    print(f"  entry_pc = (e_entry - p_vaddr) / 8 = {entry_pc}")
    print(f"  ro_section = Borrowed(0, {ro['p_offset'] if ro else cuoi_phdr}..{(ro['p_offset'] + ro['p_filesz']) if ro else cuoi_phdr}) "
          f"-> vung chi doc o dia chi 0 dai {ro['p_filesz'] if ro else 0} byte (dong 572-583)")
    print(f"  text_section_vaddr = {ma['p_vaddr']:#x}, text_section_range = {ma['p_offset']}..{ma['p_offset'] + ma['p_filesz']} "
          f"(dong 584-585); doan nay KHONG duoc dua vao ban do bo nho cua chuong trinh")
    if ro:
        print(f"  noi dung doan rodata: {in_byte(elf[ro['p_offset']:ro['p_offset'] + min(ro['p_filesz'], 32)])}")
    print(f" tong so phep kiem: {len(kq)}; dat: {sum(kq)}; sai: {len(kq) - sum(kq)}")

    print(f"\n## Ma lenh cua doan bytecode ({ma['p_filesz']} byte = {ma['p_filesz'] // 8} o lenh)")
    doan = elf[ma["p_offset"]:ma["p_offset"] + ma["p_filesz"]]
    pc = 0
    so_lenh = 0
    while pc * 8 < len(doan):
        dong, so_o = dich_nguoc(doan, pc)
        danh_dau = "  <- diem vao" if pc == entry_pc else ""
        print(f"  pc {pc:>3}  {in_byte(doan[8 * pc:8 * pc + 8 * so_o])}   {dong}{danh_dau}")
        pc += so_o
        so_lenh += 1
    print(f"  {so_lenh} lenh")
