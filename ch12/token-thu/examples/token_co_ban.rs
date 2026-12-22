//! Quy tắc cơ bản của chương trình Token qua p-token mạng chính trên SVM của Agave v4.5.0:
//! tạo mint X, tài khoản A, B; MintTo 100; Approve D hạn mức 30; D Transfer 30 -> số dư 70,
//! delegate bị xóa; các nhánh lỗi (tên + mã lỗi thật); multisig 2-trong-3 ba trường hợp.
//! Dùng: cargo run --example token_co_ban
use {
    solana_account::ReadableAccount,
    solana_instruction::Instruction,
    solana_pubkey::Pubkey,
    svm_thu::{KetQua, MoiTruong},
    token_thu::{kich_ban::meta, *},
};

fn main() {
    let token = elf::p_token();
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN_ID, &token);
    let payer = khoa("payer");
    mt.nap(payer.pubkey(), 10_000_000_000);

    // Địa chỉ cố định như ../kich_ban.py (số minh họa của sách).
    let mint_x = lap(0xC3);
    let auth = khoa("ban"); // chủ token A = người bán (NGUOI_BAN trong kịch bản)
    let tk_a = lap(0x0A);
    let tk_b = lap(0x0B);
    let delegate = khoa("uy-quyen-d");
    let nguoi_la = khoa("nguoi-la");

    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| -> KetQua {
        let mut nguoi_ky = vec![&payer];
        nguoi_ky.extend_from_slice(ky);
        let gd = solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nguoi_ky, mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };
    let dat_rong = |k: Pubkey, n: usize| {
        #[allow(deprecated)]
        mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN_ID));
    };
    let in_tk = |nhan: &str, k: &Pubkey| {
        let t = mt.tai_khoan(k).unwrap();
        let a = TaiKhoanToken(t.data());
        println!("  {nhan}: amount={} delegate={:?} delegated_amount={} state={}", a.amount(), a.delegate().map(|p| p.to_string()), a.delegated_amount(), a.state());
    };

    println!("# Quy tac co ban cua chuong trinh Token qua p-token mang chinh (spl_p_token-1.0.0.so, SBPF v0)");
    println!("# Dia chi co dinh nhu kich_ban.py. Mint X 6 chu so thap phan.\n");

    // --- Tạo mint X và hai tài khoản A, B (6 chữ số thập phân) ---
    dat_rong(mint_x, 82);
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), Some(&auth.pubkey())), vec![meta(mint_x, false, true)])], &[]).trang_thai.is_ok());
    for (tk, chu) in [(tk_a, &auth), (tk_b, &auth)] {
        dat_rong(tk, 165);
        assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&chu.pubkey()), vec![meta(tk, false, true), meta(mint_x, false, false)])], &[]).trang_thai.is_ok());
    }
    println!("## Vong doi uy quyen (delegate): MintTo 100 -> Approve D han muc 30 -> D Transfer 30");
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(100), vec![meta(mint_x, false, true), meta(tk_a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    in_tk("A sau MintTo 100", &tk_a);
    byte165("A sau MintTo (byte 64..129)", &mt, &tk_a);
    // Approve: [A, delegate, authority]
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_approve(30), vec![meta(tk_a, false, true), meta(delegate.pubkey(), false, false), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    in_tk("A sau Approve D 30", &tk_a);
    byte165("A sau Approve (byte 64..129)", &mt, &tk_a);
    // D Transfer 30: [A, B, delegate]
    let kq = chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(30), vec![meta(tk_a, false, true), meta(tk_b, false, true), meta(delegate.pubkey(), true, false)])], &[&delegate]);
    println!("  D Transfer 30: {} CU={}", ket_cuc(&kq), kq.don_vi_tinh_toan);
    in_tk("A sau D Transfer 30", &tk_a);
    in_tk("B sau D Transfer 30", &tk_b);
    byte165("A sau D Transfer 30 (byte 64..129): delegate bi xoa, delegated_amount=0", &mt, &tk_a);

    // --- Các nhánh lỗi (tên TokenError/ProgramError + mã) ---
    println!("\n## Cac nhanh loi (ten + ma loi that)");
    // Chuẩn bị lại: cấp delegate 30 cho A (A hiện 70).
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_approve(30), vec![meta(tk_a, false, true), meta(delegate.pubkey(), false, false), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    let loi = |ten: &str, lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| {
        let kq = chay(lenh, ky);
        println!("  {ten}: {}", giai_ma_loi(&kq));
    };
    // vượt hạn mức: D chuyển 31 (hạn mức 30)
    loi("D Transfer 31 (vuot han muc 30)", vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(31), vec![meta(tk_a, false, true), meta(tk_b, false, true), meta(delegate.pubkey(), true, false)])], &[&delegate]);
    // sai chủ: người lạ ký Transfer
    loi("Transfer boi NGUOI_LA (sai chu)", vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(1), vec![meta(tk_a, false, true), meta(tk_b, false, true), meta(nguoi_la.pubkey(), true, false)])], &[&nguoi_la]);
    // tài khoản đóng băng: FreezeAccount A rồi Transfer
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_freeze_account(), vec![meta(tk_a, false, true), meta(mint_x, false, false), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    loi("Transfer khi A bi dong bang", vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(1), vec![meta(tk_a, false, true), meta(tk_b, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);
    // ThawAccount để khôi phục
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &vec![11u8], vec![meta(tk_a, false, true), meta(mint_x, false, false), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    // sai mint: tạo mint Y và tài khoản Y, chuyển A(X) -> C(Y)
    let mint_y = lap(0xC4); dat_rong(mint_y, 82);
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint_y, false, true)])], &[]).trang_thai.is_ok());
    let tk_c = lap(0x0E); dat_rong(tk_c, 165);
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(tk_c, false, true), meta(mint_y, false, false)])], &[]).trang_thai.is_ok());
    loi("Transfer A(X) -> C(Y) (sai mint)", vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(1), vec![meta(tk_a, false, true), meta(tk_c, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);

    // --- Multisig 2-trong-3 ---
    println!("\n## Multisig 2-trong-3 (ba khoa KY_1, KY_2, KY_3; A2 do multisig lam chu)");
    let (k1, k2, k3) = (khoa("ky-1"), khoa("ky-2"), khoa("ky-3"));
    let ms = lap(0xE5); dat_rong(ms, 355);
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_multisig2(2),
        vec![meta(ms, false, true), meta(k1.pubkey(), false, false), meta(k2.pubkey(), false, false), meta(k3.pubkey(), false, false)])], &[]).trang_thai.is_ok());
    let tk_a2 = lap(0x1A); dat_rong(tk_a2, 165);
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&ms), vec![meta(tk_a2, false, true), meta(mint_x, false, false)])], &[]).trang_thai.is_ok());
    assert!(chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(50), vec![meta(mint_x, false, true), meta(tk_a2, false, true), meta(auth.pubkey(), true, false)])], &[&auth]).trang_thai.is_ok());
    // multisig Transfer: [A2, B, multisig, signer1, signer2...]
    let ms_transfer = |nhan: &str, kys: Vec<&solana_keypair::Keypair>| {
        let mut m = vec![meta(tk_a2, false, true), meta(tk_b, false, true), meta(ms, false, false)];
        for s in &kys { m.push(meta(s.pubkey(), true, false)); }
        let kq = chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(1), m)], &kys);
        println!("  {nhan}: {}", giai_ma_loi(&kq));
    };
    ms_transfer("KY_1 + KY_2 ky (du 2/3)", vec![&k1, &k2]);
    ms_transfer("chi KY_1 ky (thieu, 1/3)", vec![&k1]);
    ms_transfer("KY_1 + NGUOI_LA ky (NGUOI_LA khong thuoc multisig)", vec![&k1, &nguoi_la]);
}

fn byte165(nhan: &str, mt: &MoiTruong, k: &Pubkey) {
    let t = mt.tai_khoan(k).unwrap();
    let d = t.data();
    println!("  {nhan}: amount[64..72]={:02x?} delegate_tag[72..76]={:02x?} delegate[76..108]={:02x?} delegated[121..129]={:02x?}",
        &d[64..72], &d[72..76], &d[76..108], &d[121..129]);
}

fn giai_ma_loi(kq: &KetQua) -> String {
    match &kq.trang_thai {
        Ok(()) => "Ok (thanh cong)".into(),
        Err(solana_transaction_error::TransactionError::InstructionError(_, e)) => {
            use solana_instruction_error::InstructionError as IE;
            match e {
                IE::Custom(n) => format!("TokenError::{} (Custom({n}))", ten_loi_token(*n)),
                khac => format!("{khac:?}"),
            }
        }
        Err(e) => format!("{e:?}"),
    }
}
