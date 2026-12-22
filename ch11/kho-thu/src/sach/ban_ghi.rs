//! Ví dụ `ban_ghi`: kích thước bản ghi AppendVec, `AccountInfo`, mục chỉ mục, và một tệp AppendVec
//! thật chứa A, B, C (agave:accounts-db/src/append_vec.rs, account_info.rs,
//! accounts_index/account_map_entry.rs).
use {
    super::{abc, hex, rut_gon, so, ten, thu_muc_tam},
    crate::{
        account_info::{AccountInfo, MAX_OFFSET, Offset, StorageLocation},
        accounts_index::{BINS_DEFAULT, SlotList},
        append_vec::{
            AppendVec, MAXIMUM_APPEND_VEC_FILE_SIZE, STORE_META_OVERHEAD,
            file_offset_from_logical,
        },
    },
    solana_account::ReadableAccount,
    solana_clock::Slot,
    std::{fmt::Write, ops::ControlFlow},
};

/// Kích thước lưu của một tài khoản có `n` byte dữ liệu (`AppendVec::calculate_stored_size`).
pub fn kich_thuoc_luu(n: usize) -> usize {
    AppendVec::calculate_stored_size(n)
}

pub struct TepAbc {
    /// offset logic (đơn vị 8 byte) của từng bản ghi và của vị trí kế tiếp
    pub offsets: Vec<Offset>,
    pub size: usize,
    pub len: usize,
    pub byte_tho: Vec<u8>,
    pub doc_lai: Vec<(Offset, String, u64, usize)>,
    pub duong_dan: String,
}

/// Ghi A, B, C vào một AppendVec thật (`append_accounts`) và đọc lại.
pub fn tep_abc() -> TepAbc {
    let thu_muc = thu_muc_tam("ban-ghi");
    let duong = thu_muc.join("10.0");
    let av = AppendVec::new(&duong, 4096);
    let tks = abc();
    let cap: Vec<_> = tks.iter().map(|(k, a)| (k, a)).collect();
    let slot: Slot = 10;
    let kq = av.append_accounts(&(slot, &cap[..])).expect("du cho");
    av.flush().unwrap();
    let len = av.len();
    let byte_tho = std::fs::read(&duong).unwrap()[..len].to_vec();
    let mut doc_lai = Vec::new();
    av.scan_accounts_without_data(|off, acc| {
        doc_lai.push((off, ten(acc.pubkey).to_string(), acc.lamports, acc.data_len));
        ControlFlow::Continue(())
    })
    .unwrap();
    let duong_dan = rut_gon(&duong);
    let kq = TepAbc { offsets: kq.offsets, size: kq.size, len, byte_tho, doc_lai, duong_dan };
    drop(av); // xóa tệp (remove_file_on_drop)
    super::don_tam("ban-ghi");
    kq
}

pub fn chay(o: &mut String) {
    writeln!(o, "# ban_ghi: dinh dang AppendVec va kieu chi muc cua Agave v4.5.0").unwrap();
    writeln!(o, "## 1. Kich thuoc luu = u64_align(136 + data_len)").unwrap();
    // StoredMeta 48 + AccountMeta 56 + băm cũ 32: khẳng định tĩnh ở append_vec.rs:57 (hai struct
    // nằm trong module riêng `append_vec::meta`, không đo được từ ngoài module).
    writeln!(o, "STORE_META_OVERHEAD = {STORE_META_OVERHEAD}").unwrap();
    for (n, nhan) in [(0usize, "System, 0 byte"), (165, "token"), (82, "mint"), (200, "stake"), (1000, "bai tap 1"), (1, "1 byte"), (8, "8 byte"), (10 * 1024 * 1024, "10 MiB")] {
        let s = kich_thuoc_luu(n);
        writeln!(o, "data_len = {:>10} ({nhan}): luu {:>10} byte, dem {} byte", so(n as u64), so(s as u64), s - STORE_META_OVERHEAD - n).unwrap();
    }

    writeln!(o, "## 2. AccountInfo va offset").unwrap();
    writeln!(o, "size_of::<AccountInfo>() = {} byte", size_of::<AccountInfo>()).unwrap();
    writeln!(o, "MAX_OFFSET (logic) = {} = 2^31 - 1", so(MAX_OFFSET as u64)).unwrap();
    writeln!(o, "offset tep lon nhat = MAX_OFFSET x 8 = {} byte", so(file_offset_from_logical(MAX_OFFSET))).unwrap();
    writeln!(o, "MAXIMUM_APPEND_VEC_FILE_SIZE = {} byte = {} GiB", so(MAXIMUM_APPEND_VEC_FILE_SIZE), MAXIMUM_APPEND_VEC_FILE_SIZE >> 30).unwrap();
    let gib = 1u64 << 30;
    writeln!(o, "tep 1 GiB: offset logic lon nhat cua mot ban ghi 0 byte du lieu = (2^30 - 136) / 8 = {}", so((gib - 136) / 8)).unwrap();
    writeln!(o, "tep 1 GiB: so offset logic = 2^30 / 8 = {}", so(gib / 8)).unwrap();
    let ai = AccountInfo::new(StorageLocation::AccountsFile(7, 17), false);
    writeln!(o, "AccountInfo::new(AccountsFile(7, 17), false): store_id = {}, offset = {}, is_zero_lamport = {}", ai.store_id(), ai.offset(), crate::is_zero_lamport::IsZeroLamport::is_zero_lamport(&ai)).unwrap();
    let az = AccountInfo::new(StorageLocation::AccountsFile(7, MAX_OFFSET), true);
    writeln!(o, "AccountInfo::new(AccountsFile(7, MAX_OFFSET), true): offset = {}, is_zero_lamport = {}", az.offset(), crate::is_zero_lamport::IsZeroLamport::is_zero_lamport(&az)).unwrap();

    writeln!(o, "## 3. Muc chi muc").unwrap();
    writeln!(o, "size_of::<AccountMapEntry<AccountInfo>>() = {} byte (do bang size_of_val tren muc that cua chi muc)", super::ba_tang::kich_thuoc_muc()).unwrap();
    writeln!(o, "size_of::<SlotList<AccountInfo>>() = {} byte (SmallVec<[(Slot, AccountInfo); 1]>)", size_of::<SlotList<AccountInfo>>()).unwrap();
    writeln!(o, "size_of::<(Slot, AccountInfo)>() = {} byte", size_of::<(Slot, AccountInfo)>()).unwrap();
    writeln!(o, "BINS_DEFAULT = {}", so(BINS_DEFAULT as u64)).unwrap();

    writeln!(o, "## 4. Tep AppendVec that chua A, B, C").unwrap();
    let t = tep_abc();
    writeln!(o, "tep: {} (kich thuoc cap phat 4.096 byte)", t.duong_dan).unwrap();
    writeln!(o, "append_accounts tra ve offsets (logic, don vi 8 byte) = {:?}, size = {}", t.offsets, t.size).unwrap();
    writeln!(o, "len() sau khi ghi = {} byte", t.len).unwrap();
    for (off, n, lam, dl) in &t.doc_lai {
        writeln!(o, "doc lai: offset logic {off:>3} (byte {:>3}): {n}, lamports = {lam}, data_len = {dl}, luu {} byte", off * 8, kich_thuoc_luu(*dl)).unwrap();
    }
    writeln!(o, "byte tho cua ban ghi B (offset 136), phan dau co dinh 136 byte:").unwrap();
    let b = &t.byte_tho[136..];
    for (tu, den, nhan) in [(0, 8, "write_version_obsolete"), (8, 16, "data_len"), (16, 48, "pubkey"), (48, 56, "lamports"), (56, 64, "rent_epoch"), (64, 96, "owner"), (96, 97, "executable"), (97, 104, "dem repr(C)"), (104, 136, "bam cu (ObsoleteAccountHash)")] {
        writeln!(o, "  [{tu:>3}..{den:>3}) {nhan:<28} {}", hex(&b[tu..den])).unwrap();
    }
    writeln!(o, "  [136..144) 8 byte du lieu dau          {}", hex(&b[136..144])).unwrap();
    writeln!(o, "  [296..304) 5 byte du lieu cuoi + dem 3 {}", hex(&b[296..304])).unwrap();
    let a = &t.byte_tho[..136];
    writeln!(o, "ban ghi A: lamports [48..56) = {} = {} (LE)", hex(&a[48..56]), u64::from_le_bytes(a[48..56].try_into().unwrap())).unwrap();
    let [_, (_, tk_b), _] = abc();
    writeln!(o, "du lieu B trong tep trung du lieu goc: {}", &b[136..136 + 165] == tk_b.data()).unwrap();
}
