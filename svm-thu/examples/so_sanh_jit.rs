//! Chương 6: so thời gian chạy của trình thông dịch và mã máy do JIT sinh trên `tong_n`, và
//! đo thời gian biên dịch JIT cùng kích thước mã máy. Phải build --release.
//! Dùng: cargo run --release --example so_sanh_jit -- <tệp csv> <ngày> <elf>...
//! Số đo phụ thuộc máy và thay đổi giữa các lần chạy; không dùng trong kiểm thử.
use {
    solana_sbpf::{elf::Executable, verifier::RequisiteVerifier, vm::ExecutionMode},
    std::{fmt::Write as _, time::Instant},
    svm_thu::may_ao::{CheDo, ChuongTrinh, cau_hinh_agave, hop_dich, moi_truong_agave, voi_may_ao},
};

fn nguon(n: u64) -> String {
    format!("mov64 r0, 0\nmov64 r1, {n}\nadd64 r0, r1\nadd64 r1, -1\njne r1, 0, -3\nexit")
}

fn trung_vi(mut ds: Vec<u128>) -> u128 {
    ds.sort_unstable();
    ds[ds.len() / 2]
}

/// Thời gian (ns) của riêng lời gọi `execute_program`; máy ảo, ngăn xếp và heap dựng ngoài
/// khoảng đo, mã máy đã biên dịch trước.
fn do_mot_lan(ct: &ChuongTrinh, che_do: CheDo, n: u64) -> u128 {
    let ((ns, cu, r0), _) = voi_may_ao(ct, u64::MAX, &[], |vm, khung| {
        let mut che_do_vm = match che_do {
            CheDo::ThongDich => ExecutionMode::Interpreted,
            CheDo::Jit => ExecutionMode::Jit,
        };
        let bat_dau = Instant::now();
        let (cu, kq) = vm.execute_program(ct, &mut che_do_vm, khung);
        (bat_dau.elapsed().as_nanos(), cu, kq.unwrap())
    });
    assert_eq!(cu, 3 * n + 3);
    assert_eq!(r0, n * (n + 1) / 2);
    ns
}

fn ten_cpu() -> String {
    std::fs::read_to_string("/proc/cpuinfo")
        .ok()
        .and_then(|s| {
            s.lines()
                .find(|d| d.starts_with("model name"))
                .and_then(|d| d.split(':').nth(1))
                .map(|t| t.trim().to_string())
        })
        .unwrap_or_else(|| "khong ro".into())
}

fn main() {
    let tham_so: Vec<String> = std::env::args().skip(1).collect();
    let tep_csv = tham_so.first().expect("thiếu đường dẫn tệp csv");
    let ngay = tham_so.get(1).expect("thiếu ngày");
    println!("ngay do: {ngay}");
    println!("cpu: {}", ten_cpu());
    println!("build: {}", if cfg!(debug_assertions) { "debug (KHONG dung so nay)" } else { "--release" });
    println!("cau hinh: Config cua Agave tren mang chinh (noop_instruction_rate=256, sanitize_user_provided_values=true, checkpoint 10000)");
    println!("khoang do: rieng EbpfVm::execute_program; khong gom hop dich, kiem tra tinh, bien dich JIT, dung may ao");

    println!("== tong_n: thoi gian chay, trung vi cua nhieu lan");
    let mut csv = String::from("n,so_lenh,thong_dich_ns_moi_lenh,jit_ns_moi_lenh,ti_le\n");
    for (n, so_lan) in [(100_000u64, 21), (1_000_000, 21), (10_000_000, 11), (100_000_000, 5)] {
        let ct = hop_dich(&nguon(n), cau_hinh_agave()).unwrap();
        ct.verify::<RequisiteVerifier>().unwrap();
        ct.jit_compile().unwrap();
        let so_lenh = 3 * n + 3;
        // Một lần chạy thử để ước lượng; cỡ lớn nhất chỉ đo nếu một lần thông dịch dưới 4 giây.
        let thu = do_mot_lan(&ct, CheDo::ThongDich, n);
        if n == 100_000_000 && thu > 4_000_000_000 {
            println!("  n={n}: bo qua (mot lan thong dich mat {:.1} s)", thu as f64 / 1e9);
            continue;
        }
        do_mot_lan(&ct, CheDo::Jit, n);
        let td = trung_vi((0..so_lan).map(|_| do_mot_lan(&ct, CheDo::ThongDich, n)).collect());
        let jit = trung_vi((0..so_lan).map(|_| do_mot_lan(&ct, CheDo::Jit, n)).collect());
        let (td_moi, jit_moi) = (td as f64 / so_lenh as f64, jit as f64 / so_lenh as f64);
        println!("  n={n} so_lenh={so_lenh} so_lan={so_lan}: thong_dich {:.3} ms ({td_moi:.3} ns/lenh) | jit {:.3} ms ({jit_moi:.3} ns/lenh) | ti le {:.1}",
            td as f64 / 1e6, jit as f64 / 1e6, td_moi / jit_moi);
        writeln!(csv, "{n},{so_lenh},{td_moi:.3},{jit_moi:.3},{:.2}", td_moi / jit_moi).unwrap();
    }
    std::fs::write(tep_csv, csv).unwrap();

    println!("== bien dich JIT: thoi gian (trung vi) va kich thuoc ma may");
    {
        let ct = hop_dich(&nguon(4), cau_hinh_agave()).unwrap();
        ct.verify::<RequisiteVerifier>().unwrap();
        let so_lan = 101;
        let ns = trung_vi((0..so_lan).map(|_| {
            let bat_dau = Instant::now();
            ct.jit_compile().unwrap();
            bat_dau.elapsed().as_nanos()
        }).collect());
        let ma_may = ct.get_compiled_program().unwrap();
        // Chèn nop ngẫu nhiên nên kích thước mã máy đổi nhẹ giữa các lần biên dịch.
        println!("  tong_n: 6 lenh, 48 byte SBPF -> ma may {} byte (vung cap {} byte), bien dich {:.1} us (so_lan={so_lan})",
            ma_may.machine_code_length(), ma_may.mem_size(), ns as f64 / 1e3);
    }
    let moi_truong = moi_truong_agave(false);
    for duong_dan in &tham_so[2..] {
        let elf = std::fs::read(duong_dan).unwrap();
        let ten = std::path::Path::new(duong_dan).file_name().unwrap().to_string_lossy().to_string();
        let bat_dau = Instant::now();
        let ct = Executable::load(&elf, std::sync::Arc::clone(&*moi_truong)).unwrap();
        let nap = bat_dau.elapsed().as_nanos();
        let bat_dau = Instant::now();
        ct.verify::<RequisiteVerifier>().unwrap();
        let kiem = bat_dau.elapsed().as_nanos();
        let so_lenh = ct.get_text_bytes().1.len() / 8;
        let so_lan = 11;
        let ns = trung_vi((0..so_lan).map(|_| {
            let bat_dau = Instant::now();
            ct.jit_compile().unwrap();
            bat_dau.elapsed().as_nanos()
        }).collect());
        let ma_may = ct.get_compiled_program().unwrap();
        println!("  {ten}: ELF {} byte, {:?}, {so_lenh} o lenh ({} byte) -> ma may {} byte ({:.1} byte/o lenh), nap {:.1} us, kiem tra tinh {:.1} us, bien dich JIT {:.1} us ({:.1} ns/o lenh, so_lan={so_lan})",
            elf.len(), ct.get_sbpf_version(), so_lenh * 8, ma_may.machine_code_length(),
            ma_may.machine_code_length() as f64 / so_lenh as f64, nap as f64 / 1e3, kiem as f64 / 1e3,
            ns as f64 / 1e3, ns as f64 / so_lenh as f64);
    }
}
