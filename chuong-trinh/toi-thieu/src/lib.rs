//! Điểm vào nhận con trỏ tới vùng tham số đã tuần tự hóa; 8 byte đầu là số tài khoản
//! (u64, little-endian). Trả 0 nếu lệnh không kèm tài khoản nào, ngược lại trả mã
//! lỗi tùy biến bằng 8 lần số tài khoản.
#![no_std]

#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    let so_tai_khoan = *(input as *const u64);
    so_tai_khoan * 8
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
