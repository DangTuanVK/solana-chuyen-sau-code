//! Một lô nhiều giao dịch cùng ghi một tài khoản (SIMD-0083), chương 4.
//!
//! Mỗi trường hợp tạo môi trường mới và đưa cả lô vào `MoiTruong::thuc_thi`, tức MỘT lời
//! gọi `TransactionBatchProcessor::load_and_execute_sanitized_transactions`. SVM thực thi
//! tuần tự theo thứ tự trong lô; sau mỗi giao dịch, tài khoản đã đổi được ghi vào bộ đệm
//! của `AccountLoader` (agave/svm/src/transaction_processor.rs:648 và 675), nên giao dịch
//! đứng sau nạp được trạng thái mới. Dòng `so_du_sau` là số dư SVM trả về cho từng giao
//! dịch, trước khi thư viện ghi kết quả của cả lô vào kho.
//!
//! svm-thu không có khóa tài khoản của Bank, status cache hay kiểm trùng trong lô; trường
//! hợp 6 cho thấy hệ quả.
use {
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{KetQua, MoiTruong, in_ket_qua},
};

struct Vi {
    a: Keypair,
    b: Keypair,
    c: Keypair,
}

impl Vi {
    fn ten(&self, k: &Pubkey) -> String {
        if *k == self.a.pubkey() {
            "A".into()
        } else if *k == self.b.pubkey() {
            "B".into()
        } else if *k == self.c.pubkey() {
            "C".into()
        } else if *k == solana_system_program::id() {
            "System".into()
        } else {
            k.to_string()
        }
    }
}

fn chuyen(mt: &MoiTruong, tu: &Keypair, den: &Keypair, lamports: u64) -> Transaction {
    Transaction::new_signed_with_payer(
        &[system_instruction::transfer(&tu.pubkey(), &den.pubkey(), lamports)],
        Some(&tu.pubkey()),
        &[tu],
        mt.blockhash,
    )
}

fn in_lo(vi: &Vi, mt: &MoiTruong, ten: &[&str], kq: &[KetQua]) {
    for (t, k) in ten.iter().zip(kq) {
        print!("{}", in_ket_qua(t, k));
        let sd: Vec<String> = k
            .so_du_sau
            .iter()
            .filter(|(d, _)| *d != solana_system_program::id())
            .map(|(d, l)| format!("{}={l}", vi.ten(d)))
            .collect();
        println!("  so_du_sau: {}", if sd.is_empty() { "(khong co)".into() } else { sd.join(" ") });
    }
    println!(
        "  kho sau ca lo: A={} B={} C={}",
        mt.so_du(&vi.a.pubkey()),
        mt.so_du(&vi.b.pubkey()),
        mt.so_du(&vi.c.pubkey())
    );
}

fn main() {
    let vi = Vi {
        a: Keypair::new_from_array([1; 32]),
        b: Keypair::new_from_array([2; 32]),
        c: Keypair::new_from_array([3; 32]),
    };
    let (a, b, c) = (&vi.a, &vi.b, &vi.c);
    let moi = |so_du: &[(&Keypair, u64)]| {
        let mt = MoiTruong::mainnet();
        for (k, l) in so_du {
            mt.nap(k.pubkey(), *l);
        }
        mt
    };
    println!("phi moi giao dich = 5000 lamport; so du toi thieu cua tai khoan 0 byte = {}", MoiTruong::mainnet().rent.minimum_balance(0));

    println!("\n== 1. A (1 SOL) chuyen cho B (chua ton tai) hai lan trong mot lo: 10.000.000 va 20.000.000");
    let mt = moi(&[(a, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 10_000_000), chuyen(&mt, a, b, 20_000_000)]);
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T2: A->B 20.000.000"], &kq);

    println!("\n== 2. A co 15.000.000: du cho lan dau (10.000.000), khong du cho lan hai (6.000.000)");
    let mt = moi(&[(a, 15_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 10_000_000), chuyen(&mt, a, b, 6_000_000)]);
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T2: A->B 6.000.000"], &kq);
    println!("-- 2'. cung hai giao dich, thu tu nguoc lai trong lo");
    let mt = moi(&[(a, 15_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 6_000_000), chuyen(&mt, a, b, 10_000_000)]);
    in_lo(&vi, &mt, &["T2: A->B 6.000.000", "T1: A->B 10.000.000"], &kq);
    println!("-- 2''. cung hai giao dich, moi giao dich mot lo (hai loi goi SVM)");
    let mt = moi(&[(a, 15_000_000)]);
    let mut kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 10_000_000)]);
    kq.extend(mt.thuc_thi(vec![chuyen(&mt, a, b, 6_000_000)]));
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T2: A->B 6.000.000"], &kq);

    println!("\n== 3. A co 10.005.000: T1 chuyen het (10.000.000 + phi), T2 khong con nguoi tra phi");
    let mt = moi(&[(a, 10_005_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 10_000_000), chuyen(&mt, a, b, 1)]);
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T2: A->B 1"], &kq);

    println!("\n== 4. Hai nguoi gui A va C cung chuyen cho B (chua ton tai): A->B 400.000, C->B 100");
    let mt = moi(&[(a, 1_000_000_000), (c, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 400_000), chuyen(&mt, c, b, 100)]);
    in_lo(&vi, &mt, &["T1: A->B 400.000", "T2: C->B 100"], &kq);
    println!("-- 4'. thu tu nguoc lai: C->B 100 dung truoc");
    let mt = moi(&[(a, 1_000_000_000), (c, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, c, b, 100), chuyen(&mt, a, b, 400_000)]);
    in_lo(&vi, &mt, &["T2: C->B 100", "T1: A->B 400.000"], &kq);

    println!("\n== 5. T2 tieu so tien T1 vua chuyen toi: A->B 10.000.000, sau do B->C 4.000.000 (B tra phi)");
    let mt = moi(&[(a, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, a, b, 10_000_000), chuyen(&mt, b, c, 4_000_000)]);
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T2: B->C 4.000.000"], &kq);
    println!("-- 5'. thu tu nguoc lai: B->C dung truoc");
    let mt = moi(&[(a, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![chuyen(&mt, b, c, 4_000_000), chuyen(&mt, a, b, 10_000_000)]);
    in_lo(&vi, &mt, &["T2: B->C 4.000.000", "T1: A->B 10.000.000"], &kq);

    println!("\n== 6. Cung mot giao dich (cung chu ky) xuat hien hai lan trong lo");
    let mt = moi(&[(a, 1_000_000_000)]);
    let gd = chuyen(&mt, a, b, 10_000_000);
    println!("  chu ky: {} (ca hai)", gd.signatures[0]);
    let kq = mt.thuc_thi(vec![gd.clone(), gd]);
    in_lo(&vi, &mt, &["T1: A->B 10.000.000", "T1 lap lai"], &kq);
    println!("  ghi chu: svm-thu khong co hai buoc kiem trung cua Bank nen giao dich chay hai lan:");
    println!("    Bank::try_lock_accounts_with_results (agave/runtime/src/bank.rs:3948-3962) tra AlreadyProcessed");
    println!("    cho giao dich trung message_hash trong cung lo; status cache (agave/runtime/src/bank/");
    println!("    check_transactions.rs:289) tra AlreadyProcessed cho giao dich da co trong khoi truoc.");

    println!("\n== 7. Ba giao dich cung ghi A va B trong mot lo: 1.000.000, 2.000.000, 3.000.000");
    let mt = moi(&[(a, 1_000_000_000)]);
    let kq = mt.thuc_thi(vec![
        chuyen(&mt, a, b, 1_000_000),
        chuyen(&mt, a, b, 2_000_000),
        chuyen(&mt, a, b, 3_000_000),
    ]);
    in_lo(&vi, &mt, &["T1: A->B 1.000.000", "T2: A->B 2.000.000", "T3: A->B 3.000.000"], &kq);
    println!(
        "  tong CU cua lo = {}",
        kq.iter().map(|k| k.don_vi_tinh_toan).sum::<u64>()
    );
}
