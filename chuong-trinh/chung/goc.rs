//! Phần dùng chung của các chương trình mẫu chương 5 (`de-quy`, `sua-trai-phep`, `ky-thay`):
//! lời gọi syscall tĩnh của SBPF v3, đọc vùng tham số của điểm vào, và các cấu trúc của
//! syscall `sol_invoke_signed_c`. Không dùng thư viện nào (no_std); tệp được đưa vào từng
//! chương trình bằng `#[macro_use] #[path = "../../chung/goc.rs"] mod goc;`.
#![allow(dead_code)]

/// Ở SBPF v3, syscall là lệnh `syscall <mã>` với mã là murmur3-32 của tên hàm. Trình biên
/// dịch sinh lệnh đó khi gọi một con trỏ hàm có địa chỉ hằng bằng mã. Macro và hàm băm viết
/// lại theo crate solana-define-syscall 5.3.0 (src/lib.rs, nhánh `static-syscalls`).
macro_rules! syscall {
    (fn $ten:ident($($tham_so:ident: $kieu:ty),*) -> $tra_ve:ty) => {
        #[inline(always)]
        pub unsafe fn $ten($($tham_so: $kieu),*) -> $tra_ve {
            const MA: usize = $crate::goc::murmur3_32(stringify!($ten).as_bytes()) as usize;
            let ham: extern "C" fn($($kieu),*) -> $tra_ve = core::mem::transmute(MA);
            ham($($tham_so),*)
        }
    };
}

pub const fn murmur3_32(du_lieu: &[u8]) -> u32 {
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

// Chữ ký theo solana-define-syscall 5.3.0, src/definitions.rs.
syscall!(fn sol_invoke_signed_c(lenh: *const u8, thong_tin_tk: *const u8, so_thong_tin: u64, hat_giong: *const u8, so_bo_hat_giong: u64) -> u64);

/// Một tài khoản trong vùng tham số (ABI v1, `serialize_parameters_for_abiv1`,
/// agave/program-runtime/src/serialization.rs:510–631). Bản ghi của tài khoản bắt đầu ở
/// `dau`: 1 byte đánh dấu (0xff: không trùng), is_signer, is_writable, executable, 4 byte
/// đệm, khóa (32), chủ (32), lamport (8), độ dài dữ liệu (8), dữ liệu, 10.240 byte dự trữ
/// để tăng cỡ, đệm cho tròn 8 byte, rent_epoch (8).
#[derive(Clone, Copy)]
pub struct TaiKhoan {
    pub dau: *mut u8,
}

impl TaiKhoan {
    pub const RONG: Self = Self { dau: core::ptr::null_mut() };
    pub unsafe fn la_nguoi_ky(&self) -> bool {
        *self.dau.add(1) != 0
    }
    pub unsafe fn ghi_duoc(&self) -> bool {
        *self.dau.add(2) != 0
    }
    pub unsafe fn thuc_thi_duoc(&self) -> bool {
        *self.dau.add(3) != 0
    }
    pub unsafe fn khoa(&self) -> *mut u8 {
        self.dau.add(8)
    }
    pub unsafe fn chu(&self) -> *mut u8 {
        self.dau.add(40)
    }
    pub unsafe fn lamport(&self) -> *mut u64 {
        self.dau.add(72) as *mut u64
    }
    pub unsafe fn do_dai(&self) -> *mut u64 {
        self.dau.add(80) as *mut u64
    }
    pub unsafe fn du_lieu(&self) -> *mut u8 {
        self.dau.add(88)
    }
}

/// Kết quả đọc vùng tham số.
pub struct ThamSo<const N: usize> {
    pub so_tai_khoan: usize,
    pub tai_khoan: [TaiKhoan; N],
    pub du_lieu: *const u8,
    pub do_dai: usize,
    pub program_id: *const u8,
}

/// Đọc vùng tham số; giữ tối đa `N` tài khoản đầu (tài khoản trùng trỏ về bản ghi gốc).
pub unsafe fn doc_tham_so<const N: usize>(vao: *mut u8) -> ThamSo<N> {
    let so_tai_khoan = *(vao as *const u64) as usize;
    let mut tai_khoan = [TaiKhoan::RONG; N];
    let mut vi_tri = 8usize;
    let mut i = 0;
    while i < so_tai_khoan {
        let danh_dau = *vao.add(vi_tri);
        if danh_dau == 0xff {
            let tk = TaiKhoan { dau: vao.add(vi_tri) };
            let do_dai = *tk.do_dai() as usize;
            if i < N {
                tai_khoan[i] = tk;
            }
            vi_tri += 88 + do_dai + 10_240;
            vi_tri = (vi_tri + 7) & !7;
            vi_tri += 8; // rent_epoch
        } else {
            if i < N && (danh_dau as usize) < N {
                tai_khoan[i] = tai_khoan[danh_dau as usize];
            }
            vi_tri += 8;
        }
        i += 1;
    }
    let do_dai = *(vao.add(vi_tri) as *const u64) as usize;
    let du_lieu = vao.add(vi_tri + 8) as *const u8;
    ThamSo {
        so_tai_khoan,
        tai_khoan,
        du_lieu,
        do_dai,
        program_id: du_lieu.add(do_dai),
    }
}

/// `SolInstruction`, `SolAccountMeta`, `SolAccountInfo` của syscall `sol_invoke_signed_c`
/// (agave/program-runtime/src/cpi.rs:71–104, ba cấu trúc ở dòng 74, 85, 94). Các trường địa chỉ là địa chỉ trong máy ảo.
#[repr(C)]
pub struct LenhC {
    pub program_id: *const u8,
    pub tai_khoan: *const MoTaC,
    pub so_tai_khoan: u64,
    pub du_lieu: *const u8,
    pub do_dai: u64,
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct MoTaC {
    pub khoa: *const u8,
    pub ghi_duoc: bool,
    pub la_nguoi_ky: bool,
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct ThongTinC {
    pub khoa: *const u8,
    pub lamport: *mut u64,
    pub do_dai: u64,
    pub du_lieu: *mut u8,
    pub chu: *const u8,
    pub rent_epoch: u64,
    pub la_nguoi_ky: bool,
    pub ghi_duoc: bool,
    pub thuc_thi_duoc: bool,
}

impl ThongTinC {
    /// Bốn con trỏ phải trỏ đúng vào bản ghi của tài khoản trong vùng tham số: SVM so từng
    /// địa chỉ với giá trị đã ghi lúc tuần tự hóa (`check_account_info_pointer`, cpi.rs:188).
    pub unsafe fn tu(tk: &TaiKhoan) -> Self {
        Self {
            khoa: tk.khoa(),
            lamport: tk.lamport(),
            do_dai: *tk.do_dai(),
            du_lieu: tk.du_lieu(),
            chu: tk.chu(),
            rent_epoch: 0,
            la_nguoi_ky: tk.la_nguoi_ky(),
            ghi_duoc: tk.ghi_duoc(),
            thuc_thi_duoc: tk.thuc_thi_duoc(),
        }
    }
}

pub unsafe fn bang_nhau_32(a: *const u8, b: *const u8) -> bool {
    let mut i = 0;
    while i < 32 {
        if *a.add(i) != *b.add(i) {
            return false;
        }
        i += 1;
    }
    true
}
