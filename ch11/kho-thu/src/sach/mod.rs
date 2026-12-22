//! Mã của sách cho chương 11: dữ liệu ví dụ dùng chung (ba tài khoản A, B, C), hàm in và các ví
//! dụ. Mỗi ví dụ là một hàm `chay(&mut String)` ghi văn bản tất định (trừ dòng có nhãn `[do]`);
//! `examples/ch11/main.rs` in văn bản đó, `tests/ch11.rs` khẳng định lại các con số chính.
use {
    solana_account::{Account, AccountSharedData},
    solana_pubkey::Pubkey,
    std::{path::PathBuf, str::FromStr},
};

pub mod ba_tang;
pub mod bam_bank;
pub mod bam_tai_khoan;
pub mod ban_chup;
pub mod ban_ghi;
pub mod doi_chieu;
pub mod lthash;
pub mod thu_nho;

/// Token program (chủ sở hữu của B và C).
pub const TOKEN: &str = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";

pub fn token_program() -> Pubkey {
    Pubkey::from_str(TOKEN).unwrap()
}

/// Địa chỉ cố định của ví dụ: 32 byte cùng giá trị.
pub fn khoa(b: u8) -> Pubkey {
    Pubkey::new_from_array([b; 32])
}
pub fn khoa_a() -> Pubkey {
    khoa(0xA1)
}
pub fn khoa_b() -> Pubkey {
    khoa(0xB2)
}
pub fn khoa_c() -> Pubkey {
    khoa(0xC3)
}

/// Tài khoản với `executable = false`, `rent_epoch = u64::MAX`.
pub fn tk(lamports: u64, data: Vec<u8>, owner: Pubkey) -> AccountSharedData {
    AccountSharedData::from(Account {
        lamports,
        data,
        owner,
        executable: false,
        rent_epoch: u64::MAX,
    })
}

/// Dữ liệu của B: 165 byte, byte thứ i = i mod 251.
pub fn du_lieu_b() -> Vec<u8> {
    (0..165u32).map(|i| (i % 251) as u8).collect()
}
/// Dữ liệu của C: 82 byte, byte thứ i = (7 i) mod 251.
pub fn du_lieu_c() -> Vec<u8> {
    (0..82u32).map(|i| ((7 * i) % 251) as u8).collect()
}

pub const LAMPORT_A: u64 = 5_000_000_000;
pub const LAMPORT_B: u64 = 2_039_280;
pub const LAMPORT_C: u64 = 1_461_600;

/// Ba tài khoản ở slot 10: A (System, 0 byte), B (Token, 165 byte), C (Token, 82 byte).
pub fn abc() -> [(Pubkey, AccountSharedData); 3] {
    [
        (khoa_a(), tk(LAMPORT_A, vec![], Pubkey::default())),
        (khoa_b(), tk(LAMPORT_B, du_lieu_b(), token_program())),
        (khoa_c(), tk(LAMPORT_C, du_lieu_c(), token_program())),
    ]
}

/// B với byte dữ liệu đầu đổi thành `byte_dau`.
pub fn ba_tang_b(byte_dau: u8) -> AccountSharedData {
    let mut d = du_lieu_b();
    d[0] = byte_dau;
    tk(LAMPORT_B, d, token_program())
}

pub fn ten(pk: &Pubkey) -> &'static str {
    if *pk == khoa_a() {
        "A"
    } else if *pk == khoa_b() {
        "B"
    } else if *pk == khoa_c() {
        "C"
    } else {
        "?"
    }
}

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Số nguyên có dấu chấm ngăn nghìn (kiểu viết của sách).
pub fn so(n: u64) -> String {
    let s = n.to_string();
    let mut out = String::new();
    for (i, ch) in s.chars().enumerate() {
        if i > 0 && (s.len() - i) % 3 == 0 {
            out.push('.');
        }
        out.push(ch);
    }
    out
}

/// Gốc thư mục tạm: biến môi trường KHO_THU_TMP (moi-truong.sh đặt), nếu thiếu thì thư mục tạm
/// của hệ thống.
pub fn goc_tam() -> PathBuf {
    std::env::var_os("KHO_THU_TMP")
        .map(PathBuf::from)
        .unwrap_or_else(std::env::temp_dir)
}

/// Tạo mới (xóa nếu đã có) thư mục `<tmp>/kho-thu-<ten>`. Xóa bằng std::fs, không dùng
/// agave_fs::dirs::remove_dir_all (hàm đó đòi io_uring).
pub fn thu_muc_tam(ten: &str) -> PathBuf {
    let p = goc_tam().join(format!("kho-thu-{ten}"));
    let _ = std::fs::remove_dir_all(&p);
    std::fs::create_dir_all(&p).unwrap();
    p.canonicalize().unwrap()
}

/// Xóa thư mục tạm của một ví dụ (gọi sau khi mọi AccountsDb/Bank dùng thư mục đã bị hủy).
pub fn don_tam(ten: &str) {
    let _ = std::fs::remove_dir_all(goc_tam().join(format!("kho-thu-{ten}")));
}

/// Đường dẫn rút gọn để in: thay gốc thư mục tạm bằng `<tmp>`.
pub fn rut_gon(p: &std::path::Path) -> String {
    let goc = goc_tam().canonicalize().unwrap_or_else(|_| goc_tam());
    match p.strip_prefix(&goc) {
        Ok(r) => format!("<tmp>/{}", r.display()),
        Err(_) => format!("<tmp>/…/{}", p.file_name().unwrap().to_string_lossy()),
    }
}

pub const DANH_SACH: [&str; 7] = [
    "lthash",
    "bam_tai_khoan",
    "ban_ghi",
    "ba_tang",
    "bam_bank",
    "thu_nho",
    "ban_chup",
];

/// Chạy một ví dụ theo tên, trả về văn bản kết quả.
pub fn chay(ten: &str) -> Option<String> {
    let mut o = String::new();
    match ten {
        "lthash" => lthash::chay(&mut o),
        "bam_tai_khoan" => bam_tai_khoan::chay(&mut o),
        "ban_ghi" => ban_ghi::chay(&mut o),
        "ba_tang" => ba_tang::chay(&mut o),
        "bam_bank" => bam_bank::chay(&mut o),
        "thu_nho" => thu_nho::chay(&mut o),
        "ban_chup" => ban_chup::chay(&mut o),
        _ => return None,
    }
    Some(o)
}
