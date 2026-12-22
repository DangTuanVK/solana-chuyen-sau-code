//! Ví dụ `bam_tai_khoan`: hàm băm một tài khoản của accounts-db
//! (`AccountsDb::lt_hash_account`, agave:accounts-db/src/accounts_db.rs:3019; đầu vào do
//! `write_account_hash_input`, :3059, viết).
use {
    super::{abc, hex, khoa, lthash::byte_cua, ten, tk, token_program},
    crate::{accounts_db::AccountsDb, accounts_hash::ZERO_LAMPORT_ACCOUNT_LT_HASH},
    solana_account::{AccountSharedData, ReadableAccount, WritableAccount},
    solana_lattice_hash::lt_hash::LtHash,
    solana_pubkey::Pubkey,
    std::fmt::Write,
};

/// Băm tài khoản bằng mã Agave.
pub fn bam(pk: &Pubkey, acc: &AccountSharedData) -> LtHash {
    AccountsDb::lt_hash_account(acc, pk).0
}

/// Đầu vào băm dựng lại theo `write_account_hash_input`:
/// lamports (8, LE) ‖ data ‖ executable (1) ‖ owner (32) ‖ pubkey (32).
pub fn dau_vao(pk: &Pubkey, acc: &AccountSharedData) -> Vec<u8> {
    let mut v = Vec::new();
    v.extend_from_slice(&acc.lamports().to_le_bytes());
    v.extend_from_slice(acc.data());
    v.push(u8::from(acc.executable()));
    v.extend_from_slice(acc.owner().as_ref());
    v.extend_from_slice(pk.as_ref());
    v
}

fn in_bam(o: &mut String, nhan: &str, l: &LtHash) {
    writeln!(o, "{nhan}: 4 phan tu dau = {:04x?}; checksum = {} (hex {})", &l.0[..4], l.checksum(), hex(&l.checksum().0)).unwrap();
}

pub fn chay(o: &mut String) {
    writeln!(o, "# bam_tai_khoan: AccountsDb::lt_hash_account cua Agave v4.5.0").unwrap();
    writeln!(o, "## 1. Ba tai khoan A, B, C (slot 10)").unwrap();
    let mut tong = LtHash::identity();
    for (pk, acc) in abc() {
        let n = ten(&pk);
        writeln!(o, "{n}: pubkey = {pk} (hex {})", hex(pk.as_ref())).unwrap();
        writeln!(o, "   lamports = {}, owner = {}, data_len = {}, executable = {}, rent_epoch = {}", acc.lamports(), acc.owner(), acc.data().len(), acc.executable(), acc.rent_epoch()).unwrap();
        let dv = dau_vao(&pk, &acc);
        writeln!(o, "   dau vao bam: {} byte = 8 + {} + 1 + 32 + 32; 16 byte dau = {}", dv.len(), acc.data().len(), hex(&dv[..16])).unwrap();
        let l = bam(&pk, &acc);
        let tay = super::lthash::lt(&dv);
        writeln!(o, "   lt_hash_account == LtHash::with(BLAKE3(dau vao)): {}", l == tay).unwrap();
        in_bam(o, &format!("   l({n})"), &l);
        writeln!(o, "   32 byte dau cua l({n}) = {}", hex(&byte_cua(&l)[..32])).unwrap();
        tong.mix_in(&l);
    }
    in_bam(o, "L = l(A)+l(B)+l(C)", &tong);

    writeln!(o, "## 2. Tai khoan 0 lamport").unwrap();
    let [(a_pk, a), (b_pk, b), _] = abc();
    let dong = tk(0, vec![], Pubkey::default());
    let l0 = bam(&khoa(0xC3), &dong);
    writeln!(o, "C da dong (lamports = 0, du lieu rong): bang identity: {}", l0 == LtHash::identity()).unwrap();
    let mut con_du_lieu = b.clone();
    con_du_lieu.set_lamports(0);
    writeln!(o, "B voi lamports = 0 nhung con 165 byte du lieu: bang identity: {}", bam(&b_pk, &con_du_lieu) == LtHash::identity()).unwrap();
    writeln!(o, "ZERO_LAMPORT_ACCOUNT_LT_HASH == LtHash::identity(): {}", ZERO_LAMPORT_ACCOUNT_LT_HASH.0 == LtHash::identity()).unwrap();

    writeln!(o, "## 3. Truong nao vao bam (so voi l(B) goc)").unwrap();
    let goc = bam(&b_pk, &b);
    let mut t = b.clone();
    t.set_rent_epoch(0);
    writeln!(o, "doi rent_epoch u64::MAX -> 0:        bam doi = {}", bam(&b_pk, &t) != goc).unwrap();
    let mut t = b.clone();
    t.set_lamports(b.lamports() + 1);
    writeln!(o, "doi lamports +1:                     bam doi = {}", bam(&b_pk, &t) != goc).unwrap();
    let mut t = b.clone();
    let mut d = b.data().to_vec();
    d[0] = 0xFF;
    t.set_data_from_slice(&d);
    writeln!(o, "doi byte du lieu dau thanh 0xFF:     bam doi = {}", bam(&b_pk, &t) != goc).unwrap();
    in_bam(o, "   l(B voi byte dau 0xFF)", &bam(&b_pk, &t));
    let mut t = b.clone();
    t.set_executable(true);
    writeln!(o, "doi executable false -> true:        bam doi = {}", bam(&b_pk, &t) != goc).unwrap();
    let mut t = b.clone();
    t.set_owner(Pubkey::default());
    writeln!(o, "doi owner Token -> System:           bam doi = {}", bam(&b_pk, &t) != goc).unwrap();
    writeln!(o, "doi pubkey B -> A (cung noi dung):   bam doi = {}", bam(&a_pk, &b) != goc).unwrap();
    // data_len không được băm riêng: hai tài khoản khác nhau có thể cho cùng chuỗi đầu vào?
    // Không: executable, owner, pubkey có độ dài cố định ở cuối nên ranh giới data xác định duy nhất.
    let mut t = b.clone();
    let mut d = b.data().to_vec();
    d.push(0);
    t.set_data_from_slice(&d);
    writeln!(o, "them 1 byte 0 vao cuoi du lieu:      bam doi = {}", bam(&b_pk, &t) != goc).unwrap();

    writeln!(o, "## 4. Cap nhat cong don: A 5.000.000.000 -> 4.000.000.000 lamport").unwrap();
    let a_moi = tk(4_000_000_000, vec![], Pubkey::default());
    let mut cap_nhat = tong.clone();
    cap_nhat.mix_out(&bam(&a_pk, &a));
    cap_nhat.mix_in(&bam(&a_pk, &a_moi));
    let mut tu_dau = LtHash::identity();
    for (pk, acc) in [(a_pk, a_moi.clone()), abc()[1].clone(), abc()[2].clone()] {
        tu_dau.mix_in(&bam(&pk, &acc));
    }
    in_bam(o, "L - l(A cu) + l(A moi)", &cap_nhat);
    writeln!(o, "bang bam lai tu dau ba tai khoan: {}", cap_nhat == tu_dau).unwrap();
    let _ = token_program();
}
