//! Dữ liệu lệnh: [con_lai, che_do]. Nếu con_lai = 0, chương trình trả 0. Ngược lại chương
//! trình gọi chéo (CPI) với dữ liệu [con_lai - 1, che_do] tới:
//!   che_do = 0  chính mình;
//!   che_do = 1  tài khoản đầu tiên của lệnh có khóa khác program_id của mình (với hai bản
//!               triển khai A, B và danh sách [A, B]: A gọi B, B gọi lại A).
//! Mọi tài khoản của lệnh được chuyển tiếp ở dạng chỉ đọc, không ký. Tài khoản chương trình
//! đích phải có trong lệnh của bên gọi (`verify_instruction_accounts`,
//! agave/program-runtime/src/invoke_context.rs:381–394), nên lệnh mức giao dịch phải kèm
//! tài khoản của chính chương trình. Tài khoản thực thi được không cần `SolAccountInfo`
//! (`translate_accounts_common`, agave/program-runtime/src/cpi.rs:1203–1209), nên mảng thông
//! tin tài khoản để rỗng.
//! Giá trị trả về: 0 thành công; 1 dữ liệu lệnh ngắn hơn 2 byte. Lỗi của CPI không quay về
//! chương trình: máy ảo dừng và lệnh nhận lỗi của syscall.
#![no_std]

#[macro_use]
#[path = "../../chung/goc.rs"]
mod goc;
use goc::*;

const TOI_DA: usize = 4;

#[no_mangle]
pub unsafe extern "C" fn entrypoint(vao: *mut u8) -> u64 {
    let ts = doc_tham_so::<TOI_DA>(vao);
    if ts.do_dai < 2 {
        return 1;
    }
    let con_lai = *ts.du_lieu;
    let che_do = *ts.du_lieu.add(1);
    if con_lai == 0 {
        return 0;
    }
    let so = if ts.so_tai_khoan < TOI_DA { ts.so_tai_khoan } else { TOI_DA };
    let mut mo_ta = [MoTaC { khoa: ts.program_id, ghi_duoc: false, la_nguoi_ky: false }; TOI_DA];
    let mut dich = ts.program_id;
    let mut da_chon = false;
    let mut i = 0;
    while i < so {
        let khoa = ts.tai_khoan[i].khoa() as *const u8;
        mo_ta[i].khoa = khoa;
        if che_do == 1 && !da_chon && !bang_nhau_32(khoa, ts.program_id) {
            dich = khoa;
            da_chon = true;
        }
        i += 1;
    }
    let du_lieu = [con_lai - 1, che_do];
    let lenh = LenhC {
        program_id: dich,
        tai_khoan: mo_ta.as_ptr(),
        so_tai_khoan: so as u64,
        du_lieu: du_lieu.as_ptr(),
        do_dai: 2,
    };
    let rong: [u64; 1] = [0];
    sol_invoke_signed_c(
        &lenh as *const LenhC as *const u8,
        rong.as_ptr() as *const u8,
        0,
        rong.as_ptr() as *const u8,
        0,
    )
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
