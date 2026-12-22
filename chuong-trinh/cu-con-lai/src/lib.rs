//! Gọi syscall `sol_remaining_compute_units` và đặt 8 byte kết quả (u64 little-endian) làm dữ
//! liệu trả về. Syscall này chỉ được đăng ký khi cổng `remaining_compute_units_syscall_enabled`
//! bật (agave/syscalls/src/lib.rs:493–499); ở SBPF v3 lời gọi syscall là lệnh `syscall <mã>`
//! với mã băm murmur3-32 của tên, nên chương trình không nạp được nếu syscall chưa đăng ký.
#![no_std]

#[macro_use]
#[path = "../../chung/goc.rs"]
mod goc;

// Chữ ký theo solana-define-syscall 5.3.0, src/definitions.rs.
syscall!(fn sol_remaining_compute_units() -> u64);
syscall!(fn sol_set_return_data(du_lieu: *const u8, do_dai: u64) -> ());

#[no_mangle]
pub unsafe extern "C" fn entrypoint(_vao: *mut u8) -> u64 {
    let con_lai = sol_remaining_compute_units().to_le_bytes();
    sol_set_return_data(con_lai.as_ptr(), 8);
    0
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
