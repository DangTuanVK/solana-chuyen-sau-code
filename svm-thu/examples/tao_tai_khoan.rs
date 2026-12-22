//! Lệnh CreateAccount của System Program và mức số dư tối thiểu. System Program không
//! so `lamports` với mức tối thiểu (agave/programs/system/src/system_processor.rs:150–182);
//! phép kiểm nằm ở `verify_changes` sau khi mọi lệnh của giao dịch đã chạy
//! (agave/svm/src/transaction_processor.rs:1198–1213).
//!
//! F (1 SOL) trả phí và cấp tiền; N là tài khoản mới 80 byte, mức tối thiểu
//! (128 + 80) × 2.575 = 535.600 lamport. Mỗi trường hợp bắt đầu với N chưa tồn tại.
use {
    solana_account::ReadableAccount,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

fn main() {
    let mt = MoiTruong::mainnet();
    let f = Keypair::new_from_array([1; 32]);
    let n = Keypair::new_from_array([5; 32]);
    let (fk, nk) = (f.pubkey(), n.pubkey());
    let chu = Pubkey::new_from_array([8; 32]); // chương trình sở hữu tài khoản mới
    let toi_thieu = mt.rent.minimum_balance(80);
    println!(
        "lamports_per_byte={} toi_thieu(80 byte)={toi_thieu} toi_thieu(0 byte)={}",
        mt.rent.lamports_per_byte,
        mt.rent.minimum_balance(0)
    );
    let tao = |lamports: u64, space: u64| system_instruction::create_account(&fk, &nk, lamports, space, &chu);
    let truong_hop: Vec<(&str, Vec<Instruction>)> = vec![
        ("a tao 80 byte, 535599", vec![tao(toi_thieu - 1, 80)]),
        (
            "b tao 535599 + Transfer 1",
            vec![tao(toi_thieu - 1, 80), system_instruction::transfer(&fk, &nk, 1)],
        ),
        ("c tao 80 byte, 535600", vec![tao(toi_thieu, 80)]),
        ("d tao 80 byte, 0 lamport", vec![tao(0, 80)]),
        (
            "e tao 0 lamport + Transfer",
            vec![tao(0, 80), system_instruction::transfer(&fk, &nk, toi_thieu)],
        ),
        (
            "f Transfer 1 + tao",
            vec![system_instruction::transfer(&fk, &nk, 1), tao(toi_thieu - 1, 80)],
        ),
        (
            "g Transfer 1 + tao (prefund)",
            vec![
                system_instruction::transfer(&fk, &nk, 1),
                system_instruction::create_account_allow_prefund(
                    &nk,
                    Some((&fk, toi_thieu - 1)),
                    80,
                    &chu,
                ),
            ],
        ),
        ("h tao 0 byte, 329599", vec![tao(mt.rent.minimum_balance(0) - 1, 0)]),
    ];
    let mut bang = vec![format!(
        "{:<28} | {:<8} | {:>9} | {:>5} | {:>10} | loi",
        "truong hop", "ket cuc", "N sau", "byte", "F sau"
    )];
    for (ten, lenh) in &truong_hop {
        mt.nap(fk, 1_000_000_000);
        mt.kho.tai_khoan.write().unwrap().remove(&nk);
        let gd = Transaction::new_signed_with_payer(lenh, Some(&fk), &[&f, &n], mt.blockhash);
        let kq = &mt.thuc_thi(vec![gd])[0];
        print!("{}", in_ket_qua(ten, kq));
        let tk = mt.tai_khoan(&nk);
        let (so_du, byte, chu_n) = tk
            .as_ref()
            .map(|t| (t.lamports(), t.data().len(), t.owner().to_string()))
            .unwrap_or((0, 0, "-".to_string()));
        println!(
            "  so_du: F truoc=1000000000 sau={} | N truoc=khong co sau={so_du} kich_thuoc={byte} chu={chu_n} con_trong_kho={}",
            mt.so_du(&fk),
            tk.is_some()
        );
        let loi = match &kq.trang_thai {
            Ok(()) => "-".to_string(),
            Err(e) => format!("{e:?}"),
        };
        let ket_cuc = if kq.trang_thai.is_ok() { "duoc" } else { "tu choi" };
        bang.push(format!(
            "{ten:<28} | {ket_cuc:<8} | {so_du:>9} | {byte:>5} | {:>10} | {loi}",
            mt.so_du(&fk)
        ));
    }
    println!("== bang tong hop (moi giao dich co 2 chu ky, phi 10000)");
    for dong in &bang {
        println!("{dong}");
    }
}
