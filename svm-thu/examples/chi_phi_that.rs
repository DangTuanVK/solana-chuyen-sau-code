//! Chi phí theo mô hình chi phí của Agave và giới hạn của `CostTracker` (chương 4).
//! Dùng: cargo run --example chi_phi_that -- <đường dẫn tới toi_thieu.so>
//!
//! Phần 1 gọi `CostModel::calculate_cost` trên giao dịch dựng bằng `MoiTruong::dung_giao_dich`.
//! Phần 2–4 nạp giao dịch vào `CostTracker` với giới hạn của mạng chính cho tới khi bị từ chối.
//! Phần 5 thực thi giao dịch bằng SVM và sửa chi phí theo CU đã dùng, như
//! `QosService::remove_or_update_recorded_transaction_costs`
//! (agave/core/src/banking_stage/qos_service.rs:159–204).
use {
    solana_compute_budget_interface::ComputeBudgetInstruction,
    solana_cost_model::{
        cost_model::CostModel,
        cost_tracker::{CostTracker, CostTrackerError},
        transaction_cost::TransactionCost,
    },
    solana_instruction::{AccountMeta, Instruction},
    solana_keypair::Keypair,
    solana_message::{
        VersionedMessage,
        v1::{self, TransactionConfig},
    },
    solana_pubkey::Pubkey,
    solana_runtime_transaction::transaction_with_meta::writable_accounts,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::{Transaction, versioned::VersionedTransaction},
    svm_thu::{GiaoDichDaDung, MoiTruong},
};

/// Khóa sinh từ một số thứ tự, để mỗi lần chạy cho cùng địa chỉ.
fn khoa(n: u32) -> Keypair {
    let mut hat = [0u8; 32];
    hat[..4].copy_from_slice(&n.to_le_bytes());
    hat[31] = 0xc4;
    Keypair::new_from_array(hat)
}

fn dung(mt: &MoiTruong, lenh: &[Instruction], ky: &[&Keypair]) -> GiaoDichDaDung {
    let gd = Transaction::new_signed_with_payer(lenh, Some(&ky[0].pubkey()), ky, mt.blockhash);
    mt.dung_giao_dich(wincode::serialize(&VersionedTransaction::from(gd)).unwrap())
        .expect("giao dịch hợp lệ")
}

fn in_chi_phi(ten: &str, c: &TransactionCost) {
    println!(
        "  {ten:<13} chu_ky={} khoa_ghi={} du_lieu={} chuong_trinh={} nap_du_lieu={} | tong={} | cap_phat={} byte",
        c.signature_cost,
        c.write_lock_cost,
        c.data_bytes_cost,
        c.programs_execution_cost,
        c.loaded_accounts_data_size_cost,
        c.sum(),
        c.allocated_accounts_data_size,
    );
}

fn bao_cao(mt: &MoiTruong, ten: &str, gd: &GiaoDichDaDung) {
    let (uu_tien, chi_phi, thuong) = mt.uu_tien_va_chi_phi(gd).unwrap();
    println!("[{ten}]");
    in_chi_phi("calculate_cost", &mt.chi_phi(gd));
    in_chi_phi("du_tru (QoS)", &mt.chi_phi_du_tru(gd));
    println!("  uu_tien: thuong={thuong} lamport, chi_phi={chi_phi}, uu_tien={uu_tien}");
}

/// Nạp lần lượt các giao dịch do `tao(i)` sinh ra tới khi `try_add` trả lỗi.
fn nap_toi_loi(
    mt: &MoiTruong,
    ten: &str,
    mut tao: impl FnMut(u32) -> GiaoDichDaDung,
) -> (u64, CostTrackerError) {
    let mut bo_dem = CostTracker::default();
    bo_dem.set_limits(mt.gioi_han_chi_phi());
    let mut tai_khoan_dat_nhat = 0;
    let (chi_phi_moi_gd, loi) = loop {
        let gd = tao(bo_dem.transaction_count() as u32);
        let chi_phi = mt.chi_phi_du_tru(&gd);
        match bo_dem.try_add(&chi_phi, writable_accounts(&gd)) {
            Ok(cap_nhat) => tai_khoan_dat_nhat = cap_nhat.updated_costliest_account_cost,
            Err(loi) => break (chi_phi.sum(), loi),
        }
    };
    println!(
        "[{ten}] chi_phi_moi_giao_dich={chi_phi_moi_gd} so_giao_dich_nhan={} loi_o_giao_dich_ke_tiep={loi:?}\n  chi_phi_khoi={} tai_khoan_ghi_dat_nhat={tai_khoan_dat_nhat}",
        bo_dem.transaction_count(),
        bo_dem.block_cost(),
    );
    (bo_dem.transaction_count(), loi)
}

fn main() {
    let duong_dan = std::env::args().nth(1).expect("thiếu đường dẫn tệp toi_thieu.so");
    let mt = MoiTruong::mainnet();
    let (a, b, c) = (khoa(1), khoa(2), khoa(3));
    let (ak, bk) = (a.pubkey(), b.pubkey());
    let chuong_trinh = Pubkey::new_from_array([9; 32]);
    let x = Pubkey::new_from_array([0x58; 32]);
    let chuyen = system_instruction::transfer(&ak, &bk, 10_000_000);
    let goi = |ghi: Pubkey| {
        Instruction::new_with_bytes(chuong_trinh, &[0; 8], vec![AccountMeta::new(ghi, false)])
    };

    println!("== 1. Chi phi tung thanh phan (don vi: CU; cap phat: byte)");
    bao_cao(&mt, "chuyen SOL mac dinh", &dung(&mt, &[chuyen.clone()], &[&a]));
    bao_cao(
        &mt,
        "chuyen SOL + SetComputeUnitLimit(1000) + SetComputeUnitPrice(2000000)",
        &dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(1_000),
                ComputeBudgetInstruction::set_compute_unit_price(2_000_000),
                chuyen.clone(),
            ],
            &[&a],
        ),
    );
    bao_cao(
        &mt,
        "chuyen SOL + SetComputeUnitPrice(2000000), khong dat gioi han CU",
        &dung(
            &mt,
            &[ComputeBudgetInstruction::set_compute_unit_price(2_000_000), chuyen.clone()],
            &[&a],
        ),
    );
    bao_cao(
        &mt,
        "chuyen SOL + SetLoadedAccountsDataSizeLimit(32768)",
        &dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024),
                chuyen.clone(),
            ],
            &[&a],
        ),
    );
    bao_cao(
        &mt,
        "chuyen SOL + SetLoadedAccountsDataSizeLimit(32769)",
        &dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024 + 1),
                chuyen.clone(),
            ],
            &[&a],
        ),
    );
    bao_cao(
        &mt,
        "chuyen SOL + SetComputeUnitLimit(450) + SetLoadedAccountsDataSizeLimit(299)",
        &dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(450),
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(299),
                chuyen.clone(),
            ],
            &[&a],
        ),
    );
    bao_cao(&mt, "goi chuong trinh nguoi dung (8 byte du lieu, ghi X), mac dinh 200000 CU", &dung(&mt, &[goi(x)], &[&a]));
    bao_cao(
        &mt,
        "goi chuong trinh + SetComputeUnitLimit(200000) + SetLoadedAccountsDataSizeLimit(32768)",
        &dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(200_000),
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024),
                goi(x),
            ],
            &[&a],
        ),
    );
    bao_cao(
        &mt,
        "CreateAccount 80 byte (2 chu ky)",
        &dung(
            &mt,
            &[system_instruction::create_account(&ak, &c.pubkey(), 535_600, 80, &chuong_trinh)],
            &[&a, &c],
        ),
    );
    let v1 = |cau_hinh: TransactionConfig| {
        let m = v1::Message::try_compile_with_config(&ak, &[chuyen.clone()], mt.blockhash, cau_hinh)
            .unwrap();
        let gd = VersionedTransaction::try_new(VersionedMessage::V1(m), &[&a]).unwrap();
        mt.dung_giao_dich(wincode::serialize(&gd).unwrap()).unwrap()
    };
    bao_cao(
        &mt,
        "V1 chuyen SOL: CU 1000, phi uu tien 2000 lamport, gioi han nap 149",
        &v1(TransactionConfig::empty()
            .with_compute_unit_limit(1_000)
            .with_priority_fee(2_000)
            .with_loaded_accounts_data_size_limit(149)),
    );
    bao_cao(&mt, "V1 chuyen SOL: cau hinh rong", &v1(TransactionConfig::empty()));

    let gh = mt.gioi_han_chi_phi();
    println!(
        "\n== 2. Gioi han cua CostTracker tren mang chinh (SLOT_PARAMS_200MS x 100/60)\n  tai_khoan_ghi={} khoi={} cap_phat={} byte",
        gh.account_cost, gh.block_cost, gh.allocated_data_size
    );
    println!("  mac dinh cua CostTracker::default(): tai_khoan_ghi={} khoi={} cap_phat={}",
        CostTracker::default().get_account_limit(), CostTracker::default().get_block_limit(),
        CostTracker::default().get_allocated_data_size_limit());

    println!("\n== 3. Nap toi khi bi tu choi (chi phi du tru, moi giao dich mot nguoi tra phi rieng)");
    nap_toi_loi(&mt, "i. goi chuong trinh 200000 CU, cung ghi X", |i| {
        dung(&mt, &[goi(x)], &[&khoa(1000 + i)])
    });
    nap_toi_loi(&mt, "i'. nhu i, co SetComputeUnitLimit(200000) + SetLoadedAccountsDataSizeLimit(32768)", |i| {
        dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(200_000),
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024),
                goi(x),
            ],
            &[&khoa(1000 + i)],
        )
    });
    nap_toi_loi(&mt, "ii. goi chuong trinh 200000 CU, moi giao dich ghi mot tai khoan rieng", |i| {
        dung(&mt, &[goi(khoa(5000 + i).pubkey())], &[&khoa(1000 + i)])
    });
    nap_toi_loi(&mt, "ii'. nhu ii, co SetComputeUnitLimit(200000) + SetLoadedAccountsDataSizeLimit(32768)", |i| {
        dung(
            &mt,
            &[
                ComputeBudgetInstruction::set_compute_unit_limit(200_000),
                ComputeBudgetInstruction::set_loaded_accounts_data_size_limit(32 * 1024),
                goi(khoa(5000 + i).pubkey()),
            ],
            &[&khoa(1000 + i)],
        )
    });
    nap_toi_loi(&mt, "iii. chuyen SOL mac dinh, nguoi gui va nguoi nhan rieng", |i| {
        let gui = khoa(1000 + i);
        dung(
            &mt,
            &[system_instruction::transfer(&gui.pubkey(), &khoa(5000 + i).pubkey(), 1)],
            &[&gui],
        )
    });
    nap_toi_loi(&mt, "iii'. chuyen SOL mac dinh, cung nguoi nhan B", |i| {
        let gui = khoa(1000 + i);
        dung(&mt, &[system_instruction::transfer(&gui.pubkey(), &bk, 1)], &[&gui])
    });

    println!("\n== 4. Thu tu kiem cua try_add_cost");
    {
        let mut bo_dem = CostTracker::default();
        bo_dem.set_limits(gh);
        let gd = dung(&mt, &[goi(x)], &[&a]);
        let mut lon = mt.chi_phi_du_tru(&gd);
        lon.programs_execution_cost = gh.account_cost; // tổng vượt giới hạn tài khoản
        println!(
            "  mot giao dich co tong {} > gioi han tai khoan: {:?}",
            lon.sum(),
            bo_dem.try_add(&lon, writable_accounts(&gd)).map(|_| ())
        );
        lon.programs_execution_cost = gh.block_cost; // tổng vượt cả giới hạn khối
        println!(
            "  mot giao dich co tong {} > gioi han khoi: {:?}",
            lon.sum(),
            bo_dem.try_add(&lon, writable_accounts(&gd)).map(|_| ())
        );
        // Cấp phát: mỗi giao dịch CreateAccount xin 10 MiB (mức tối đa của một tài khoản);
        // giới hạn 50.000.000 byte mỗi khối.
        let mut so = 0;
        let loi = loop {
            let (tra, moi) = (khoa(1000 + so), khoa(5000 + so));
            let gd = dung(
                &mt,
                &[system_instruction::create_account(
                    &tra.pubkey(),
                    &moi.pubkey(),
                    1,
                    10 * 1024 * 1024,
                    &chuong_trinh,
                )],
                &[&tra, &moi],
            );
            match bo_dem.try_add(&mt.chi_phi_du_tru(&gd), writable_accounts(&gd)) {
                Ok(_) => so += 1,
                Err(loi) => break loi,
            }
        };
        println!(
            "  CreateAccount 10485760 byte: nhan {so} giao dich, giao dich ke tiep: {loi:?}; da cap phat {} byte, chi_phi_khoi={}",
            bo_dem.stats().allocated_accounts_data_size,
            bo_dem.block_cost()
        );
        // Hoàn lại: giao dịch ghi hai tài khoản, tài khoản thứ hai đã đầy.
        let mut bo_dem = CostTracker::default();
        bo_dem.set_limits(gh);
        let y = Pubkey::new_from_array([0x59; 32]);
        let day = dung(&mt, &[goi(y)], &[&b]);
        let mut chi_phi_day = mt.chi_phi_du_tru(&day);
        chi_phi_day.programs_execution_cost = gh.account_cost - 100_000;
        bo_dem.try_add(&chi_phi_day, [y].iter()).unwrap();
        let gd = dung(
            &mt,
            &[Instruction::new_with_bytes(
                chuong_trinh,
                &[0; 8],
                vec![AccountMeta::new(x, false), AccountMeta::new(y, false)],
            )],
            &[&a],
        );
        let truoc = (bo_dem.block_cost(), bo_dem.stats().number_of_accounts);
        let kq = bo_dem.try_add(&mt.chi_phi_du_tru(&gd), writable_accounts(&gd)).map(|_| ());
        println!(
            "  Y da co {} CU; giao dich ghi (nguoi tra phi, X, Y) chi phi {}: {kq:?}; chi_phi_khoi {} -> {}, so tai khoan co chi phi {} -> {}",
            chi_phi_day.sum(),
            mt.chi_phi_du_tru(&gd).sum(),
            truoc.0,
            bo_dem.block_cost(),
            truoc.1,
            bo_dem.stats().number_of_accounts
        );
    }

    println!("\n== 5. Du tru truoc thuc thi, sua sau thuc thi (thuc thi bang SVM)");
    let elf = std::fs::read(&duong_dan).unwrap();
    mt.trien_khai(chuong_trinh, &elf);
    mt.nap(ak, 1_000_000_000);
    let mut bo_dem = CostTracker::default();
    bo_dem.set_limits(gh);
    let goi_khong_tk = Instruction::new_with_bytes(chuong_trinh, &[], vec![]);
    for (ten, lenh) in [
        ("chuyen SOL mac dinh", vec![chuyen.clone()]),
        ("goi toi_thieu, mac dinh 200000 CU", vec![goi_khong_tk.clone()]),
    ] {
        let gd_ky = Transaction::new_signed_with_payer(&lenh, Some(&ak), &[&a], mt.blockhash);
        let gd = dung(&mt, &lenh, &[&a]);
        let du_tru = mt.chi_phi_du_tru(&gd);
        let truoc = bo_dem.block_cost();
        bo_dem.try_add(&du_tru, writable_accounts(&gd)).unwrap();
        let sau_du_tru = bo_dem.block_cost();
        let kq = mt.thuc_thi(vec![gd_ky]).remove(0);
        // qos_service.rs:182–195
        let uoc_luong = du_tru.programs_execution_cost() + du_tru.loaded_accounts_data_size_cost();
        let thuc_te = kq.don_vi_tinh_toan
            + CostModel::calculate_loaded_accounts_data_size_cost(kq.kich_thuoc_tai_khoan_nap, &mt.cong);
        bo_dem.update_cost(uoc_luong, thuc_te, writable_accounts(&gd));
        let sau = mt.chi_phi_sau_thuc_thi(&gd, kq.don_vi_tinh_toan, kq.kich_thuoc_tai_khoan_nap);
        println!(
            "[{ten}] trang_thai={:?} CU_da_dung={} byte_nap={}\n  du_tru={} (chuong_trinh+nap = {uoc_luong}) -> sau thuc thi {} (chuong_trinh+nap = {thuc_te})\n  chi_phi_khoi: {truoc} -> {sau_du_tru} (du tru) -> {} (da sua); calculate_cost_for_executed_transaction={}",
            kq.trang_thai,
            kq.don_vi_tinh_toan,
            kq.kich_thuoc_tai_khoan_nap,
            du_tru.sum(),
            du_tru.sum() - uoc_luong + thuc_te,
            bo_dem.block_cost(),
            sau.sum(),
        );
    }
    // Nếu mỗi lô chỉ có một giao dịch và chi phí được sửa ngay sau khi cam kết, số giao dịch
    // chuyển SOL mà giới hạn khối cho phép tính theo chi phí đã sửa.
    let gd = dung(&mt, &[system_instruction::transfer(&ak, &bk, 1)], &[&a]);
    let thuc = mt.chi_phi_sau_thuc_thi(&gd, 150, 213).sum();
    println!(
        "  chuyen SOL (150 CU, 213 byte nap): chi phi sau thuc thi {thuc}; gioi han khoi / chi phi = {} giao dich; theo chi phi du tru {} = {} giao dich",
        gh.block_cost / thuc,
        mt.chi_phi_du_tru(&gd).sum(),
        gh.block_cost / mt.chi_phi_du_tru(&gd).sum()
    );
}
