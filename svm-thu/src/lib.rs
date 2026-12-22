//! Môi trường thực thi giao dịch trong tiến trình cho sách "Solana chuyên sâu".
//!
//! Thư viện gọi thẳng `solana_svm::transaction_processor::TransactionBatchProcessor`
//! của Agave v4.5.0, không qua trình xác thực hay RPC. Phần nối với SVM (kho tài
//! khoản, đăng ký chương trình dựng sẵn, triển khai chương trình) viết lại theo
//! `svm/tests/mock_bank.rs` và `svm/tests/integration_test.rs` của Agave (giấy
//! phép Apache-2.0), với bốn điểm khác:
//!
//! 1. Tập cổng tính năng lấy từ mạng chính (`du-lieu/cong-mainnet.tsv`).
//! 2. Môi trường chạy chương trình (syscall, cấu hình máy ảo) tạo bằng
//!    `solana_syscalls::create_program_runtime_environment`, là hàm mà `Bank` gọi.
//! 3. Ngân sách tính toán và phí tính như `Bank::check_compute_budget_and_limits`.
//! 4. Giao dịch đi vào dưới dạng byte trên dây và được dựng thành `RuntimeTransaction`
//!    theo các bước của `Bank::verify_transaction` (xem `MoiTruong::dung_giao_dich`).
//!
//! Ba precompile (Ed25519, secp256k1, secp256r1) chạy qua `InvokeContextCallback`
//! cài giống `Bank`.
//!
//! Những việc thuộc `Bank` mà thư viện này KHÔNG làm: kiểm tuổi blockhash, khóa
//! tài khoản giữa các giao dịch, ghi nhận phí cho người dẫn khối, cập nhật bộ đệm
//! chương trình sau khi một giao dịch triển khai chương trình mới.

use {
    agave_feature_set::{self as feature_set, FeatureSet},
    agave_precompiles::{get_precompile, get_precompiles, is_precompile},
    agave_reserved_account_keys::ReservedAccountKeys,
    agave_transaction_view::{
        resolved_transaction_view::ResolvedTransactionView,
        transaction_version::TransactionVersion,
        transaction_view::{SanitizedTransactionView, UnsanitizedTransactionView},
    },
    solana_account::{
        Account, AccountSharedData, ReadableAccount, WritableAccount,
        state_traits::StateMutWincode as _,
    },
    solana_address_lookup_table_interface::state::{AddressLookupTable, LookupTableMeta},
    solana_clock::{Clock, Epoch, Slot},
    solana_epoch_schedule::EpochSchedule,
    solana_fee::{FeeFeatures, calculate_fee_details},
    solana_fee_structure::FeeDetails,
    solana_hash::Hash,
    solana_message::v0::LoadedAddresses,
    solana_precompile_error::PrecompileError,
    solana_loader_v3_interface::{get_program_data_address, state::UpgradeableLoaderState},
    solana_program_runtime::{
        execution_budget::{
            SVMTransactionExecutionAndFeeBudgetLimits, SVMTransactionExecutionBudget,
        },
        loaded_programs::{BlockRelation, ForkGraph, ProgramRuntimeEnvironments},
        program_cache_entry::ProgramCacheEntry,
        solana_sbpf::program::BuiltinFunctionDefinition as _,
    },
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_runtime_transaction::{
        runtime_transaction::RuntimeTransaction, transaction_meta::TransactionMeta as _,
    },
    solana_sdk_ids::{
        address_lookup_table, bpf_loader, bpf_loader_deprecated, bpf_loader_upgradeable,
        native_loader,
    },
    solana_slot_hashes::SlotHashes,
    solana_svm::{
        account_loader::CheckedTransactionDetails,
        transaction_processing_result::ProcessedTransaction,
        transaction_processor::{
            ExecutionRecordingConfig, TransactionBatchProcessor, TransactionProcessingConfig,
            TransactionProcessingEnvironment,
        },
    },
    solana_svm_callback::{
        AccountLoadCallback, InvokeContextCallback, TransactionProcessingCallback,
    },
    solana_svm_transaction::svm_message::{SVMMessage, SVMStaticMessage},
    solana_syscalls::create_program_runtime_environment,
    solana_sysvar_id::SysvarId,
    solana_transaction::{
        Transaction, sanitized::MessageHash, versioned::VersionedTransaction,
    },
    solana_transaction_error::{AddressLoaderError, TransactionError},
    std::{
        borrow::Cow,
        cmp::Ordering,
        collections::{HashMap, HashSet},
        str::FromStr,
        sync::{Arc, RwLock},
    },
};

/// Các cổng đã bật trên mạng chính (địa chỉ, slot kích hoạt, tên); dòng đầu ghi thời điểm lấy.
pub const CONG_MAINNET: &str = include_str!("../du-lieu/cong-mainnet.tsv");
/// Slot và epoch của mạng chính lúc lấy tập cổng (22/12/2026).
pub const SLOT_MAINNET: Slot = 484_308_550;
pub const EPOCH_MAINNET: Epoch = 1121;
/// Phí cơ sở cho mỗi chữ ký, `FeeStructure::default().lamports_per_signature`.
pub const LAMPORTS_PER_SIGNATURE: u64 = 5000;
/// Kích thước tối đa của giao dịch legacy và V0 (`solana_packet::PACKET_DATA_SIZE`).
pub const PACKET_DATA_SIZE: usize = 1232;

/// Giao dịch đã qua các bước của `Bank::verify_transaction`: dạng mà `Bank` đưa vào SVM.
pub type GiaoDichDaDung = RuntimeTransaction<ResolvedTransactionView<Vec<u8>>>;

/// Đồ thị nhánh một đường thẳng: slot nhỏ hơn là tổ tiên của slot lớn hơn.
pub struct NhanhDonTuyen;

impl ForkGraph for NhanhDonTuyen {
    fn relationship(&self, a: Slot, b: Slot) -> BlockRelation {
        match a.cmp(&b) {
            Ordering::Less => BlockRelation::Ancestor,
            Ordering::Equal => BlockRelation::Equal,
            Ordering::Greater => BlockRelation::Descendant,
        }
    }
}

/// Kho tài khoản trong bộ nhớ; SVM đọc tài khoản qua `AccountLoadCallback`.
#[derive(Default, Clone)]
pub struct KhoTaiKhoan {
    pub tai_khoan: Arc<RwLock<HashMap<Pubkey, AccountSharedData>>>,
    /// Tập cổng, cần cho `Precompile::check_id` và `Precompile::verify`.
    pub cong: Arc<FeatureSet>,
}

/// Hai hàm precompile chép từ `impl InvokeContextCallback for Bank`
/// (runtime/src/bank.rs:6881–6900). Hai hàm về cổ phần giữ mặc định (trả 0).
impl InvokeContextCallback for KhoTaiKhoan {
    fn is_precompile(&self, program_id: &Pubkey) -> bool {
        is_precompile(program_id, |cong: &Pubkey| self.cong.is_active(cong))
    }

    fn process_precompile(
        &self,
        program_id: &Pubkey,
        data: &[u8],
        instruction_datas: Vec<&[u8]>,
    ) -> Result<(), PrecompileError> {
        match get_precompile(program_id, |cong: &Pubkey| self.cong.is_active(cong)) {
            Some(precompile) => precompile.verify(data, &instruction_datas, &self.cong),
            None => Err(PrecompileError::InvalidPublicKey),
        }
    }
}
impl TransactionProcessingCallback for KhoTaiKhoan {}
impl AccountLoadCallback for KhoTaiKhoan {
    fn get_account_shared_data(&self, pubkey: &Pubkey) -> Option<AccountSharedData> {
        self.tai_khoan.read().unwrap().get(pubkey).cloned()
    }
}

/// Kết quả của một giao dịch sau khi qua SVM.
#[derive(Debug, Clone)]
pub struct KetQua {
    /// `Ok(())`, lỗi thực thi (vẫn thu phí), hoặc lỗi khiến giao dịch bị loại.
    pub trang_thai: Result<(), TransactionError>,
    /// `"thuc-thi"`, `"chi-thu-phi"`, `"khong-tac-dung"` hoặc `"bi-loai"`.
    pub loai: &'static str,
    pub don_vi_tinh_toan: u64, // số đơn vị tính toán đã tiêu
    pub phi: FeeDetails,
    pub kich_thuoc_tai_khoan_nap: u32,
    pub nhat_ky: Vec<String>,
    pub du_lieu_tra_ve: Option<(Pubkey, Vec<u8>)>,
    pub so_du_sau: Vec<(Pubkey, u64)>, // số dư các tài khoản SVM trả về cho giao dịch này
    pub tai_khoan_ghi: Vec<Pubkey>, // tài khoản được ghi lại vào kho (xem `thuc_thi_byte`)
}

pub struct MoiTruong {
    pub kho: KhoTaiKhoan,
    pub cong: FeatureSet,
    pub slot: Slot,
    pub epoch: Epoch,
    pub rent: Rent,
    pub blockhash: Hash,
    pub xu_ly: TransactionBatchProcessor<NhanhDonTuyen>,
    /// Khóa dành riêng đang hiệu lực theo tập cổng, như `Bank::get_reserved_account_keys`.
    pub khoa_danh_rieng: HashSet<Pubkey>,
    moi_truong_xu_ly: TransactionProcessingEnvironment,
    // Giữ `Arc` này sống: bộ đệm chương trình chỉ giữ tham chiếu yếu.
    _nhanh: Arc<RwLock<NhanhDonTuyen>>,
}

/// Đọc `du-lieu/cong-mainnet.tsv` thành `FeatureSet` chỉ bật các cổng trong tệp.
pub fn cong_mainnet() -> FeatureSet {
    let mut cong = FeatureSet::default();
    for dong in CONG_MAINNET.lines().filter(|d| !d.starts_with('#')) {
        let mut cot = dong.split('\t');
        let dia_chi = Pubkey::from_str(cot.next().unwrap()).unwrap();
        let slot: u64 = cot.next().unwrap().parse().unwrap();
        cong.activate(&dia_chi, slot);
    }
    cong
}

/// Giá thuê theo các cổng SIMD-0437/0438, như `Bank::apply_feature_activations`:
/// cổng kích hoạt sau cùng quyết định `lamports_per_byte`.
pub fn rent_theo_cong(cong: &FeatureSet) -> Rent {
    let cac_cong = [
        (
            feature_set::set_lamports_per_byte_to_6333::id(),
            feature_set::set_lamports_per_byte_to_6333::LAMPORTS_PER_BYTE,
        ),
        (
            feature_set::set_lamports_per_byte_to_5080::id(),
            feature_set::set_lamports_per_byte_to_5080::LAMPORTS_PER_BYTE,
        ),
        (
            feature_set::set_lamports_per_byte_to_2575::id(),
            feature_set::set_lamports_per_byte_to_2575::LAMPORTS_PER_BYTE,
        ),
        (
            feature_set::set_lamports_per_byte_to_1322::id(),
            feature_set::set_lamports_per_byte_to_1322::LAMPORTS_PER_BYTE,
        ),
        (
            feature_set::set_lamports_per_byte_to_696::id(),
            feature_set::set_lamports_per_byte_to_696::LAMPORTS_PER_BYTE,
        ),
        (
            feature_set::set_lamports_per_byte_to_6960::id(),
            solana_rent::DEFAULT_LAMPORTS_PER_BYTE,
        ),
    ];
    let moi_nhat = cac_cong
        .iter()
        .filter_map(|(id, gia)| cong.activated_slot(id).map(|slot| (slot, *gia)))
        .max_by_key(|(slot, _)| *slot);
    match moi_nhat {
        Some((_, gia)) => Rent::with_lamports_per_byte(gia),
        None => Rent::default(),
    }
}

impl MoiTruong {
    /// Môi trường với tập cổng, slot, epoch và giá thuê của mạng chính ngày 22/12/2026.
    pub fn mainnet() -> Self {
        Self::moi(cong_mainnet(), SLOT_MAINNET, EPOCH_MAINNET)
    }

    pub fn moi(cong: FeatureSet, slot: Slot, epoch: Epoch) -> Self {
        let kho = KhoTaiKhoan {
            cong: Arc::new(cong.clone()),
            ..Default::default()
        };
        let rent = rent_theo_cong(&cong);
        let tinh_nang_svm = cong.runtime_features();
        let ngan_sach = SVMTransactionExecutionBudget::new_with_defaults(
            cong.snapshot().raise_cpi_nesting_limit_to_8,
        );
        // Hai môi trường như Bank: một để thực thi, một (chặt hơn) để kiểm ELF khi triển khai.
        let thuc_thi = create_program_runtime_environment(&tinh_nang_svm, &ngan_sach, false, false)
            .expect("tạo môi trường thực thi");
        let trien_khai = create_program_runtime_environment(&tinh_nang_svm, &ngan_sach, true, false)
            .expect("tạo môi trường triển khai");

        let nhanh = Arc::new(RwLock::new(NhanhDonTuyen));
        let xu_ly = TransactionBatchProcessor::new(
            slot,
            epoch,
            Arc::downgrade(&nhanh),
            Some(thuc_thi.clone()),
        );

        let mut khoa_danh_rieng = ReservedAccountKeys::default();
        khoa_danh_rieng.update_active_set(&cong);
        let blockhash = Hash::new_from_array([7; 32]);
        let moi_truong = Self {
            moi_truong_xu_ly: TransactionProcessingEnvironment {
                blockhash,
                blockhash_lamports_per_signature: LAMPORTS_PER_SIGNATURE,
                alpenglow_migration_succeeded: true,
                epoch_total_stake: 0,
                feature_set: tinh_nang_svm,
                program_runtime_environments: ProgramRuntimeEnvironments::new(
                    thuc_thi, trien_khai,
                ),
                rent: rent.clone(),
            },
            kho,
            cong,
            slot,
            epoch,
            rent,
            blockhash,
            xu_ly,
            khoa_danh_rieng: khoa_danh_rieng.active,
            _nhanh: nhanh,
        };
        moi_truong.dat_sysvar();
        moi_truong
            .xu_ly
            .fill_missing_sysvar_cache_entries(&moi_truong.kho);
        moi_truong.dang_ky_chuong_trinh_dung_san();
        moi_truong
    }

    fn dat_sysvar(&self) {
        let chu = solana_sdk_ids::sysvar::id();
        let clock = Clock {
            slot: self.slot,
            epoch_start_timestamp: 1_797_897_600,
            epoch: self.epoch,
            leader_schedule_epoch: self.epoch + 1,
            unix_timestamp: 1_797_897_600, // 22/12/2026 00:00:00 UTC, giá trị đặt tay
        };
        let mut kho = self.kho.tai_khoan.write().unwrap();
        kho.insert(
            Clock::id(),
            AccountSharedData::new_data(1, &clock, &chu).unwrap(),
        );
        kho.insert(
            Rent::id(),
            AccountSharedData::new_data(1, &self.rent, &chu).unwrap(),
        );
        kho.insert(
            EpochSchedule::id(),
            AccountSharedData::new_data(1, &EpochSchedule::without_warmup(), &chu).unwrap(),
        );
        // SlotHashes chỉ để xét trạng thái của bảng tra địa chỉ (giao dịch V0); một mục
        // cho slot liền trước, băm đặt tay.
        let slot_hashes = SlotHashes::new(&[(self.slot - 1, Hash::new_from_array([6; 32])).into()]);
        kho.insert(
            SlotHashes::id(),
            AccountSharedData::new_data(1, &slot_hashes, &chu).unwrap(),
        );
    }

    /// Đăng ký các chương trình dựng sẵn cần cho sách, tên theo `builtins/src/lib.rs`.
    fn dang_ky_chuong_trinh_dung_san(&self) {
        let ds = [
            (
                solana_system_program::id(),
                "solana_system_program",
                ProgramCacheEntry::new_builtin(
                    solana_system_program::system_processor::Entrypoint::register,
                ),
            ),
            (
                bpf_loader_deprecated::id(),
                "solana_bpf_loader_program",
                ProgramCacheEntry::new_builtin(solana_bpf_loader_program::Entrypoint::register),
            ),
            (
                bpf_loader::id(),
                "solana_bpf_loader_program",
                ProgramCacheEntry::new_builtin(solana_bpf_loader_program::Entrypoint::register),
            ),
            (
                bpf_loader_upgradeable::id(),
                "solana_bpf_loader_upgradeable_program",
                ProgramCacheEntry::new_builtin(solana_bpf_loader_program::Entrypoint::register),
            ),
            (
                solana_sdk_ids::compute_budget::id(),
                "compute_budget_program",
                ProgramCacheEntry::new_builtin(solana_compute_budget_program::Entrypoint::register),
            ),
        ];
        for (id, ten, muc) in ds {
            self.dat_tai_khoan(
                id,
                AccountSharedData::from(Account {
                    lamports: 1,
                    data: ten.as_bytes().to_vec(),
                    owner: native_loader::id(),
                    executable: true,
                    rent_epoch: 0,
                }),
            );
            self.xu_ly.add_builtin(id, muc);
        }
        // Ba precompile (secp256k1, Ed25519, secp256r1): tài khoản rỗng, executable, thuộc
        // native loader, như `Bank::add_precompiled_account` (runtime/src/bank.rs:3507–3540).
        // Không có mục nào trong bộ đệm chương trình: `process_message` rẽ sang
        // `process_precompile` trước khi tìm chương trình.
        for precompile in get_precompiles() {
            if precompile.feature.is_none_or(|c| self.cong.is_active(&c)) {
                self.dat_tai_khoan(
                    precompile.program_id,
                    AccountSharedData::from(Account {
                        lamports: 1,
                        data: vec![],
                        owner: native_loader::id(),
                        executable: true,
                        rent_epoch: u64::MAX, // RENT_EXEMPT_RENT_EPOCH
                    }),
                );
            }
        }
    }

    pub fn dat_tai_khoan(&self, dia_chi: Pubkey, tai_khoan: AccountSharedData) {
        self.kho.tai_khoan.write().unwrap().insert(dia_chi, tai_khoan);
    }

    pub fn tai_khoan(&self, dia_chi: &Pubkey) -> Option<AccountSharedData> {
        self.kho.get_account_shared_data(dia_chi)
    }

    pub fn so_du(&self, dia_chi: &Pubkey) -> u64 {
        self.tai_khoan(dia_chi).map(|t| t.lamports()).unwrap_or(0)
    }

    /// Tạo tài khoản ví (thuộc System Program, không dữ liệu) với số dư cho trước.
    pub fn nap(&self, dia_chi: Pubkey, lamports: u64) {
        self.dat_tai_khoan(
            dia_chi,
            AccountSharedData::new(lamports, 0, &solana_system_program::id()),
        );
    }

    /// Đặt thẳng một chương trình loader-v3 vào kho (cặp tài khoản Program và
    /// ProgramData), coi như đã triển khai ở slot 0. ELF chỉ được kiểm khi nạp
    /// lần đầu để thực thi.
    pub fn trien_khai(&self, chuong_trinh: Pubkey, elf: &[u8]) {
        let dia_chi_du_lieu = get_program_data_address(&chuong_trinh);
        let trang_thai = UpgradeableLoaderState::Program {
            programdata_address: dia_chi_du_lieu,
        };
        let mut tk =
            AccountSharedData::new_data(0, &trang_thai, &bpf_loader_upgradeable::id()).unwrap();
        tk.set_lamports(self.rent.minimum_balance(tk.data().len()));
        tk.set_executable(true);
        self.dat_tai_khoan(chuong_trinh, tk);

        let trang_thai = UpgradeableLoaderState::ProgramData {
            slot: 0,
            upgrade_authority_address: None,
        };
        let dau = UpgradeableLoaderState::size_of_programdata_metadata();
        let kich_thuoc = dau + elf.len();
        let mut tk = AccountSharedData::new_data_with_space(
            self.rent.minimum_balance(kich_thuoc),
            &trang_thai,
            kich_thuoc,
            &bpf_loader_upgradeable::id(),
        )
        .unwrap();
        tk.data_as_mut_slice()[dau..].copy_from_slice(elf);
        self.dat_tai_khoan(dia_chi_du_lieu, tk);
    }

    /// Đặt một bảng tra địa chỉ (ALT) đang hoạt động vào kho: 56 byte siêu dữ liệu và
    /// 32 byte mỗi địa chỉ. Bảng được coi là mở rộng lần cuối ở slot 0, nên mọi địa chỉ
    /// đều dùng được ở slot hiện tại.
    pub fn dat_bang_tra(&self, dia_chi: Pubkey, cac_dia_chi: &[Pubkey]) {
        let bang = AddressLookupTable {
            meta: LookupTableMeta::default(),
            addresses: Cow::Borrowed(cac_dia_chi),
        };
        let du_lieu = bang.serialize_for_tests().unwrap();
        let mut tk = AccountSharedData::new(
            self.rent.minimum_balance(du_lieu.len()),
            du_lieu.len(),
            &address_lookup_table::id(),
        );
        tk.set_data_from_slice(&du_lieu);
        self.dat_tai_khoan(dia_chi, tk);
    }

    /// Nạp địa chỉ từ các bảng tra của một giao dịch V0, theo
    /// `Bank::load_addresses_for_view` (runtime/src/bank.rs:5780–5792) và
    /// `Accounts::load_lookup_table_addresses_into` (accounts-db/src/accounts.rs:112–165).
    /// Legacy và V1 không có bảng tra.
    fn nap_dia_chi(
        &self,
        gd: &SanitizedTransactionView<Vec<u8>>,
    ) -> Result<Option<LoadedAddresses>, AddressLoaderError> {
        match gd.version() {
            TransactionVersion::Legacy | TransactionVersion::V1 => Ok(None),
            TransactionVersion::V0 => {
                let slot_hashes = self
                    .xu_ly
                    .sysvar_cache()
                    .get_slot_hashes()
                    .map_err(|_| AddressLoaderError::SlotHashesSysvarNotFound)?;
                let mut nap = LoadedAddresses::default();
                for tra in gd.address_table_lookup_iter() {
                    let tk = self
                        .tai_khoan(tra.account_key)
                        .ok_or(AddressLoaderError::LookupTableAccountNotFound)?;
                    if tk.owner() != &address_lookup_table::id() {
                        return Err(AddressLoaderError::InvalidAccountOwner);
                    }
                    let bang = AddressLookupTable::deserialize(tk.data())
                        .map_err(|_| AddressLoaderError::InvalidAccountData)?;
                    for (chi_so, dich) in [
                        (tra.writable_indexes, &mut nap.writable),
                        (tra.readonly_indexes, &mut nap.readonly),
                    ] {
                        let dia_chi = bang
                            .lookup_iter(self.slot, chi_so, &slot_hashes)
                            .map_err(|_| AddressLoaderError::LookupTableAccountNotFound)?;
                        for d in dia_chi {
                            dich.push(d.ok_or(AddressLoaderError::InvalidLookupIndex)?);
                        }
                    }
                }
                Ok(Some(nap))
            }
        }
    }

    /// Dựng `RuntimeTransaction` từ byte trên dây theo các bước của
    /// `Bank::verify_transaction` với `FullVerification` (runtime/src/bank.rs:5726–5776):
    /// kích thước tối đa theo phiên bản, `sanitize` của `agave-transaction-view`, kiểm
    /// chữ ký, `RuntimeTransaction::<SanitizedTransactionView>::try_new` (trong đó có
    /// `validate_transaction_limits`), nạp địa chỉ từ bảng tra và
    /// `RuntimeTransaction::<ResolvedTransactionView>::try_new` với tập khóa dành riêng.
    /// Phép kiểm chữ ký chép từ `verify_transaction_view_signatures`
    /// (perf/src/sigverify.rs:50–58) để không kéo crate `solana-perf`.
    pub fn dung_giao_dich(&self, byte: Vec<u8>) -> Result<GiaoDichDaDung, TransactionError> {
        let gd = UnsanitizedTransactionView::try_new_unsanitized(byte)
            .map_err(|_| TransactionError::SanitizeFailure)?;
        let kich_thuoc_toi_da = match gd.version() {
            TransactionVersion::V1 => solana_message::v1::MAX_TRANSACTION_SIZE,
            _ => PACKET_DATA_SIZE,
        };
        if gd.data().len() > kich_thuoc_toi_da {
            return Err(TransactionError::SanitizeFailure);
        }
        let gd = gd.sanitize().map_err(|_| TransactionError::SanitizeFailure)?;
        let thong_diep = gd.message_data();
        if !gd
            .signatures()
            .iter()
            .zip(gd.static_account_keys())
            .all(|(chu_ky, khoa)| chu_ky.verify(khoa.as_ref(), thong_diep))
        {
            return Err(TransactionError::SignatureFailure);
        }
        let gd = RuntimeTransaction::<SanitizedTransactionView<_>>::try_new(
            gd,
            MessageHash::Compute,
            None,
        )?;
        let dia_chi_nap = self.nap_dia_chi(&gd)?;
        RuntimeTransaction::<ResolvedTransactionView<_>>::try_new(
            gd,
            dia_chi_nap,
            &self.khoa_danh_rieng,
        )
    }

    /// Ngân sách và phí của một giao dịch, theo nhánh mặc định của
    /// `Bank::check_compute_budget_and_limits` (runtime/src/bank/check_transactions.rs).
    pub fn ngan_sach_va_phi(
        &self,
        gd: &GiaoDichDaDung,
    ) -> Result<SVMTransactionExecutionAndFeeBudgetLimits, TransactionError> {
        let cau_hinh = gd.transaction_configuration(&self.cong)?;
        let phi = calculate_fee_details(
            gd,
            LAMPORTS_PER_SIGNATURE,
            cau_hinh.priority_fee_lamports,
            FeeFeatures {},
        );
        Ok(SVMTransactionExecutionAndFeeBudgetLimits {
            budget: SVMTransactionExecutionBudget {
                compute_unit_limit: u64::from(cau_hinh.compute_unit_limit),
                heap_size: cau_hinh.updated_heap_bytes,
                ..SVMTransactionExecutionBudget::new_with_defaults(
                    self.cong.snapshot().raise_cpi_nesting_limit_to_8,
                )
            },
            loaded_accounts_data_size_limit: cau_hinh.loaded_accounts_data_size_limit,
            fee_details: phi,
        })
    }

    /// Thực thi một lô giao dịch legacy theo thứ tự và ghi thay đổi tài khoản vào kho.
    /// Mỗi giao dịch được chuyển thành byte trên dây và đi cùng đường với
    /// `thuc_thi_phien_ban`.
    pub fn thuc_thi(&self, giao_dich: Vec<Transaction>) -> Vec<KetQua> {
        self.thuc_thi_phien_ban(giao_dich.into_iter().map(VersionedTransaction::from).collect())
    }

    /// Thực thi một lô giao dịch có phiên bản (legacy, V0, V1).
    pub fn thuc_thi_phien_ban(&self, giao_dich: Vec<VersionedTransaction>) -> Vec<KetQua> {
        self.thuc_thi_byte(
            giao_dich
                .iter()
                .map(|g| wincode::serialize(g).expect("tuần tự hóa giao dịch"))
                .collect(),
        )
    }

    /// Thực thi một lô giao dịch dạng byte trên dây; giao dịch không dựng được nhận `bi-loai`.
    pub fn thuc_thi_byte(&self, giao_dich: Vec<Vec<u8>>) -> Vec<KetQua> {
        let bi_loai = |loi: TransactionError| KetQua {
            trang_thai: Err(loi),
            loai: "bi-loai",
            don_vi_tinh_toan: 0,
            phi: FeeDetails::default(),
            kich_thuoc_tai_khoan_nap: 0,
            nhat_ky: Vec::new(),
            du_lieu_tra_ve: None,
            so_du_sau: Vec::new(),
            tai_khoan_ghi: Vec::new(),
        };
        let mut gd: Vec<GiaoDichDaDung> = Vec::new();
        let mut vi_tri: Vec<Result<usize, TransactionError>> = Vec::new(); // vị trí trong `gd`
        for byte in giao_dich {
            vi_tri.push(self.dung_giao_dich(byte).map(|g| {
                gd.push(g);
                gd.len() - 1
            }));
        }
        let kiem = gd
            .iter()
            .map(|g| {
                self.ngan_sach_va_phi(g)
                    .map(|ns| CheckedTransactionDetails::new(self.dia_chi_nonce(g), ns))
            })
            .collect();
        let cau_hinh = TransactionProcessingConfig {
            recording_config: ExecutionRecordingConfig {
                enable_cpi_recording: true,
                enable_log_recording: true,
                enable_return_data_recording: true,
                enable_transaction_balance_recording: false,
            },
            ..Default::default()
        };
        let dau_ra = self.xu_ly.load_and_execute_sanitized_transactions(
            &self.kho,
            &gd,
            kiem,
            &self.moi_truong_xu_ly,
            &cau_hinh,
        );
        lenh_trong::ghi(&dau_ra.processing_results); // chương 12: lệnh trong (CPI) của lô vừa chạy

        let mut ket_qua_svm = Vec::new();
        for (i, kq) in dau_ra.processing_results.iter().enumerate() {
            match kq {
                Ok(da_xu_ly) => {
                    // Số dư mà SVM trả về cho từng giao dịch; với một lô nhiều giao dịch, đây
                    // là trạng thái ngay sau giao dịch đó, trước các giao dịch đứng sau trong lô.
                    let mut so_du_sau = Vec::new();
                    // Tài khoản được ghi lại vào kho, theo `collect_accounts_to_store`
                    // (runtime/src/account_saver.rs:54–162): giao dịch thành công ghi các tài
                    // khoản ghi được đã bị chạm tới; giao dịch thất bại hoặc chỉ-thu-phí ghi
                    // các tài khoản hoàn lại (người trả phí, tài khoản nonce nếu có).
                    let mut tai_khoan_ghi = Vec::new();
                    let loai = match da_xu_ly {
                        ProcessedTransaction::Executed(tt) => {
                            if tt.was_successful() {
                                for (j, (dia_chi, tk)) in
                                    tt.loaded_transaction.accounts.iter().enumerate()
                                {
                                    so_du_sau.push((*dia_chi, tk.lamports()));
                                    // Quy tắc của `collect_accounts_for_successful_tx`
                                    // (runtime/src/account_saver.rs:116–143): ghi được, đã bị
                                    // chạm tới, và không phải chương trình chỉ được gọi.
                                    if gd[i].is_writable(j)
                                        && tt.loaded_transaction.touched_flags[j]
                                        && !(gd[i].is_invoked(j) && !gd[i].is_instruction_account(j))
                                    {
                                        tai_khoan_ghi.push(*dia_chi);
                                        self.ghi(*dia_chi, tk.clone());
                                    }
                                }
                            } else {
                                for (dia_chi, tk) in &tt.loaded_transaction.rollback_accounts {
                                    so_du_sau.push((*dia_chi, tk.lamports()));
                                    tai_khoan_ghi.push(*dia_chi);
                                    self.ghi(*dia_chi, tk.clone());
                                }
                            }
                            "thuc-thi"
                        }
                        ProcessedTransaction::FeesOnly(chi_phi) => {
                            for (dia_chi, tk) in &chi_phi.rollback_accounts {
                                so_du_sau.push((*dia_chi, tk.lamports()));
                                tai_khoan_ghi.push(*dia_chi);
                                self.ghi(*dia_chi, tk.clone());
                            }
                            "chi-thu-phi"
                        }
                        ProcessedTransaction::NoOp(_) => "khong-tac-dung",
                    };
                    let chi_tiet = da_xu_ly.execution_details();
                    ket_qua_svm.push(KetQua {
                        trang_thai: da_xu_ly.status(),
                        loai,
                        don_vi_tinh_toan: da_xu_ly.executed_units(),
                        phi: da_xu_ly.fee_details(),
                        kich_thuoc_tai_khoan_nap: da_xu_ly.loaded_accounts_data_size(),
                        nhat_ky: chi_tiet
                            .and_then(|c| c.log_messages.clone())
                            .unwrap_or_default(),
                        du_lieu_tra_ve: chi_tiet
                            .and_then(|c| c.return_data.clone())
                            .map(|d| (d.program_id, d.data)),
                        so_du_sau,
                        tai_khoan_ghi,
                    });
                }
                Err(loi) => ket_qua_svm.push(bi_loai(loi.clone())),
            }
        }
        vi_tri
            .into_iter()
            .map(|v| match v {
                Ok(i) => ket_qua_svm[i].clone(),
                Err(loi) => bi_loai(loi),
            })
            .collect()
    }

    fn ghi(&self, dia_chi: Pubkey, tk: AccountSharedData) {
        // Tài khoản hết lamport bị xóa khỏi trạng thái.
        if tk.lamports() == 0 {
            self.kho.tai_khoan.write().unwrap().remove(&dia_chi);
        } else {
            self.dat_tai_khoan(dia_chi, tk);
        }
    }
}

/// In một kết quả theo dạng cố định để lưu vào `ket-qua/`.
pub fn in_ket_qua(ten: &str, kq: &KetQua) -> String {
    let mut s = format!(
        "[{ten}] loai={} trang_thai={:?}\n  don_vi_tinh_toan={} phi_chu_ky={} phi_uu_tien={} tai_khoan_nap={} byte\n",
        kq.loai,
        kq.trang_thai,
        kq.don_vi_tinh_toan,
        kq.phi.transaction_fee(),
        kq.phi.prioritization_fee(),
        kq.kich_thuoc_tai_khoan_nap,
    );
    for dong in &kq.nhat_ky {
        s.push_str(&format!("  | {dong}\n"));
    }
    if let Some((ct, dl)) = &kq.du_lieu_tra_ve {
        s.push_str(&format!("  tra_ve[{ct}] = {dl:02x?}\n"));
    }
    s
}

pub mod chi_phi;

// ---------------------------------------------------------------------------------------
// Chương 5: nonce bền. Phần này đặt ở cuối tệp để số dòng của `thuc_thi`,
// `thuc_thi_phien_ban` và `thuc_thi_byte` (xuất hiện trong các vết gdb của chương 2–4)
// không đổi.
//
// Giao dịch dùng nonce bền được nhận ra như `Bank::check_transactions`: lệnh đầu là
// `AdvanceNonceAccount` và blockhash của giao dịch khác blockhash của môi trường. Địa chỉ
// tài khoản nonce được chuyển cho SVM qua `CheckedTransactionDetails`; SVM kiểm lại tài
// khoản trong `validate_transaction_nonce` (svm/src/transaction_processor.rs:890–959).
// ---------------------------------------------------------------------------------------
use solana_nonce::{
    state::{DurableNonce, State as TrangThaiNonce},
    versions::Versions as PhienBanNonce,
};

impl MoiTruong {
    /// Đặt một tài khoản nonce bền đã khởi tạo vào kho (80 byte, thuộc System Program).
    /// Giá trị nonce lưu trong tài khoản là `DurableNonce::from_blockhash(hat)`; trả về giá
    /// trị đó, là blockhash mà giao dịch dùng nonce phải ghi. Lần gọi đầu cũng đặt sysvar
    /// RecentBlockhashes (đã lỗi thời): lệnh AdvanceNonceAccount của System Program vẫn đọc
    /// sysvar này và đòi khác rỗng (programs/system/src/system_processor.rs:415–426); một
    /// mục là blockhash của môi trường. Môi trường không dùng nonce không có sysvar này.
    pub fn dat_nonce(&self, dia_chi: Pubkey, quyen: &Pubkey, hat: &Hash, lamports: u64) -> Hash {
        #[allow(deprecated)]
        {
            use solana_sysvar::recent_blockhashes::{IterItem, RecentBlockhashes};
            let gan_day: RecentBlockhashes =
                [IterItem(0, &self.blockhash, LAMPORTS_PER_SIGNATURE)].into_iter().collect();
            self.dat_tai_khoan(
                RecentBlockhashes::id(),
                AccountSharedData::new_data(1, &gan_day, &solana_sdk_ids::sysvar::id()).unwrap(),
            );
            self.xu_ly.fill_missing_sysvar_cache_entries(&self.kho);
        }
        let nonce = DurableNonce::from_blockhash(hat);
        let trang_thai = PhienBanNonce::new(TrangThaiNonce::new_initialized(
            quyen,
            nonce,
            LAMPORTS_PER_SIGNATURE,
        ));
        let mut tk =
            AccountSharedData::new(lamports, TrangThaiNonce::size(), &solana_system_program::id());
        tk.set_state(&trang_thai).expect("ghi trạng thái nonce");
        self.dat_tai_khoan(dia_chi, tk);
        *nonce.as_hash()
    }

    /// Giá trị nonce đang lưu trong một tài khoản nonce đã khởi tạo.
    pub fn nonce(&self, dia_chi: &Pubkey) -> Option<Hash> {
        let tk = self.tai_khoan(dia_chi)?;
        let phien_ban: PhienBanNonce = tk.state().ok()?;
        match phien_ban.state() {
            TrangThaiNonce::Initialized(dl) => Some(dl.blockhash()),
            TrangThaiNonce::Uninitialized => None,
        }
    }

    /// Địa chỉ tài khoản nonce nếu giao dịch dùng nonce bền, theo
    /// `Bank::check_nonce_semantics` (runtime/src/bank/check_transactions.rs:225–237):
    /// blockhash của giao dịch khác nonce kế tiếp và lệnh đầu là `AdvanceNonceAccount`
    /// trên một tài khoản được yêu cầu quyền ghi. Giao dịch ghi blockhash của môi trường
    /// không được xét là giao dịch nonce (trên `Bank`, blockhash còn hạn được ưu tiên).
    pub fn dia_chi_nonce(&self, gd: &GiaoDichDaDung) -> Option<Pubkey> {
        let ke_tiep = DurableNonce::from_blockhash(&self.blockhash);
        if gd.recent_blockhash() == &self.blockhash || gd.recent_blockhash() == ke_tiep.as_hash() {
            return None;
        }
        gd.get_durable_nonce(true).copied()
    }
}

// Chương 6: gọi thẳng máy ảo solana-sbpf (đặt ở cuối tệp để giữ nguyên số dòng phía trên).
pub mod may_ao;

// Chương 12: lệnh trong (inner instructions) của lô giao dịch vừa thực thi. Đặt ở cuối tệp và
// trong mô-đun riêng để giữ nguyên số dòng phía trên (tới lời gọi SVM ở dòng 623).
pub mod lenh_trong;
