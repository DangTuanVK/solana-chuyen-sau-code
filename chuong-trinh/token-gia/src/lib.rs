//! Chương trình "token giả": trả 0 cho mọi lệnh, không đọc và không ghi tài khoản nào. Một
//! chương trình gọi chéo tới đây thay cho chương trình Token nhận được "thành công" cho lệnh
//! Transfer và CloseAccount dù không token nào được chuyển (chương 12, lỗi CPI tới chương
//! trình tùy ý).
#![no_std]

#[no_mangle]
pub unsafe extern "C" fn entrypoint(_vao: *mut u8) -> u64 {
    0
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
