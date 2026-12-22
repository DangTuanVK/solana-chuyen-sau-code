//! Ví dụ `bam_bank`: LtHash của một `Bank` kiểm thử và băm bank
//! (`Bank::freeze`, agave:runtime/src/bank.rs:3294; `hash_internal_state`, :5592;
//! `enqueue_on_chain_accounts_lt_hash_updates`, runtime/src/bank/accounts_lt_hash.rs:59;
//! `calculate_accounts_lt_hash_at_startup_from_index`, accounts-db/src/accounts_db.rs:3532).
//!
//! Các module runtime trong crate dùng crate `solana_accounts_db` thật, nên ở đây
//! `lt_hash_account` là hàm của crate đó (cùng mã nguồn với bản trong crate này).
use {
    super::{abc, hex, khoa_a, khoa_b, khoa_c, lthash::byte_cua, so, ten, thu_muc_tam},
    crate::{
        bank::{Bank, BankTestConfig},
        bank_forks::BankForks,
        genesis_utils::create_genesis_config_with_leader_ex,
    },
    agave_feature_set::FeatureSet,
    solana_account::{AccountSharedData, ReadableAccount},
    solana_accounts_db::{
        accounts_db::{ACCOUNTS_DB_CONFIG_FOR_TESTING, AccountsDb, AccountsDbConfig},
        accounts_file::AccountsFileProvider,
    },
    solana_cluster_type::ClusterType,
    solana_fee_calculator::FeeRateGovernor,
    solana_genesis_config::GenesisConfig,
    solana_hash::Hash,
    solana_keypair::Keypair,
    solana_lattice_hash::lt_hash::LtHash,
    solana_leader_schedule::SlotLeader,
    solana_pubkey::Pubkey,
    solana_rent::Rent,
    solana_sha256_hasher::hashv,
    solana_signer::Signer,
    std::{
        fmt::Write,
        sync::{Arc, RwLock},
    },
};

pub fn khoa_bi_mat(b: u8) -> Keypair {
    Keypair::new_from_array([b; 32])
}
/// Tài khoản mint của genesis (hạt giống 0x01 lặp 32 lần).
pub fn mint() -> Keypair {
    khoa_bi_mat(0x01)
}
pub fn lanh_dao() -> SlotLeader {
    SlotLeader { id: khoa_bi_mat(0x10).pubkey(), vote_address: khoa_bi_mat(0x30).pubkey() }
}

/// Genesis tất định: khóa cố định, thời điểm tạo cố định, mọi cổng tính năng bật, phí 5.000
/// lamport mỗi chữ ký.
pub fn genesis() -> GenesisConfig {
    let mut g = create_genesis_config_with_leader_ex(
        1_000_000_000_000,
        &mint().pubkey(),
        &khoa_bi_mat(0x10).pubkey(),
        &khoa_bi_mat(0x30).pubkey(),
        &khoa_bi_mat(0x50).pubkey(),
        None,
        42_000_000_000,
        500_000_000_000,
        FeeRateGovernor::new(5000, 0),
        Rent::default(),
        ClusterType::Development,
        &FeatureSet::all_enabled(),
        vec![],
    );
    g.creation_time = 1_700_000_000;
    g
}

pub fn cau_hinh_kho() -> AccountsDbConfig {
    AccountsDbConfig {
        accounts_file_provider: AccountsFileProvider::AppendVec,
        ..ACCOUNTS_DB_CONFIG_FOR_TESTING
    }
}

/// Bank gốc (slot 0) với thư mục tài khoản `<tmp>/kho-thu-<ten>`.
pub fn bank_goc(ten_thu_muc: &str) -> (Arc<Bank>, Arc<RwLock<BankForks>>) {
    let thu_muc = thu_muc_tam(ten_thu_muc);
    Bank::new_with_paths_for_tests(
        &genesis(),
        Some(BankTestConfig { accounts_db_config: cau_hinh_kho() }),
        vec![thu_muc],
        Some(lanh_dao()),
    )
    .wrap_with_bank_forks_for_tests()
}

/// Đăng ký đủ tick của slot với mã băm tất định SHA-256("tick" ‖ slot ‖ i).
pub fn tick_du(bank: &Bank) {
    let mut i = 0u64;
    while bank.tick_height() < bank.max_tick_height() {
        bank.register_tick_for_test(&hashv(&[b"tick", &bank.slot().to_le_bytes(), &i.to_le_bytes()]));
        i += 1;
    }
}

pub fn dong_bang(bank: &Bank) {
    tick_du(bank);
    bank.freeze();
}

pub fn bank_con(cha: &Arc<Bank>, slot: u64) -> Arc<Bank> {
    Arc::new(Bank::new_from_parent(cha.clone(), lanh_dao(), slot))
}

/// LtHash đầy đủ (2.048 byte) của bank; trường `accounts_lt_hash` là riêng của `Bank`, đọc qua
/// bản sao trong `get_fields_to_serialize` (bank.rs:2384, `pub(crate)`).
pub fn lt_cua_bank(bank: &Bank) -> LtHash {
    if bank.block_id().is_none() {
        bank.set_block_id(Some(Default::default()));
    }
    bank.get_fields_to_serialize().accounts_lt_hash.0
}

/// Băm bank tính lại theo `hash_internal_state` (không có hard fork):
/// h0 = SHA-256(parent_hash ‖ signature_count (8, LE) ‖ last_blockhash); h1 = SHA-256(h0 ‖ L).
pub fn bam_bank_tinh_lai(parent_hash: &Hash, so_chu_ky: u64, last_blockhash: &Hash, l: &LtHash) -> (Hash, Hash) {
    let h0 = hashv(&[parent_hash.as_ref(), &so_chu_ky.to_le_bytes(), last_blockhash.as_ref()]);
    let h1 = hashv(&[h0.as_ref(), byte_cua(l)]);
    (h0, h1)
}

pub fn bam_tk(pk: &Pubkey, acc: &AccountSharedData) -> LtHash {
    AccountsDb::lt_hash_account(acc, pk).0
}

/// Tên dễ đọc của các địa chỉ xuất hiện trong ví dụ.
pub fn nhan(pk: &Pubkey) -> String {
    use solana_sdk_ids::sysvar;
    let bang: [(Pubkey, &str); 12] = [
        (khoa_a(), "A"),
        (khoa_b(), "B"),
        (khoa_c(), "C"),
        (mint().pubkey(), "mint"),
        (lanh_dao().id, "lanh dao"),
        (sysvar::clock::id(), "sysvar Clock"),
        (sysvar::slot_hashes::id(), "sysvar SlotHashes"),
        (sysvar::slot_history::id(), "sysvar SlotHistory"),
        (sysvar::recent_blockhashes::id(), "sysvar RecentBlockhashes"),
        (sysvar::epoch_rewards::id(), "sysvar EpochRewards"),
        (sysvar::stake_history::id(), "sysvar StakeHistory"),
        (solana_sdk_ids::incinerator::id(), "incinerator"),
    ];
    bang.iter().find(|(k, _)| k == pk).map(|(_, n)| n.to_string()).unwrap_or_else(|| pk.to_string())
}

/// Tài khoản đã ghi ở slot của `bank` (sắp theo tên), kèm bản trước đó đọc từ bank cha.
pub fn da_doi(bank: &Bank, cha: &Bank) -> Vec<(Pubkey, Option<AccountSharedData>, AccountSharedData)> {
    let mut v: Vec<_> = bank
        .get_all_accounts_modified_since_parent()
        .into_iter()
        .map(|(pk, moi)| (pk, cha.get_account(&pk), moi))
        .collect();
    v.sort_by_key(|x| nhan(&x.0));
    v
}

/// L_con dự kiến = L_cha − Σ l(bản cũ) + Σ l(bản mới) trên các tài khoản đã đổi.
pub fn lt_du_kien(l_cha: &LtHash, doi: &[(Pubkey, Option<AccountSharedData>, AccountSharedData)]) -> LtHash {
    let mut l = l_cha.clone();
    for (pk, cu, moi) in doi {
        if let Some(cu) = cu {
            l.mix_out(&bam_tk(pk, cu));
        }
        l.mix_in(&bam_tk(pk, moi));
    }
    l
}

/// Băm lại toàn bộ tài khoản bằng `scan_all_accounts`; trả về (LtHash, số tài khoản).
pub fn bam_lai_toan_bo(bank: &Bank) -> (LtHash, usize) {
    let mut l = LtHash::identity();
    let mut n = 0;
    bank.scan_all_accounts(|x| {
        if let Some((pk, acc, _slot)) = x {
            l.mix_in(&bam_tk(pk, &acc));
            n += 1;
        }
    })
    .unwrap();
    (l, n)
}

pub struct KichBan {
    pub bank0: Arc<Bank>,
    pub bank1: Arc<Bank>,
    pub bank2: Arc<Bank>,
    pub forks: Arc<RwLock<BankForks>>,
}

/// Slot 0: ghi A, B, C (không qua giao dịch). Slot 1: một giao dịch chuyển 1.000.000.000 lamport
/// từ mint sang A. Slot 2: ghi B với byte dữ liệu đầu 0xFF và đóng C (không qua giao dịch).
pub fn kich_ban(ten_thu_muc: &str) -> KichBan {
    let (bank0, forks) = bank_goc(ten_thu_muc);
    for (pk, acc) in abc() {
        bank0.store_account(&pk, &acc);
    }
    dong_bang(&bank0);
    let bank1 = bank_con(&bank0, 1);
    bank1.transfer(1_000_000_000, &mint(), &khoa_a()).unwrap();
    dong_bang(&bank1);
    let bank2 = bank_con(&bank1, 2);
    bank2.store_account(&khoa_b(), &super::ba_tang_b(0xFF));
    bank2.store_account(&khoa_c(), &super::tk(0, vec![], Pubkey::default()));
    dong_bang(&bank2);
    KichBan { bank0, bank1, bank2, forks }
}

fn in_bank(o: &mut String, bank: &Bank) -> LtHash {
    let l = lt_cua_bank(bank);
    writeln!(o, "slot {}: BankId = {}, parent_slot = {}", bank.slot(), u64::from(bank.bank_id()), bank.parent_slot()).unwrap();
    writeln!(o, "  parent_hash     = {}", bank.parent_hash()).unwrap();
    writeln!(o, "  signature_count = {}", bank.signature_count()).unwrap();
    writeln!(o, "  last_blockhash  = {}", bank.last_blockhash()).unwrap();
    writeln!(o, "  accounts_lt_hash: 4 phan tu dau = {:04x?}, checksum = {}", &l.0[..4], l.checksum()).unwrap();
    writeln!(o, "  get_snapshot_hash() = {} (bang checksum: {})", bank.get_snapshot_hash().0, bank.get_snapshot_hash().0.to_bytes() == l.checksum().0).unwrap();
    let (h0, h1) = bam_bank_tinh_lai(&bank.parent_hash(), bank.signature_count(), &bank.last_blockhash(), &l);
    writeln!(o, "  h0 = SHA-256(parent_hash || signature_count || last_blockhash) = {h0}").unwrap();
    writeln!(o, "  h1 = SHA-256(h0 || 2.048 byte LtHash)                          = {h1}").unwrap();
    writeln!(o, "  bank.hash()                                                    = {} (bang h1: {})", bank.hash(), bank.hash() == h1).unwrap();
    writeln!(o, "  capitalization = {}", so(bank.capitalization())).unwrap();
    l
}

fn in_doi(o: &mut String, doi: &[(Pubkey, Option<AccountSharedData>, AccountSharedData)]) {
    writeln!(o, "  tai khoan da ghi trong slot: {}", doi.len()).unwrap();
    for (pk, cu, moi) in doi {
        let cu_s = cu.as_ref().map(|a| format!("{} lamport, {} byte", a.lamports(), a.data().len())).unwrap_or("(chua co)".into());
        writeln!(o, "    {:<24} {} -> {} lamport, {} byte", nhan(pk), cu_s, moi.lamports(), moi.data().len()).unwrap();
    }
}

pub fn chay(o: &mut String) {
    writeln!(o, "# bam_bank: LtHash cua slot va bam bank tren mot Bank kiem thu cua Agave v4.5.0").unwrap();
    writeln!(o, "genesis: mint = {}, lanh dao = {}, moi cong tinh nang bat, 5.000 lamport moi chu ky, creation_time co dinh", mint().pubkey(), lanh_dao().id).unwrap();
    let k = kich_ban("bam-bank");
    writeln!(o, "## 1. Slot 0 (genesis + A, B, C ghi bang store_account)").unwrap();
    let l0 = in_bank(o, &k.bank0);
    let (lai0, n0) = bam_lai_toan_bo(&k.bank0);
    writeln!(o, "  bam lai toan bo {n0} tai khoan (scan_all_accounts + lt_hash_account) == accounts_lt_hash: {}", lai0 == l0).unwrap();
    for (pk, acc) in abc() {
        writeln!(o, "  doc lai {}: lamports = {}", ten(&pk), k.bank0.get_account(&pk).map(|a| a.lamports()).unwrap_or(0)).unwrap();
        let _ = acc;
    }

    writeln!(o, "## 2. Slot 1 (mot giao dich: mint chuyen 1.000.000.000 lamport cho A)").unwrap();
    let l1 = in_bank(o, &k.bank1);
    let doi1 = da_doi(&k.bank1, &k.bank0);
    in_doi(o, &doi1);
    writeln!(o, "  L1 == L0 - sum l(ban cu) + sum l(ban moi): {}", lt_du_kien(&l0, &doi1) == l1).unwrap();
    writeln!(o, "  calculate_accounts_lt_hash_at_startup_from_index == L1: {}", k.bank1.calculate_accounts_lt_hash_for_tests().0 == l1).unwrap();
    let (lai1, n1) = bam_lai_toan_bo(&k.bank1);
    writeln!(o, "  bam lai toan bo {n1} tai khoan == L1: {}", lai1 == l1).unwrap();

    writeln!(o, "## 3. Slot 2 (store_account: B doi byte dau thanh 0xFF, C dong)").unwrap();
    let l2 = in_bank(o, &k.bank2);
    let doi2 = da_doi(&k.bank2, &k.bank1);
    in_doi(o, &doi2);
    writeln!(o, "  L2 == L1 - sum l(ban cu) + sum l(ban moi): {}", lt_du_kien(&l1, &doi2) == l2).unwrap();
    writeln!(o, "  calculate_accounts_lt_hash_at_startup_from_index == L2: {}", k.bank2.calculate_accounts_lt_hash_for_tests().0 == l2).unwrap();
    let (lai2, n2) = bam_lai_toan_bo(&k.bank2);
    writeln!(o, "  bam lai toan bo {n2} tai khoan == L2: {}", lai2 == l2).unwrap();
    writeln!(o, "  get_account(C) o slot 2: {:?} (ban 0 lamport khong duoc tra ve va gop phan tu trung hoa vao LtHash)", k.bank2.get_account(&khoa_c()).map(|a| a.lamports())).unwrap();
    // Chỉ riêng phần của A, B, C trong hiệu L2 − L0.
    let mut hieu = l2.clone();
    hieu.mix_out(&l0);
    writeln!(o, "  checksum(L2 - L0) = {}", hieu.checksum()).unwrap();

    writeln!(o, "## 4. Thanh phan cua bam bank").unwrap();
    let (h0, h1) = bam_bank_tinh_lai(&k.bank2.parent_hash(), k.bank2.signature_count(), &k.bank2.last_blockhash(), &l2);
    writeln!(o, "dau vao h0: 32 + 8 + 32 = 72 byte; dau vao h1: 32 + 2.048 = 2.080 byte").unwrap();
    writeln!(o, "h0 (hex) = {}", hex(h0.as_ref())).unwrap();
    writeln!(o, "h1 (hex) = {}", hex(h1.as_ref())).unwrap();
    let (_, h1_sai) = bam_bank_tinh_lai(&k.bank2.parent_hash(), k.bank2.signature_count(), &k.bank2.last_blockhash(), &l1);
    writeln!(o, "thay L2 bang L1 thi h1 doi: {}", h1_sai != h1).unwrap();
    let h1_checksum = hashv(&[h0.as_ref(), &l2.checksum().0]);
    writeln!(o, "bam bank KHONG dung checksum 32 byte: SHA-256(h0 || checksum) == bank.hash(): {}", h1_checksum == k.bank2.hash()).unwrap();
    writeln!(o, "parent_hash cua slot 2 == bank.hash() cua slot 1: {}", k.bank2.parent_hash() == k.bank1.hash()).unwrap();
    drop(k);
    super::don_tam("bam-bank");
}

/// Kịch bản cho `vet_kho.sh` (gdb): ba slot của `kich_ban`, sau đó slot 2 thành gốc, bộ đệm ghi
/// được flush, và A được đọc hai lần (lần đầu từ tệp, lần sau từ bộ đệm đọc).
pub fn vet() -> String {
    let k = kich_ban("vet-kho");
    k.bank2.squash();
    k.bank2.force_flush_accounts_cache();
    let a1 = k.bank2.get_account(&khoa_a()).map(|a| a.lamports());
    let a2 = k.bank2.get_account(&khoa_a()).map(|a| a.lamports());
    let s = format!("vet_kho: bam bank slot 2 = {}; A = {:?}, {:?}\n", k.bank2.hash(), a1, a2);
    drop(k);
    super::don_tam("vet-kho");
    s
}
