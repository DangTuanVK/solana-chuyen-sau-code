//! Kho của một người dùng là PDA với hạt giống ["kho", <khóa người dùng>, bump], dẫn xuất
//! theo program_id của chương trình này và do System Program sở hữu. Chương trình chuyển
//! lamport từ kho cho người nhận bằng lệnh Transfer của System Program, ký thay cho kho
//! qua `sol_invoke_signed_c`.
//! Tài khoản của lệnh: [kho (ghi), người nhận (ghi), người dùng, System Program].
//! Dữ liệu lệnh: [che_do (1), bump (1), số lamport (8, little-endian)].
//!   che_do = 0  một bộ hạt giống ["kho", người dùng, bump]
//!   che_do = 1  hạt giống đầu sai: ["khO", người dùng, bump]
//!   che_do = 2  một bộ 17 hạt giống (ba hạt giống đúng và 14 hạt giống rỗng)
//!   che_do = 3  17 bộ hạt giống đúng
//!   che_do = 4  không kèm bộ hạt giống nào
//! Chương trình không kiểm gì: không kiểm người dùng đã ký, không kiểm địa chỉ kho. Một
//! chương trình thật phải kiểm cả hai; ở đây bỏ để mọi lỗi đều do runtime sinh ra.
//! Giá trị trả về: giá trị của syscall (0); 1 nếu lệnh thiếu tài khoản hoặc dữ liệu.
#![no_std]

#[macro_use]
#[path = "../../chung/goc.rs"]
mod goc;
use goc::*;

const SYSTEM: [u8; 32] = [0; 32];

#[no_mangle]
pub unsafe extern "C" fn entrypoint(vao: *mut u8) -> u64 {
    let ts = doc_tham_so::<4>(vao);
    if ts.so_tai_khoan < 4 || ts.do_dai < 10 {
        return 1;
    }
    let che_do = *ts.du_lieu;
    let bump = [*ts.du_lieu.add(1)];
    let (kho, nhan, nguoi_dung) = (ts.tai_khoan[0], ts.tai_khoan[1], ts.tai_khoan[2]);

    // Lệnh Transfer của System Program: mã lệnh 2 (u32) và số lamport (u64).
    let mut du_lieu = [0u8; 12];
    du_lieu[0] = 2;
    let mut i = 0;
    while i < 8 {
        du_lieu[4 + i] = *ts.du_lieu.add(2 + i);
        i += 1;
    }
    let mo_ta = [
        MoTaC { khoa: kho.khoa(), ghi_duoc: true, la_nguoi_ky: true },
        MoTaC { khoa: nhan.khoa(), ghi_duoc: true, la_nguoi_ky: false },
    ];
    let lenh = LenhC {
        program_id: SYSTEM.as_ptr(),
        tai_khoan: mo_ta.as_ptr(),
        so_tai_khoan: 2,
        du_lieu: du_lieu.as_ptr(),
        do_dai: 12,
    };
    let thong_tin = [ThongTinC::tu(&kho), ThongTinC::tu(&nhan)];

    // Một hạt giống là cặp (con trỏ, độ dài); một bộ hạt giống là cặp (con trỏ tới mảng hạt
    // giống, số hạt giống). `&[u8]` và `&[&[u8]]` của Rust có đúng bố cục đó.
    let khoa_nguoi_dung = core::slice::from_raw_parts(nguoi_dung.khoa() as *const u8, 32);
    let dau: &[u8] = if che_do == 1 { b"khO" } else { b"kho" };
    let mut hat: [&[u8]; 17] = [&[]; 17];
    hat[0] = dau;
    hat[1] = khoa_nguoi_dung;
    hat[2] = &bump;
    let so_hat = if che_do == 2 { 17 } else { 3 };
    let bo: [&[&[u8]]; 17] = [&hat[..so_hat]; 17];
    let so_bo: u64 = match che_do {
        3 => 17,
        4 => 0,
        _ => 1,
    };
    sol_invoke_signed_c(
        &lenh as *const LenhC as *const u8,
        thong_tin.as_ptr() as *const u8,
        2,
        bo.as_ptr() as *const u8,
        so_bo,
    )
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
