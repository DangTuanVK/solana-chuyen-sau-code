//! Quy tắc sửa tài khoản của runtime, đo bằng chương trình `sua-trai-phep` (SBPF v3): chương
//! trình S thực hiện đúng các thao tác ghi trong dữ liệu lệnh và không kiểm gì; mọi lỗi là
//! của runtime. Mỗi trường hợp chạy trong một giao dịch riêng trên trạng thái đặt lại từ đầu.
//! Tài khoản: X, Y, W do S sở hữu (8 byte dữ liệu; W toàn byte 0); Z do chương trình khác
//! sở hữu (8 byte dữ liệu).
//! Dùng: cargo run --example quyen_sua -- <đường dẫn tới sua_trai_phep.so>
use {
    solana_account::{AccountSharedData, ReadableAccount},
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_transaction::Transaction,
    svm_thu::MoiTruong,
};

const LAMPORT: i64 = 1;
const DU_LIEU: i64 = 2;
const CHU: i64 = 3;
const CO: i64 = 4;

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn sua_trai_phep.so");
    let elf = std::fs::read(&duong_dan).unwrap();
    let a = Keypair::new_from_array([1; 32]);
    let s = Pubkey::new_from_array([0x54; 32]);
    let khac = Pubkey::new_from_array([0x55; 32]); // chủ của Z, không phải chương trình S
    let (x, y, z, w) = (
        Pubkey::new_from_array([0x61; 32]),
        Pubkey::new_from_array([0x62; 32]),
        Pubkey::new_from_array([0x63; 32]),
        Pubkey::new_from_array([0x64; 32]),
    );
    const SO_DU: u64 = 1_000_000;
    let dung = || {
        let mt = MoiTruong::mainnet();
        mt.nap(a.pubkey(), 1_000_000_000);
        mt.trien_khai(s, &elf);
        for (dia_chi, chu, du_lieu) in [
            (x, s, [1u8, 2, 3, 4, 5, 6, 7, 8]),
            (y, s, [1, 2, 3, 4, 5, 6, 7, 8]),
            (z, khac, [1, 2, 3, 4, 5, 6, 7, 8]),
            (w, s, [0; 8]),
        ] {
            let mut tk = AccountSharedData::new(SO_DU, 8, &chu);
            tk.set_data_from_slice(&du_lieu);
            mt.dat_tai_khoan(dia_chi, tk);
        }
        mt
    };
    let ghi = |k: Pubkey| AccountMeta::new(k, false);
    let doc = |k: Pubkey| AccountMeta::new_readonly(k, false);
    let ten = |k: &Pubkey| match k {
        k if *k == x => "X",
        k if *k == y => "Y",
        k if *k == z => "Z",
        k if *k == w => "W",
        _ => "?",
    };

    // (nhãn, mô tả, tài khoản của lệnh, thao tác (mã, chỉ số, giá trị), nơi sinh lỗi)
    type TruongHop = (&'static str, &'static str, Vec<AccountMeta>, Vec<(i64, u8, i64)>, &'static str);
    let ds: Vec<TruongHop> = vec![
        ("a", "sua du lieu Z (khong so huu, ghi)", vec![ghi(z)], vec![(DU_LIEU, 0, 0)],
            "may ao: vi pham truy cap, doi ma o vm.rs:424-476 (tieu het CU: vm.rs:399-415)"),
        ("b", "giam 1 lamport cua Z (khong so huu, ghi), cong vao X", vec![ghi(z), ghi(x)],
            vec![(LAMPORT, 0, -1), (LAMPORT, 1, 1)], "set_lamports, instruction_accounts.rs:122-124"),
        ("b2", "giam 1 lamport cua Z (khong so huu, chi doc), cong vao X", vec![doc(z), ghi(x)],
            vec![(LAMPORT, 0, -1), (LAMPORT, 1, 1)], "set_lamports, instruction_accounts.rs:122-124"),
        ("b3", "tang 1 lamport cua Z (khong so huu, ghi), tru o X", vec![ghi(z), ghi(x)],
            vec![(LAMPORT, 0, 1), (LAMPORT, 1, -1)], "-"),
        ("c", "tang 1 lamport cua Y (so huu, chi doc), tru o X", vec![doc(y), ghi(x)],
            vec![(LAMPORT, 0, 1), (LAMPORT, 1, -1)], "set_lamports, instruction_accounts.rs:126-128"),
        ("d", "tru 10 lamport o X, cong 9 vao Y (deu so huu, ghi)", vec![ghi(x), ghi(y)],
            vec![(LAMPORT, 0, -10), (LAMPORT, 1, 9)], "TransactionContext::pop, transaction.rs:641-649"),
        ("e", "sua du lieu Y (so huu, chi doc)", vec![doc(y)], vec![(DU_LIEU, 0, 0)],
            "may ao: vi pham truy cap, doi ma o vm.rs:424-476 (tieu het CU: vm.rs:399-415)"),
        ("f", "doi chu X (so huu, ghi, du lieu khac 0)", vec![ghi(x)], vec![(CHU, 0, 0x55)],
            "set_owner, instruction_accounts.rs:101-103"),
        ("f2", "doi chu W (so huu, ghi, du lieu toan 0)", vec![ghi(w)], vec![(CHU, 0, 0x55)], "-"),
        ("f3", "doi chu Z (khong so huu, ghi)", vec![ghi(z)], vec![(CHU, 0, 0x54)],
            "set_owner, instruction_accounts.rs:93-95"),
        ("g", "tang co du lieu X them 10.241 byte", vec![ghi(x)], vec![(CO, 0, 10_241)],
            "deserialize_parameters_for_abiv1, serialization.rs:678-682"),
        ("g2", "tang co du lieu X them 10.240 byte", vec![ghi(x)], vec![(CO, 0, 10_240)],
            "muc giao dich: verify_changes, svm/src/rent_calculator.rs:172-174"),
        ("g3", "tang co du lieu Z (khong so huu, ghi) them 1 byte", vec![ghi(z)], vec![(CO, 0, 1)],
            "can_data_be_resized, instruction_accounts.rs:358-364"),
        ("h", "tru 10 lamport o X, cong 10 vao Y (doi chung)", vec![ghi(x), ghi(y)],
            vec![(LAMPORT, 0, -10), (LAMPORT, 1, 10)], "-"),
        ("i", "sua du lieu X (so huu, ghi; doi chung)", vec![ghi(x)], vec![(DU_LIEU, 0, 0)], "-"),
    ];

    println!("chuong trinh S = {s} (sua_trai_phep.so, {} byte); chu cua Z = {khac}", elf.len());
    println!("X, Y, W: chu S; Z: chu khac; moi tai khoan {SO_DU} lamport, 8 byte du lieu (W toan 0)");
    println!("gioi han CU mac dinh cua giao dich: 200000 (mot lenh khong phai builtin)");
    println!("tep trong cot 'noi sinh loi': vm.rs, serialization.rs thuoc agave/program-runtime/src; instruction_accounts.rs, transaction.rs thuoc agave/transaction-context/src");
    let mut bang = vec![format!(
        "{:<3}| {:<57}| {:<50}| {:>6} | noi sinh loi",
        "", "thao tac", "loi", "CU"
    )];
    for (nhan, mo_ta, tai_khoan, thao_tac, noi) in ds {
        let mt = dung();
        let truoc: Vec<_> = tai_khoan.iter().map(|m| mt.tai_khoan(&m.pubkey).unwrap()).collect();
        let mut du_lieu = Vec::new();
        for (ma, chi_so, v) in &thao_tac {
            du_lieu.push(*ma as u8);
            du_lieu.push(*chi_so);
            du_lieu.extend_from_slice(&v.to_le_bytes());
        }
        let lenh = Instruction::new_with_bytes(s, &du_lieu, tai_khoan.clone());
        let gd = Transaction::new_signed_with_payer(&[lenh], Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = mt.thuc_thi(vec![gd]).remove(0);
        let loi = match &kq.trang_thai {
            Ok(()) => "Ok".to_string(),
            Err(e) => format!("{e:?}"),
        };
        bang.push(format!(
            "{nhan:<3}| {mo_ta:<57}| {loi:<50}| {:>6} | {noi}",
            kq.don_vi_tinh_toan
        ));
        println!("[{nhan}] {mo_ta}: {loi}, CU = {}", kq.don_vi_tinh_toan);
        for d in &kq.nhat_ky {
            println!("  | {d}");
        }
        // Trạng thái sau giao dịch của các tài khoản trong lệnh.
        for (m, t) in tai_khoan.iter().zip(&truoc) {
            let sau = mt.tai_khoan(&m.pubkey).unwrap();
            let doi = sau.lamports() != t.lamports()
                || sau.data() != t.data()
                || sau.owner() != t.owner();
            println!(
                "  {}: lamport {} -> {}, du lieu {} byte (byte 0: {:#04x} -> {:#04x}), chu {} -> {}{}",
                ten(&m.pubkey),
                t.lamports(),
                sau.lamports(),
                sau.data().len(),
                t.data()[0],
                sau.data()[0],
                if *t.owner() == s { "S" } else { "khac" },
                if *sau.owner() == s { "S" } else { "khac" },
                if doi { "" } else { " (khong doi)" },
            );
        }
        println!("  phi {} lamport; tai khoan duoc ghi lai: {}", kq.phi.total_fee(), kq.tai_khoan_ghi.len());
    }
    println!("== bang tong hop (moi truong hop deu co ket cuc thuc-thi va mat 5000 lamport phi)");
    for d in &bang {
        println!("{d}");
    }
}
