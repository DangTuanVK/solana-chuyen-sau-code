//! Khóa tài khoản theo luồng của bộ lập lịch (chương 4): gọi
//! `ThreadAwareAccountLocks::try_lock_accounts` của agave/scheduling-utils trên ví dụ
//! 2 luồng, 5 giao dịch, mỗi giao dịch 5.000 CU.
//!
//! Bộ lập lịch thật (`GreedyScheduler::schedule`, agave/core/src/banking_stage/
//! transaction_scheduler/greedy_scheduler.rs:83–240) nằm trong crate `solana-core`, không
//! thêm vào đây. Ví dụ chỉ dùng hai thành phần của vòng lặp đó: bảng khóa (mã thật) và
//! bộ chọn luồng `select_thread` (chép lại bên dưới). Giao dịch được cho dưới dạng danh
//! sách (tài khoản, ghi?) đúng như tham số của `try_lock_accounts`; giao dịch thật còn
//! khóa ghi người trả phí, ở đây coi mỗi giao dịch có người trả phí riêng và lược đi.
use {
    agave_scheduling_utils::thread_aware_account_locks::{
        ThreadAwareAccountLocks, ThreadId, ThreadSet, TryLockError,
    },
    solana_pubkey::Pubkey,
    std::cell::Cell,
};

const SO_LUONG: usize = 2;
/// `TEST_TRANSACTION_COST` của greedy_scheduler.rs:384.
const CHI_PHI: u64 = 5_000;

/// Chép từ agave/core/src/banking_stage/transaction_scheduler/scheduler_common.rs:144–163
/// (Apache-2.0); `batches_per_thread` ở đây là số giao dịch đang gom của từng luồng thay
/// cho `&[Vec<Tx>]`.
fn select_thread(
    thread_set: ThreadSet,
    batch_cus_per_thread: &[u64],
    in_flight_cus_per_thread: &[u64],
    batches_per_thread: &[usize],
    in_flight_per_thread: &[usize],
) -> ThreadId {
    thread_set
        .contained_threads_iter()
        .map(|thread_id| {
            (
                thread_id,
                batch_cus_per_thread[thread_id] + in_flight_cus_per_thread[thread_id],
                batches_per_thread[thread_id] + in_flight_per_thread[thread_id],
            )
        })
        .min_by(|a, b| a.1.cmp(&b.1).then_with(|| a.2.cmp(&b.2)))
        .map(|(thread_id, _, _)| thread_id)
        .unwrap()
}

fn tap(t: ThreadSet) -> String {
    let ds: Vec<String> = t.contained_threads_iter().map(|i| i.to_string()).collect();
    format!("{{{}}}", ds.join(", "))
}

struct LapLich {
    khoa: ThreadAwareAccountLocks,
    cu: [u64; SO_LUONG],
    so_gd: [usize; SO_LUONG],
}

type Khoa<'a> = &'a [(Pubkey, bool)];

impl LapLich {
    fn moi() -> Self {
        Self {
            khoa: ThreadAwareAccountLocks::new(SO_LUONG),
            cu: [0; SO_LUONG],
            so_gd: [0; SO_LUONG],
        }
    }

    /// Một bước của vòng lặp lập lịch: thử khóa, chọn luồng, cộng CU vào lô của luồng.
    fn thu(&mut self, ten: &str, mo_ta: &str, khoa: Khoa, cho_phep: ThreadSet) -> Result<ThreadId, TryLockError> {
        let tap_luong = Cell::new(None);
        let (cu, so_gd) = (self.cu, self.so_gd);
        let kq = self.khoa.try_lock_accounts(
            khoa.iter().map(|(k, ghi)| (k, *ghi)),
            cho_phep,
            |tap_hop| {
                tap_luong.set(Some(tap_hop));
                select_thread(tap_hop, &cu, &[0; SO_LUONG], &so_gd, &[0; SO_LUONG])
            },
        );
        match (&kq, tap_luong.get()) {
            (Ok(luong), Some(t)) => {
                self.cu[*luong] += CHI_PHI;
                self.so_gd[*luong] += 1;
                println!(
                    "  {ten} ({mo_ta}): tap luong dua cho bo chon = {} -> luong {luong}; CU dang gom = {:?}",
                    tap(t),
                    self.cu
                );
            }
            (Err(loi), _) => println!("  {ten} ({mo_ta}): loi {loi:?}; CU dang gom = {:?}", self.cu),
            _ => unreachable!(),
        }
        kq
    }

    fn nha(&mut self, khoa: Khoa, luong: ThreadId) {
        self.khoa.unlock_accounts(khoa.iter().map(|(k, ghi)| (k, *ghi)), luong);
        self.cu[luong] -= CHI_PHI;
        self.so_gd[luong] -= 1;
    }

    /// Tập luồng mà bảng khóa cho phép đối với một tài khoản, đọc hoặc ghi: thử khóa,
    /// ghi lại tập luồng mà bộ chọn nhận được, sau đó nhả ngay.
    fn do_tap(&mut self, tk: &Pubkey, ghi: bool) -> String {
        let tap_luong = Cell::new(ThreadSet::none());
        match self.khoa.try_lock_accounts([(tk, ghi)].into_iter(), ThreadSet::any(SO_LUONG), |t| {
            tap_luong.set(t);
            t.contained_threads_iter().next().unwrap()
        }) {
            Ok(luong) => {
                self.khoa.unlock_accounts([(tk, ghi)].into_iter(), luong);
                tap(tap_luong.get())
            }
            Err(loi) => format!("rong ({loi:?})"),
        }
    }
}

fn main() {
    let tk = |c: u8| Pubkey::new_from_array([c; 32]);
    let (a, b, c, d, e) = (tk(b'A'), tk(b'B'), tk(b'C'), tk(b'D'), tk(b'E'));
    let moi_luong = ThreadSet::any(SO_LUONG);
    let gd: [(&str, &str, Vec<(Pubkey, bool)>); 5] = [
        ("T1", "ghi A", vec![(a, true)]),
        ("T2", "ghi A, B", vec![(a, true), (b, true)]),
        ("T3", "ghi B, C", vec![(b, true), (c, true)]),
        ("T4", "doc C", vec![(c, false)]),
        ("T5", "ghi D", vec![(d, true)]),
    ];

    println!("== 1. Vi du cua chuong: {SO_LUONG} luong, 5 giao dich theo uu tien giam dan, moi giao dich {CHI_PHI} CU");
    let mut ll = LapLich::moi();
    let mut luong_cua = Vec::new();
    for (ten, mo_ta, khoa) in &gd {
        luong_cua.push(ll.thu(ten, mo_ta, khoa, moi_luong).unwrap());
    }
    println!("  ket qua: luong cua T1..T5 = {luong_cua:?}");

    println!("\n== 2. Tap luong cho phep theo trang thai khoa (sau buoc 1; E duoc khoa them de co du bon trang thai)");
    let f = tk(b'F');
    let g = tk(b'G');
    ll.khoa.try_lock_accounts([(&e, false)].into_iter(), ThreadSet::only(1), |_| 1).unwrap();
    ll.khoa.try_lock_accounts([(&f, false)].into_iter(), ThreadSet::only(0), |_| 0).unwrap();
    ll.khoa.try_lock_accounts([(&f, false)].into_iter(), ThreadSet::only(1), |_| 1).unwrap();
    for (ten, tkhoan, trang_thai) in [
        ("G", g, "chua khoa"),
        ("E", e, "chi khoa doc, boi luong 1"),
        ("F", f, "chi khoa doc, boi luong 0 va 1"),
        ("A", a, "khoa ghi boi luong 0 (T1, T2)"),
        ("C", c, "khoa ghi (T3) va khoa doc (T4) boi luong 0"),
        ("D", d, "khoa ghi boi luong 1 (T5)"),
    ] {
        println!(
            "  {ten}: {trang_thai:<44} xin doc -> {:<28} xin ghi -> {}",
            ll.do_tap(&tkhoan, false),
            ll.do_tap(&tkhoan, true)
        );
    }
    ll.khoa.unlock_accounts([(&e, false)].into_iter(), 1);
    ll.khoa.unlock_accounts([(&f, false)].into_iter(), 0);
    ll.khoa.unlock_accounts([(&f, false)].into_iter(), 1);

    println!("\n== 3. Cac truong hop loi (tiep theo buoc 1)");
    let t6 = vec![(a, true), (d, true)];
    let t7 = vec![(d, true)];
    let _ = ll.thu("T6", "ghi A, D", &t6, moi_luong);
    let _ = ll.thu("T7", "ghi D, chi cho phep luong 0", &t7, ThreadSet::only(0));
    let _ = ll.thu("T8", "doc A, doc D", &[(a, false), (d, false)], moi_luong);
    println!("  nha khoa cua T1..T4 (lo cua luong 0 da xong)");
    for ((_, _, khoa), luong) in gd.iter().zip(&luong_cua).take(4) {
        ll.nha(khoa, *luong);
    }
    let _ = ll.thu("T6", "ghi A, D, thu lai", &t6, moi_luong);
    let _ = ll.thu("T9", "ghi A", &[(a, true)], moi_luong);
    let _ = ll.thu("T10", "ghi G", &[(g, true)], moi_luong);

    println!("\n== 4. Doi thu tu: T5 dung truoc T4");
    let mut ll = LapLich::moi();
    for i in [0, 1, 2, 4, 3] {
        let (ten, mo_ta, khoa) = &gd[i];
        ll.thu(ten, mo_ta, khoa, moi_luong).unwrap();
    }

    println!("\n== 5. Khong co T2: chuoi xung dot A-B-C dut");
    let mut ll = LapLich::moi();
    for i in [0, 2, 3, 4] {
        let (ten, mo_ta, khoa) = &gd[i];
        ll.thu(ten, mo_ta, khoa, moi_luong).unwrap();
    }
}
