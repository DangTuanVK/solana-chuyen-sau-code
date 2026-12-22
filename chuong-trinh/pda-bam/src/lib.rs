//! Byte đầu của dữ liệu lệnh chọn việc:
//!   0  tìm PDA với seed "vault" (sol_try_find_program_address); trả về 32 byte địa chỉ + 1 byte bump
//!   1  tạo PDA với seed "vault" và bump 254 (sol_create_program_address); trả về 32 byte địa chỉ
//!   2  SHA-256 của 32 byte 0 (sol_sha256); trả về 32 byte băm
//!   3  tìm PDA với 16 seed "s" (thêm bump là 17 seed, quá giới hạn MAX_SEEDS = 16)
//!   khác: không gọi syscall nào (đo chi phí nền của chương trình)
//! program_id dùng để dẫn xuất luôn là System Program (32 byte 0). Lệnh không kèm tài khoản.
//! Giá trị trả về của điểm vào là giá trị trả về của syscall (0: thành công, 1: không tìm được).
#![no_std]

/// Ở SBPF v3, syscall là lệnh `syscall <mã>` với mã là murmur3-32 của tên hàm. Trình biên
/// dịch sinh lệnh đó khi gọi một con trỏ hàm có địa chỉ hằng bằng mã. Macro và hàm băm viết
/// lại theo crate solana-define-syscall 5.3.0 (src/lib.rs, nhánh `static-syscalls`).
macro_rules! syscall {
    (fn $ten:ident($($tham_so:ident: $kieu:ty),*) -> $tra_ve:ty) => {
        #[inline(always)]
        unsafe fn $ten($($tham_so: $kieu),*) -> $tra_ve {
            const MA: usize = murmur3_32(stringify!($ten).as_bytes()) as usize;
            let ham: extern "C" fn($($kieu),*) -> $tra_ve = core::mem::transmute(MA);
            ham($($tham_so),*)
        }
    };
}

const fn murmur3_32(du_lieu: &[u8]) -> u32 {
    const fn tron(k: u32) -> u32 {
        k.wrapping_mul(0xcc9e2d51).rotate_left(15).wrapping_mul(0x1b873593)
    }
    let mut h: u32 = 0; // hạt giống 0
    let mut i = 0;
    while i + 4 <= du_lieu.len() {
        let k = u32::from_le_bytes([du_lieu[i], du_lieu[i + 1], du_lieu[i + 2], du_lieu[i + 3]]);
        h = (h ^ tron(k)).rotate_left(13).wrapping_mul(5).wrapping_add(0xe6546b64);
        i += 4;
    }
    let mut duoi = [0u8; 4];
    let mut j = 0;
    while i + j < du_lieu.len() {
        duoi[j] = du_lieu[i + j];
        j += 1;
    }
    if j > 0 {
        h ^= tron(u32::from_le_bytes(duoi));
    }
    h ^= du_lieu.len() as u32;
    h ^= h >> 16;
    h = h.wrapping_mul(0x85ebca6b);
    h ^= h >> 13;
    h = h.wrapping_mul(0xc2b2ae35);
    h ^ (h >> 16)
}

// Chữ ký hàm theo solana-define-syscall 5.3.0, src/definitions.rs.
syscall!(fn sol_try_find_program_address(seeds: *const u8, so_seed: u64, program_id: *const u8, dia_chi: *mut u8, bump: *mut u8) -> u64);
syscall!(fn sol_create_program_address(seeds: *const u8, so_seed: u64, program_id: *const u8, dia_chi: *mut u8) -> u64);
syscall!(fn sol_sha256(cac_doan: *const u8, so_doan: u64, ket_qua: *mut u8) -> u64);
syscall!(fn sol_set_return_data(du_lieu: *const u8, do_dai: u64) -> ());

const PROGRAM_ID: [u8; 32] = [0; 32];

#[no_mangle]
pub unsafe extern "C" fn entrypoint(input: *mut u8) -> u64 {
    // Vùng tham số khi không có tài khoản: số tài khoản (u64), độ dài dữ liệu lệnh (u64),
    // dữ liệu lệnh, program_id.
    let do_dai = *(input.add(8) as *const u64);
    let lenh = if do_dai > 0 { *input.add(16) } else { u8::MAX };

    // Một dãy seed là mảng các cặp (con trỏ, độ dài); `&[&[u8]]` của Rust có đúng bố cục đó.
    let mut ra = [0u8; 33];
    let (ma, do_dai_ra) = match lenh {
        0 => {
            let seeds: [&[u8]; 1] = [b"vault"];
            let ma = sol_try_find_program_address(
                seeds.as_ptr() as *const u8,
                1,
                PROGRAM_ID.as_ptr(),
                ra.as_mut_ptr(),
                ra.as_mut_ptr().add(32),
            );
            (ma, 33)
        }
        1 => {
            let seeds: [&[u8]; 2] = [b"vault", &[254]];
            let ma = sol_create_program_address(
                seeds.as_ptr() as *const u8,
                2,
                PROGRAM_ID.as_ptr(),
                ra.as_mut_ptr(),
            );
            (ma, 32)
        }
        2 => {
            let doan: [&[u8]; 1] = [&PROGRAM_ID];
            (sol_sha256(doan.as_ptr() as *const u8, 1, ra.as_mut_ptr()), 32)
        }
        3 => {
            let seeds: [&[u8]; 16] = [b"s"; 16];
            let ma = sol_try_find_program_address(
                seeds.as_ptr() as *const u8,
                16,
                PROGRAM_ID.as_ptr(),
                ra.as_mut_ptr(),
                ra.as_mut_ptr().add(32),
            );
            (ma, 33)
        }
        _ => return 0,
    };
    if ma == 0 {
        sol_set_return_data(ra.as_ptr(), do_dai_ra);
    }
    ma
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
