//! Các kết cục của một giao dịch qua SVM, trên ví dụ xuyên suốt của chương 5: A có
//! 1.000.000.000 lamport, phí 5.000 lamport mỗi chữ ký. Một lô năm giao dịch:
//!   G1  A chuyển 10.000.000 cho B;
//!   G2  như G1, kèm SetComputeUnitLimit(1.000) và SetComputeUnitPrice(2.000.000);
//!   G3  A chuyển 5 SOL cho B (quá số dư): lệnh lỗi, vẫn thu phí;
//!   G4  A gọi một chương trình không tồn tại: chỉ thu phí;
//!   G6  C (4.000 lamport) trả phí cho một lệnh chuyển: bị loại, không thu phí.
//! (Nhãn G5 dành cho giao dịch gọi chéo ở ví dụ goi_cheo.)
//! Phần hai: một giao dịch dùng nonce bền thất bại khi thực thi.
//! Dùng: cargo run --example ket_cuc
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_hash::Hash,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{KetQua, MoiTruong, in_ket_qua},
};

fn kieu(kq: &KetQua) -> &'static str {
    match (kq.loai, kq.trang_thai.is_ok()) {
        ("thuc-thi", true) => "Executed, thanh cong",
        ("thuc-thi", false) => "Executed, loi",
        ("chi-thu-phi", _) => "FeesOnly",
        ("khong-tac-dung", _) => "NoOp",
        _ => "bi loai (Err, khong vao khoi)",
    }
}

fn main() {
    let mt = MoiTruong::mainnet();
    let (a, b, c) = (
        Keypair::new_from_array([1; 32]),
        Keypair::new_from_array([2; 32]),
        Keypair::new_from_array([5; 32]),
    );
    let (ak, bk, ck) = (a.pubkey(), b.pubkey(), c.pubkey());
    let khong_co = Pubkey::new_from_array([0x5f; 32]); // không có tài khoản nào ở địa chỉ này
    let nonce = Pubkey::new_from_array([0x5e; 32]);
    mt.nap(ak, 1_000_000_000);
    mt.nap(ck, 4_000);
    let ten = move |k: &Pubkey| -> String {
        match k {
            k if *k == ak => "A".into(),
            k if *k == bk => "B".into(),
            k if *k == ck => "C".into(),
            k if *k == nonce => "N".into(),
            _ => k.to_string(),
        }
    };
    println!("A = {ak}\nB = {bk}\nC = {ck}");
    println!(
        "slot={} lamports_per_byte={} so_du_toi_thieu_0_byte={} cong relax_fee_payer_constraint (SIMD-0290) dang bat: {}",
        mt.slot,
        mt.rent.lamports_per_byte,
        mt.rent.minimum_balance(0),
        mt.cong.runtime_features().relax_fee_payer_constraint
    );

    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let gd = |lenh: &[Instruction], tra: &Keypair, blockhash: Hash| {
        Transaction::new_signed_with_payer(lenh, Some(&tra.pubkey()), &[tra], blockhash)
    };
    let lo = vec![
        ("G1 chuyen", gd(&[chuyen.clone()], &a, mt.blockhash)),
        (
            "G2 chuyen+ngan_sach",
            gd(
                &[
                    ComputeBudgetInstruction::set_compute_unit_limit(1_000),
                    ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
                    chuyen.clone(),
                ],
                &a,
                mt.blockhash,
            ),
        ),
        (
            "G3 chuyen_qua_so_du",
            gd(&[system_instruction::transfer(&ak, &bk, 5_000_000_000)], &a, mt.blockhash),
        ),
        (
            "G4 chuong_trinh_khong_ton_tai",
            gd(&[Instruction::new_with_bytes(khong_co, &[], vec![])], &a, mt.blockhash),
        ),
        (
            "G6 nguoi_tra_phi_thieu_tien",
            gd(&[system_instruction::transfer(&ck, &bk, 1)], &c, mt.blockhash),
        ),
    ];

    // Cả năm giao dịch đi vào SVM trong MỘT lời gọi load_and_execute_sanitized_transactions.
    println!("== 1. mot lo nam giao dich");
    let (ten_gd, gds): (Vec<_>, Vec<_>) = lo.into_iter().unzip();
    let kq = mt.thuc_thi(gds);
    let (mut sa, mut sb, mut sc) = (1_000_000_000u64, 0u64, 4_000u64);
    let mut bang = vec![format!(
        "{:<30}| {:<30}| {:<34}| {:>4} | {:>5} | {:>4} | {:>10} | {:>10} | {:>8} | ghi",
        "giao dich", "kieu ket qua", "loi", "CU", "phi", "nap", "A sau", "B sau", "A giam"
    )];
    let (mut tong_co_so, mut tong_uu_tien) = (0u64, 0u64);
    for (t, k) in ten_gd.iter().zip(&kq) {
        print!("{}", in_ket_qua(t, k));
        let (truoc_a, truoc_b) = (sa, sb);
        for (dia_chi, so_du) in &k.so_du_sau {
            // Chỉ các tài khoản được ghi mới đổi số dư trong kho.
            if k.tai_khoan_ghi.contains(dia_chi) {
                match dia_chi {
                    d if *d == ak => sa = *so_du,
                    d if *d == bk => sb = *so_du,
                    d if *d == ck => sc = *so_du,
                    _ => {}
                }
            }
        }
        let ghi: Vec<String> = k.tai_khoan_ghi.iter().map(&ten).collect();
        println!("  kieu: {}", kieu(k));
        println!("  so_du: a {truoc_a} -> {sa}; b {truoc_b} -> {sb}");
        println!("  tai_khoan_ghi: [{}]", ghi.join(", "));
        let loi = match &k.trang_thai {
            Ok(()) => "-".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!(
            "{t:<30}| {:<30}| {loi:<34}| {:>4} | {:>5} | {:>4} | {sa:>10} | {sb:>10} | {:>8} | {}",
            kieu(k),
            k.don_vi_tinh_toan,
            k.phi.total_fee(),
            k.kich_thuoc_tai_khoan_nap,
            truoc_a - sa,
            ghi.join(",")
        ));
        tong_co_so += k.phi.transaction_fee();
        tong_uu_tien += k.phi.prioritization_fee();
    }
    println!("== bang tong hop cua lo");
    for d in &bang {
        println!("{d}");
    }
    assert_eq!((sa, sb, sc), (mt.so_du(&ak), mt.so_du(&bk), mt.so_du(&ck)));
    println!("so du trong kho sau lo: a={} b={} c={}", mt.so_du(&ak), mt.so_du(&bk), mt.so_du(&ck));
    println!(
        "A giam tong cong {} = 2 x 10000000 (chuyen) + {} (phi)",
        1_000_000_000 - sa,
        tong_co_so + tong_uu_tien
    );
    // svm-thu không có Bank nên không chạy bước chia phí; các số dưới áp công thức của
    // Bank (đốt 50% phí chữ ký, người dẫn khối nhận phần còn lại và toàn bộ phí ưu tiên).
    let dot = tong_co_so / 2;
    println!(
        "phi cua lo: chu ky {tong_co_so} + uu tien {tong_uu_tien} = {}; theo cong thuc chia phi (khong chay Bank): dot {dot}, nguoi dan khoi nhan {}",
        tong_co_so + tong_uu_tien,
        tong_co_so - dot + tong_uu_tien
    );
    let ba = &kq[..3];
    let (cs3, ut3): (u64, u64) = ba
        .iter()
        .fold((0, 0), |(x, y), k| (x + k.phi.transaction_fee(), y + k.phi.prioritization_fee()));
    println!(
        "rieng G1-G3: phi {} = {cs3} + {ut3}; dot {}, nguoi dan khoi nhan {}",
        cs3 + ut3,
        cs3 / 2,
        cs3 - cs3 / 2 + ut3
    );

    // Phần hai: nonce bền. Tài khoản nonce N (80 byte, quyền thuộc A) lưu giá trị nonce
    // dẫn từ một blockhash cũ; giao dịch ghi giá trị đó vào trường recent_blockhash và mở
    // đầu bằng AdvanceNonceAccount.
    println!("== 2. giao dich dung nonce ben, that bai khi thuc thi");
    let hat = Hash::new_from_array([9; 32]);
    let gia_tri = mt.dat_nonce(nonce, &ak, &hat, mt.rent.minimum_balance(80));
    println!("N = {nonce} (80 byte, {} lamport)", mt.so_du(&nonce));
    println!("blockhash cua moi truong: {}", mt.blockhash);
    println!("nonce truoc: {}", mt.nonce(&nonce).unwrap());
    let lenh = [
        system_instruction::advance_nonce_account(&nonce, &ak),
        system_instruction::transfer(&ak, &bk, 5_000_000_000),
    ];
    let gd_nonce = gd(&lenh, &a, gia_tri);
    let truoc = (mt.so_du(&ak), mt.so_du(&bk), mt.so_du(&nonce));
    let k = mt.thuc_thi(vec![gd_nonce.clone()]).remove(0);
    print!("{}", in_ket_qua("nonce + chuyen_qua_so_du", &k));
    let ghi: Vec<String> = k.tai_khoan_ghi.iter().map(&ten).collect();
    println!("  kieu: {}", kieu(&k));
    println!(
        "  so_du: a {} -> {}; b {} -> {}; n {} -> {}",
        truoc.0,
        mt.so_du(&ak),
        truoc.1,
        mt.so_du(&bk),
        truoc.2,
        mt.so_du(&nonce)
    );
    println!("  tai_khoan_ghi: [{}]", ghi.join(", "));
    println!("nonce sau:   {}", mt.nonce(&nonce).unwrap());
    let ke_tiep = *solana_nonce::state::DurableNonce::from_blockhash(&mt.blockhash).as_hash();
    println!(
        "  nonce sau = DurableNonce::from_blockhash(blockhash cua moi truong): {}; lenh AdvanceNonceAccount (lenh 0) da bi hoan lai cung giao dich, gia tri moi do SVM ghi qua tai khoan hoan lai",
        mt.nonce(&nonce).unwrap() == ke_tiep
    );
    // Gửi lại đúng giao dịch đó: nonce trong tài khoản đã khác giá trị giao dịch ghi.
    let k = mt.thuc_thi(vec![gd_nonce]).remove(0);
    print!("{}", in_ket_qua("gui lai giao dich nonce", &k));
    println!("  kieu: {}", kieu(&k));
    println!("  so_du: a={} b={}", mt.so_du(&ak), mt.so_du(&bk));
}
