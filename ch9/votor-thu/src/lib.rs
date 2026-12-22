//! Ví dụ Votor của chương 9. Mọi phép đếm cổ phần, dựng chứng chỉ, quyết định bỏ phiếu, theo dõi
//! parent-ready và hẹn giờ đều do mã Agave v4.5.0 thực hiện; tệp này chỉ dựng đầu vào, chuyển
//! thông điệp giữa các nút mô phỏng và in kết quả.
//!
//! Cách gọi mã `pub(crate)`: khối `mod agave` dưới đây biên dịch thẳng các tệp nguồn
//! `code-solana/agave/votor/src/*.rs` vào crate này (thuộc tính `#[path]` trỏ tới thư mục nguồn,
//! không chép và không sửa tệp nào). Các tệp đó tham chiếu nhau bằng `crate::<module>`, nên các
//! module được xuất lại ở gốc crate bằng `use agave::*`. Nhờ vậy module `cum`, `nut`, `mang` của
//! sách nằm cùng crate với `ConsensusPool`, `EventHandler`, `TimerManager` và gọi được các hàm
//! `pub(crate)` của chúng. Hàm riêng (không có `pub`) như `try_notar`, `try_produce_cert`,
//! `calculate_timeout_multiplier` vẫn không gọi trực tiếp được; kết quả của chúng được quan sát
//! qua hàm `pub(crate)` gọi chúng.
#[macro_use]
extern crate log;

#[path = "../../../../code-solana/agave/votor/src"]
mod agave {
    pub mod aggregate_accumulator;
    pub mod commitment;
    pub mod common;
    pub mod consensus_metrics;
    pub mod consensus_pool;
    pub(crate) mod consensus_pool_service;
    pub mod event;
    pub(crate) mod event_handler;
    pub mod peer_list_updater;
    pub mod root_utils;
    pub mod slot_clock;
    pub(crate) mod timer_manager;
    pub mod vote_history;
    pub mod vote_history_storage;
    pub mod voting_service;
    pub mod voting_utils;
    pub mod votor;
}
pub use agave::*;

pub mod cum;
pub mod kich_ban;
pub mod mang;
pub mod mau_thuan;
pub mod nut;
pub mod tro;

use {
    agave_votor_messages::{
        certificate::{Certificate, CertificateType},
        consensus_message::{Block, BlockId},
        vote::Vote,
    },
};

/// Tên năm trình xác thực của ví dụ xuyên suốt và cổ phần (phần trăm).
pub const TEN: [&str; 5] = ["A", "B", "C", "D", "E"];
pub const CO_PHAN: [u64; 5] = [30, 25, 20, 15, 10];
/// Một phần trăm cổ phần ứng với ngần này lamport (tổng 100 tỉ lamport = 100 SOL).
pub const DON_VI: u64 = 1_000_000_000;
/// Cửa sổ lãnh đạo của ví dụ: slot 8–11, khối cha p ở slot 7.
pub const SLOT_CHA: u64 = 7;
pub const SLOT_DAU: u64 = 8;

pub fn hex(b: impl AsRef<[u8]>) -> String {
    b.as_ref().iter().map(|x| format!("{x:02x}")).collect()
}

/// Mã khối tất định: SHA-256 của một nhãn, vd. "ch9 khoi b".
pub fn ma_khoi(nhan: &str) -> BlockId {
    BlockId::from(solana_sha256_hasher::hash(nhan.as_bytes()))
}

/// Ba khối của chương: p (slot 7), b và b' (slot 8).
pub fn khoi_p() -> Block {
    Block { slot: SLOT_CHA, block_id: ma_khoi("ch9 khoi p") }
}
pub fn khoi_b() -> Block {
    Block { slot: SLOT_DAU, block_id: ma_khoi("ch9 khoi b") }
}
pub fn khoi_b_phay() -> Block {
    Block { slot: SLOT_DAU, block_id: ma_khoi("ch9 khoi b'") }
}

/// Khối c ở slot 9 (con của b) và c' ở slot 10 (con của b, bỏ qua slot 9), dùng cho ví dụ khối chờ.
pub fn khoi_c() -> Block {
    Block { slot: SLOT_DAU + 1, block_id: ma_khoi("ch9 khoi c") }
}
pub fn khoi_c_phay() -> Block {
    Block { slot: SLOT_DAU + 2, block_id: ma_khoi("ch9 khoi c'") }
}

/// Tên ngắn của một khối trong kết quả in: p, b, b', hoặc 8 chữ số hex đầu của mã khối.
pub fn ten_khoi(k: &Block) -> String {
    for (t, m) in [("p", khoi_p()), ("b", khoi_b()), ("b'", khoi_b_phay()), ("c", khoi_c()), ("c'", khoi_c_phay())] {
        if *k == m {
            return t.to_string();
        }
    }
    if k.block_id == BlockId::default() {
        return format!("goc{}", k.slot);
    }
    format!("{}:{}", k.slot, &hex(k.block_id.as_bytes())[..8])
}

pub fn ten_phieu(v: &Vote) -> String {
    match v {
        Vote::Notarize(x) => format!("Notarize({})", ten_khoi(&x.block)),
        Vote::NotarizeFallback(x) => format!("NotarizeFallback({})", ten_khoi(&x.block)),
        Vote::Genesis(x) => format!("Genesis({})", ten_khoi(&x.block)),
        Vote::Finalize(x) => format!("Finalize({})", x.slot),
        Vote::Skip(x) => format!("Skip({})", x.slot),
        Vote::SkipFallback(x) => format!("SkipFallback({})", x.slot),
    }
}

pub fn ten_loai_chung_chi(c: &CertificateType) -> String {
    match c {
        CertificateType::Finalize(s) => format!("Finalize({s})"),
        CertificateType::FinalizeFast(b) => format!("FinalizeFast({})", ten_khoi(b)),
        CertificateType::Notarize(b) => format!("Notarize({})", ten_khoi(b)),
        CertificateType::NotarizeFallback(b) => format!("NotarizeFallback({})", ten_khoi(b)),
        CertificateType::Skip(s) => format!("Skip({s})"),
        CertificateType::Genesis(b) => format!("Genesis({})", ten_khoi(b)),
    }
}

/// Chứng chỉ kèm bitmap đã giải mã (rank ký phiếu chính | rank ký phiếu dự phòng).
pub fn ten_chung_chi(c: &Certificate) -> String {
    let (kieu, chinh, du_phong) = giai_ma_bitmap(&c.bitmap, 65535);
    let ten = |r: &[usize]| -> String {
        if r.iter().all(|&i| i < TEN.len()) {
            r.iter().map(|&i| TEN[i]).collect::<Vec<_>>().join(",")
        } else {
            format!("{r:?}")
        }
    };
    match kieu {
        2 => format!("{} [base2: {}] bitmap={}", ten_loai_chung_chi(&c.cert_type), ten(&chinh), hex(&c.bitmap)),
        _ => format!(
            "{} [base3: chinh {} | du phong {}] bitmap={}",
            ten_loai_chung_chi(&c.cert_type),
            ten(&chinh),
            ten(&du_phong),
            hex(&c.bitmap)
        ),
    }
}

/// Giải mã bitmap bằng `solana_signer_store::decode`: (2 hoặc 3, rank chính, rank dự phòng).
pub fn giai_ma_bitmap(bitmap: &[u8], max: usize) -> (u8, Vec<usize>, Vec<usize>) {
    match solana_signer_store::decode(bitmap, max).expect("bitmap hop le") {
        solana_signer_store::Decoded::Base2(a) => (2, a.iter_ones().collect(), vec![]),
        solana_signer_store::Decoded::Base3(a, b) => (3, a.iter_ones().collect(), b.iter_ones().collect()),
    }
}

pub fn ten_su_kien(e: &event::VotorEvent) -> String {
    use event::VotorEvent as E;
    match e {
        E::Block(b) => format!("Block(slot {})", b.slot),
        E::BlockNotarized(b) => format!("BlockNotarized({})", ten_khoi(b)),
        E::BlockNotarFallback(b) => format!("BlockNotarFallback({})", ten_khoi(b)),
        E::FirstShred(s) => format!("FirstShred({s})"),
        E::ParentReady { slot, parent_block } => format!("ParentReady{{slot {slot}, cha {}}}", ten_khoi(parent_block)),
        E::TimeoutCrashedLeader(s) => format!("TimeoutCrashedLeader({s})"),
        E::Timeout(s) => format!("Timeout({s})"),
        E::SafeToNotar(b) => format!("SafeToNotar({})", ten_khoi(b)),
        E::SafeToSkip(s) => format!("SafeToSkip({s})"),
        E::ProduceWindow(w) => format!("ProduceWindow({}..={}, cha {})", w.start_slot, w.end_slot, ten_khoi(&w.parent_block)),
        E::Finalized(b, nhanh) => format!("Finalized({}, nhanh={nhanh})", ten_khoi(b)),
        E::Standstill(s) => format!("Standstill({s})"),
        E::SetIdentity => "SetIdentity".to_string(),
    }
}
