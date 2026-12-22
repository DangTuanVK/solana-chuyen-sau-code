//! Kích thước dữ liệu nạp S(T) của các giao dịch chương 5 và ngưỡng của lệnh
//! SetLoadedAccountsDataSizeLimit. Phép cộng viết lại theo `load_transaction_accounts`
//! (agave/svm/src/account_loader.rs:540–651):
//!   - mỗi bảng tra địa chỉ: 8.248 byte (dòng 552–558; hằng ở dòng 53);
//!   - mỗi tài khoản có trong kho: 64 + số byte dữ liệu (dòng 149–156; hằng ở dòng 41);
//!   - tài khoản chưa tồn tại: 0 byte (dòng 677–684); sysvar Instructions: 0 byte (665–671);
//!   - chương trình loader v3: thêm 64 + max(độ dài ProgramData, 45) một lần nếu ProgramData
//!     không nằm trong danh sách khóa (dòng 581–616).
//! Giới hạn: tổng chạy vượt giới hạn thì trả MaxLoadedAccountsDataSizeExceeded (dòng 506–529),
//! giao dịch thành chỉ-thu-phí.
//! Ví dụ `nap_tai_khoan` (chương 3) đã kiểm phép cộng trên mười giao dịch; ví dụ này áp cho
//! G1–G5 của chương 5, một giao dịch V0 có bảng tra, và tìm ngưỡng bằng tìm kiếm nhị phân.
//! Dùng: cargo run --example kich_thuoc_nap -- <simple_transfer_program.so> <de_quy.so>
use {
    solana_account::{AccountSharedData, ReadableAccount},
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_loader_v3_interface::state::UpgradeableLoaderState,
    solana_message::{AddressLookupTableAccount, VersionedMessage, v0},
    solana_pubkey::Pubkey,
    solana_sdk_ids::bpf_loader_upgradeable,
    solana_signer::Signer,
    solana_svm_transaction::svm_message::{SVMMessage, SVMStaticMessage},
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    solana_transaction_error::TransactionError,
    svm_thu::{KetQua, MoiTruong},
};

const CO_SO: usize = 64; // TRANSACTION_ACCOUNT_BASE_SIZE
const BANG_TRA: usize = 8248; // ADDRESS_LOOKUP_TABLE_BASE_SIZE

/// Viết lại phép cộng của `load_transaction_accounts`; trả về tổng và chuỗi các số hạng.
fn phep_cong(mt: &MoiTruong, byte: &[u8], ten: &dyn Fn(&Pubkey) -> String) -> (usize, String) {
    let gd = mt.dung_giao_dich(byte.to_vec()).expect("giao dịch hợp lệ");
    let khoa: Vec<Pubkey> = gd.account_keys().iter().copied().collect();
    let mut tong = 0;
    let mut so_hang = Vec::new();
    let so_bang = gd.num_lookup_tables();
    if so_bang > 0 {
        so_hang.push(format!("{so_bang} bang tra x {BANG_TRA}"));
        tong += so_bang * BANG_TRA;
    }
    let mut da_tinh: Vec<Pubkey> = Vec::new();
    for k in &khoa {
        match mt.tai_khoan(k) {
            None => so_hang.push(format!("{} 0 (chua ton tai)", ten(k))),
            Some(tk) => {
                let n = tk.data().len();
                so_hang.push(format!("{} {CO_SO}+{n}", ten(k)));
                tong += CO_SO + n;
                if tk.owner() == &bpf_loader_upgradeable::id()
                    && let Ok(UpgradeableLoaderState::Program { programdata_address }) =
                        solana_account::state_traits::StateMutWincode::state(&tk)
                    && !khoa.contains(&programdata_address)
                    && !da_tinh.contains(&programdata_address)
                {
                    let m = mt
                        .tai_khoan(&programdata_address)
                        .map(|t| t.data().len())
                        .unwrap_or(0)
                        .max(UpgradeableLoaderState::size_of_programdata_metadata());
                    so_hang.push(format!("ProgramData({}) {CO_SO}+{m}", ten(k)));
                    tong += CO_SO + m;
                    da_tinh.push(programdata_address);
                }
            }
        }
    }
    (tong, so_hang.join(" + "))
}

fn main() {
    let elf_ct = std::fs::read(std::env::args().nth(1).expect("thiếu simple_transfer_program.so")).unwrap();
    let elf_dq = std::fs::read(std::env::args().nth(2).expect("thiếu de_quy.so")).unwrap();
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let khong_co = Pubkey::new_from_array([0x5f; 32]);
    let ct = Pubkey::new_from_array([0x51; 32]); // simple-transfer
    let dq = Pubkey::new_from_array([0x52; 32]); // de-quy
    let bang_tra = Pubkey::new_from_array([0x58; 32]);
    let token = Pubkey::new_from_array([0x59; 32]); // tài khoản 165 byte (cỡ tài khoản token)
    let ten = move |k: &Pubkey| -> String {
        match k {
            k if *k == ak => "A".into(),
            k if *k == bk => "B".into(),
            k if *k == solana_system_program::id() => "System".into(),
            k if *k == solana_sdk_ids::compute_budget::id() => "ComputeBudget".into(),
            k if *k == ct => "simple_transfer".into(),
            k if *k == dq => "de_quy".into(),
            k if *k == token => "token165".into(),
            k if *k == khong_co => "khong_co".into(),
            _ => k.to_string(),
        }
    };
    let moi = || {
        let mt = MoiTruong::mainnet();
        mt.nap(ak, 1_000_000_000);
        mt
    };
    let legacy = |mt: &MoiTruong, lenh: &[Instruction]| {
        wincode::serialize(&VersionedTransaction::from(Transaction::new_signed_with_payer(
            lenh,
            Some(&ak),
            &[&a],
            mt.blockhash,
        )))
        .unwrap()
    };
    let loi = |kq: &KetQua| match &kq.trang_thai {
        Ok(()) => "-".to_string(),
        Err(e) => format!("{e:?}"),
    };

    // 1. Các giao dịch của chương, chạy lần lượt trên cùng một trạng thái.
    println!("== 1. phep cong cho G1-G5 (64 byte moi tai khoan + do dai du lieu)");
    let mt = moi();
    mt.trien_khai(ct, &elf_ct);
    println!(
        "du lieu tai khoan: System {} byte, ComputeBudget {} byte, simple_transfer {} byte, ProgramData(simple_transfer) {} = 45 + {} byte",
        mt.tai_khoan(&solana_system_program::id()).unwrap().data().len(),
        mt.tai_khoan(&solana_sdk_ids::compute_budget::id()).unwrap().data().len(),
        mt.tai_khoan(&ct).unwrap().data().len(),
        45 + elf_ct.len(),
        elf_ct.len()
    );
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let cac_gd = vec![
        ("G1 chuyen (B chua ton tai)", vec![chuyen.clone()]),
        (
            "G2 chuyen + 2 lenh ngan sach",
            vec![
                ComputeBudgetInstruction::set_compute_unit_limit(1_000),
                ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
                chuyen.clone(),
            ],
        ),
        ("G3 chuyen 5 SOL (loi)", vec![system_instruction::transfer(&ak, &bk, 5_000_000_000)]),
        ("G4 chuong trinh khong ton tai", vec![Instruction::new_with_bytes(khong_co, &[], vec![])]),
        (
            "G5 goi cheo simple_transfer",
            vec![Instruction::new_with_bytes(
                ct,
                &10_000_000u64.to_be_bytes(),
                vec![
                    AccountMeta::new(ak, true),
                    AccountMeta::new(bk, false),
                    AccountMeta::new_readonly(solana_system_program::id(), false),
                ],
            )],
        ),
    ];
    for (nhan, lenh) in &cac_gd {
        let byte = legacy(&mt, lenh);
        let (tong, so_hang) = phep_cong(&mt, &byte, &ten);
        let kq = mt.thuc_thi_byte(vec![byte]).remove(0);
        println!("[{nhan}] {so_hang} = {tong}");
        println!("    SVM: {} byte, {} ({})", kq.kich_thuoc_tai_khoan_nap, kq.loai, loi(&kq));
        // G4 dừng ở bước kiểm chương trình, sau khi đã cộng xong mọi tài khoản.
        assert_eq!(tong as u32, kq.kich_thuoc_tai_khoan_nap);
    }

    // 2. Giao dịch V0 của bài tập: một bảng tra, người trả phí, một tài khoản 165 byte lấy
    //    từ bảng tra, chương trình loader v3 (de_quy, dữ liệu lệnh [0, 0]: trả 0 ngay).
    println!("== 2. giao dich V0: bang tra + nguoi tra phi + tai khoan 165 byte + chuong trinh loader v3");
    let dung_v0 = |do_dai_programdata: usize, gioi_han: Option<u32>| {
        let mt = moi();
        let mut elf = elf_dq.clone();
        elf.resize(do_dai_programdata - 45, 0); // đệm byte 0 sau ELF, như vùng dự trữ của ProgramData
        mt.trien_khai(dq, &elf);
        mt.dat_tai_khoan(token, AccountSharedData::new(2_000_000, 165, &Pubkey::new_from_array([0x5a; 32])));
        mt.dat_bang_tra(bang_tra, &[token]);
        let mut lenh = vec![];
        if let Some(g) = gioi_han {
            lenh.push(ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(g));
        }
        lenh.push(Instruction::new_with_bytes(dq, &[0, 0], vec![AccountMeta::new_readonly(token, false)]));
        let bang = AddressLookupTableAccount { key: bang_tra, addresses: vec![token] };
        let msg = v0::Message::try_compile(&ak, &lenh, &[bang], mt.blockhash).unwrap();
        assert_eq!(msg.address_table_lookups.len(), 1);
        let gd = VersionedTransaction::try_new(VersionedMessage::V0(msg), &[&a]).unwrap();
        (mt, wincode::serialize(&gd).unwrap())
    };
    let n0 = 45 + elf_dq.len();
    let (mt, byte) = dung_v0(n0, None);
    let (tong, so_hang) = phep_cong(&mt, &byte, &ten);
    let kq = mt.thuc_thi_byte(vec![byte]).remove(0);
    println!("[V0, ProgramData {n0} byte, khong dat gioi han] {so_hang} = {tong}");
    println!("    SVM: {} byte, {} ({})", kq.kich_thuoc_tai_khoan_nap, kq.loai, loi(&kq));
    assert_eq!(tong as u32, kq.kich_thuoc_tai_khoan_nap);
    let co_dinh = tong - n0;
    println!("    phan co dinh (khong ke N byte cua ProgramData): {BANG_TRA} + 64 + (64+165) + (64+36) + 64 = {co_dinh}");
    let mac_dinh: usize = 64 * 1024 * 1024;
    println!(
        "    gioi han mac dinh {mac_dinh} byte (64 MiB): N <= {} ; mot tai khoan toi da {} byte (10 MiB), nen gioi han mac dinh khong rang buoc giao dich nay",
        mac_dinh - co_dinh,
        10 * 1024 * 1024
    );

    // 3. Ngưỡng: giới hạn nhỏ nhất mà giao dịch còn được thực thi, tìm bằng tìm kiếm nhị phân.
    println!("== 3. nguong cua SetLoadedAccountsDataSizeLimit (tim nhi phan gioi han nho nhat con thuc thi)");
    let thuc_thi_duoc = |kq: &KetQua| kq.loai == "thuc-thi";
    let tim = |chay: &dyn Fn(u32) -> KetQua| -> u32 {
        let (mut thap, mut cao) = (1u32, 64 * 1024 * 1024); // thap: thất bại; cao: thực thi
        assert!(!thuc_thi_duoc(&chay(thap)) && thuc_thi_duoc(&chay(cao)));
        while cao - thap > 1 {
            let giua = thap + (cao - thap) / 2;
            if thuc_thi_duoc(&chay(giua)) { cao = giua } else { thap = giua }
        }
        cao
    };
    // (a) chuyển SOL, B đã tồn tại
    let chay_chuyen = |g: u32| {
        let mt = moi();
        mt.nap(bk, 10_000_000);
        let byte = legacy(&mt, &[ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(g), chuyen.clone()]);
        mt.thuc_thi_byte(vec![byte]).remove(0)
    };
    // (b) gọi chéo simple_transfer, B đã tồn tại
    let chay_goi_cheo = |g: u32| {
        let mt = moi();
        mt.nap(bk, 10_000_000);
        mt.trien_khai(ct, &elf_ct);
        let byte = legacy(&mt, &[ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(g), cac_gd[4].1[0].clone()]);
        mt.thuc_thi_byte(vec![byte]).remove(0)
    };
    // (c) giao dịch V0 ở mục 2
    let chay_v0 = |g: u32| {
        let (mt, byte) = dung_v0(n0, Some(g));
        mt.thuc_thi_byte(vec![byte]).remove(0)
    };
    println!("{:<34}| {:>8} | {:<28}| {:<60}", "giao dich", "nguong", "tai nguong", "duoi nguong 1 byte");
    let mut nguong_v0 = 0;
    for (nhan, chay) in [
        ("chuyen SOL, B da ton tai", &chay_chuyen as &dyn Fn(u32) -> KetQua),
        ("goi cheo simple_transfer", &chay_goi_cheo),
        ("V0 + bang tra + loader v3", &chay_v0),
    ] {
        let g = tim(chay);
        let (du, thieu) = (chay(g), chay(g - 1));
        assert_eq!(thieu.trang_thai, Err(TransactionError::MaxLoadedAccountsDataSizeExceeded));
        println!(
            "{nhan:<34}| {g:>8} | {:<28}| {}",
            format!("{}, nap {} byte", du.loai, du.kich_thuoc_tai_khoan_nap),
            format!("{} ({}), nap {} byte, CU {}, phi {}", thieu.loai, loi(&thieu), thieu.kich_thuoc_tai_khoan_nap, thieu.don_vi_tinh_toan, thieu.phi.total_fee())
        );
        nguong_v0 = g;
    }
    println!("    moi nguong = S(T) khi khong dat gioi han + 86 (tai khoan ComputeBudget, 64 + 22, do chinh lenh dat gioi han keo vao)");
    println!("    V0: {} = {co_dinh} + {n0} + 86", nguong_v0);

    // 4. Chiều ngược lại: giới hạn cố định 32.768 byte (32 KiB), tìm N lớn nhất của ProgramData.
    println!("== 4. gioi han 32768 byte: N lon nhat cua ProgramData de giao dich V0 con thuc thi");
    let gioi_han = 32 * 1024u32;
    let (mut thap, mut cao) = (n0, 40_000usize); // thap: thực thi; cao: thất bại
    let chay_n = |n: usize| {
        let (mt, byte) = dung_v0(n, Some(gioi_han));
        mt.thuc_thi_byte(vec![byte]).remove(0)
    };
    assert!(thuc_thi_duoc(&chay_n(thap)) && !thuc_thi_duoc(&chay_n(cao)));
    while cao - thap > 1 {
        let giua = thap + (cao - thap) / 2;
        if thuc_thi_duoc(&chay_n(giua)) { thap = giua } else { cao = giua }
    }
    let (du, thieu) = (chay_n(thap), chay_n(thap + 1));
    println!("    N = {thap}: {} ({}), nap {} byte", du.loai, loi(&du), du.kich_thuoc_tai_khoan_nap);
    println!("    N = {}: {} ({}), nap {} byte", thap + 1, thieu.loai, loi(&thieu), thieu.kich_thuoc_tai_khoan_nap);
    println!(
        "    N lon nhat = {gioi_han} - {co_dinh} - 86 = {}; neu bo qua tai khoan ComputeBudget se ra {}",
        gioi_han as usize - co_dinh - 86,
        gioi_han as usize - co_dinh
    );
    assert_eq!(thap, gioi_han as usize - co_dinh - 86);
}
