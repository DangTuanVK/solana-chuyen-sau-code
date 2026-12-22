//! Kịch bản ký quỹ đầy đủ trên SVM của Agave v4.5.0 với p-token của mạng chính: khoi_tao -> nhan
//! và khoi_tao -> huy. In số dư mọi tài khoản trước/sau, CU từng lệnh, kích thước ELF, nhật ký
//! chương trình, lệnh trong (inner instructions) và độ cao ngăn xếp lệnh của CPI.
//! Dùng: cargo run --example ky_quy [-- mot]   ("mot": chỉ chạy khoi_tao -> nhan, cho vet_token.sh)
use {
    solana_account::ReadableAccount,
    solana_pubkey::Pubkey,
    svm_thu::{lenh_trong, KetQua},
    token_thu::{kich_ban::Van, *},
};

/// Phép kiểm của từng lệnh theo đúng thứ tự trong ../../chuong-trinh/ky-quy/src/lib.rs.
const PHEP_KIEM: &[(&str, &[(u32, &str, &str)])] = &[
    ("khoi_tao", &[
        (8, "THIEU_TAI_KHOAN", "it hon 6 tai khoan hoac du lieu lenh ngan hon 17 byte"),
        (1, "NGUOI_BAN_CHUA_KY", "seller khong ky"),
        (2, "CHU_SO_HUU_TRANG_THAI", "trang thai khong do chuong trinh ky quy so huu [co bo_owner]"),
        (7, "SAI_CHUONG_TRINH_TOKEN", "tai khoan chuong trinh token khac Tokenkeg [co bo_cpi]"),
        (11, "SAI_DO_DAI_TRANG_THAI", "trang thai khong dai 114 byte"),
        (3, "DA_KHOI_TAO", "byte init cua trang thai khac 0"),
        (10, "SAI_TAI_KHOAN_NHAN", "kho khong do Token so huu hoac khong dai 165 byte [co bo_owner]"),
        (10, "SAI_TAI_KHOAN_NHAN", "mint Y khong do Token so huu hoac khong dai 82 byte"),
        (6, "SAI_PDA_CHU_QUYEN", "khong tim duoc PDA [\"authority\", trang thai]"),
        (6, "SAI_PDA_CHU_QUYEN", "chu token cua kho khac PDA chuan [co bo_quan_he]"),
    ]),
    ("nhan", &[
        (8, "THIEU_TAI_KHOAN", "it hon 9 tai khoan"),
        (2, "CHU_SO_HUU_TRANG_THAI", "trang thai khong do chuong trinh ky quy so huu [co bo_owner]"),
        (11, "SAI_DO_DAI_TRANG_THAI", "trang thai khong dai 114 byte"),
        (4, "CHUA_KHOI_TAO", "byte init khac 1"),
        (7, "SAI_CHUONG_TRINH_TOKEN", "tai khoan chuong trinh token khac Tokenkeg [co bo_cpi]"),
        (5, "SAI_NGUOI_BAN", "seller khac nguoi ban ghi trong trang thai"),
        (10, "SAI_TAI_KHOAN_NHAN", "(a) seller_y khong do Token so huu hoac khong dai 165 byte"),
        (10, "SAI_TAI_KHOAN_NHAN", "kho khong do Token so huu hoac khong dai 165 byte [co bo_owner]"),
        (10, "SAI_TAI_KHOAN_NHAN", "(b) mint cua seller_y khac mint Y trong trang thai [co bo_quan_he]"),
        (10, "SAI_TAI_KHOAN_NHAN", "(c) chu token cua seller_y khac nguoi ban [co bo_quan_he]"),
        (10, "SAI_TAI_KHOAN_NHAN", "mint cua kho khac mint X trong trang thai [co bo_quan_he]"),
        (6, "SAI_PDA_CHU_QUYEN", "authority khac PDA dan tu bump luu trong trang thai [co bo_bump: bump lay tu du lieu lenh]"),
        (12, "TRAN_SO", "cong lamport khi dong trang thai bi tran"),
    ]),
    ("huy", &[
        (8, "THIEU_TAI_KHOAN", "it hon 6 tai khoan"),
        (2, "CHU_SO_HUU_TRANG_THAI", "trang thai khong do chuong trinh ky quy so huu [co bo_owner]"),
        (11, "SAI_DO_DAI_TRANG_THAI", "trang thai khong dai 114 byte"),
        (4, "CHUA_KHOI_TAO", "byte init khac 1"),
        (1, "NGUOI_BAN_CHUA_KY", "seller khong ky [co bo_chu_ky]"),
        (5, "SAI_NGUOI_BAN", "seller khac nguoi ban ghi trong trang thai"),
        (7, "SAI_CHUONG_TRINH_TOKEN", "tai khoan chuong trinh token khac Tokenkeg [co bo_cpi]"),
        (10, "SAI_TAI_KHOAN_NHAN", "kho khong do Token so huu hoac khong dai 165 byte [co bo_owner]"),
        (10, "SAI_TAI_KHOAN_NHAN", "mint cua kho khac mint X trong trang thai [co bo_quan_he]"),
        (6, "SAI_PDA_CHU_QUYEN", "authority khac PDA dan tu bump luu trong trang thai [co bo_bump]"),
        (12, "TRAN_SO", "cong lamport khi dong trang thai bi tran"),
    ]),
];

fn main() {
    let mot = std::env::args().nth(1).as_deref() == Some("mot");
    let (elf_kq, elf_token) = (elf::cua_sach("ky_quy.so"), elf::p_token());
    if mot {
        let v = Van::moi(&elf_kq, &elf_token);
        let kq = v.chay(&[v.lenh_nhan()], &[&v.buyer]);
        println!("nhan: {} CU={}", ket_cuc(&kq), kq.don_vi_tinh_toan);
        return;
    }
    println!("# Chuong trinh ky quy (code/chuong-trinh/ky-quy, no_std, SBPF v3) tren SVM cua Agave v4.5.0");
    println!("# cung p-token cua mang chinh (spl_p_token-1.0.0.so, {} byte, SBPF v0). So lieu: nguoi ban khoa 100 X, gia 30 Y.", elf_token.len());
    println!("ky_quy.so: {} byte", elf_kq.len());
    println!("## Phep kiem cua tung lenh, theo thu tu trong ma (ma loi tra ve la Custom(n))");
    for (lenh, ds) in PHEP_KIEM {
        println!("{lenh}:");
        for (i, (ma, ten, mo_ta)) in ds.iter().enumerate() {
            println!("  {:>2}. Custom({ma:>2}) {ten:<24} {mo_ta}", i + 1);
        }
    }
    println!("  (loi cua mot CPI khong quay ve chuong trinh: may ao dung va lenh nhan loi cua chuong trinh duoc goi;");
    println!("   ma Custom(9) CPI_THAT_BAI chi de phong syscall tra khac 0)");
    for kich_ban in ["nhan", "huy"] {
        chay(&elf_kq, &elf_token, kich_ban);
    }
}

fn chay(elf_kq: &[u8], elf_token: &[u8], kich_ban: &str) {
    let v = Van::dung(elf_kq, elf_token);
    println!("\n## Kich ban khoi_tao -> {kich_ban}");
    println!("chuong trinh ky quy = {} (0x4B x 32, nhu kich_ban.py)", v.escrow);
    println!("nguoi ban = {} ; nguoi mua = {}", v.seller.pubkey(), v.buyer.pubkey());
    println!("trang thai = {} ; kho = {}", v.state.pubkey(), v.vault.pubkey());
    println!("PDA chu quyen = PDA([\"authority\", trang thai], ky quy) = {} (bump {})", v.authority, v.bump);
    let ten = |v: &Van| vec![
        ("seller_x", v.seller_x), ("kho", v.vault.pubkey()), ("buyer_x", v.buyer_x),
        ("seller_y", v.seller_y), ("buyer_y", v.buyer_y),
    ];
    let lam = |v: &Van| vec![("nguoi ban", v.seller.pubkey()), ("nguoi mua", v.buyer.pubkey()), ("payer", v.payer.pubkey()), ("trang thai", v.state.pubkey()), ("kho", v.vault.pubkey())];
    in_so_du(&v, "truoc khoi_tao", &ten(&v), &lam(&v));
    let kq = v.chay(&v.lenh_khoi_tao(), &[&v.state, &v.vault, &v.seller]);
    bao_cao(&v, "khoi_tao (giao dich 4 lenh: CreateAccount x2, InitializeAccount3, khoi_tao)", &kq);
    in_so_du(&v, "sau khoi_tao", &ten(&v), &lam(&v));
    let tt = v.mt.tai_khoan(&v.state.pubkey()).unwrap();
    let d = tt.data();
    println!("  trang thai (114 byte): init={} bump={} nguoi_ban={} mint_x={} mint_y={} price_y={} amount_x={}",
        d[0], d[1], Pubkey::try_from(&d[2..34]).unwrap(), Pubkey::try_from(&d[34..66]).unwrap(),
        Pubkey::try_from(&d[66..98]).unwrap(), u64::from_le_bytes(d[98..106].try_into().unwrap()),
        u64::from_le_bytes(d[106..114].try_into().unwrap()));
    let kq = if kich_ban == "nhan" {
        v.chay(&[v.lenh_nhan()], &[&v.buyer])
    } else {
        v.chay(&[v.lenh_huy()], &[&v.seller])
    };
    bao_cao(&v, kich_ban, &kq);
    in_so_du(&v, &format!("sau {kich_ban}"), &ten(&v), &lam(&v));
    println!("  kho con trong trang thai chuoi: {} ; trang thai con: {}",
        v.mt.tai_khoan(&v.vault.pubkey()).is_some(), v.mt.tai_khoan(&v.state.pubkey()).is_some());
}

fn in_so_du(v: &Van, nhan: &str, token: &[(&str, Pubkey)], lamport: &[(&str, Pubkey)]) {
    print!("  token [{nhan}]:");
    for (ten, k) in token {
        print!(" {ten}={}", v.so_du(k));
    }
    print!("\n  lamport [{nhan}]:");
    for (ten, k) in lamport {
        print!(" {ten}={}", v.mt.so_du(k));
    }
    println!();
}

fn bao_cao(v: &Van, ten: &str, kq: &KetQua) {
    println!("  [{ten}] {} ; CU={} ; phi={} lamport ; tai khoan nap={} byte", ket_cuc(kq), kq.don_vi_tinh_toan, kq.phi.transaction_fee(), kq.kich_thuoc_tai_khoan_nap);
    let lo = lenh_trong::lo_cuoi();
    let ds = lo.first().cloned().unwrap_or_default();
    let cao = ds.iter().map(|l| l.do_cao).max().unwrap_or(1);
    println!("    lenh trong: {} ; do cao ngan xep lenh lon nhat: {cao} (lenh muc giao dich = 1)", ds.len());
    let ten_lenh = |b: u8| match b { 3 => "Transfer", 9 => "CloseAccount", 18 => "InitializeAccount3", _ => "?" };
    for l in &ds {
        let so = if l.du_lieu.len() == 9 { format!(" so luong {}", u64::from_le_bytes(l.du_lieu[1..9].try_into().unwrap())) } else { String::new() };
        println!("    - sinh boi lenh {} ; do cao {} ; Token.{}{so} ; {} tai khoan ; du lieu {:02x?}", l.lenh_ngoai, l.do_cao, ten_lenh(l.du_lieu[0]), l.tai_khoan.len(), l.du_lieu);
    }
    let _ = v;
    for d in &kq.nhat_ky {
        println!("    | {d}");
    }
}
