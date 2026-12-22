"""Mã hóa, giải mã và chạy tay lệnh SBPF; khóa murmur3 của lời gọi hệ thống; đồng hồ lệnh của JIT.

Mọi quy tắc đọc từ sbpf v0.27.0 (code-solana/sbpf):
  - bố cục 8 byte của một ô lệnh: get_insn_unchecked, src/ebpf.rs:675-684
        byte 0 = opcode; byte 1 = (src << 4) | dst; byte 2-3 = off (i16 LE); byte 4-7 = imm (i32 LE);
  - opcode: bảng OPCODE của hang_so.py, tính lại từ các hằng của src/ebpf.rs;
  - một bước thông dịch: Interpreter::step, src/interpreter.rs:210-634, theo đúng thứ tự
        (1) due_insn_count >= previous_instruction_meter -> ExceededMaxInstructions   (dòng 213-215)
        (2) due_insn_count += 1                                                       (dòng 216)
        (3) pc * 8 >= độ dài chương trình -> ExecutionOverrun                         (dòng 217-219)
        (4) next_pc = pc + 1, giải mã, thực hiện, reg[11] = next_pc                   (dòng 220-632);
  - khóa lời gọi hệ thống: hash_symbol_name, src/ebpf.rs:697-701 (murmur3 32 bit, hạt giống 0);
  - đồng hồ lệnh của JIT: emit_validate_instruction_count, emit_profile_instruction_count,
    emit_undo_profile_instruction_count, src/jit.rs:937-956; khởi tạo ở JitProgram::invoke (dòng 83-84);
    đoạn ném lỗi và đoạn kết ở emit_subroutines (dòng 1422-1462).

Trình thông dịch ở đây chỉ cài các lệnh mà ví dụ của chương dùng (số học 64 bit, nhảy, exit, lddw); không có
bộ nhớ, không có lời gọi. Chạy: python3 ma_hoa.py > ket-qua/ma_hoa.txt"""
import struct

import hang_so as hs

OP = hs.OPCODE
M64 = (1 << 64) - 1

# cú pháp hợp ngữ -> (opcode, dạng toán hạng); dạng: "ri" = dst, imm; "rr" = dst, src; "j" = off;
# "rij" = dst, imm, off; "rrj" = dst, src, off; "" = không toán hạng
LENH = {
    "mov64": {"ri": OP["MOV64_IMM"], "rr": OP["MOV64_REG"]},
    "add64": {"ri": OP["ADD64_IMM"], "rr": OP["ADD64_REG"]},
    "sub64": {"ri": OP["SUB64_IMM"], "rr": OP["SUB64_REG"]},
    "mul64": {"ri": OP["MUL64_IMM"], "rr": OP["MUL64_REG"]},
    "div64": {"ri": OP["DIV64_IMM"], "rr": OP["DIV64_REG"]},
    "lsh64": {"ri": OP["LSH64_IMM"], "rr": OP["LSH64_REG"]},
    "rsh64": {"ri": OP["RSH64_IMM"]},
    "mov32": {"ri": OP["MOV32_IMM"], "rr": OP["MOV32_REG"]},
    "ja": {"j": OP["JA"]},
    "jeq": {"rij": OP["JEQ64_IMM"], "rrj": OP["JEQ64_REG"]},
    "jne": {"rij": OP["JNE64_IMM"], "rrj": OP["JNE64_REG"]},
    "jgt": {"rij": OP["JGT64_IMM"]},
    "exit": {"": OP["EXIT"]},
}
TEN_OPCODE = {}
for _ten, _dang in LENH.items():
    for _d, _opc in _dang.items():
        TEN_OPCODE[_opc] = (_ten, _d)
# các lệnh chỉ dùng khi dịch ngược (doc_elf.py)
TEN_OPCODE.update({
    OP["LD_DW_IMM"]: ("lddw", "ri"), OP["CALL_IMM"]: ("call", "call"), OP["CALL_REG"]: ("callx", "r"),
    OP["LD_B_REG"]: ("ldxb", "ld"), OP["LD_H_REG"]: ("ldxh", "ld"), OP["LD_W_REG"]: ("ldxw", "ld"),
    OP["LD_DW_REG"]: ("ldxdw", "ld"),
    OP["ST_B_REG"]: ("stxb", "stx"), OP["ST_H_REG"]: ("stxh", "stx"), OP["ST_W_REG"]: ("stxw", "stx"),
    OP["ST_DW_REG"]: ("stxdw", "stx"),
    OP["ST_B_IMM"]: ("stb", "st"), OP["ST_H_IMM"]: ("sth", "st"), OP["ST_W_IMM"]: ("stw", "st"),
    OP["ST_DW_IMM"]: ("stdw", "st"),
    OP["OR64_IMM"]: ("or64", "ri"), OP["AND64_IMM"]: ("and64", "ri"), OP["XOR64_IMM"]: ("xor64", "ri"),
    OP["ARSH64_IMM"]: ("arsh64", "ri"), OP["MOD64_IMM"]: ("mod64", "ri"), OP["NEG64"]: ("neg64", "r"),
    OP["ADD32_IMM"]: ("add32", "ri"), OP["ADD32_REG"]: ("add32", "rr"),
    OP["SUB32_IMM"]: ("sub32", "ri"), OP["SUB32_REG"]: ("sub32", "rr"),
    OP["JGE64_IMM"]: ("jge", "rij"), OP["JSET64_IMM"]: ("jset", "rij"), OP["JSGT64_IMM"]: ("jsgt", "rij"),
    OP["JLT64_IMM"]: ("jlt", "rij"),
    OP["JEQ32_IMM"]: ("jeq32", "rij"), OP["JNE32_IMM"]: ("jne32", "rij"), OP["JGT32_IMM"]: ("jgt32", "rij"),
})


def ma_hoa(opc, dst=0, src=0, off=0, imm=0):
    """Một ô lệnh 8 byte. imm nhận cả giá trị có dấu lẫn không dấu 32 bit."""
    if not (0 <= dst <= 15 and 0 <= src <= 15):
        raise ValueError("thanh ghi ngoai 0..15")
    return struct.pack("<BBhI", opc, (src << 4) | dst, off, imm & 0xFFFFFFFF)


def giai_ma(chuong_trinh, pc):
    """get_insn_unchecked: trả dict opc, dst, src, off (i16), imm (i32 mở rộng dấu)."""
    opc, thanh_ghi, off, imm = struct.unpack_from("<BBhi", chuong_trinh, 8 * pc)
    return {"ptr": pc, "opc": opc, "dst": thanh_ghi & 0x0F, "src": (thanh_ghi & 0xF0) >> 4, "off": off, "imm": imm}


def _thanh_ghi(s):
    if not s.startswith("r"):
        raise ValueError(f"cho doi thanh ghi, gap {s!r}")
    return int(s[1:])


def hop_ngu(nguon):
    """Dịch các dòng 'ten toan_hang, ...' thành bytes. Số viết thập phân hoặc 0x...; off của lệnh nhảy tính
    theo số ô lệnh kể từ lệnh kế tiếp (đích = pc + 1 + off)."""
    kq = b""
    for dong in nguon:
        ten, _, phan_con = dong.strip().partition(" ")
        th = [t.strip() for t in phan_con.split(",")] if phan_con.strip() else []
        dang = LENH[ten]
        if not th:
            kq += ma_hoa(dang[""])
        elif ten == "ja":
            kq += ma_hoa(dang["j"], off=int(th[0], 0))
        elif len(th) == 3:
            if th[1].startswith("r"):
                kq += ma_hoa(dang["rrj"], dst=_thanh_ghi(th[0]), src=_thanh_ghi(th[1]), off=int(th[2], 0))
            else:
                kq += ma_hoa(dang["rij"], dst=_thanh_ghi(th[0]), imm=int(th[1], 0), off=int(th[2], 0))
        elif th[1].startswith("r"):
            kq += ma_hoa(dang["rr"], dst=_thanh_ghi(th[0]), src=_thanh_ghi(th[1]))
        else:
            kq += ma_hoa(dang["ri"], dst=_thanh_ghi(th[0]), imm=int(th[1], 0))
    return kq


def dich_nguoc(chuong_trinh, pc):
    """Một dòng hợp ngữ cho lệnh ở pc (cú pháp của sbpf; lệnh ngoài bảng in dạng thô). Trả (chuỗi, số ô)."""
    i = giai_ma(chuong_trinh, pc)
    ten, dang = TEN_OPCODE.get(i["opc"], (None, None))
    d, s, off, imm = f"r{i['dst']}", f"r{i['src']}", i["off"], i["imm"]
    if ten is None:
        return f".byte opc={i['opc']:#04x} dst={i['dst']} src={i['src']} off={off} imm={imm}", 1
    if ten == "lddw":
        cao = struct.unpack_from("<i", chuong_trinh, 8 * (pc + 1) + 4)[0]
        return f"lddw {d}, {((imm & 0xFFFFFFFF) | ((cao & 0xFFFFFFFF) << 32)):#x}", 2
    mau = {"": ten, "ri": f"{ten} {d}, {imm}", "rr": f"{ten} {d}, {s}", "r": f"{ten} {d}",
           "j": f"{ten} {off:+d}", "rij": f"{ten} {d}, {imm}, {off:+d}", "rrj": f"{ten} {d}, {s}, {off:+d}",
           "ld": f"{ten} {d}, [{s}{off:+d}]", "stx": f"{ten} [{d}{off:+d}], {s}", "st": f"{ten} [{d}{off:+d}], {imm}",
           "call": f"call src={i['src']} imm={imm & 0xFFFFFFFF:#010x}"}
    return mau[dang], 1


# ---------------------------------------------------------------------------------------------
# Trình thông dịch tối giản theo Interpreter::step
# ---------------------------------------------------------------------------------------------
class LoiMayAo(Exception):
    pass


def buoc(chuong_trinh, reg, dem):
    """Một bước. reg: list 12 phần tử (r0..r10, pc). dem: dict due (số lệnh đã tính), ngan_sach.
    Trả False khi chương trình kết thúc (exit ở độ sâu 0). Ném LoiMayAo khi lỗi."""
    if dem["due"] >= dem["ngan_sach"]:                      # interpreter.rs:213
        raise LoiMayAo("ExceededMaxInstructions")
    dem["due"] += hs.CU_MOI_LENH                            # interpreter.rs:216
    pc = reg[11]
    if pc * hs.INSN_SIZE >= len(chuong_trinh):              # interpreter.rs:217
        raise LoiMayAo("ExecutionOverrun")
    next_pc = pc + 1                                        # interpreter.rs:220
    i = giai_ma(chuong_trinh, pc)
    opc, dst, src, off = i["opc"], i["dst"], i["src"], i["off"]
    imm64 = i["imm"] & M64                                  # `insn.imm as u64`: mở rộng dấu
    if opc == OP["LD_DW_IMM"]:
        cao = struct.unpack_from("<i", chuong_trinh, 8 * (pc + 1) + 4)[0]
        reg[dst] = (i["imm"] & 0xFFFFFFFF) | ((cao & 0xFFFFFFFF) << 32)
        next_pc += 1                                        # interpreter.rs:232-233
    elif opc == OP["MOV64_IMM"]:
        reg[dst] = imm64
    elif opc == OP["MOV64_REG"]:
        reg[dst] = reg[src]
    elif opc == OP["ADD64_IMM"]:
        reg[dst] = (reg[dst] + imm64) & M64                 # wrapping_add
    elif opc == OP["ADD64_REG"]:
        reg[dst] = (reg[dst] + reg[src]) & M64
    elif opc == OP["SUB64_IMM"]:
        reg[dst] = (reg[dst] - imm64) & M64                 # V0, V1, V3; V2 đổi chỗ toán hạng
    elif opc == OP["SUB64_REG"]:
        reg[dst] = (reg[dst] - reg[src]) & M64
    elif opc == OP["MUL64_IMM"]:
        reg[dst] = (reg[dst] * imm64) & M64
    elif opc == OP["LSH64_IMM"]:
        reg[dst] = (reg[dst] << (i["imm"] & 63)) & M64      # wrapping_shl: số bit dịch lấy modulo 64
    elif opc == OP["RSH64_IMM"]:
        reg[dst] = reg[dst] >> (i["imm"] & 63)
    elif opc == OP["JA"]:
        next_pc += off
    elif opc == OP["JEQ64_IMM"]:
        if reg[dst] == imm64:
            next_pc += off
    elif opc == OP["JNE64_IMM"]:
        if reg[dst] != imm64:
            next_pc += off
    elif opc == OP["EXIT"]:
        return False                                        # call_depth = 0: program_result = Ok(r0)
    else:
        raise LoiMayAo(f"UnsupportedInstruction (trinh thong dich toi gian khong cai opcode {opc:#04x})")
    reg[11] = next_pc
    return True


def chay(chuong_trinh, ngan_sach, in_bang=False, toi_da_dong=40):
    """Chạy tới khi exit hoặc lỗi. Trả (kết quả, r0, số CU, pc lúc dừng, số bước đã thực hiện)."""
    reg = [0] * 12
    dem = {"due": 0, "ngan_sach": ngan_sach}
    so_buoc = 0
    if in_bang:
        print(f"  {'buoc':>4} {'pc':>3}  {'lenh':<18} {'r0':>4} {'r1':>4} {'CU da dung':>10}")
    while True:
        pc = reg[11]
        try:
            tiep = buoc(chuong_trinh, reg, dem)
        except LoiMayAo as e:
            if in_bang:
                print(f"  {so_buoc + 1:>4} {pc:>3}  -> {e} (due_insn_count = {dem['due']}, ngan sach = {ngan_sach})")
            return str(e), reg[0], dem["due"], pc, so_buoc
        so_buoc += 1
        if in_bang and so_buoc <= toi_da_dong:
            print(f"  {so_buoc:>4} {pc:>3}  {dich_nguoc(chuong_trinh, pc)[0]:<18} {reg[0]:>4} {reg[1]:>4} {dem['due']:>10}")
        if not tiep:
            return "Ok", reg[0], dem["due"], pc, so_buoc


# ---------------------------------------------------------------------------------------------
# murmur3 32 bit (hạt giống 0), như hash32::Murmur3Hasher mà hash_symbol_name dùng
# ---------------------------------------------------------------------------------------------
def murmur3_32(du_lieu, hat_giong=0):
    c1, c2, m32 = 0xCC9E2D51, 0x1B873593, 0xFFFFFFFF

    def xoay(x, r):
        return ((x << r) | (x >> (32 - r))) & m32

    h = hat_giong
    so_khoi = len(du_lieu) // 4
    for k in struct.unpack_from(f"<{so_khoi}I", du_lieu):
        k = xoay((k * c1) & m32, 15) * c2 & m32
        h = (xoay(h ^ k, 13) * 5 + 0xE6546B64) & m32
    duoi = du_lieu[4 * so_khoi:]
    if duoi:
        k = int.from_bytes(duoi, "little")
        h ^= xoay((k * c1) & m32, 15) * c2 & m32
    h ^= len(du_lieu)
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & m32
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & m32
    return h ^ (h >> 16)


# ---------------------------------------------------------------------------------------------
# Đồng hồ lệnh của JIT
# ---------------------------------------------------------------------------------------------
NHAY_CO_DIEU_KIEN = {OP["JEQ64_IMM"], OP["JNE64_IMM"], OP["JGT64_IMM"], OP["JEQ64_REG"], OP["JNE64_REG"]}


def dong_ho_jit(chuong_trinh, ngan_sach, in_bang=False, toi_da_luot=1000):
    """Mô phỏng thanh ghi đồng hồ M (R10 của x86-64) khi mã JIT chạy chương trình.

    Quy tắc (src/jit.rs):
      khởi tạo  M = previous_instruction_meter + pc_vào                      (invoke, dòng 83-84)
      kiểm      nếu M <= pc thì ném ExceededMaxInstructions                  (dòng 937-946; cmp + JBE)
      tính      M += đích - (pc + 1)                                         (dòng 949-951)
      hoàn      M += (pc + 1) - đích     khi nhánh có điều kiện không nhảy   (dòng 954-956)
      ja:       kiểm, tính(đích)                                             (dòng 718-722)
      jcc:      kiểm, tính(đích), so sánh, nhảy; nếu không nhảy thì hoàn     (dòng 1246-1263)
      exit:     kiểm, tính(0); số lệnh = ngân sách - (M + 1 - 1 - 0)         (dòng 783-799, 1457-1462, 1422-1428)
      khi ném ExceededMaxInstructions: pc báo về = M, số lệnh = ngân sách    (dòng 1444-1454, 1422-1428)
    Giả định của mô phỏng: chương trình ngắn hơn instruction_meter_checkpoint_distance (10.000 trên Agave) nên
    không có điểm kiểm giữa đoạn thẳng; không có lddw, lệnh nạp/ghi bộ nhớ, call hay syscall (mỗi loại có điểm
    kiểm riêng); lệnh giữa hai điểm kiểm được thực hiện bằng trình thông dịch ở trên mà không kiểm ngân sách,
    giống mã máy chạy thẳng. Trả (kết quả, r0, số CU báo về, pc báo về, danh sách pc đã chạy thật)."""
    reg = [0] * 12
    m = ngan_sach + reg[11]
    da_chay = []
    if in_bang:
        print(f"  khoi tao M = {ngan_sach} + {reg[11]} = {m}")
    for _ in range(toi_da_luot):
        pc = reg[11]
        i = giai_ma(chuong_trinh, pc)
        opc = i["opc"]
        la_nhanh = opc == OP["JA"] or opc in NHAY_CO_DIEU_KIEN or opc == OP["EXIT"]
        if la_nhanh:
            if m <= pc:
                if in_bang:
                    print(f"  pc {pc} {dich_nguoc(chuong_trinh, pc)[0]:<16} kiem M > pc: {m} > {pc} sai -> "
                          f"ExceededMaxInstructions; pc bao ve = M = {m}; so lenh bao ve = {ngan_sach}")
                return "ExceededMaxInstructions", reg[0], ngan_sach, m, da_chay
            if opc == OP["EXIT"]:
                m_truoc = m
                m += 0 - (pc + 1)
                so_lenh = ngan_sach - m
                da_chay.append(pc)
                if in_bang:
                    print(f"  pc {pc} exit             kiem M > pc: {m_truoc} > {pc} dung; M += 0 - {pc + 1} -> {m}; "
                          f"so lenh = {ngan_sach} - {m} = {so_lenh}")
                return "Ok", reg[0], so_lenh, pc, da_chay
            dich = pc + 1 + i["off"]
            m_truoc = m
            m += dich - (pc + 1)
        dem = {"due": 0, "ngan_sach": 1 << 62}
        buoc(chuong_trinh, reg, dem)
        da_chay.append(pc)
        if la_nhanh:
            nhay = reg[11] == dich and i["off"] != 0 or opc == OP["JA"]
            ghi = f"M += {dich} - {pc + 1} -> {m}"
            if not nhay:
                m += (pc + 1) - dich
                ghi += f"; khong nhay, hoan {pc + 1} - {dich} -> {m}"
            if in_bang:
                print(f"  pc {pc} {dich_nguoc(chuong_trinh, pc)[0]:<16} kiem M > pc: {m_truoc} > {pc} dung; {ghi}")
    raise SystemExit("mo phong JIT vuot so luot toi da")


def in_byte(b):
    return " ".join(f"{x:02x}" for x in b)


TONG_N = ["mov64 r0, 0", "mov64 r1, 4", "add64 r0, r1", "add64 r1, -1", "jne r1, 0, -3", "exit"]

if __name__ == "__main__":
    print("# Ma hoa lenh SBPF (sbpf v0.27.0); opcode lay tu hang_so.OPCODE, da doi chieu voi src/ebpf.rs")
    print("bo cuc o lenh: byte 0 opcode | byte 1 (src << 4) | dst | byte 2-3 off (i16 LE) | byte 4-7 imm (i32 LE)")

    print("\n## 1. Chuong trinh tong_n voi n = 4")
    ct = hop_ngu(TONG_N)
    for pc, dong in enumerate(TONG_N):
        i = giai_ma(ct, pc)
        print(f"  pc {pc}  {dong:<16} {in_byte(ct[8 * pc:8 * pc + 8])}   opc={i['opc']:#04x} dst={i['dst']} src={i['src']} "
              f"off={i['off']} imm={i['imm']}")
    print(f"tong cong {len(ct)} byte: {ct.hex()}")
    mong_doi = ("b700000000000000" "b701000004000000" "0f10000000000000" "07010000ffffffff" "5501fdff00000000"
                "9500000000000000")
    assert ct.hex() == mong_doi, "lech voi ma hoa so bo cua dan y"
    print("trung voi 48 byte ghi trong dan y chuong")
    for pc in range(len(TONG_N)):
        assert dich_nguoc(ct, pc)[0].replace("+", "") == TONG_N[pc].replace("+", ""), (pc, dich_nguoc(ct, pc))

    print("\n## 2. Giai ma b7 12 56 34 de bc 9a 78 (vi du trong chu thich cua src/ebpf.rs, ham get_insn)")
    i = giai_ma(bytes.fromhex("b7125634debc9a78"), 0)
    print(f"  opc = {i['opc']:#04x} (MOV64_IMM, lop {i['opc'] & 7}), dst = {i['dst']}, src = {i['src']}, "
          f"off = {i['off'] & 0xFFFF:#06x}, imm = {i['imm'] & 0xFFFFFFFF:#010x}")
    assert (i["opc"], i["dst"], i["src"], i["off"], i["imm"]) == (0xB7, 2, 1, 0x3456, 0x789ABCDE)

    print("\n## 3. Chay tay tong_n theo Interpreter::step")
    print("ngan sach 15 CU:")
    kq = chay(ct, 15, in_bang=True)
    print(f"  ket qua: {kq[0]}, r0 = {kq[1]}, CU da dung = {kq[2]}, pc luc dung = {kq[3]}, so buoc = {kq[4]}")
    assert kq[:3] == ("Ok", 10, 15)
    print("ngan sach 14 CU:")
    kq = chay(ct, 14, in_bang=True)
    print(f"  ket qua: {kq[0]}, r0 = {kq[1]}, CU da dung = {kq[2]}, pc luc dung = {kq[3]}, so lenh da thuc hien = {kq[4]}")
    assert kq[0] == "ExceededMaxInstructions" and kq[2] == 14 and kq[3] == 5
    print("so lenh theo n (3n + 3) va r0 = n(n+1)/2:")
    for n in (1, 2, 4, 10, 100):
        ct_n = hop_ngu([TONG_N[0], f"mov64 r1, {n}"] + TONG_N[2:])
        kq = chay(ct_n, 10**9)
        assert kq[1] == n * (n + 1) // 2 and kq[2] == 3 * n + 3
        print(f"  n = {n:>3}: r0 = {kq[1]:>5}, CU = {kq[2]:>4}")

    print("\n## 4. Khoa murmur3 32 bit cua loi goi he thong (hash_symbol_name)")
    for ten in ("abort", "sol_log_", "entrypoint", "sol_memcpy_", "sol_invoke_signed_rust", "sol_alloc_free_"):
        h = murmur3_32(ten.encode())
        print(f"  {ten:<24} {h:#010x}   call V3: {in_byte(ma_hoa(OP['CALL_IMM'], src=0, imm=h))}")
    assert murmur3_32(b"entrypoint") == hs.KHOA_ENTRYPOINT, "lech voi ENTRYPOINT_KEY cua Agave"
    assert murmur3_32(b"abort") == 0xB6FC1A11 and murmur3_32(b"sol_log_") == 0x207559BD
    print(f"  entrypoint trung ENTRYPOINT_KEY ({hs.nguon('KHOA_ENTRYPOINT')}); abort trung vi du 85 00 00 00 11 1a fc b6 cua SIMD-0178")
    khoa = {}
    for ten, _dk, _d in hs.syscall_dang_ky()[0]:
        khoa.setdefault(murmur3_32(ten.encode()), []).append(ten)
    print(f"  {sum(len(v) for v in khoa.values())} ten syscall trong create_program_runtime_environment cho {len(khoa)} khoa khac nhau")

    print("\n## 5. Bai tap 1: mov64 r0, 7 / lsh64 r0, 3 / exit")
    bt = ["mov64 r0, 7", "lsh64 r0, 3", "exit"]
    ct1 = hop_ngu(bt)
    for pc, dong in enumerate(bt):
        print(f"  pc {pc}  {dong:<14} {in_byte(ct1[8 * pc:8 * pc + 8])}")
    kq = chay(ct1, 100)
    print(f"  ket qua: {kq[0]}, r0 = {kq[1]}, CU = {kq[2]}")
    assert kq[1] == 56 and kq[2] == 3
    ct1b = hop_ngu(["mov64 r0, 7", "lsh64 r0, 64", "exit"])
    print(f"  doi 3 thanh 64: {in_byte(ct1b[8:16])}; check_imm_shift (src/verifier.rs:195-203) tra "
          f"ShiftWithOverflow(64, 64, 1) vi imm >= 64")

    print("\n## 6. Bien the tong_n co jne r1, 0, +5 (kiem tra tinh)")
    bien_the = hop_ngu(TONG_N[:4] + ["jne r1, 0, 5", "exit"])
    dich = 4 + 1 + 5
    print(f"  {in_byte(bien_the[32:40])}; dich = 4 + 1 + 5 = {dich}, chuong trinh co {len(bien_the) // 8} lenh (pc 0..5) -> "
          f"check_jmp_offset (src/verifier.rs:150-172) tra JumpOutOfCode({dich}, 4)")

    print("\n## 7. Dong ho lenh cua JIT (mo phong; gia dinh neu trong docstring cua dong_ho_jit)")
    print("bai toan 1: mov64 r0, 0 / add64 r0, 1 / add64 r0, 1 / ja -3 (ja o pc 3 nhay ve pc 1), ngan sach 10")
    vong = hop_ngu(["mov64 r0, 0", "add64 r0, 1", "add64 r0, 1", "ja -3"])
    print(f"  ma: {in_byte(vong)}")
    kq = dong_ho_jit(vong, 10, in_bang=True)
    tt = chay(vong, 10)
    print(f"  JIT: {kq[0]}, pc bao ve {kq[3]}, so lenh bao ve {kq[2]}, so lenh ma may da chay that {len(kq[4])} "
          f"(r0 = {kq[1]})")
    print(f"  thong dich: {tt[0]} o lenh thu {tt[4] + 1}, pc {tt[3]}, CU {tt[2]}, r0 = {tt[1]}")
    print(f"  lenh JIT chay vuot ngan sach truoc khi phat hien: {len(kq[4]) - tt[4]} (pc {kq[4][tt[4]:]})")
    assert kq[3] == tt[3] and kq[2] == tt[2] == 10
    for ns in (15, 14, 13, 12):
        print(f"tong_n, ngan sach {ns}:")
        kq = dong_ho_jit(ct, ns, in_bang=True)
        tt = chay(ct, ns)
        print(f"  JIT: {kq[0]}, pc bao ve {kq[3]}, so lenh bao ve {kq[2]}, lenh da chay that {len(kq[4])}; "
              f"thong dich: {tt[0]}, pc {tt[3]}, CU {tt[2]}, lenh da thuc hien {tt[4]}")
        assert (kq[0], kq[2], kq[3]) == (tt[0], tt[2], tt[3])
    print("ca hai che do bao cung ket qua, cung so CU va cung pc; khac nhau o so lenh da chay that truoc khi dung.")
