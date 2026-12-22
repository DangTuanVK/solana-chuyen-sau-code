//! Tiện ích dùng chung cho các ví dụ token của chương 12: khóa cố định, mã hóa dữ liệu lệnh
//! của chương trình Token (p-token, cùng ABI với SPL Token), và giải mã bố cục 82/165 byte.
pub use solana_signer::Signer;
use {solana_keypair::Keypair, solana_pubkey::Pubkey};

/// Địa chỉ cố định của chương trình Token trên mạng chính (Tokenkeg…); dùng cho p-token.
pub const TOKEN_ID: Pubkey = Pubkey::from_str_const("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA");

/// Khóa tất định cho các tài khoản phải ký: hạt giống = SHA-256("ch12-" + ten). Phần Python
/// (`../kich_ban.py`) mô phỏng chữ ký bằng cờ nên dùng địa chỉ `lap()` không có khóa bí mật;
/// ở đây giao dịch được ký thật nên người ký cần cặp khóa.
pub fn khoa(ten: &str) -> Keypair {
    use solana_sha256_hasher_mini::sha256;
    let mut hat = Vec::from(b"ch12-".as_slice());
    hat.extend_from_slice(ten.as_bytes());
    Keypair::new_from_array(sha256(&hat))
}

pub fn dia_chi(ten: &str) -> Pubkey {
    khoa(ten).pubkey()
}

/// SHA-256 32 byte, không kéo thêm phụ thuộc (viết lại; chỉ dùng để sinh khóa ví dụ cố định).
pub mod solana_sha256_hasher_mini {
    pub fn sha256(du_lieu: &[u8]) -> [u8; 32] {
        // hằng số SHA-256
        const K: [u32; 64] = [
            0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
            0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
            0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
            0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
            0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
            0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
            0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
            0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
        let mut h: [u32; 8] = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
        let mut m = du_lieu.to_vec();
        let bit = (m.len() as u64) * 8;
        m.push(0x80);
        while m.len() % 64 != 56 { m.push(0); }
        m.extend_from_slice(&bit.to_be_bytes());
        for khoi in m.chunks(64) {
            let mut w = [0u32; 64];
            for i in 0..16 { w[i] = u32::from_be_bytes([khoi[4*i],khoi[4*i+1],khoi[4*i+2],khoi[4*i+3]]); }
            for i in 16..64 {
                let s0 = w[i-15].rotate_right(7) ^ w[i-15].rotate_right(18) ^ (w[i-15] >> 3);
                let s1 = w[i-2].rotate_right(17) ^ w[i-2].rotate_right(19) ^ (w[i-2] >> 10);
                w[i] = w[i-16].wrapping_add(s0).wrapping_add(w[i-7]).wrapping_add(s1);
            }
            let (mut a,mut b,mut c,mut d,mut e,mut f,mut g,mut hh)=(h[0],h[1],h[2],h[3],h[4],h[5],h[6],h[7]);
            for i in 0..64 {
                let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
                let ch = (e & f) ^ ((!e) & g);
                let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
                let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
                let maj = (a & b) ^ (a & c) ^ (b & c);
                let t2 = s0.wrapping_add(maj);
                hh=g; g=f; f=e; e=d.wrapping_add(t1); d=c; c=b; b=a; a=t1.wrapping_add(t2);
            }
            h[0]=h[0].wrapping_add(a); h[1]=h[1].wrapping_add(b); h[2]=h[2].wrapping_add(c); h[3]=h[3].wrapping_add(d);
            h[4]=h[4].wrapping_add(e); h[5]=h[5].wrapping_add(f); h[6]=h[6].wrapping_add(g); h[7]=h[7].wrapping_add(hh);
        }
        let mut out = [0u8; 32];
        for i in 0..8 { out[4*i..4*i+4].copy_from_slice(&h[i].to_be_bytes()); }
        out
    }
}

// --- Mã hóa dữ liệu lệnh của chương trình Token (discriminant = chỉ số biến thể, repr(u8)) ---
pub fn ix_initialize_mint2(decimals: u8, mint_authority: &Pubkey, freeze_authority: Option<&Pubkey>) -> Vec<u8> {
    let mut d = vec![20u8, decimals];
    d.extend_from_slice(mint_authority.as_ref());
    match freeze_authority { Some(f) => { d.push(1); d.extend_from_slice(f.as_ref()); } None => d.push(0) }
    d
}
pub fn ix_initialize_account3(owner: &Pubkey) -> Vec<u8> {
    let mut d = vec![18u8]; d.extend_from_slice(owner.as_ref()); d
}
pub fn ix_u64(disc: u8, amount: u64) -> Vec<u8> {
    let mut d = vec![disc]; d.extend_from_slice(&amount.to_le_bytes()); d
}
pub fn ix_transfer(amount: u64) -> Vec<u8> { ix_u64(3, amount) }
pub fn ix_approve(amount: u64) -> Vec<u8> { ix_u64(4, amount) }
pub fn ix_mint_to(amount: u64) -> Vec<u8> { ix_u64(7, amount) }
pub fn ix_revoke() -> Vec<u8> { vec![5u8] }
pub fn ix_close_account() -> Vec<u8> { vec![9u8] }
pub fn ix_freeze_account() -> Vec<u8> { vec![10u8] }
pub fn ix_initialize_multisig2(m: u8) -> Vec<u8> { vec![19u8, m] }
/// TransferChecked: disc 12, amount u64, decimals u8.
pub fn ix_transfer_checked(amount: u64, decimals: u8) -> Vec<u8> {
    let mut d = ix_u64(12, amount); d.push(decimals); d
}

// --- Giải mã bố cục tài khoản token 165 byte ---
pub struct TaiKhoanToken<'a>(pub &'a [u8]);
impl<'a> TaiKhoanToken<'a> {
    pub fn mint(&self) -> Pubkey { Pubkey::try_from(&self.0[0..32]).unwrap() }
    pub fn owner(&self) -> Pubkey { Pubkey::try_from(&self.0[32..64]).unwrap() }
    pub fn amount(&self) -> u64 { u64::from_le_bytes(self.0[64..72].try_into().unwrap()) }
    pub fn delegate(&self) -> Option<Pubkey> {
        if u32::from_le_bytes(self.0[72..76].try_into().unwrap()) == 1 { Some(Pubkey::try_from(&self.0[76..108]).unwrap()) } else { None }
    }
    pub fn state(&self) -> u8 { self.0[108] }
    pub fn delegated_amount(&self) -> u64 { u64::from_le_bytes(self.0[121..129].try_into().unwrap()) }
}

/// Địa chỉ 32 byte lặp một giá trị, như `lap()` của ../kich_ban.py (không có khóa bí mật: chỉ
/// dùng cho tài khoản không phải ký).
pub fn lap(b: u8) -> Pubkey {
    Pubkey::new_from_array([b; 32])
}

/// Tên biến thể của `TokenError` theo mã `Custom(n)` (token:pinocchio/interface/src/error.rs).
pub fn ten_loi_token(n: u32) -> &'static str {
    [
        "NotRentExempt", "InsufficientFunds", "InvalidMint", "MintMismatch", "OwnerMismatch",
        "FixedSupply", "AlreadyInUse", "InvalidNumberOfProvidedSigners",
        "InvalidNumberOfRequiredSigners", "UninitializedState", "NativeNotSupported",
        "NonNativeHasBalance", "InvalidInstruction", "InvalidState", "Overflow",
        "AuthorityTypeNotSupported", "MintCannotFreeze", "AccountFrozen", "MintDecimalsMismatch",
        "NonNativeNotSupported",
    ]
    .get(n as usize)
    .copied()
    .unwrap_or("?")
}

/// Đường dẫn các tệp ELF, tính từ thư mục dự án (không in ra kết quả).
pub mod elf {
    const GOC: &str = env!("CARGO_MANIFEST_DIR");
    fn doc(duong: String) -> Vec<u8> {
        std::fs::read(&duong).unwrap_or_else(|e| panic!("không đọc được ELF {}: {e}", duong.rsplit('/').next().unwrap()))
    }
    /// p-token đang chạy trên mạng chính (kèm trong mã nguồn Agave v4.5.0), SBPF v0.
    pub fn p_token() -> Vec<u8> {
        doc(format!("{GOC}/../../../code-solana/agave/program-binaries/src/programs/spl_p_token-1.0.0.so"))
    }
    /// Token-2022 bản 10.0.0 kèm trong mã nguồn Agave v4.5.0, SBPF v0.
    pub fn token_2022() -> Vec<u8> {
        doc(format!("{GOC}/../../../code-solana/agave/program-binaries/src/programs/spl_token_2022-10.0.0.so"))
    }
    fn sbf() -> String {
        format!("{}/target-sbf", std::env::var("SOLANA_TOOLS").expect("hãy source env.sh của solana-tools"))
    }
    /// Chương trình của sách dựng bởi chay.sh: `ky_quy.so`, `ky_quy-<cờ>.so`, `token_gia.so`, `ky_quy_sdk.so`.
    pub fn cua_sach(ten: &str) -> Vec<u8> {
        doc(format!("{}/ch12/{ten}", sbf()))
    }
    /// p-token tự biên dịch từ token:pinocchio/program (SBPF v3); `None` nếu chưa dựng.
    pub fn p_token_tu_dung() -> Option<Vec<u8>> {
        std::fs::read(format!("{}-token/sbpfv3-solana-solana/release/pinocchio_token_program.so", sbf())).ok()
    }
    /// Token-2022 tải từ mạng chính (không nằm trong code/): đường dẫn ở biến TOKEN2022_MAINNET.
    pub fn token_2022_mainnet() -> Option<Vec<u8>> {
        std::fs::read(std::env::var("TOKEN2022_MAINNET").ok()?).ok()
    }
}

// --- Dàn cảnh ký quỹ dùng chung cho ví dụ ky_quy, tan_cong và kiểm thử ---
pub mod kich_ban {
    use super::*;
    use {
        solana_account::ReadableAccount,
        solana_instruction::{AccountMeta, Instruction},
        solana_keypair::Keypair,
        solana_system_interface::instruction as si,
        solana_transaction::Transaction,
        svm_thu::{KetQua, MoiTruong},
    };

    pub fn meta(k: Pubkey, s: bool, w: bool) -> AccountMeta {
        if w { AccountMeta::new(k, s) } else { AccountMeta::new_readonly(k, s) }
    }

    /// Một ván ký quỹ: người bán có 100 X, người mua có 30 Y. Địa chỉ chương trình ký quỹ và hai
    /// mint theo ../kich_ban.py (KY_QUY = 0x4B x 32, MINT_X = 0xC3 x 32, MINT_Y = 0xC4 x 32); các
    /// tài khoản phải ký dùng khóa `khoa(tên)`.
    pub struct Van {
        pub mt: MoiTruong,
        pub escrow: Pubkey,
        pub payer: Keypair,
        pub seller: Keypair,
        pub buyer: Keypair,
        pub mint_auth: Keypair,
        pub mint_x: Pubkey,
        pub mint_y: Pubkey,
        pub seller_x: Pubkey,
        pub seller_y: Pubkey,
        pub buyer_x: Pubkey,
        pub buyer_y: Pubkey,
        pub state: Keypair,
        pub vault: Keypair,
        pub authority: Pubkey,
        pub bump: u8,
    }

    impl Van {
        /// Dựng hai mint, bốn tài khoản token, đúc 100 X cho seller_x và 30 Y cho buyer_y. Chưa
        /// chạy khoi_tao.
        pub fn dung(escrow_elf: &[u8], token_elf: &[u8]) -> Van {
            let mt = MoiTruong::mainnet();
            let escrow = lap(0x4B);
            mt.trien_khai(TOKEN_ID, token_elf);
            mt.trien_khai(escrow, escrow_elf);
            let (payer, seller, buyer) = (khoa("payer"), khoa("nguoi-ban"), khoa("nguoi-mua"));
            for kp in [&payer, &seller, &buyer] {
                mt.nap(kp.pubkey(), 2_000_000_000);
            }
            let state = khoa("trang-thai");
            let vault = khoa("kho");
            let (authority, bump) =
                Pubkey::find_program_address(&[b"authority", state.pubkey().as_ref()], &escrow);
            let v = Van {
                mt, escrow, payer, seller, buyer, mint_auth: khoa("mint-auth"),
                mint_x: lap(0xC3), mint_y: lap(0xC4),
                seller_x: lap(0x0A), seller_y: lap(0x0D), buyer_x: lap(0x0B), buyer_y: lap(0x0C),
                state, vault, authority, bump,
            };
            v.tao_mint(v.mint_x, &v.mint_auth.pubkey());
            v.tao_mint(v.mint_y, &v.mint_auth.pubkey());
            v.tao_tk(v.seller_x, v.mint_x, &v.seller.pubkey());
            v.tao_tk(v.seller_y, v.mint_y, &v.seller.pubkey());
            v.tao_tk(v.buyer_x, v.mint_x, &v.buyer.pubkey());
            v.tao_tk(v.buyer_y, v.mint_y, &v.buyer.pubkey());
            v.duc(v.mint_x, v.seller_x, 100, &v.mint_auth);
            v.duc(v.mint_y, v.buyer_y, 30, &v.mint_auth);
            v
        }

        /// `dung` và chạy khoi_tao (100 X vào kho, giá 30 Y).
        pub fn moi(escrow_elf: &[u8], token_elf: &[u8]) -> Van {
            let v = Self::dung(escrow_elf, token_elf);
            let kq = v.chay(&v.lenh_khoi_tao(), &[&v.state, &v.vault, &v.seller]);
            assert!(kq.trang_thai.is_ok(), "khoi_tao: {:?}", kq.trang_thai);
            v
        }

        /// Thực thi một giao dịch do `payer` trả phí, kèm các chữ ký khác.
        pub fn chay(&self, lenh: &[Instruction], ky: &[&Keypair]) -> KetQua {
            let mut nguoi_ky: Vec<&Keypair> = vec![&self.payer];
            nguoi_ky.extend_from_slice(ky);
            let gd = Transaction::new_signed_with_payer(lenh, Some(&self.payer.pubkey()), &nguoi_ky, self.mt.blockhash);
            self.mt.thuc_thi(vec![gd]).remove(0)
        }

        /// Đặt một tài khoản rỗng do chương trình Token sở hữu ở địa chỉ cho trước (thay cho lệnh
        /// CreateAccount, vì địa chỉ kiểu `lap()` không có khóa bí mật để ký).
        pub fn dat_rong(&self, dia_chi: Pubkey, do_dai: usize, chu: &Pubkey) {
            #[allow(deprecated)]
            let tk = solana_account::AccountSharedData::new(self.mt.rent.minimum_balance(do_dai), do_dai, chu);
            self.mt.dat_tai_khoan(dia_chi, tk);
        }

        /// Mint 6 chữ số thập phân, khởi tạo bằng lệnh InitializeMint2 thật.
        pub fn tao_mint(&self, mint: Pubkey, quyen: &Pubkey) {
            self.dat_rong(mint, 82, &TOKEN_ID);
            let kq = self.chay(&[Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, quyen, Some(quyen)), vec![meta(mint, false, true)])], &[]);
            assert!(kq.trang_thai.is_ok(), "InitializeMint2: {:?}", kq.trang_thai);
        }

        /// Tài khoản token, khởi tạo bằng lệnh InitializeAccount3 thật.
        pub fn tao_tk(&self, tk: Pubkey, mint: Pubkey, chu: &Pubkey) {
            self.dat_rong(tk, 165, &TOKEN_ID);
            let kq = self.chay(&[Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(chu), vec![meta(tk, false, true), meta(mint, false, false)])], &[]);
            assert!(kq.trang_thai.is_ok(), "InitializeAccount3: {:?}", kq.trang_thai);
        }

        pub fn duc(&self, mint: Pubkey, tk: Pubkey, so_luong: u64, quyen: &Keypair) {
            let kq = self.chay(&[Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(so_luong), vec![meta(mint, false, true), meta(tk, false, true), meta(quyen.pubkey(), true, false)])], &[quyen]);
            assert!(kq.trang_thai.is_ok(), "MintTo: {:?}", kq.trang_thai);
        }

        /// Bốn lệnh của giao dịch khoi_tao: tạo trạng thái (114 byte, chủ = ký quỹ), tạo kho (165
        /// byte, chủ = Token), InitializeAccount3 kho với chủ token = PDA, và lệnh khoi_tao.
        pub fn lenh_khoi_tao(&self) -> Vec<Instruction> {
            let mut d = vec![0u8];
            d.extend_from_slice(&30u64.to_le_bytes()); // price_y
            d.extend_from_slice(&100u64.to_le_bytes()); // amount_x
            let r = |n| self.mt.rent.minimum_balance(n);
            vec![
                si::create_account(&self.payer.pubkey(), &self.state.pubkey(), r(114), 114, &self.escrow),
                si::create_account(&self.payer.pubkey(), &self.vault.pubkey(), r(165), 165, &TOKEN_ID),
                Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&self.authority),
                    vec![meta(self.vault.pubkey(), false, true), meta(self.mint_x, false, false)]),
                Instruction::new_with_bytes(self.escrow, &d, vec![
                    meta(self.state.pubkey(), false, true), meta(self.vault.pubkey(), false, true),
                    meta(self.seller.pubkey(), true, false), meta(self.seller_x, false, true),
                    meta(self.mint_y, false, false), meta(TOKEN_ID, false, false),
                ]),
            ]
        }

        /// Lệnh nhan với các tài khoản chuẩn; ví dụ tấn công sửa `accounts` trước khi gửi.
        pub fn lenh_nhan(&self) -> Instruction {
            Instruction::new_with_bytes(self.escrow, &[1u8], vec![
                meta(self.state.pubkey(), false, true), meta(self.vault.pubkey(), false, true),
                meta(self.authority, false, false), meta(self.buyer.pubkey(), true, false),
                meta(self.buyer_y, false, true), meta(self.seller_y, false, true),
                meta(self.buyer_x, false, true), meta(self.seller.pubkey(), false, true),
                meta(TOKEN_ID, false, false),
            ])
        }

        /// Lệnh huy với các tài khoản chuẩn.
        pub fn lenh_huy(&self) -> Instruction {
            Instruction::new_with_bytes(self.escrow, &[2u8], vec![
                meta(self.state.pubkey(), false, true), meta(self.vault.pubkey(), false, true),
                meta(self.authority, false, false), meta(self.seller.pubkey(), true, true),
                meta(self.seller_x, false, true), meta(TOKEN_ID, false, false),
            ])
        }

        /// Số dư token của một tài khoản (0 nếu không còn).
        pub fn so_du(&self, k: &Pubkey) -> u64 {
            self.mt.tai_khoan(k).filter(|t| t.data().len() >= 165).map(|t| TaiKhoanToken(t.data()).amount()).unwrap_or(0)
        }
    }
}

/// Chuỗi kết quả ngắn của một giao dịch: "Ok" hoặc lỗi của SVM.
pub fn ket_cuc(kq: &svm_thu::KetQua) -> String {
    match &kq.trang_thai {
        Ok(()) => "Ok".to_string(),
        Err(e) => format!("{e:?}"),
    }
}
