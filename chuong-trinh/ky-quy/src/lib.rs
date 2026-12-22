//! Chương trình ký quỹ (escrow) của chương 12, bản `no_std` tự đọc vùng đầu vào (SBPF v3).
//!
//! Người bán khóa `amount_x` token X vào một **kho** (tài khoản token do một PDA làm chủ sở
//! hữu quyền) và ghi giá bán `price_y` token Y vào một **tài khoản trạng thái** (do chính
//! chương trình này sở hữu). Người mua trả `price_y` Y cho người bán và nhận `amount_x` X từ
//! kho; hoặc người bán hủy để rút lại. Chương trình không tự tạo tài khoản: tài khoản trạng
//! thái và kho được tạo sẵn trong cùng giao dịch (xem ví dụ ở `code/ch12/`), kho đã được
//! `InitializeAccount3` với chủ quyền là PDA `["authority", <trạng thái>]`.
//!
//! PDA chủ quyền của kho: `pda(["authority", <địa chỉ trạng thái>], program_id)`; bump chuẩn
//! được tính ở `khoi_tao` và lưu vào trạng thái, dùng lại khi ký thay ở `nhan`/`huy`.
//!
//! Dữ liệu lệnh (byte đầu là mã lệnh):
//!   [0] khoi_tao : [0, price_y(u64 LE), amount_x(u64 LE)]
//!   [1] nhan     : [1]
//!   [2] huy      : [2]
//! (Với cờ `bo_bump`, lệnh `nhan`/`huy` nhận thêm 1 byte bump ở cuối dữ liệu.)
//!
//! Bố cục tài khoản trạng thái (114 byte):
//!   [0]       init (1 = đã khởi tạo)
//!   [1]       bump chuẩn của PDA chủ quyền
//!   [2..34]   người bán
//!   [34..66]  mint X
//!   [66..98]  mint Y
//!   [98..106] price_y (u64 LE)
//!   [106..114] amount_x (u64 LE)
//!
//! Sáu cờ tính năng (xem Cargo.toml) mỗi cờ bỏ một nhóm phép kiểm để dựng bản lỗi minh họa.
//! Mã lỗi trả về là `Custom(n)`, n ở mô-đun `loi` (1..10).
#![no_std]

#[macro_use]
#[path = "../../chung/goc.rs"]
mod goc;
use goc::*;

// Syscall dẫn xuất PDA (chữ ký theo solana-define-syscall 5.3.0, src/definitions.rs).
syscall!(fn sol_try_find_program_address(seeds: *const u8, so_seed: u64, program_id: *const u8, dia_chi: *mut u8, bump: *mut u8) -> u64);
syscall!(fn sol_create_program_address(seeds: *const u8, so_seed: u64, program_id: *const u8, dia_chi: *mut u8) -> u64);

const TRANG_THAI_LEN: usize = 114;

/// Mã lỗi tùy biến trả về (ProgramError::Custom(n)); mỗi phép kiểm một mã riêng để đối chiếu.
#[allow(dead_code)]
mod loi {
    pub const NGUOI_BAN_CHUA_KY: u64 = 1; // khoi_tao/huy: người bán phải ký
    pub const CHU_SO_HUU_TRANG_THAI: u64 = 2; // tài khoản trạng thái phải do chương trình này sở hữu
    pub const DA_KHOI_TAO: u64 = 3; // khoi_tao: trạng thái đã dùng
    pub const CHUA_KHOI_TAO: u64 = 4; // nhan/huy: trạng thái chưa khởi tạo
    pub const SAI_NGUOI_BAN: u64 = 5; // người bán truyền vào khác người bán ghi trong trạng thái
    pub const SAI_PDA_CHU_QUYEN: u64 = 6; // tài khoản authority khác PDA chuẩn của kho
    pub const SAI_CHUONG_TRINH_TOKEN: u64 = 7; // chương trình token đích của CPI không đúng
    pub const THIEU_TAI_KHOAN: u64 = 8; // thiếu tài khoản hoặc dữ liệu
    pub const CPI_THAT_BAI: u64 = 9; // một lời gọi chéo trả về khác 0
    pub const SAI_DO_DAI_TRANG_THAI: u64 = 11; // tài khoản trạng thái không dài 114 byte
    pub const TRAN_SO: u64 = 12; // cộng lamport khi đóng tài khoản bị tràn u64
    pub const SAI_TAI_KHOAN_NHAN: u64 = 10; // nhan/huy: seller_y hoặc kho sai chủ sở hữu, sai độ dài, sai mint, sai chủ token
}

/// Độ dài một tài khoản token (bố cục `Account`, chương 12 mục 12.2.1).
const TOKEN_ACCOUNT_LEN: u64 = 165;
/// Độ dài một mint (bố cục `Mint`).
const MINT_LEN: u64 = 82;

/// Địa chỉ cố định của chương trình Token trên mạng chính (Tokenkeg…); đích CPI hợp lệ.
const TOKEN_ID: [u8; 32] = [
    0x06, 0xdd, 0xf6, 0xe1, 0xd7, 0x65, 0xa1, 0x93, 0xd9, 0xcb, 0xe1, 0x46, 0xce, 0xeb, 0x79, 0xac,
    0x1c, 0xb4, 0x85, 0xed, 0x5f, 0x5b, 0x37, 0x91, 0x3a, 0x8c, 0xf5, 0x85, 0x7e, 0xff, 0x00, 0xa9,
];

const HAT_AUTHORITY: &[u8] = b"authority";

#[no_mangle]
pub unsafe extern "C" fn entrypoint(vao: *mut u8) -> u64 {
    let ts = doc_tham_so::<9>(vao);
    if ts.do_dai < 1 {
        return cham_dut(loi::THIEU_TAI_KHOAN);
    }
    match *ts.du_lieu {
        0 => khoi_tao(&ts),
        1 => nhan(&ts),
        2 => huy(&ts),
        _ => cham_dut(loi::THIEU_TAI_KHOAN),
    }
}

// --------------------------------------------------------------------------------------------
// khoi_tao: ghi trạng thái và chuyển amount_x token X từ seller_x vào kho.
// Tài khoản: [0]=trạng thái(w) [1]=kho(w) [2]=seller(s) [3]=seller_x(w) [4]=mint_y [5]=token.
// --------------------------------------------------------------------------------------------
unsafe fn khoi_tao(ts: &ThamSo<9>) -> u64 {
    if ts.so_tai_khoan < 6 || ts.do_dai < 17 {
        return cham_dut(loi::THIEU_TAI_KHOAN);
    }
    let (trang_thai, kho, seller, seller_x, mint_y, token) = (
        ts.tai_khoan[0], ts.tai_khoan[1], ts.tai_khoan[2],
        ts.tai_khoan[3], ts.tai_khoan[4], ts.tai_khoan[5],
    );
    let program_id = ts.program_id;

    // Người bán phải ký: chặn người khác khóa token thay danh nghĩa người bán.
    if !seller.la_nguoi_ky() {
        return cham_dut(loi::NGUOI_BAN_CHUA_KY);
    }
    // Tài khoản trạng thái phải do CHÍNH chương trình này sở hữu: chặn trạng thái giả do kẻ
    // tấn công nhồi sẵn (với cờ bo_owner thì bỏ kiểm này).
    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(trang_thai.chu(), program_id) {
        return cham_dut(loi::CHU_SO_HUU_TRANG_THAI);
    }
    // Đích CPI phải là chương trình Token thật: chặn chương trình token giả.
    #[cfg(not(feature = "bo_cpi"))]
    if !bang_nhau_32(token.khoa(), TOKEN_ID.as_ptr()) {
        return cham_dut(loi::SAI_CHUONG_TRINH_TOKEN);
    }
    // Trạng thái phải dài đúng 114 byte: chặn ghi ra ngoài vùng dữ liệu, chặn nhầm kiểu tài khoản.
    if *trang_thai.do_dai() != TRANG_THAI_LEN as u64 {
        return cham_dut(loi::SAI_DO_DAI_TRANG_THAI);
    }
    // Trạng thái phải còn trống: chặn khởi tạo đè lên một ký quỹ đang mở.
    let du_tt = trang_thai.du_lieu();
    if *du_tt != 0 {
        return cham_dut(loi::DA_KHOI_TAO);
    }
    // kho do chương trình Token sở hữu và dài 165 byte: chặn kho giả (cờ bo_owner bỏ kiểm này).
    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(kho.chu(), TOKEN_ID.as_ptr()) || *kho.do_dai() != TOKEN_ACCOUNT_LEN {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }
    // mint Y do chương trình Token sở hữu và dài 82 byte: chặn ghi một địa chỉ không phải mint.
    if !bang_nhau_32(mint_y.chu(), TOKEN_ID.as_ptr()) || *mint_y.do_dai() != MINT_LEN {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }

    // Bump chuẩn của PDA chủ quyền kho, dẫn từ ["authority", <địa chỉ trạng thái>].
    let mut dia_chi_pda = [0u8; 32];
    let mut bump = 0u8;
    if tim_pda(trang_thai.khoa(), program_id, dia_chi_pda.as_mut_ptr(), &mut bump) != 0 {
        return cham_dut(loi::SAI_PDA_CHU_QUYEN);
    }
    // Chủ token của kho phải là PDA chuẩn: chặn khóa token vào một kho mà chương trình không
    // ký rút được (hoặc do người khác nắm quyền).
    #[cfg(not(feature = "bo_quan_he"))]
    if !bang_nhau_32(kho.du_lieu().add(32), dia_chi_pda.as_ptr()) {
        return cham_dut(loi::SAI_PDA_CHU_QUYEN);
    }

    // CPI Transfer: seller_x -> kho, số lượng amount_x, người ký là seller.
    let amount_x = doc_u64(ts.du_lieu.add(9));
    if cpi_transfer(token.khoa(), &seller_x, &kho, &seller, amount_x, &[]) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }

    // Ghi trạng thái. mint X lấy từ 32 byte đầu của dữ liệu kho (đã InitializeAccount3).
    *du_tt = 1;
    *du_tt.add(1) = bump;
    chep32(du_tt.add(2), seller.khoa());
    chep32(du_tt.add(34), kho.du_lieu()); // mint của kho
    chep32(du_tt.add(66), mint_y.khoa());
    ghi_u64(du_tt.add(98), doc_u64(ts.du_lieu.add(1))); // price_y
    ghi_u64(du_tt.add(106), amount_x);
    0
}

// --------------------------------------------------------------------------------------------
// nhan: người mua trả price_y Y cho người bán và nhận amount_x X từ kho; đóng kho và trạng thái.
// Tài khoản: [0]=trạng thái(w) [1]=kho(w) [2]=authority [3]=buyer(s) [4]=buyer_y(w)
//            [5]=seller_y(w) [6]=buyer_x(w) [7]=seller(w) [8]=token.
// --------------------------------------------------------------------------------------------
unsafe fn nhan(ts: &ThamSo<9>) -> u64 {
    if ts.so_tai_khoan < 9 {
        return cham_dut(loi::THIEU_TAI_KHOAN);
    }
    let (trang_thai, kho, authority, buyer, buyer_y, seller_y, buyer_x, seller, token) = (
        ts.tai_khoan[0], ts.tai_khoan[1], ts.tai_khoan[2], ts.tai_khoan[3], ts.tai_khoan[4],
        ts.tai_khoan[5], ts.tai_khoan[6], ts.tai_khoan[7], ts.tai_khoan[8],
    );
    let program_id = ts.program_id;
    let du_tt = trang_thai.du_lieu();

    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(trang_thai.chu(), program_id) {
        return cham_dut(loi::CHU_SO_HUU_TRANG_THAI);
    }
    // Độ dài 114 byte và byte init = 1: chặn tài khoản khác kiểu hoặc ký quỹ đã đóng.
    if *trang_thai.do_dai() != TRANG_THAI_LEN as u64 {
        return cham_dut(loi::SAI_DO_DAI_TRANG_THAI);
    }
    if *du_tt != 1 {
        return cham_dut(loi::CHUA_KHOI_TAO);
    }
    #[cfg(not(feature = "bo_cpi"))]
    if !bang_nhau_32(token.khoa(), TOKEN_ID.as_ptr()) {
        return cham_dut(loi::SAI_CHUONG_TRINH_TOKEN);
    }
    // seller truyền vào phải khớp người bán ghi trong trạng thái.
    if !bang_nhau_32(seller.khoa(), du_tt.add(2)) {
        return cham_dut(loi::SAI_NGUOI_BAN);
    }

    // Quan hệ giữa các tài khoản (phép kiểm then chốt của mục 12.2.4). Người mua tự chọn
    // buyer_y và seller_y, nên phải ràng buộc seller_y về đúng tài khoản Y của người bán; nếu
    // không, người mua "trả" cho một tài khoản vô giá trị của chính mình mà vẫn nhận X.
    //   (a) seller_y do chương trình Token sở hữu (tầng runtime) và dài 165 byte: chặn truyền
    //       một tài khoản không phải tài khoản token.
    if !bang_nhau_32(seller_y.chu(), TOKEN_ID.as_ptr()) || *seller_y.do_dai() != TOKEN_ACCOUNT_LEN {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }
    // kho do chương trình Token sở hữu và dài 165 byte: chặn kho giả do chương trình khác nhồi
    // dữ liệu (với cờ bo_owner thì bỏ kiểm này).
    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(kho.chu(), TOKEN_ID.as_ptr()) || *kho.do_dai() != TOKEN_ACCOUNT_LEN {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }
    #[cfg(not(feature = "bo_quan_he"))]
    {
        let du_sy = seller_y.du_lieu();
        // (b) mint của seller_y = mint Y lưu trong trạng thái: chặn trả bằng một mint khác.
        if !bang_nhau_32(du_sy, du_tt.add(66)) {
            return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
        }
        // (c) chủ token của seller_y = người bán: chặn trả vào tài khoản của người khác/kẻ gian.
        if !bang_nhau_32(du_sy.add(32), du_tt.add(2)) {
            return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
        }
        // mint của kho = mint X lưu trong trạng thái: chặn tráo kho sang mint khác.
        if !bang_nhau_32(kho.du_lieu(), du_tt.add(34)) {
            return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
        }
    }

    let bump = lay_bump(ts, du_tt);
    if kiem_authority(&authority, trang_thai.khoa(), program_id, bump) != 0 {
        return cham_dut(loi::SAI_PDA_CHU_QUYEN);
    }
    let price_y = doc_u64(du_tt.add(98));
    let amount_x = doc_u64(du_tt.add(106));

    // 1) buyer trả price_y Y: buyer_y -> seller_y, người ký là buyer.
    if cpi_transfer(token.khoa(), &buyer_y, &seller_y, &buyer, price_y, &[]) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }
    // 2) kho -> buyer_x amount_x, ký thay bằng PDA chủ quyền.
    let hat_bump = [bump];
    let hat: [&[u8]; 3] = [HAT_AUTHORITY, doan32(trang_thai.khoa()), &hat_bump];
    if cpi_transfer(token.khoa(), &kho, &buyer_x, &authority, amount_x, &hat) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }
    // 3) đóng kho: dồn lamport về seller, ký thay bằng PDA.
    if cpi_close(token.khoa(), &kho, &seller, &authority, &hat) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }
    // 4) đóng tài khoản trạng thái về seller.
    dong_trang_thai(&trang_thai, &seller)
}

// --------------------------------------------------------------------------------------------
// huy: người bán rút amount_x X về seller_x; đóng kho và trạng thái.
// Tài khoản: [0]=trạng thái(w) [1]=kho(w) [2]=authority [3]=seller(s,w) [4]=seller_x(w) [5]=token.
// --------------------------------------------------------------------------------------------
unsafe fn huy(ts: &ThamSo<9>) -> u64 {
    if ts.so_tai_khoan < 6 {
        return cham_dut(loi::THIEU_TAI_KHOAN);
    }
    let (trang_thai, kho, authority, seller, seller_x, token) = (
        ts.tai_khoan[0], ts.tai_khoan[1], ts.tai_khoan[2],
        ts.tai_khoan[3], ts.tai_khoan[4], ts.tai_khoan[5],
    );
    let program_id = ts.program_id;
    let du_tt = trang_thai.du_lieu();

    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(trang_thai.chu(), program_id) {
        return cham_dut(loi::CHU_SO_HUU_TRANG_THAI);
    }
    // Độ dài 114 byte và byte init = 1: chặn tài khoản khác kiểu hoặc ký quỹ đã đóng.
    if *trang_thai.do_dai() != TRANG_THAI_LEN as u64 {
        return cham_dut(loi::SAI_DO_DAI_TRANG_THAI);
    }
    if *du_tt != 1 {
        return cham_dut(loi::CHUA_KHOI_TAO);
    }
    // Người bán phải ký: chỉ người bán mới được hủy (với cờ bo_chu_ky thì bỏ kiểm này).
    #[cfg(not(feature = "bo_chu_ky"))]
    if !seller.la_nguoi_ky() {
        return cham_dut(loi::NGUOI_BAN_CHUA_KY);
    }
    if !bang_nhau_32(seller.khoa(), du_tt.add(2)) {
        return cham_dut(loi::SAI_NGUOI_BAN);
    }
    #[cfg(not(feature = "bo_cpi"))]
    if !bang_nhau_32(token.khoa(), TOKEN_ID.as_ptr()) {
        return cham_dut(loi::SAI_CHUONG_TRINH_TOKEN);
    }
    // kho do chương trình Token sở hữu và dài 165 byte: chặn kho giả (cờ bo_owner bỏ kiểm này).
    #[cfg(not(feature = "bo_owner"))]
    if !bang_nhau_32(kho.chu(), TOKEN_ID.as_ptr()) || *kho.do_dai() != TOKEN_ACCOUNT_LEN {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }
    // mint của kho = mint X lưu trong trạng thái: chặn tráo kho sang mint khác.
    #[cfg(not(feature = "bo_quan_he"))]
    if !bang_nhau_32(kho.du_lieu(), du_tt.add(34)) {
        return cham_dut(loi::SAI_TAI_KHOAN_NHAN);
    }
    let bump = lay_bump(ts, du_tt);
    if kiem_authority(&authority, trang_thai.khoa(), program_id, bump) != 0 {
        return cham_dut(loi::SAI_PDA_CHU_QUYEN);
    }
    let amount_x = doc_u64(du_tt.add(106));
    let hat_bump = [bump];
    let hat: [&[u8]; 3] = [HAT_AUTHORITY, doan32(trang_thai.khoa()), &hat_bump];
    if cpi_transfer(token.khoa(), &kho, &seller_x, &authority, amount_x, &hat) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }
    if cpi_close(token.khoa(), &kho, &seller, &authority, &hat) != 0 {
        return cham_dut(loi::CPI_THAT_BAI);
    }
    dong_trang_thai(&trang_thai, &seller)
}

// --------------------------------------- tiện ích ------------------------------------------

/// Lấy bump dùng để ký thay: bản đúng dùng bump chuẩn lưu trong trạng thái; cờ bo_bump lấy từ
/// byte cuối của dữ liệu lệnh (lỗi: tin bump do người gọi cung cấp, không kiểm tính chuẩn).
#[inline(always)]
unsafe fn lay_bump(ts: &ThamSo<9>, du_tt: *const u8) -> u8 {
    #[cfg(feature = "bo_bump")]
    {
        let _ = du_tt;
        return *ts.du_lieu.add(ts.do_dai - 1);
    }
    #[cfg(not(feature = "bo_bump"))]
    {
        let _ = ts;
        *du_tt.add(1)
    }
}

/// Kiểm tài khoản `authority` đúng là PDA chuẩn `pda(["authority", trạng thái], bump)`.
#[inline(always)]
unsafe fn kiem_authority(authority: &TaiKhoan, trang_thai: *const u8, program_id: *const u8, bump: u8) -> u64 {
    let hat_bump = [bump];
    let hat: [&[u8]; 3] = [HAT_AUTHORITY, doan32(trang_thai), &hat_bump];
    let mut pda = [0u8; 32];
    if tao_pda(&hat, program_id, pda.as_mut_ptr()) != 0 {
        return 1;
    }
    if !bang_nhau_32(authority.khoa(), pda.as_ptr()) {
        return loi::SAI_PDA_CHU_QUYEN;
    }
    0
}

/// Đóng một tài khoản do chương trình này sở hữu: dồn lamport về `tới`, rồi (bản đúng) xóa
/// sạch dữ liệu và đánh dấu chưa khởi tạo để chống hồi sinh trong cùng giao dịch. Cờ bo_xoa
/// bỏ bước xóa (lỗi: dữ liệu cũ còn nguyên, tài khoản có thể được dùng lại nếu được nạp tiền).
#[inline(always)]
unsafe fn dong_trang_thai(trang_thai: &TaiKhoan, toi: &TaiKhoan) -> u64 {
    let so_du = *trang_thai.lamport();
    // Cộng có kiểm tràn: chặn số dư người nhận quay vòng về giá trị nhỏ.
    let Some(tong) = (*toi.lamport()).checked_add(so_du) else {
        return cham_dut(loi::TRAN_SO);
    };
    *toi.lamport() = tong;
    *trang_thai.lamport() = 0;
    #[cfg(not(feature = "bo_xoa"))]
    {
        let du = trang_thai.du_lieu();
        let mut i = 0;
        while i < TRANG_THAI_LEN {
            *du.add(i) = 0;
            i += 1;
        }
    }
    0
}

/// Một CPI Transfer (lệnh số 3 của chương trình Token): nguồn -> đích, số lượng, người ký là
/// `authority` (nếu `hat` rỗng) hoặc PDA (nếu `hat` là bộ hạt giống ký thay).
#[inline(always)]
unsafe fn cpi_transfer(
    token: *const u8, nguon: &TaiKhoan, dich: &TaiKhoan, authority: &TaiKhoan, so_luong: u64, hat: &[&[u8]],
) -> u64 {
    let mut du_lieu = [0u8; 9];
    du_lieu[0] = 3; // Transfer
    ghi_u64(du_lieu.as_mut_ptr().add(1), so_luong);
    // authority luôn là người ký của lệnh Transfer: hoặc người ký thật (hat rỗng) hoặc PDA
    // ký thay (hat là bộ hạt giống). Mô tả tài khoản đánh dấu signer trong cả hai trường hợp.
    let mo_ta = [
        MoTaC { khoa: nguon.khoa(), ghi_duoc: true, la_nguoi_ky: false },
        MoTaC { khoa: dich.khoa(), ghi_duoc: true, la_nguoi_ky: false },
        MoTaC { khoa: authority.khoa(), ghi_duoc: false, la_nguoi_ky: true },
    ];
    let thong_tin = [ThongTinC::tu(nguon), ThongTinC::tu(dich), ThongTinC::tu(authority)];
    goi(token, &mo_ta, &du_lieu, &thong_tin, hat)
}

/// Một CPI CloseAccount (lệnh số 9): đóng `kho`, dồn lamport về `toi`, người ký là PDA.
#[inline(always)]
unsafe fn cpi_close(token: *const u8, kho: &TaiKhoan, toi: &TaiKhoan, authority: &TaiKhoan, hat: &[&[u8]]) -> u64 {
    let du_lieu = [9u8];
    let mo_ta = [
        MoTaC { khoa: kho.khoa(), ghi_duoc: true, la_nguoi_ky: false },
        MoTaC { khoa: toi.khoa(), ghi_duoc: true, la_nguoi_ky: false },
        MoTaC { khoa: authority.khoa(), ghi_duoc: false, la_nguoi_ky: true },
    ];
    let thong_tin = [ThongTinC::tu(kho), ThongTinC::tu(toi), ThongTinC::tu(authority)];
    goi(token, &mo_ta, &du_lieu, &thong_tin, hat)
}

/// Dựng `LenhC` và gọi `sol_invoke_signed_c`. `hat` rỗng -> không bộ hạt giống nào (người ký
/// là tài khoản đã đánh dấu signer); `hat` khác rỗng -> một bộ hạt giống để PDA ký thay.
#[inline(always)]
unsafe fn goi(program: *const u8, mo_ta: &[MoTaC], du_lieu: &[u8], thong_tin: &[ThongTinC], hat: &[&[u8]]) -> u64 {
    let lenh = LenhC {
        program_id: program,
        tai_khoan: mo_ta.as_ptr(),
        so_tai_khoan: mo_ta.len() as u64,
        du_lieu: du_lieu.as_ptr(),
        do_dai: du_lieu.len() as u64,
    };
    // một bộ hạt giống = &[&[u8]]; mảng một phần tử trỏ tới nó. `hat` rỗng -> không bộ nào.
    let bo: [&[&[u8]]; 1] = [hat];
    let (bo_ptr, so_bo): (*const u8, u64) = if hat.is_empty() {
        (core::ptr::null(), 0)
    } else {
        (bo.as_ptr() as *const u8, 1)
    };
    sol_invoke_signed_c(
        &lenh as *const LenhC as *const u8,
        thong_tin.as_ptr() as *const u8,
        thong_tin.len() as u64,
        bo_ptr,
        so_bo,
    )
}

#[inline(always)]
unsafe fn tim_pda(trang_thai: *const u8, program_id: *const u8, dia_chi: *mut u8, bump: *mut u8) -> u64 {
    let hat: [&[u8]; 2] = [HAT_AUTHORITY, doan32(trang_thai)];
    sol_try_find_program_address(
        hat.as_ptr() as *const u8, hat.len() as u64, program_id, dia_chi, bump,
    )
}

#[inline(always)]
unsafe fn tao_pda(hat: &[&[u8]], program_id: *const u8, dia_chi: *mut u8) -> u64 {
    sol_create_program_address(hat.as_ptr() as *const u8, hat.len() as u64, program_id, dia_chi)
}

#[inline(always)]
unsafe fn doan32<'a>(p: *const u8) -> &'a [u8] {
    core::slice::from_raw_parts(p, 32)
}

#[inline(always)]
unsafe fn doc_u64(p: *const u8) -> u64 {
    let mut b = [0u8; 8];
    let mut i = 0;
    while i < 8 {
        b[i] = *p.add(i);
        i += 1;
    }
    u64::from_le_bytes(b)
}

#[inline(always)]
unsafe fn ghi_u64(p: *mut u8, v: u64) {
    let b = v.to_le_bytes();
    let mut i = 0;
    while i < 8 {
        *p.add(i) = b[i];
        i += 1;
    }
}

#[inline(always)]
unsafe fn chep32(dich: *mut u8, nguon: *const u8) {
    let mut i = 0;
    while i < 32 {
        *dich.add(i) = *nguon.add(i);
        i += 1;
    }
}

/// Trả về mã lỗi tùy biến. Máy ảo trả giá trị r0 này cho runtime; `InstructionError::from(u64)`
/// (solana-instruction-error) ánh xạ một giá trị không có bit cao (ma < 2^32, không trùng mã
/// builtin) thành `Custom(ma as u32)`. Vì vậy trả thẳng `ma` (1..9) cho `Custom(1)`..`Custom(9)`.
#[inline(always)]
fn cham_dut(ma: u64) -> u64 {
    ma
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
