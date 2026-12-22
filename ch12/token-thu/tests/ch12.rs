//! Kiểm thử chương 12: khẳng định lại các con số chính của ví dụ token và ký quỹ bằng cách chạy
//! lại trên SVM thật của Agave v4.5.0 với p-token mạng chính. ELF chương trình ký quỹ (bản đúng
//! và các bản lỗi) lấy từ $SOLANA_TOOLS/target-sbf/ch12/ do chay.sh dựng trước.
use {
    solana_account::ReadableAccount,
    solana_instruction::Instruction,
    solana_pubkey::Pubkey,
    svm_thu::{KetQua, MoiTruong},
    token_thu::{kich_ban::{meta, Van}, *},
};

fn ptoken() -> Vec<u8> { elf::p_token() }
fn cu_token(kq: &KetQua) -> u64 {
    kq.nhat_ky.iter().filter(|d| !d.contains("invoke [1]")).find_map(|d| {
        d.find("consumed ").map(|i| d[i + 9..].chars().take_while(|c| c.is_ascii_digit()).collect::<String>().parse().unwrap())
    }).unwrap()
}
fn ma_custom(kq: &KetQua) -> Option<u32> {
    match &kq.trang_thai {
        Err(solana_transaction_error::TransactionError::InstructionError(_, solana_instruction_error::InstructionError::Custom(n))) => Some(*n),
        _ => None,
    }
}

// --- p-token cơ bản ---
#[test]
fn transfer_cu_khop_simd_0266() {
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN_ID, &ptoken());
    let payer = khoa("payer"); mt.nap(payer.pubkey(), 10_000_000_000);
    let (mint, auth, a, b) = (lap(0xC3), khoa("ban"), lap(0x0A), lap(0x0B));
    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        mt.thuc_thi(vec![solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash)]).remove(0)
    };
    let dat = |k, n| { #[allow(deprecated)] mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN_ID)); };
    dat(mint, 82);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint, false, true)])], &[]);
    for t in [a, b] { dat(t, 165); chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(t, false, true), meta(mint, false, false)])], &[]); }
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(100), vec![meta(mint, false, true), meta(a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
    let kq = chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(1), vec![meta(a, false, true), meta(b, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
    assert!(kq.trang_thai.is_ok());
    assert_eq!(cu_token(&kq), 76, "Transfer CU phải khớp SIMD-0266");
}

#[test]
fn delegate_bi_xoa_sau_khi_chuyen_het_han_muc() {
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN_ID, &ptoken());
    let payer = khoa("payer"); mt.nap(payer.pubkey(), 10_000_000_000);
    let (mint, auth, a, b, d) = (lap(0xC3), khoa("ban"), lap(0x0A), lap(0x0B), khoa("uy-quyen-d"));
    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        mt.thuc_thi(vec![solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash)]).remove(0)
    };
    let dat = |k, n| { #[allow(deprecated)] mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN_ID)); };
    dat(mint, 82);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint, false, true)])], &[]);
    for t in [a, b] { dat(t, 165); chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(t, false, true), meta(mint, false, false)])], &[]); }
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(100), vec![meta(mint, false, true), meta(a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_approve(30), vec![meta(a, false, true), meta(d.pubkey(), false, false), meta(auth.pubkey(), true, false)])], &[&auth]);
    let ta = mt.tai_khoan(&a).unwrap();
    assert_eq!(TaiKhoanToken(ta.data()).delegated_amount(), 30);
    assert_eq!(TaiKhoanToken(ta.data()).delegate(), Some(d.pubkey()));
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(30), vec![meta(a, false, true), meta(b, false, true), meta(d.pubkey(), true, false)])], &[&d]);
    let ta = mt.tai_khoan(&a).unwrap();
    let acc = TaiKhoanToken(ta.data());
    assert_eq!(acc.amount(), 70);
    assert_eq!(acc.delegated_amount(), 0);
    assert_eq!(acc.delegate(), None, "delegate phải bị xóa");
}

#[test]
fn delegate_vuot_han_muc_insufficient_funds() {
    let (mt, payer, mint, auth, a, b, d) = chuan_bi_delegate();
    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        mt.thuc_thi(vec![solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash)]).remove(0)
    };
    let _ = (mint, b);
    let kq = chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(31), vec![meta(a, false, true), meta(b, false, true), meta(d.pubkey(), true, false)])], &[&d]);
    assert_eq!(ma_custom(&kq), Some(1), "InsufficientFunds (vượt hạn mức)");
    let _ = auth;
}

fn chuan_bi_delegate() -> (MoiTruong, solana_keypair::Keypair, Pubkey, solana_keypair::Keypair, Pubkey, Pubkey, solana_keypair::Keypair) {
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN_ID, &ptoken());
    let payer = khoa("payer"); mt.nap(payer.pubkey(), 10_000_000_000);
    let (mint, auth, a, b, d) = (lap(0xC3), khoa("ban"), lap(0x0A), lap(0x0B), khoa("uy-quyen-d"));
    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        mt.thuc_thi(vec![solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash)]).remove(0)
    };
    let dat = |k, n| { #[allow(deprecated)] mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN_ID)); };
    dat(mint, 82);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint, false, true)])], &[]);
    for t in [a, b] { dat(t, 165); chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(t, false, true), meta(mint, false, false)])], &[]); }
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(100), vec![meta(mint, false, true), meta(a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_approve(30), vec![meta(a, false, true), meta(d.pubkey(), false, false), meta(auth.pubkey(), true, false)])], &[&auth]);
    (mt, payer, mint, auth, a, b, d)
}

// --- Chương trình ký quỹ: bản đúng ---
#[test]
fn ky_quy_khoi_tao_nhan_chuyen_dung_token() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    assert_eq!(v.so_du(&v.vault.pubkey()), 100, "kho giữ 100 X sau khoi_tao");
    assert_eq!(v.so_du(&v.seller_x), 0);
    let kq = v.chay(&[v.lenh_nhan()], &[&v.buyer]);
    assert!(kq.trang_thai.is_ok(), "{:?}", kq.trang_thai);
    assert_eq!(v.so_du(&v.buyer_x), 100, "người mua nhận 100 X");
    assert_eq!(v.so_du(&v.seller_y), 30, "người bán nhận 30 Y");
    assert!(v.mt.tai_khoan(&v.vault.pubkey()).is_none(), "kho đã đóng");
    assert!(v.mt.tai_khoan(&v.state.pubkey()).is_none(), "trạng thái đã đóng");
}

#[test]
fn ky_quy_huy_tra_lai_nguoi_ban() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let kq = v.chay(&[v.lenh_huy()], &[&v.seller]);
    assert!(kq.trang_thai.is_ok(), "{:?}", kq.trang_thai);
    assert_eq!(v.so_du(&v.seller_x), 100, "người bán lấy lại 100 X");
    assert!(v.mt.tai_khoan(&v.vault.pubkey()).is_none());
    assert!(v.mt.tai_khoan(&v.state.pubkey()).is_none());
}

#[test]
fn ky_quy_nhan_co_3_lenh_trong_do_cao_2() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    v.chay(&[v.lenh_nhan()], &[&v.buyer]);
    let lo = svm_thu::lenh_trong::lo_cuoi();
    let ds = &lo[0];
    assert_eq!(ds.len(), 3, "nhan sinh 3 CPI");
    assert!(ds.iter().all(|l| l.do_cao == 2), "mọi CPI ở độ cao 2");
    assert_eq!(ds[2].du_lieu[0], 9, "CPI cuối là CloseAccount");
}

// --- Chương trình ký quỹ: bản đúng chặn mọi biến thể tấn công ---
#[test]
fn tan_cong_quan_he_bi_chan_tren_ban_dung() {
    // Người mua trả bằng mint Z vô giá trị: bản đúng trả Custom(10).
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let (mint_z, buyer_z, gia_sy) = (lap(0x5A), lap(0x5B), lap(0x5C));
    v.tao_mint(mint_z, &v.buyer.pubkey());
    v.tao_tk(buyer_z, mint_z, &v.buyer.pubkey());
    v.tao_tk(gia_sy, mint_z, &v.buyer.pubkey());
    v.duc(mint_z, buyer_z, 30, &v.buyer);
    let mut ix = v.lenh_nhan();
    ix.accounts[4].pubkey = buyer_z;
    ix.accounts[5].pubkey = gia_sy;
    let kq = v.chay(&[ix], &[&v.buyer]);
    assert_eq!(ma_custom(&kq), Some(10), "bản đúng chặn seller_y sai quan hệ");
    assert_eq!(v.so_du(&v.buyer_x), 0, "không rò rỉ X");
}

#[test]
fn tan_cong_quan_he_thanh_cong_tren_ban_loi() {
    // Cùng khai thác trên bản lỗi bo_quan_he: thành công, người mua nhận 100 X trả 30 Z vô giá trị.
    let v = Van::moi(&elf::cua_sach("ky_quy-bo_quan_he.so"), &ptoken());
    let (mint_z, buyer_z, gia_sy) = (lap(0x5A), lap(0x5B), lap(0x5C));
    v.tao_mint(mint_z, &v.buyer.pubkey());
    v.tao_tk(buyer_z, mint_z, &v.buyer.pubkey());
    v.tao_tk(gia_sy, mint_z, &v.buyer.pubkey());
    v.duc(mint_z, buyer_z, 30, &v.buyer);
    let mut ix = v.lenh_nhan();
    ix.accounts[4].pubkey = buyer_z;
    ix.accounts[5].pubkey = gia_sy;
    let kq = v.chay(&[ix], &[&v.buyer]);
    assert!(kq.trang_thai.is_ok(), "bản lỗi phải cho khai thác: {:?}", kq.trang_thai);
    assert_eq!(v.so_du(&v.buyer_x), 100, "kẻ gian nhận 100 X");
    assert_eq!(v.so_du(&v.seller_y), 0, "người bán không nhận Y thật");
}

#[test]
fn tan_cong_chu_ky_bi_chan_tren_ban_dung() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let attacker_x = lap(0x6A);
    v.tao_tk(attacker_x, v.mint_x, &v.buyer.pubkey());
    let mut ix = v.lenh_huy();
    ix.accounts[3].is_signer = false;
    ix.accounts[4].pubkey = attacker_x;
    let kq = v.chay(&[ix], &[]);
    assert_eq!(ma_custom(&kq), Some(1), "bản đúng đòi chữ ký người bán");
    assert_eq!(v.so_du(&attacker_x), 0);
}

#[test]
fn tan_cong_chu_ky_thanh_cong_tren_ban_loi() {
    let v = Van::moi(&elf::cua_sach("ky_quy-bo_chu_ky.so"), &ptoken());
    let attacker_x = lap(0x6A);
    v.tao_tk(attacker_x, v.mint_x, &v.buyer.pubkey());
    let mut ix = v.lenh_huy();
    ix.accounts[3].is_signer = false;
    ix.accounts[4].pubkey = attacker_x;
    let kq = v.chay(&[ix], &[]);
    assert!(kq.trang_thai.is_ok());
    assert_eq!(v.so_du(&attacker_x), 100, "kẻ gian rút 100 X không cần chữ ký");
}

#[test]
fn tan_cong_cpi_bi_chan_tren_ban_dung() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    v.mt.trien_khai(lap(0x6F), &elf::cua_sach("token_gia.so"));
    let mut ix = v.lenh_huy();
    ix.accounts[5].pubkey = lap(0x6F);
    let kq = v.chay(&[ix], &[&v.seller]);
    assert_eq!(ma_custom(&kq), Some(7), "bản đúng kiểm chương trình đích CPI");
}

#[test]
fn tan_cong_bump_bi_chan_tren_ban_dung() {
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let bump_khac = (0..v.bump).rev().find(|b| Pubkey::create_program_address(&[b"authority", v.state.pubkey().as_ref(), &[*b]], &v.escrow).is_ok()).unwrap();
    let auth_khac = Pubkey::create_program_address(&[b"authority", v.state.pubkey().as_ref(), &[bump_khac]], &v.escrow).unwrap();
    let mut ix = v.lenh_huy();
    ix.data = vec![2u8, bump_khac];
    ix.accounts[2].pubkey = auth_khac;
    let kq = v.chay(&[ix], &[&v.seller]);
    assert_eq!(ma_custom(&kq), Some(6), "bản đúng dùng bump chuẩn, chặn authority phi chuẩn");
}

#[test]
fn tan_cong_xoa_ban_dung_xoa_du_lieu() {
    use token_thu::Signer;
    let v = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let huy = v.lenh_huy();
    let nap = solana_system_interface::instruction::transfer(&v.payer.pubkey(), &v.state.pubkey(), 1_000_000);
    let kq = v.chay(&[huy, nap], &[&v.seller]);
    assert!(kq.trang_thai.is_ok());
    let tt = v.mt.tai_khoan(&v.state.pubkey()).expect("state được nạp lại");
    assert_eq!(tt.data()[0], 0, "bản đúng xóa byte init -> không hồi sinh");
}

#[test]
fn tan_cong_xoa_ban_loi_giu_du_lieu() {
    use token_thu::Signer;
    let v = Van::moi(&elf::cua_sach("ky_quy-bo_xoa.so"), &ptoken());
    let huy = v.lenh_huy();
    let nap = solana_system_interface::instruction::transfer(&v.payer.pubkey(), &v.state.pubkey(), 1_000_000);
    let kq = v.chay(&[huy, nap], &[&v.seller]);
    assert!(kq.trang_thai.is_ok());
    let tt = v.mt.tai_khoan(&v.state.pubkey()).unwrap();
    assert_eq!(tt.data()[0], 1, "bản lỗi giữ init=1 -> hồi sinh");
}

// --- Bản SDK của chương trình ký quỹ (entrypoint! + AccountInfo) ---
#[test]
fn ky_quy_sdk_cung_ket_qua_va_ton_cu_hon() {
    let v = Van::moi(&elf::cua_sach("ky_quy_sdk.so"), &ptoken());
    let kq = v.chay(&[v.lenh_nhan()], &[&v.buyer]);
    assert!(kq.trang_thai.is_ok(), "{:?}", kq.trang_thai);
    assert_eq!((v.so_du(&v.buyer_x), v.so_du(&v.seller_y)), (100, 30));
    assert!(v.mt.tai_khoan(&v.state.pubkey()).is_none() && v.mt.tai_khoan(&v.vault.pubkey()).is_none());
    assert_eq!(kq.don_vi_tinh_toan, 8843, "CU nhan của bản SDK");
    let w = Van::moi(&elf::cua_sach("ky_quy.so"), &ptoken());
    let kq2 = w.chay(&[w.lenh_nhan()], &[&w.buyer]);
    assert_eq!(kq2.don_vi_tinh_toan, 6413, "CU nhan của bản no_std");
}

#[test]
fn ky_quy_sdk_chan_tan_cong_quan_he_va_chu_ky() {
    let v = Van::moi(&elf::cua_sach("ky_quy_sdk.so"), &ptoken());
    let (mint_z, buyer_z, gia_sy) = (lap(0x5A), lap(0x5B), lap(0x5C));
    v.tao_mint(mint_z, &v.buyer.pubkey());
    v.tao_tk(buyer_z, mint_z, &v.buyer.pubkey());
    v.tao_tk(gia_sy, mint_z, &v.buyer.pubkey());
    v.duc(mint_z, buyer_z, 30, &v.buyer);
    let mut ix = v.lenh_nhan();
    ix.accounts[4].pubkey = buyer_z;
    ix.accounts[5].pubkey = gia_sy;
    assert_eq!(ma_custom(&v.chay(&[ix], &[&v.buyer])), Some(10));
    let mut ix = v.lenh_huy();
    ix.accounts[3].is_signer = false;
    assert_eq!(ma_custom(&v.chay(&[ix], &[])), Some(1));
}
