//! Kích thước tài khoản nạp (loaded accounts data size, SIMD-0186): viết lại phép cộng
//! của `load_transaction_accounts` (agave/svm/src/account_loader.rs:540–651) cho từng
//! giao dịch và so với con số SVM trả về.
//!
//! Quy tắc đọc từ mã:
//!   - mỗi bảng tra địa chỉ giao dịch dùng tới: 8.248 byte (dòng 552–558, hằng ở dòng 53);
//!   - mỗi tài khoản có trong kho: 64 + số byte dữ liệu (`LoadedTransactionAccount::new`,
//!     dòng 149–156);
//!   - tài khoản chưa tồn tại: 0 byte (dòng 677–684); sysvar Instructions: 0 byte (665–671);
//!   - tài khoản chương trình LoaderV3: cộng thêm tài khoản ProgramData một lần,
//!     64 + max(số byte dữ liệu, 45), nếu ProgramData không nằm trong danh sách khóa
//!     (dòng 581–616, nhánh `loaderv3_programdata_size_floor` đã bật).
//! Dùng: cargo run --example nap_tai_khoan -- [toi_thieu.so] [pda_bam.so]
use {
    solana_account::ReadableAccount,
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
    svm_thu::{MoiTruong, in_ket_qua},
};

const CO_SO: usize = 64; // TRANSACTION_ACCOUNT_BASE_SIZE
const BANG_TRA: usize = 8248; // ADDRESS_LOOKUP_TABLE_BASE_SIZE

/// Viết lại phép cộng của `load_transaction_accounts`; trả về tổng và in từng số hạng.
fn phep_cong(mt: &MoiTruong, byte: &[u8], ten: &dyn Fn(&Pubkey) -> String) -> usize {
    let gd = mt.dung_giao_dich(byte.to_vec()).expect("giao dịch hợp lệ");
    let khoa: Vec<Pubkey> = gd.account_keys().iter().copied().collect();
    let mut tong = 0;
    let so_bang = gd.num_lookup_tables();
    if so_bang > 0 {
        println!("    {so_bang} bang tra x {BANG_TRA} = {}", so_bang * BANG_TRA);
        tong += so_bang * BANG_TRA;
    }
    let mut da_tinh: Vec<Pubkey> = Vec::new();
    for k in &khoa {
        match mt.tai_khoan(k) {
            None => println!("    {:<14} chua ton tai: 0", ten(k)),
            Some(tk) => {
                let n = tk.data().len();
                println!("    {:<14} {CO_SO} + {n} = {}", ten(k), CO_SO + n);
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
                    println!("    {:<14} {CO_SO} + {m} = {}", "  ProgramData", CO_SO + m);
                    tong += CO_SO + m;
                    da_tinh.push(programdata_address);
                }
            }
        }
    }
    println!("    tong = {tong}");
    tong
}

fn main() {
    let mt = MoiTruong::mainnet();
    let (a, b) = (Keypair::new_from_array([1; 32]), Keypair::new_from_array([2; 32]));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let ct1 = Pubkey::new_from_array([9; 32]);
    let ct2 = Pubkey::new_from_array([10; 32]);
    let bang_tra = Pubkey::new_from_array([11; 32]);
    let ed25519 = solana_sdk_ids::ed25519_program::id();
    let ten = move |k: &Pubkey| -> String {
        if *k == ak {
            "A".into()
        } else if *k == bk {
            "B".into()
        } else if *k == solana_system_interface::program::id() {
            "System".into()
        } else if *k == solana_sdk_ids::compute_budget::id() {
            "ComputeBudget".into()
        } else if *k == ed25519 {
            "Ed25519".into()
        } else if *k == ct1 {
            "toi_thieu".into()
        } else if *k == ct2 {
            "pda_bam".into()
        } else {
            k.to_string()
        }
    };
    mt.nap(ak, 1_000_000_000);
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let legacy = |lenh: &[Instruction]| {
        wincode::serialize(&VersionedTransaction::from(Transaction::new_signed_with_payer(
            lenh,
            Some(&ak),
            &[&a],
            mt.blockhash,
        )))
        .unwrap()
    };
    let mut bang = vec![format!("{:<34} | {:>8} | {:>6} | {:<11} | loi", "giao dich", "tinh tay", "SVM", "ket cuc")];
    let mut chay = |nhan: &str, byte: Vec<u8>| {
        println!("[{nhan}] phep cong:");
        let tinh = phep_cong(&mt, &byte, &ten);
        let kq = &mt.thuc_thi_byte(vec![byte])[0];
        print!("{}", in_ket_qua(nhan, kq));
        println!("  so_du: a={} b={}", mt.so_du(&ak), mt.so_du(&bk));
        let loi = match &kq.trang_thai {
            Ok(()) => "-".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!(
            "{nhan:<34} | {tinh:>8} | {:>6} | {:<11} | {loi}",
            kq.kich_thuoc_tai_khoan_nap, kq.loai
        ));
    };

    chay("1 chuyen, B chua ton tai", legacy(&[chuyen.clone()]));
    chay("2 chuyen, B da ton tai", legacy(&[chuyen.clone()]));
    chay(
        "3 chuyen + 2 lenh ngan sach",
        legacy(&[
            ComputeBudgetInstruction::set_compute_unit_limit(1_000),
            ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
            chuyen.clone(),
        ]),
    );
    // Giới hạn do người gửi đặt: cần 64 + 64 + 85 + 86 = 299 byte (có thêm tài khoản
    // ComputeBudget vì chính lệnh đặt giới hạn).
    chay(
        "4 gioi han nap 299 (vua du)",
        legacy(&[
            ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(299),
            chuyen.clone(),
        ]),
    );
    chay(
        "5 gioi han nap 298 (thieu 1)",
        legacy(&[
            ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(298),
            chuyen.clone(),
        ]),
    );
    chay(
        "6 gioi han nap 100",
        legacy(&[
            ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(100),
            chuyen.clone(),
        ]),
    );

    // Precompile Ed25519: tài khoản precompile của svm-thu không có dữ liệu.
    let thong_diep = b"abc";
    let chu_ky: [u8; 64] = a.sign_message(thong_diep).into();
    chay(
        "7 precompile Ed25519",
        legacy(&[solana_ed25519_program::new_ed25519_instruction_with_signature(
            thong_diep,
            &chu_ky,
            &ak.to_bytes(),
        )]),
    );

    // V0 với một bảng tra: B lấy từ bảng (chỉ số 0, ghi được).
    mt.dat_bang_tra(bang_tra, &[bk, Pubkey::new_from_array([12; 32])]);
    let bang_tra_tk = AddressLookupTableAccount {
        key: bang_tra,
        addresses: vec![bk, Pubkey::new_from_array([12; 32])],
    };
    let v0_msg = v0::Message::try_compile(&ak, &[chuyen.clone()], &[bang_tra_tk], mt.blockhash).unwrap();
    println!(
        "v0: khoa tinh={} bang tra={} (ghi {:?}, doc {:?}); tai khoan bang tra dai {} byte",
        v0_msg.account_keys.len(),
        v0_msg.address_table_lookups.len(),
        v0_msg.address_table_lookups[0].writable_indexes,
        v0_msg.address_table_lookups[0].readonly_indexes,
        mt.tai_khoan(&bang_tra).unwrap().data().len()
    );
    let v0_gd = VersionedTransaction::try_new(VersionedMessage::V0(v0_msg), &[&a]).unwrap();
    let v0_byte = wincode::serialize(&v0_gd).unwrap();
    println!("v0: kich thuoc giao dich {} byte", v0_byte.len());
    chay("8 v0, B lay tu 1 bang tra", v0_byte);

    // Chương trình LoaderV3: tài khoản chương trình 36 byte và ProgramData (45 byte đầu + ELF).
    let cac_ct = [(ct1, "9 goi toi_thieu", vec![]), (ct2, "10 goi pda_bam (lenh 255)", vec![255u8])];
    for (i, (ct, nhan, du_lieu)) in cac_ct.into_iter().enumerate() {
        let Some(duong_dan) = std::env::args().nth(i + 1) else {
            println!("[{nhan}] bo qua: khong co tep .so");
            continue;
        };
        let elf = std::fs::read(&duong_dan).unwrap();
        mt.trien_khai(ct, &elf);
        println!("{nhan}: elf {} byte", elf.len());
        chay(
            nhan,
            legacy(&[Instruction::new_with_bytes(ct, &du_lieu, Vec::<AccountMeta>::new())]),
        );
    }

    println!("== bang tong hop (byte)");
    for dong in &bang {
        println!("{dong}");
    }
}
