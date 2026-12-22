//! CU thật của các lệnh p-token trên SVM của Agave v4.5.0, đặt cạnh số mẫu của SIMD-0266.
//! Đo CU "thuần" của lệnh = số chương trình Token tự báo trong nhật ký ("consumed N of M"),
//! không gồm phí nạp/giải mã giao dịch. Đo trên ELF mạng chính (SBPF v0) và, nếu có, ELF tự
//! biên dịch (SBPF v3). Dùng: cargo run --example ptoken_cu
use {
    solana_instruction::Instruction,
    solana_pubkey::Pubkey,
    svm_thu::{KetQua, MoiTruong},
    token_thu::{kich_ban::meta, *},
};

/// Chi phí CPI cơ sở mỗi lần gọi chéo (chương 5), `SVMTransactionExecutionCost::invoke_units`.
const INVOKE_UNITS: u64 = solana_program_runtime::execution_budget::DEFAULT_INVOCATION_COST;

/// CU chương trình Token tự báo trong nhật ký cho lần gọi ở độ sâu 1 (lệnh mức giao dịch).
fn cu_token(kq: &KetQua) -> Option<u64> {
    for d in &kq.nhat_ky {
        if d.contains("invoke [1]") { continue; }
        if let Some(i) = d.find("consumed ") {
            let s = &d[i + 9..];
            let n: String = s.chars().take_while(|c| c.is_ascii_digit()).collect();
            if !n.is_empty() { return n.parse().ok(); }
        }
    }
    None
}

struct Ban { ten: &'static str, elf: Vec<u8> }

fn main() {
    let mut bans = vec![Ban { ten: "p-token mang chinh (SBPF v0)", elf: elf::p_token() }];
    if let Some(e) = elf::p_token_tu_dung() {
        bans.push(Ban { ten: "p-token tu bien dich (SBPF v3)", elf: e });
    }
    // Số mẫu của SIMD-0266 (proposals/0266-efficient-token-program.md): cột "p-token - logs"
    // (dòng 120-130) và bảng so với spl-token (dòng 143-166).
    let simd: &[(&str, u64, u32)] = &[
        ("Transfer", 76, 126), ("TransferChecked", 105, 127), ("MintTo", 119, 159),
        ("Approve", 124, 143), ("CloseAccount", 120, 147),
    ];
    println!("# CU that cua p-token tren SVM cua Agave v4.5.0 (solana-sbpf 0.27.0), dat canh so mau SIMD-0266");
    println!("# Dia chi/so lieu nhu kich_ban.py. CU 'thuan' = so chuong trinh Token tu bao trong nhat ky.\n");
    for ban in &bans {
        println!("== {} ({} byte)", ban.ten, ban.elf.len());
        let d = do_cu(&ban.elf);
        println!("  {:<22} {:>8} {:>18} {:>14}", "lenh", "CU that", "SIMD-0266 (CU)", "nguon SIMD");
        for (ten, cu) in &d.don {
            let s = simd.iter().find(|(t, _, _)| t == ten);
            let (sm, dong) = s.map(|(_, c, l)| (c.to_string(), format!("dong {l}"))).unwrap_or(("-".into(), "-".into()));
            println!("  {ten:<22} {cu:>8} {sm:>18} {dong:>14}");
        }
        println!("  --- Batch (lenh 255): giam chi phi CPI CO SO, khong giam phi giao dich ---");
        println!("  CU token cua Batch[Transfer, Transfer]          : {} CU", d.batch);
        println!("  CU token cua hai Transfer roi (cong hai lan)    : {} CU", d.hai_roi);
        println!("  O MUC GIAO DICH (goi truc tiep, khong CPI): Batch KHONG re hon (them chi phi phan tich");
        println!("    header va dieu phoi noi bo); loi the cua Batch nam o CHI PHI CPI CO SO.");
        println!("  Khi mot chuong trinh goi token hai lan: hai CPI ton 2 x invoke_units (chuong 5: {} CU/CPI)", INVOKE_UNITS);
        println!("    = {} CU co so; mot Batch chi mot CPI = {} CU co so -> tiet kiem ~{} CU (bai tap 4).\n",
            2 * INVOKE_UNITS, INVOKE_UNITS, INVOKE_UNITS);
    }
    println!("# Ghi chu: CU 'thuan' khop so cot 'p-token - logs' cua SIMD vi ca hai deu khong tinh phan");
    println!("# nap/giai ma giao dich; bản mạng chính khong bat logging nen giong cot do.");
}

struct Ket { don: Vec<(&'static str, u64)>, batch: u64, hai_roi: u64 }

fn do_cu(elf: &[u8]) -> Ket {
    let mt = MoiTruong::mainnet();
    mt.trien_khai(TOKEN_ID, elf);
    let payer = khoa("payer");
    mt.nap(payer.pubkey(), 10_000_000_000);
    let (mint_x, auth) = (lap(0xC3), khoa("ban"));
    let (a, b) = (lap(0x0A), lap(0x0B));
    let delegate = khoa("uy-quyen-d");
    let dat_rong = |k: Pubkey, n: usize| {
        #[allow(deprecated)]
        mt.dat_tai_khoan(k, solana_account::AccountSharedData::new(mt.rent.minimum_balance(n), n, &TOKEN_ID));
    };
    let chay = |lenh: Vec<Instruction>, ky: &[&solana_keypair::Keypair]| -> KetQua {
        let mut nk = vec![&payer]; nk.extend_from_slice(ky);
        let gd = solana_transaction::Transaction::new_signed_with_payer(&lenh, Some(&payer.pubkey()), &nk, mt.blockhash);
        mt.thuc_thi(vec![gd]).remove(0)
    };
    dat_rong(mint_x, 82);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_mint2(6, &auth.pubkey(), None), vec![meta(mint_x, false, true)])], &[]);
    for tk in [a, b] { dat_rong(tk, 165); chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![meta(tk, false, true), meta(mint_x, false, false)])], &[]); }
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(1_000_000), vec![meta(mint_x, false, true), meta(a, false, true), meta(auth.pubkey(), true, false)])], &[&auth]);

    let m = |k, s, w| meta(k, s, w);
    let transfer = |amt| Instruction::new_with_bytes(TOKEN_ID, &ix_transfer(amt), vec![m(a, false, true), m(b, false, true), m(auth.pubkey(), true, false)]);
    let mut don = Vec::new();
    don.push(("Transfer", cu_token(&chay(vec![transfer(1)], &[&auth])).unwrap()));
    don.push(("TransferChecked", cu_token(&chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_transfer_checked(1, 6), vec![m(a, false, true), m(mint_x, false, false), m(b, false, true), m(auth.pubkey(), true, false)])], &[&auth])).unwrap()));
    don.push(("MintTo", cu_token(&chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_mint_to(1), vec![m(mint_x, false, true), m(a, false, true), m(auth.pubkey(), true, false)])], &[&auth])).unwrap()));
    don.push(("Approve", cu_token(&chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_approve(30), vec![m(a, false, true), m(delegate.pubkey(), false, false), m(auth.pubkey(), true, false)])], &[&auth])).unwrap()));
    // CloseAccount: đóng một tài khoản token rỗng (tạo riêng, số dư 0).
    let c = lap(0x0F); dat_rong(c, 165);
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_initialize_account3(&auth.pubkey()), vec![m(c, false, true), m(mint_x, false, false)])], &[]);
    don.push(("CloseAccount", cu_token(&chay(vec![Instruction::new_with_bytes(TOKEN_ID, &ix_close_account(), vec![m(c, false, true), m(auth.pubkey(), false, true), m(auth.pubkey(), true, false)])], &[&auth])).unwrap()));

    // Thu hồi ủy quyền (Revoke, lệnh 5) trước khi đo Batch và hai Transfer rời: khi tài khoản nguồn
    // còn ghi người được ủy quyền, bước kiểm thẩm quyền của Transfer tốn thêm một phép so, và số đo
    // lệch với hàng "Transfer" ở trên.
    chay(vec![Instruction::new_with_bytes(TOKEN_ID, &[5u8], vec![m(a, false, true), m(auth.pubkey(), true, false)])], &[&auth]);

    // Batch: hai Transfer con, mỗi lệnh 3 tài khoản. Header mỗi lệnh [n_accounts, data_len].
    let mut bd = vec![255u8];
    for _ in 0..2 {
        bd.push(3); // 3 tài khoản
        let sub = ix_transfer(1);
        bd.push(sub.len() as u8);
        bd.extend_from_slice(&sub);
    }
    let batch_accs = vec![m(a, false, true), m(b, false, true), m(auth.pubkey(), true, false), m(a, false, true), m(b, false, true), m(auth.pubkey(), true, false)];
    let batch = cu_token(&chay(vec![Instruction::new_with_bytes(TOKEN_ID, &bd, batch_accs)], &[&auth])).unwrap();
    // Hai Transfer rời trong cùng một giao dịch: cộng CU token hai lần.
    let kq = chay(vec![transfer(1), transfer(1)], &[&auth]);
    let hai_roi: u64 = kq.nhat_ky.iter().filter_map(|d| d.find("consumed ").map(|i| {
        d[i + 9..].chars().take_while(|c| c.is_ascii_digit()).collect::<String>().parse::<u64>().unwrap_or(0)
    })).sum();

    Ket { don, batch, hai_roi }
}
