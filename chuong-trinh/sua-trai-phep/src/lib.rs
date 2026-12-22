//! Dữ liệu lệnh là một dãy thao tác, mỗi thao tác 10 byte: mã (1), chỉ số tài khoản trong
//! lệnh (1), giá trị v kiểu i64 little-endian (8). Chương trình thực hiện lần lượt, không
//! kiểm quyền gì; mọi phép kiểm là của runtime.
//!   mã 1  lamport của tài khoản += v (v âm là trừ)
//!   mã 2  đảo mọi bit của byte dữ liệu thứ v
//!   mã 3  ghi 32 byte có giá trị v vào trường chủ sở hữu
//!   mã 4  độ dài dữ liệu += v
//! Với ánh xạ trực tiếp (account_data_direct_mapping), mã 2 ghi thẳng vào bộ đệm của tài
//! khoản qua một vùng nhớ riêng của máy ảo; mã 1, 3, 4 chỉ sửa bản ghi trong vùng tham số,
//! runtime đọc lại và kiểm khi chương trình trả về (`deserialize_parameters_for_abiv1`,
//! agave/program-runtime/src/serialization.rs:633–715).
//! Giá trị trả về: 0; 1 nếu dữ liệu lệnh không chia hết cho 10, chỉ số tài khoản quá lớn
//! hoặc mã không hợp lệ.
#![no_std]

#[macro_use]
#[path = "../../chung/goc.rs"]
mod goc;
use goc::*;

const TOI_DA: usize = 4;

#[no_mangle]
pub unsafe extern "C" fn entrypoint(vao: *mut u8) -> u64 {
    let ts = doc_tham_so::<TOI_DA>(vao);
    if ts.do_dai % 10 != 0 {
        return 1;
    }
    let mut i = 0;
    while i < ts.do_dai {
        let ma = *ts.du_lieu.add(i);
        let chi_so = *ts.du_lieu.add(i + 1) as usize;
        let v = core::ptr::read_unaligned(ts.du_lieu.add(i + 2) as *const i64);
        if chi_so >= TOI_DA || chi_so >= ts.so_tai_khoan {
            return 1;
        }
        let tk = ts.tai_khoan[chi_so];
        match ma {
            1 => *tk.lamport() = (*tk.lamport()).wrapping_add(v as u64),
            2 => {
                let byte = tk.du_lieu().add(v as usize);
                core::ptr::write_volatile(byte, !core::ptr::read_volatile(byte));
            }
            3 => {
                let mut j = 0;
                while j < 32 {
                    *tk.chu().add(j) = v as u8;
                    j += 1;
                }
            }
            4 => *tk.do_dai() = (*tk.do_dai()).wrapping_add(v as u64),
            _ => return 1,
        }
        i += 10;
    }
    0
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
