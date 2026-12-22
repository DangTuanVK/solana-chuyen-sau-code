//! Đối chiếu kết quả đo bằng SVM thật (phần Rust) với mô phỏng/tính tay của phần Python trong
//! cùng thư mục ket-qua/. Mỗi dòng in: giá trị Python | giá trị Rust | KHỚP/LỆCH. Thiếu tệp
//! Python nào thì ghi rõ. Dùng: cargo run --example doi_chieu -- <thư mục ket-qua>
use std::fs;

fn doc(duong: &str) -> Option<String> {
    fs::read_to_string(duong).ok()
}

fn main() {
    let dir = std::env::args().nth(1).unwrap_or_else(|| "../ket-qua".into());
    println!("# Doi chieu phan Rust (SVM that) voi phan Python (mo phong/tinh tay) cua chuong 12");
    let mut tong = 0;
    let mut khop = 0;

    // 1) Ma loi cua process_transfer: so sanh ten+ma loi trong mo_phong_token.txt (Python) voi
    //    token_co_ban_svm.txt (Rust chay p-token that).
    let py = doc(&format!("{dir}/mo_phong_token.txt"));
    let rs = doc(&format!("{dir}/token_co_ban_svm.txt"));
    match (&py, &rs) {
        (Some(py), Some(rs)) => {
            // (ten loi cua Rust, nhan trong Python, nhan trong Rust)
            let cap: &[(&str, &str, &str)] = &[
                ("InsufficientFunds (Custom(1))", "InsufficientFunds (Custom 1)", "vuot han muc"),
                ("MintMismatch (Custom(3))", "MintMismatch (Custom 3)", "sai mint"),
                ("OwnerMismatch (Custom(4))", "OwnerMismatch (Custom 4)", "sai chu"),
                ("AccountFrozen (Custom(17))", "AccountFrozen (Custom 17)", "dong bang"),
            ];
            println!("\n## Ma loi process_transfer (Python mo phong p-token | Rust chay p-token that)");
            for (rs_pat, py_pat, mo_ta) in cap {
                let p = py.contains(py_pat);
                let r = rs.contains(rs_pat);
                tong += 1;
                let ok = p && r;
                if ok { khop += 1; }
                println!("  {mo_ta:<16}: Python[{}] Rust[{}] -> {}", py_pat, rs_pat, if ok { "KHOP" } else { "LECH/THIEU" });
            }
        }
        _ => println!("  (thieu mo_phong_token.txt hoac token_co_ban_svm.txt: bo qua phan ma loi)"),
    }

    // 2) CU cua Transfer: SIMD-0266 = 76; Rust do duoc trong ptoken_cu_svm.txt.
    if let Some(cu) = doc(&format!("{dir}/ptoken_cu_svm.txt")) {
        println!("\n## CU Transfer cua p-token mang chinh");
        let dong = cu.lines().find(|l| l.trim_start().starts_with("Transfer ")).unwrap_or("");
        let so: Vec<u64> = dong.split_whitespace().filter_map(|t| t.parse().ok()).collect();
        tong += 1;
        let ok = so.first() == Some(&76) && so.get(1) == Some(&76);
        if ok { khop += 1; }
        println!("  Transfer: Rust do = {:?} ; SIMD-0266 = 76 -> {}", so.first(), if ok { "KHOP" } else { "LECH" });
    } else {
        println!("  (thieu ptoken_cu_svm.txt: bo qua phan CU)");
    }

    // 3) Delegate bi xoa sau khi delegate chuyen het han muc: Python mo_phong + Rust token_co_ban.
    if let (Some(py), Some(rs)) = (&py, &rs) {
        println!("\n## Vong doi delegate (chuyen 30 -> delegated_amount 0, delegate bi xoa)");
        let p = py.contains("delegate None") || py.contains("delegate=None") || py.contains("xoa delegate");
        let r = rs.contains("delegated[121..129]=[00") && rs.contains("A sau D Transfer 30: amount=70");
        tong += 1;
        if p && r { khop += 1; }
        println!("  A: Python[so du 70, delegate xoa] Rust[amount=70, delegated=0] -> {}", if p && r { "KHOP" } else { "LECH" });
    }

    println!("\n# Tong: {khop}/{tong} muc khop");
    if khop != tong {
        eprintln!("co muc lech hoac thieu tep Python");
        std::process::exit(1);
    }
}
