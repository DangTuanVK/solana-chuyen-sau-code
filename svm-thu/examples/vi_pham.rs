//! Chương 6: các lỗi lúc chạy của máy ảo SBPF, mỗi trường hợp một chương trình hợp ngữ vài
//! lệnh chạy thẳng trên `solana-sbpf` 0.27.0 ở cả hai chế độ. Chương trình được gói vào một
//! ELF v3 dựng tay (rodata 16 byte ở địa chỉ 0, mã ở 1 << 32) và nạp bằng bộ phân tích chặt,
//! bản đồ bộ nhớ gồm rodata, ngăn xếp 64 x 4.096 byte, heap 32 KiB và một vùng đầu vào 64 byte.
//! Dùng: cargo run --example vi_pham
use {
    solana_sbpf::{program::SBPFVersion, verifier::RequisiteVerifier},
    svm_thu::may_ao::{
        CheDo, ChuongTrinh, KetQuaChay, cau_hinh_agave, cau_hinh_phien_ban, chay, hop_dich,
        hop_dich_thanh_elf, nap_elf,
    },
};

/// 16 byte rodata: hai số 64 bit dễ nhận.
const RODATA: [u8; 16] = [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x22, 0x22, 0x22, 0x22, 0x22, 0x22, 0x22, 0x22];
const VAO: [u8; 64] = [0x33; 64];

fn nap_v3(nguon: &str) -> ChuongTrinh {
    let elf = hop_dich_thanh_elf(nguon, &RODATA, cau_hinh_agave()).unwrap_or_else(|l| panic!("{l}\n{nguon}"));
    nap_elf(&elf, cau_hinh_agave()).unwrap()
}

fn in_kq(che_do: CheDo, kq: &KetQuaChay) {
    let them = match &kq.ket_qua {
        Ok(r0) => format!(" r0={r0:#x}"),
        Err((_, thong_bao)) => format!(" \"{thong_bao}\""),
    };
    println!("    {}: {}{them} cu={} pc_dung={} do_sau={}", che_do.ten(), kq.mo_ta(), kq.cu, kq.pc, kq.do_sau);
}

fn chay_ct(ten: &str, nguon: &str, ct: &ChuongTrinh, ngan_sach: u64) -> KetQuaChay {
    println!("  {ten}: {}", nguon.trim().lines().map(str::trim).collect::<Vec<_>>().join(" / "));
    if let Err(loi) = ct.verify::<RequisiteVerifier>() {
        println!("    kiem tra tinh: Err({loi:?})");
    }
    let td = chay(ct, CheDo::ThongDich, ngan_sach, &VAO);
    in_kq(CheDo::ThongDich, &td);
    let jit = chay(ct, CheDo::Jit, ngan_sach, &VAO);
    in_kq(CheDo::Jit, &jit);
    assert_eq!(td.mo_ta(), jit.mo_ta(), "hai chế độ phải cho cùng kết quả");
    assert_eq!(td.cu, jit.cu, "hai chế độ phải tính cùng số CU");
    td
}

fn th(ten: &str, nguon: &str) -> KetQuaChay {
    chay_ct(ten, nguon, &nap_v3(nguon), 1000)
}

fn doc(dia_chi: u64) -> String {
    format!("lddw r1, {dia_chi:#x}\nldxdw r0, [r1+0]\nexit")
}

fn ghi(dia_chi: u64) -> String {
    format!("lddw r1, {dia_chi:#x}\nstxdw [r1+0], r1\nmov64 r0, 0\nexit")
}

fn main() {
    println!("== ban do bo nho: rodata 0x0 (16 byte, chi doc), ngan xep 0x2_0000_0000 (262144 byte), heap 0x3_0000_0000 (32768 byte), dau vao 0x4_0000_0000 (64 byte)");

    println!("== doc, ghi ngoai cac vung");
    th("doc_0x5_0000_0000", &doc(0x5_0000_0000));
    th("doc_rodata_0x0", &doc(0x0));
    th("doc_rodata_0x8", &doc(0x8));
    th("doc_qua_cuoi_rodata_0x10", &doc(0x10));
    th("doc_vat_qua_cuoi_rodata_0xc", &doc(0xc));
    th("ghi_rodata_0x0", &ghi(0x0));
    th("ghi_hang_vao_rodata", "mov64 r1, 0\nstdw [r1+0], 1\nmov64 r0, 0\nexit");
    th("doc_dau_vao", &doc(0x4_0000_0000));
    th("ghi_dau_vao", &ghi(0x4_0000_0000));
    th("doc_heap", &doc(0x3_0000_0000));
    th("ghi_heap", &ghi(0x3_0000_0000));

    println!("== vung bytecode 0x1_0000_0000 (muc kiem 3 cua dan y)");
    th("v3_elf_doc_0x1_0000_0000", &doc(0x1_0000_0000));
    th("v3_elf_ghi_0x1_0000_0000", &ghi(0x1_0000_0000));
    th("v3_elf_doc_0x1_0000_0008", &doc(0x1_0000_0008));
    // `assemble` không dựng ELF: ở V3 vùng rodata của Executable là chính các byte lệnh, đặt ở
    // địa chỉ 0 (new_from_text_bytes); ở V0 vùng đó nằm ở 1 << 32.
    for (ten, phien_ban) in [("v3_assemble", SBPFVersion::V3), ("v0_assemble", SBPFVersion::V0)] {
        for dia_chi in [0x0u64, 0x1_0000_0000] {
            let nguon = doc(dia_chi);
            let ct = hop_dich(&nguon, cau_hinh_phien_ban(phien_ban)).unwrap();
            chay_ct(&format!("{ten}_doc_{dia_chi:#x}"), &nguon, &ct, 1000);
        }
    }

    println!("== ngan xep: r10 = 0x2_0000_1000 o frame dau; khong co khoang trong giua cac frame");
    th("doc_r10", "mov64 r0, r10\nexit");
    th("ghi_trong_frame [r10-8]", "mov64 r1, 4\nstxdw [r10-8], r1\nldxdw r0, [r10-8]\nexit");
    th("ghi_day_frame [r10-4096]", "mov64 r1, 4\nstxdw [r10-4096], r1\nldxdw r0, [r10-4096]\nexit");
    th("ghi_duoi_day_ngan_xep [r10-4104]", "mov64 r1, 4\nstxdw [r10-4104], r1\nmov64 r0, 0\nexit");
    th("ghi_vat_qua_day_ngan_xep [r10-4100]", "mov64 r1, 4\nstxdw [r10-4100], r1\nmov64 r0, 0\nexit");
    th("ghi_tren_frame [r10+0] (frame ke tiep)", "mov64 r1, 4\nstxdw [r10+0], r1\nldxdw r0, [r10+0]\nexit");
    th("ghi_tren_frame [r10+4096] (frame thu ba)", "mov64 r1, 4\nstxdw [r10+4096], r1\nldxdw r0, [r10+4096]\nexit");
    println!("  dia chi lon nhat cua vung ngan xep con ghi duoc 8 byte (bai tap 4): 0x2_0000_0000 + 262144 - 8 = {:#x}", 0x2_0000_0000u64 + 262_144 - 8);
    th("ghi_8_byte_cuoi_ngan_xep 0x2_0003_fff8", &ghi(0x2_0003_fff8));
    th("ghi_vat_qua_cuoi_ngan_xep 0x2_0003_fff9", &ghi(0x2_0003_fff9));
    th("ghi_1_byte_cuoi_ngan_xep 0x2_0003_ffff", "lddw r1, 0x20003ffff\nstxb [r1+0], r1\nmov64 r0, 0\nexit");
    th("ghi_ngay_sau_ngan_xep 0x2_0004_0000", &ghi(0x2_0004_0000));
    th("ghi_ngoai_64_frame 0x2_0004_2000", &ghi(0x2_0004_2000));

    println!("== truy cap vat qua ranh hai vung");
    th("ghi_8_byte_cuoi_heap 0x3_0000_7ff8", &ghi(0x3_0000_7ff8));
    th("ghi_vat_qua_cuoi_heap 0x3_0000_7ffc", &ghi(0x3_0000_7ffc));
    th("doc_8_byte_cuoi_dau_vao 0x4_0000_0038", &doc(0x4_0000_0038));
    th("doc_vat_qua_cuoi_dau_vao 0x4_0000_003c", &doc(0x4_0000_003c));
    th("doc_vat_tu_truoc_heap 0x2_ffff_fffc", &doc(0x2_ffff_fffc));

    println!("== chia cho thanh ghi bang 0 (V3 co div32, div64, mod32, mod64; khong co lop PQR)");
    for lenh in ["div64", "div32", "mod64", "mod32"] {
        th(&format!("{lenh}_cho_0"), &format!("mov64 r0, 7\nmov64 r1, 0\n{lenh} r0, r1\nexit"));
    }
    th("div64_cho_2", "mov64 r0, 7\nmov64 r1, 2\ndiv64 r0, r1\nexit");

    println!("== loi goi noi bo");
    let de_quy = "call function_f\nexit\nfunction_f:\ncall function_f\nexit";
    let kq = chay_ct("de_quy_vo_han", de_quy, &nap_v3(de_quy), 1_000_000);
    println!("    do sau dat duoc (vm.call_depth) = {}; so lenh call da chay = {}", kq.do_sau, kq.cu);
    // Đệ quy có đếm: xuống đúng `d` tầng và trở về.
    for d in [62u64, 63, 64] {
        let nguon = format!("mov64 r1, {d}\ncall function_f\nmov64 r0, 0\nexit\nfunction_f:\nadd64 r1, -1\njeq r1, 0, +1\ncall function_f\nexit");
        chay_ct(&format!("de_quy_{d}_tang"), &nguon, &nap_v3(&nguon), 1_000_000);
    }
    th("r10_trong_ham_duoc_goi (bai tap 2)", "call function_f\nexit\nfunction_f:\nmov64 r0, r10\nexit");
    th("r10_trong_ham_tang_hai", "call function_f\nexit\nfunction_f:\ncall function_g\nexit\nfunction_g:\nmov64 r0, r10\nexit");
    th("r6_duoc_khoi_phuc_sau_call", "mov64 r6, 5\ncall function_f\nmov64 r0, r6\nexit\nfunction_f:\nmov64 r6, 9\nexit");
    {
        let nguon = "call function_f\nexit\nfunction_f:\nmov64 r0, r10\nexit";
        let ct = hop_dich(nguon, cau_hinh_phien_ban(SBPFVersion::V0)).unwrap();
        chay_ct("v0_r10_trong_ham_duoc_goi", nguon, &ct, 1000);
    }
    th("call_ra_ngoai_chuong_trinh", "call 100\nexit");
    th("exit_o_frame_goc", "mov64 r0, 3\nexit");

    println!("== callx");
    th("callx_toi_lenh_hop_le (pc 4)", "lddw r1, 0x100000020\ncallx r1\nexit\nmov64 r0, 9\nmov64 r0, 5\nexit");
    th("callx_dia_chi_khong_chia_het_cho_8", "lddw r1, 0x100000024\ncallx r1\nexit\nmov64 r0, 9\nmov64 r0, 5\nexit");
    th("callx_ngoai_doan_ma", "lddw r1, 0x100000400\ncallx r1\nexit");
    th("callx_toi_ngan_xep", "lddw r1, 0x200000000\ncallx r1\nexit");
    th("callx_toi_dia_chi_0", "mov64 r1, 0\ncallx r1\nexit");
    th("callx_vao_o_thu_hai_cua_lddw", "lddw r1, 0x100000008\ncallx r1\nexit");

    println!("== ket thuc va syscall");
    th("khong_co_exit", "mov64 r0, 1\nmov64 r0, 2");
    th("syscall_chua_dang_ky", "mov64 r0, 1\nsyscall sol_khong_co\nexit");
    th("vong_lap_vo_han (ngan sach 1000)", "ja -1\nexit");

    println!("== tong_n dung call noi bo cho than vong lap (bai tap 2): CU = 5n + 3");
    for n in [1u64, 4, 10, 100] {
        let nguon = format!("mov64 r0, 0\nmov64 r1, {n}\ncall function_than\nadd64 r1, -1\njne r1, 0, -3\nexit\nfunction_than:\nadd64 r0, r1\nexit");
        let ct = nap_v3(&nguon);
        let td = chay(&ct, CheDo::ThongDich, 1_000_000, &VAO);
        let jit = chay(&ct, CheDo::Jit, 1_000_000, &VAO);
        assert_eq!(td.cu, 5 * n + 3);
        println!("  n={n}: thong_dich {} cu={} | jit {} cu={} | 5n+3={}", td.mo_ta(), td.cu, jit.mo_ta(), jit.cu, 5 * n + 3);
    }
}
