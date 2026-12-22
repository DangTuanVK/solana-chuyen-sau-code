//! Quy tắc số dư sau thực thi (SIMD-0392): `get_post_exec_account_rent_state` và
//! `transition_allowed` (agave/svm/src/rent_calculator.rs:119–142, 188–207), gọi từ
//! `verify_changes` (agave/svm/src/transaction_account_state_info.rs:105–125).
//!
//! F (1 SOL) trả phí cho mọi giao dịch; tài khoản được xét là X (700.000 lamport, trên
//! mức tối thiểu), U (100.000 lamport, dưới mức tối thiểu) hoặc N (chưa tồn tại). Mỗi
//! trường hợp chạy trên một môi trường mới, nên các trường hợp không ảnh hưởng nhau.
use {
    agave_feature_set as feature_set,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{EPOCH_MAINNET, MoiTruong, SLOT_MAINNET, cong_mainnet, in_ket_qua},
};

const SO_DU_X: u64 = 700_000;
const SO_DU_U: u64 = 100_000;

fn main() {
    let f = Keypair::new_from_array([1; 32]);
    let x = Keypair::new_from_array([3; 32]);
    let u = Keypair::new_from_array([4; 32]);
    let n = Keypair::new_from_array([5; 32]);
    let b = Keypair::new_from_array([2; 32]);
    let khac = Pubkey::new_from_array([8; 32]); // một chương trình khác, chỉ dùng làm chủ mới
    let (fk, xk, uk, nk, bk) = (f.pubkey(), x.pubkey(), u.pubkey(), n.pubkey(), b.pubkey());
    let ten_tk = |k: &Pubkey| match k {
        k if *k == xk => "X",
        k if *k == uk => "U",
        k if *k == nk => "N",
        _ => "?",
    };

    // (tên, mô tả, tài khoản được xét, lệnh, người ký thêm)
    let truong_hop: Vec<(&str, &str, Pubkey, Vec<Instruction>, Vec<&Keypair>)> = vec![
        ("a", "X rut con 329600", xk, vec![system_instruction::transfer(&xk, &bk, 370_400)], vec![&x]),
        ("b", "X rut con 329599", xk, vec![system_instruction::transfer(&xk, &bk, 370_401)], vec![&x]),
        ("c", "X rut ve 0", xk, vec![system_instruction::transfer(&xk, &bk, 700_000)], vec![&x]),
        ("d", "N moi nhan 1", nk, vec![system_instruction::transfer(&fk, &nk, 1)], vec![]),
        ("e", "N moi nhan 329599", nk, vec![system_instruction::transfer(&fk, &nk, 329_599)], vec![]),
        ("f", "N moi nhan 329600", nk, vec![system_instruction::transfer(&fk, &nk, 329_600)], vec![]),
        ("g", "U nhan 1", uk, vec![system_instruction::transfer(&fk, &uk, 1)], vec![]),
        ("h", "U giu nguyen", uk, vec![system_instruction::transfer(&uk, &bk, 0)], vec![&u]),
        ("i", "U rut 1", uk, vec![system_instruction::transfer(&uk, &bk, 1)], vec![&u]),
        ("k", "U rut ve 0", uk, vec![system_instruction::transfer(&uk, &bk, 100_000)], vec![&u]),
        ("l", "U cap 10 byte", uk, vec![system_instruction::allocate(&uk, 10)], vec![&u]),
        ("m", "U doi chu", uk, vec![system_instruction::assign(&uk, &khac)], vec![&u]),
        ("n", "X cap 10 byte", xk, vec![system_instruction::allocate(&xk, 10)], vec![&x]),
        ("o", "X doi chu", xk, vec![system_instruction::assign(&xk, &khac)], vec![&x]),
        (
            "p",
            "U cap 10 byte + nap bu",
            uk,
            vec![
                system_instruction::allocate(&uk, 10),
                system_instruction::transfer(&fk, &uk, 255_350),
            ],
            vec![&u],
        ),
    ];

    let chay = |mt: &MoiTruong, tieu_de: &str, chon: &[&str]| {
        println!(
            "== {tieu_de}: lamports_per_byte={} toi_thieu(0 byte)={} toi_thieu(10 byte)={}",
            mt.rent.lamports_per_byte,
            mt.rent.minimum_balance(0),
            mt.rent.minimum_balance(10)
        );
        let mut bang = vec![format!(
            "{:<26} | {:>9} | {:>9} | {:<8} | loi",
            "truong hop", "truoc", "sau", "ket cuc"
        )];
        for (ten, mo_ta, xet, lenh, ky_them) in &truong_hop {
            if !chon.is_empty() && !chon.contains(ten) {
                continue;
            }
            // Đặt lại bốn tài khoản trước mỗi trường hợp.
            mt.nap(fk, 1_000_000_000);
            mt.nap(bk, 1_000_000_000);
            mt.nap(xk, SO_DU_X);
            mt.nap(uk, SO_DU_U);
            mt.kho.tai_khoan.write().unwrap().remove(&nk);
            let truoc = mt.so_du(xet);
            let mut ky: Vec<&Keypair> = vec![&f];
            ky.extend(ky_them.iter().copied());
            let gd = Transaction::new_signed_with_payer(lenh, Some(&fk), &ky, mt.blockhash);
            let kq = &mt.thuc_thi(vec![gd])[0];
            let nhan = format!("{ten} {mo_ta}");
            print!("{}", in_ket_qua(&nhan, kq));
            let sau = mt.so_du(xet);
            let tk = mt.tai_khoan(xet);
            println!(
                "  {}: truoc={truoc} sau={sau} kich_thuoc={} con_trong_kho={} | F sau={}",
                ten_tk(xet),
                tk.as_ref().map(|t| solana_account::ReadableAccount::data(t).len()).unwrap_or(0),
                tk.is_some(),
                mt.so_du(&fk)
            );
            let loi = match &kq.trang_thai {
                Ok(()) => "-".to_string(),
                Err(e) => format!("{e:?}"),
            };
            let ket_cuc = if kq.trang_thai.is_ok() { "duoc" } else { "tu choi" };
            bang.push(format!("{nhan:<26} | {truoc:>9} | {sau:>9} | {ket_cuc:<8} | {loi}"));
        }
        println!("-- bang tong hop ({tieu_de})");
        for dong in &bang {
            println!("{dong}");
        }
    };

    chay(&MoiTruong::mainnet(), "mang chinh", &[]);

    // Giả định: cổng chốt an toàn của SIMD-0438 (giá về 6.960) bật sau các cổng hiện có.
    // Cổng này CHƯA đăng ký trên mạng chính; phần này chỉ để thấy quy tắc khi giá tăng.
    let mut cong = cong_mainnet();
    cong.activate(&feature_set::set_lamports_per_byte_to_6960::id(), SLOT_MAINNET);
    let gia_dinh = MoiTruong::moi(cong, SLOT_MAINNET, EPOCH_MAINNET);
    // Ở giá 6.960, X (700.000) nằm dưới mức tối thiểu 890.880.
    chay(&gia_dinh, "gia dinh gia 6960 (cong chua dang ky)", &["a", "c", "n", "o"]);
    {
        let mt = &gia_dinh;
        mt.nap(fk, 1_000_000_000);
        mt.nap(xk, SO_DU_X);
        let gd = Transaction::new_signed_with_payer(
            &[system_instruction::transfer(&fk, &xk, 1)],
            Some(&fk),
            &[&f],
            mt.blockhash,
        );
        let kq = &mt.thuc_thi(vec![gd])[0];
        print!("{}", in_ket_qua("q X nhan 1 (gia 6960)", kq));
        println!("  X: truoc={SO_DU_X} sau={}", mt.so_du(&xk));
    }
}
