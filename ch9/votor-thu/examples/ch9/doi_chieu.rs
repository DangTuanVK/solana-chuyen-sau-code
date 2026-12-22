//! Đối chiếu các tệp kết quả của phần Python (mô phỏng của sách) với mã Agave thật. Thiếu tệp nào
//! thì ghi "khong co tep"; không coi là lỗi. Mỗi giá trị được tính lại bằng mã thật và so nguyên văn.
use {
    crate::bo_hen_gio::{delta_timeout_gian, he_so},
    agave_votor_messages::{certificate::CertificateType, consensus_message::Block, vote::Vote},
    bitvec::vec::BitVec,
    std::{collections::BTreeMap, path::Path},
    votor_thu::{
        TEN, hex, khoi_b, khoi_b_phay, khoi_p,
        kich_ban::{CumPool, Thu, khoi, kich_ban_3, phieu_da_bo, ten_cc_py, ten_sk_py},
        mang::Mang,
        mau_thuan::KetQua,
        ten_khoi, tro,
    },
};

#[derive(Default)]
struct Dem {
    trung: usize,
    khac: usize,
    bo_qua: usize,
}

impl Dem {
    fn so(&mut self, nhan: &str, python: &str, that: &str) {
        if python == that {
            self.trung += 1;
        } else {
            self.khac += 1;
            println!("  KHAC [{nhan}]\n    python: {python}\n    ma that: {that}");
        }
    }
}

fn nut(ten: &str) -> Vec<usize> {
    ten.chars().filter(|c| c.is_ascii_uppercase()).map(|c| (c as u8 - b'A') as usize).collect()
}

fn khoi_theo_ten(t: &str) -> Block {
    match t {
        "p" => khoi_p(),
        "b" => khoi_b(),
        "b'" => khoi_b_phay(),
        _ => khoi(t.trim_start_matches('b').parse().expect("ten khoi dang bN")),
    }
}

/// "Notarize(b)" | "Skip(8)" ... -> Vote
fn phieu(s: &str) -> Option<Vote> {
    let (loai, doi) = s.trim().trim_end_matches(')').split_once('(')?;
    Some(match loai {
        "Notarize" => Vote::new_notarization_vote(khoi_theo_ten(doi)),
        "NotarizeFallback" => Vote::new_notarization_fallback_vote(khoi_theo_ten(doi)),
        "Skip" => Vote::new_skip_vote(doi.parse().ok()?),
        "SkipFallback" => Vote::new_skip_fallback_vote(doi.parse().ok()?),
        "Finalize" => Vote::new_finalization_vote(doi.parse().ok()?),
        _ => return None,
    })
}

/// Các dòng con (thụt 6 dấu cách) của một bước, chuẩn hóa: dòng "pool X: ..." bỏ phần lý do.
fn dong_con(ds: &[&str]) -> Vec<String> {
    ds.iter()
        .map(|d| d.trim())
        .filter(|d| d.starts_with("pool ") || d.starts_with("CHUNG CHI ") || d.starts_with("su kien: "))
        .filter(|d| !d.contains(" nhan ") || d.starts_with("CHUNG CHI"))
        .map(|d| if d.starts_with("pool ") { d.split("   (").next().unwrap().trim().to_string() } else { d.to_string() })
        .collect()
}

/// Phát lại từng bước "N. X bo Phieu" của kich_ban_*.txt trên năm ConsensusPool thật.
fn kich_ban(duong: &Path, dem: &mut Dem) {
    let nd = std::fs::read_to_string(duong).unwrap();
    let dong: Vec<&str> = nd.lines().collect();
    let mut cum: Option<CumPool> = None;
    let mut ngung: Vec<usize> = vec![];
    // Các bước vòng một của mục trước (trước dòng "-- het vong mot"): mục có tiêu đề "cung cac
    // phieu" dùng lại chúng mà không in.
    let mut vong_mot: Vec<(Vec<usize>, Vote)> = vec![];
    let mut het_vong_mot = false;
    let mut i = 0;
    while i < dong.len() {
        let d = dong[i];
        i += 1;
        if let Some(tieu_de) = d.strip_prefix("## ") {
            if let Some(vt) = tieu_de.find(" ngung chay") {
                ngung = nut(&tieu_de[vt - 1..vt]);
            } else if !tieu_de.contains("nhu tren") {
                ngung = vec![];
            }
            let mut c = CumPool::moi(&ngung);
            if tieu_de.contains("cung cac phieu") {
                for (nguoi, v) in &vong_mot {
                    c.phat(nguoi, *v);
                }
            } else {
                vong_mot.clear();
            }
            het_vong_mot = false;
            cum = Some(c);
            println!(" {tieu_de}");
            continue;
        }
        let Some(c) = cum.as_mut() else { continue };
        let t = d.trim_start();
        let la_buoc = t.split_once(". ").is_some_and(|(so, _)| !so.is_empty() && so.chars().all(|x| x.is_ascii_digit()));
        if d.trim_start().starts_with("-- het vong mot") {
            het_vong_mot = true;
            continue;
        }
        if la_buoc && d.len() - t.len() <= 1 {
            let than = t.split_once(". ").unwrap().1;
            let mut j = i;
            while j < dong.len() && dong[j].starts_with("      ") {
                j += 1;
            }
            let py = dong_con(&dong[i..j]);
            let mut that = vec![];
            if let Some((nguoi, v)) = than.split_once(" bo ") {
                let v = v.split("   [").next().unwrap();
                let Some(vote) = phieu(v) else {
                    dem.bo_qua += 1;
                    continue;
                };
                if !het_vong_mot {
                    vong_mot.push((nut(nguoi), vote));
                }
                let kq = c.phat(&nut(nguoi), vote);
                for (nhan, t, k) in &kq.bi_loc {
                    that.push(format!("pool {}: phieu cua {} bi loc ({})", TEN[*nhan], TEN[*t], if *k == KetQua::TrungLap { "Duplicate" } else { "Invalid" }));
                }
                for (nhan, sk) in &kq.rieng {
                    that.push(format!("pool {}: {}", TEN[*nhan], sk.join(", ")));
                }
                for (cc, noi, sk) in &kq.moi {
                    that.push(format!("CHUNG CHI {}   (pool {})", ten_cc_py(cc), noi.iter().map(|&n| TEN[n]).collect::<String>()));
                    that.push(format!("su kien: {}", if sk.is_empty() { "(khong co)".to_string() } else { sk.join(", ") }));
                }
            } else if let Some((dau, cuoi)) = than.split_once(" nhan ") {
                // "pool E nhan Notarize(b) cua A+B+C+D (...)": một lô vào một Pool riêng.
                let nhan = nut(dau.trim_start_matches("pool "))[0];
                let (v, con) = cuoi.split_once(" cua ").unwrap();
                let nguoi = nut(con.split(' ').next().unwrap());
                let mut rieng = CumPool::moi(&(0..5).filter(|&k| k != nhan).collect::<Vec<_>>());
                let kq = rieng.phat(&nguoi, phieu(v).unwrap());
                for (cc, _, sk) in &kq.moi {
                    that.push(format!("CHUNG CHI {}", ten_cc_py(cc)));
                    that.push(format!("su kien: {}", sk.join(", ")));
                }
            } else {
                dem.bo_qua += 1;
                continue;
            }
            dem.so(&format!("buoc {than}"), &py.join(" | "), &that.join(" | "));
            i = j;
        } else if d.starts_with("chung chi theo thu tu dung:") {
            let mut j = i;
            while j < dong.len() && dong[j].starts_with("  ") {
                j += 1;
            }
            let py: Vec<String> = dong[i..j].iter().map(|x| x.trim().to_string()).collect();
            let mut that: Vec<String> = c.chung_chi.iter().map(ten_cc_py).collect();
            if that.is_empty() {
                that.push("(khong co)".into());
            }
            dem.so("chung chi theo thu tu dung", &py.join(" | "), &that.join(" | "));
            i = j;
        } else if let Some(s) = d.strip_prefix("slot chot cao nhat: ") {
            dem.so("slot chot cao nhat", s.trim(), &c.chot_cao_nhat());
        }
    }
}

fn so_trong_ngoac(s: &str) -> Vec<usize> {
    s.split(|c: char| !c.is_ascii_digit()).filter(|x| !x.is_empty()).map(|x| x.parse().unwrap()).collect()
}

fn bits(dat: &[usize], n: usize) -> BitVec<u8> {
    let mut v: BitVec<u8> = BitVec::repeat(false, n);
    for &i in dat {
        v.set(i, true);
    }
    v
}

fn hex_cach(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect::<Vec<_>>().join(" ")
}

/// Dòng "base2 rank [..]: aa bb" và "base3 chinh [..], du phong [..]: aa bb" trong tệp bất kỳ.
fn bitmap(nd: &str, dem: &mut Dem) {
    for d in nd.lines() {
        let d = d.trim();
        if let Some(con) = d.strip_prefix("base2 rank [") {
            let Some((r, sau)) = con.split_once("]: ") else { continue };
            let r = so_trong_ngoac(r);
            let py = sau.split("  ").next().unwrap().trim();
            let n = r.iter().max().map_or(0, |m| m + 1);
            dem.so(&format!("base2 {r:?}"), py, &hex_cach(&solana_signer_store::encode_base2(&bits(&r, n)).unwrap()));
        } else if let Some(con) = d.strip_prefix("base3 chinh [") {
            let Some((c, sau)) = con.split_once("], du phong [") else { continue };
            let Some((dp, sau)) = sau.split_once("]: ") else { continue };
            let (c, dp) = (so_trong_ngoac(c), so_trong_ngoac(dp));
            let py = sau.split("  ").next().unwrap().trim();
            let n = c.iter().chain(dp.iter()).max().map_or(0, |m| m + 1);
            dem.so(&format!("base3 {c:?} {dp:?}"), py, &hex_cach(&solana_signer_store::encode_base3(&bits(&c, n), &bits(&dp, n)).unwrap()));
        }
    }
}

/// Mục "## 2. Vi du cua chuong" của parent_ready.txt: mỗi ca là một dãy chứng chỉ; so sự kiện
/// ParentReady và block_production_parent(12) với ParentReadyTracker thật (qua ConsensusPool).
fn parent_ready(nd: &str, dem: &mut Dem) {
    let dong: Vec<&str> = nd.lines().collect();
    let Some(dau) = dong.iter().position(|d| d.starts_with("## 2.")) else { return };
    let mut i = dau + 1;
    while i < dong.len() {
        let d = dong[i];
        i += 1;
        let Some(mo_ta) = d.strip_prefix("- ") else { continue };
        let truoc = mo_ta.split(';').next().unwrap();
        let mut cc: Vec<CertificateType> = vec![];
        for tu in truoc.split(|c: char| c == ' ' || c == ',').filter(|x| x.contains('(')) {
            let (loai, doi) = tu.trim_end_matches(')').split_once('(').unwrap();
            cc.push(match loai {
                "Notarize" => CertificateType::Notarize(khoi_theo_ten(doi)),
                "NotarizeFallback" => CertificateType::NotarizeFallback(khoi_theo_ten(doi)),
                "Skip" => CertificateType::Skip(doi.parse().unwrap()),
                _ => continue,
            });
        }
        if cc.is_empty() && mo_ta.contains("thu tu den") {
            cc = so_trong_ngoac(mo_ta.split("thu tu den").nth(1).unwrap()).iter().map(|&s| CertificateType::Skip(s as u64)).collect();
        }
        if cc.is_empty() {
            dem.bo_qua += 1;
            continue;
        }
        let mut t = Thu::moi();
        t.im_lang = true;
        t.cc(CertificateType::Notarize(khoi_p()));
        let mut sk = vec![];
        for c in cc {
            let c = t.cc_tra_su_kien(c);
            sk.extend(c.iter().filter(|e| matches!(e, votor_thu::event::VotorEvent::ParentReady { .. })).map(|e| ten_py_pr(&ten_sk_py(e))));
        }
        let cha = ten_py_pr(&t.cha(12));
        let that = format!("su kien phat ra: {} | block_production_parent(12) = {cha}", sk.join(", "));
        let py1 = dong.get(i).map(|x| x.trim()).unwrap_or("");
        let py2 = dong.get(i + 1).map(|x| x.trim().split(';').next().unwrap()).unwrap_or("");
        dem.so(&format!("parent-ready: {mo_ta}"), &format!("{py1} | {py2}"), &that);
    }
}

/// Khối thử của ví dụ in là "9:b910c2b0"; parent_ready.py viết "b9".
fn ten_py_pr(s: &str) -> String {
    let mut kq = String::new();
    let mut con = s;
    while let Some(vt) = con.find(':') {
        let dau = con[..vt].rfind(|c: char| !c.is_ascii_digit()).map_or(0, |x| x + 1);
        if dau < vt && con.len() >= vt + 9 && con[vt + 1..vt + 9].chars().all(|c| c.is_ascii_hexdigit()) {
            kq += &con[..dau];
            kq += &format!("b{}", &con[dau..vt]);
            con = &con[vt + 9..];
        } else {
            kq += &con[..=vt];
            con = &con[vt + 1..];
        }
    }
    kq + con
}

/// timers.csv: w, he_so, delta_timeout_ms, bốn hạn Timeout (delta_block = 200 ms).
fn timers(nd: &str, dem: &mut Dem) {
    let dt = tro::hang_so().delta_timeout;
    let (mut trung, mut khac) = (0, 0);
    for d in nd.lines().filter(|d| d.chars().next().is_some_and(|c| c.is_ascii_digit())) {
        let c: Vec<&str> = d.split(',').collect();
        let w: u64 = c[0].parse().unwrap();
        let k = he_so(8 + 4 * w, Some(8));
        let ms = delta_timeout_gian(dt, k).as_secs_f64() * 1000.0;
        let that = format!("{w},{k:.6},{ms:.3},{:.3},{:.3},{:.3},{:.3}", ms + 200.0, ms + 400.0, ms + 600.0, ms + 800.0);
        // So theo số (sai khác cho phép 0,0011 ms: chữ số thập phân thứ ba đổi theo cách làm tròn
        // của hai ngôn ngữ khi giá trị rơi đúng giữa, vd. 486,2025 ms ở w = 4).
        let gan = |a: &str, b: &str| {
            let (x, y): (Vec<f64>, Vec<f64>) = (a.split(',').map(|v| v.parse().unwrap()).collect(), b.split(',').map(|v| v.parse().unwrap()).collect());
            x.len() == y.len() && x.iter().zip(&y).enumerate().all(|(i, (p, q))| (p - q).abs() <= if i == 1 { 1.1e-6 } else { 1.1e-3 })
        };
        if gan(&that, d.trim()) {
            trung += 1;
        } else {
            khac += 1;
            if khac <= 5 {
                println!("  KHAC [timers w = {w}]\n    python: {d}\n    ma that: {that}");
            }
        }
    }
    println!("  {trung} dong trung, {khac} dong khac (cong thuc 1,05^w cua timers.rs, DELTA_TIMEOUT that; he so w = 20 da kiem bang phep do tren TimerManager that)");
    dem.trung += trung;
    dem.khac += khac;
}

/// Khối "phieu da bo (loai: cac slot):" của một vết votor_nut.py -> nút -> xâu chuẩn hóa.
fn phieu_da_bo_py(nd: &str) -> BTreeMap<String, String> {
    let mut kq = BTreeMap::new();
    let mut trong = false;
    for d in nd.lines() {
        if d.starts_with("phieu da bo") {
            trong = true;
            continue;
        }
        if trong {
            if !d.starts_with("  ") {
                break;
            }
            let (ten, con) = d.trim().split_once(": ").unwrap();
            kq.insert(ten.to_string(), con.trim().to_string());
        }
    }
    kq
}

/// Phiếu thật của một nút theo cách viết của votor_nut.py: "Notarize [8]; Skip [9, 10, 11]; ...".
fn phieu_da_bo_that(m: &Mang, i: usize) -> String {
    if m.ngung[i] {
        return "khong bo phieu nao (ngung chay)".to_string();
    }
    let Some(h) = m.nut[i].lich_su() else { return "khong bo phieu nao".to_string() };
    let mut theo_loai: Vec<(String, Vec<u64>)> = vec![];
    for loai in ["Notarize", "Skip", "NotarizeFallback", "SkipFallback", "Finalize"] {
        let mut slot: Vec<u64> = h
            .votes_cast_since(0)
            .iter()
            .filter(|v| match v {
                Vote::Notarize(_) => loai == "Notarize",
                Vote::Skip(_) => loai == "Skip",
                Vote::NotarizeFallback(_) => loai == "NotarizeFallback",
                Vote::SkipFallback(_) => loai == "SkipFallback",
                Vote::Finalize(_) => loai == "Finalize",
                Vote::Genesis(_) => false,
            })
            .map(|v| v.slot())
            .collect();
        slot.sort();
        if !slot.is_empty() {
            theo_loai.push((loai.to_string(), slot));
        }
    }
    let _ = phieu_da_bo(&h);
    theo_loai.iter().map(|(l, s)| format!("{l} {s:?}")).collect::<Vec<_>>().join("; ")
}

fn chuan_hoa_phieu(s: &str) -> String {
    let mut ds: Vec<&str> = s.split("; ").collect();
    ds.sort();
    ds.join("; ")
}

fn vet(nd: &str, m: &Mang, dem: &mut Dem) {
    let py = phieu_da_bo_py(nd);
    if py.is_empty() {
        println!("  khong thay khoi 'phieu da bo' trong tep");
        dem.bo_qua += 1;
        return;
    }
    let truoc = (dem.trung, dem.khac);
    for i in 0..5 {
        let that = phieu_da_bo_that(m, i);
        let p = py.get(TEN[i]).cloned().unwrap_or_default();
        dem.so(&format!("phieu da bo cua {}", TEN[i]), &chuan_hoa_phieu(&p), &chuan_hoa_phieu(&that));
        println!("  {}: {}", TEN[i], chuan_hoa_phieu(&that));
    }
    println!("  {} nut trung, {} nut khac", dem.trung - truoc.0, dem.khac - truoc.1);
}

/// Bảng phiếu mâu thuẫn của pool_bai_tap.txt: hàng = phiếu đã có, năm cột = phiếu đến
/// (Notarize(b), NotarizeFallback(b), Skip, SkipFallback, Finalize); so từng ô với bộ lọc thật.
fn bang_mau_thuan(nd: &str, dem: &mut Dem) {
    let dong: Vec<&str> = nd.lines().collect();
    let Some(dau) = dong.iter().position(|d| d.starts_with("da co ") && d.contains("Notarize(b)")) else {
        println!("  khong thay bang");
        dem.bo_qua += 1;
        return;
    };
    let b = khoi_b();
    let den = [
        Vote::new_notarization_vote(b),
        Vote::new_notarization_fallback_vote(b),
        Vote::new_skip_vote(8),
        Vote::new_skip_fallback_vote(8),
        Vote::new_finalization_vote(8),
    ];
    let truoc = (dem.trung, dem.khac);
    for d in &dong[dau + 1..] {
        let o: Vec<&str> = d.split_whitespace().collect();
        if o.len() < 6 || !o[o.len() - 5..].iter().all(|x| ["nhan", "Dup", "INV"].contains(x)) {
            break;
        }
        let nhan = o[..o.len() - 5].join(" ");
        let mut co: Vec<Vote> = vec![];
        let mut hieu = true;
        for tu in nhan.split(" + ") {
            match tu {
                "(chua co phieu)" => {}
                "Skip" => co.push(Vote::new_skip_vote(8)),
                "SkipFallback" => co.push(Vote::new_skip_fallback_vote(8)),
                "Finalize" => co.push(Vote::new_finalization_vote(8)),
                "Genesis(g)" => co.push(Vote::new_genesis_vote(khoi(8))),
                "3 NotarizeFallback(b1..b3)" => {
                    for k in 1..=3 {
                        co.push(Vote::new_notarization_fallback_vote(Block { slot: 8, block_id: votor_thu::ma_khoi(&format!("doi chieu b{k}")) }));
                    }
                }
                t => match phieu(t) {
                    Some(v) => co.push(v),
                    None => hieu = false,
                },
            }
        }
        if !hieu {
            dem.bo_qua += 1;
            continue;
        }
        let that: Vec<&str> = den
            .iter()
            .map(|v| {
                let mut loc = votor_thu::mau_thuan::BoLoc::default();
                for c in &co {
                    assert_eq!(loc.them(*c, 0, 5), KetQua::Nhan, "hang {nhan}: phieu da co phai hop le");
                }
                match loc.them(*v, 0, 5) {
                    KetQua::Nhan => "nhan",
                    KetQua::TrungLap => "Dup",
                    KetQua::MauThuan => "INV",
                }
            })
            .collect();
        for (k, (py, t)) in o[o.len() - 5..].iter().zip(&that).enumerate() {
            dem.so(&format!("mau thuan: da co {nhan}, cot {}", k + 1), py, t);
        }
    }
    println!("  {} o trung, {} o khac", dem.trung - truoc.0, dem.khac - truoc.1);
}

/// kich_thuoc_day.txt: dòng "the N <Ten>Vote  K byte" và dòng "<chung chi>, ... bitmap [..] (..) -> chung chi K byte".
fn kich_thuoc_day(nd: &str, dem: &mut Dem) {
    let cum = votor_thu::cum::Cum::chuong();
    let goc = cum.bank_goc();
    let b = khoi_b();
    let truoc = (dem.trung, dem.khac);
    for d in nd.lines() {
        let o: Vec<&str> = d.split_whitespace().collect();
        if o.len() == 5 && o[0] == "the" && o[4] == "byte" && o[2].ends_with("Vote") {
            let v = match o[1] {
                "1" => Vote::new_notarization_vote(b),
                "2" => Vote::new_finalization_vote(8),
                "3" => Vote::new_skip_vote(8),
                "4" => Vote::new_notarization_fallback_vote(b),
                "5" => Vote::new_skip_fallback_vote(8),
                "6" => Vote::new_genesis_vote(b),
                _ => continue,
            };
            let day = tro::day_phieu(&cum.ky(&goc, 0, v), 0);
            dem.so(&format!("phieu the {} ({})", o[1], o[2]), &format!("the {} {} byte", o[1], o[3]), &format!("the {} {} byte", day[1], day.len()));
        } else if let (Some(vt), Some(mt)) = (d.find(" bitmap ["), d.find("-> chung chi ")) {
            let Some((loai, doi)) = d.split(',').next().and_then(|x| x.trim().trim_end_matches(')').split_once('(')) else { continue };
            let loai = match loai {
                "Notarize" => CertificateType::Notarize(khoi_theo_ten(doi)),
                "NotarizeFallback" => CertificateType::NotarizeFallback(khoi_theo_ten(doi)),
                "FinalizeFast" => CertificateType::FinalizeFast(khoi_theo_ten(doi)),
                "Finalize" => CertificateType::Finalize(doi.parse().unwrap()),
                "Skip" => CertificateType::Skip(doi.parse().unwrap()),
                _ => continue,
            };
            let hexs = &d[vt + 9..d[vt..].find(']').unwrap() + vt];
            let bitmap: Vec<u8> = hexs.split_whitespace().map(|x| u8::from_str_radix(x, 16).unwrap()).collect();
            let py: String = d[mt + 13..].split_whitespace().next().unwrap().to_string();
            let cc = agave_votor_messages::certificate::Certificate {
                cert_type: loai,
                signature: solana_bls_signatures::Signature([0; solana_bls_signatures::BLS_SIGNATURE_AFFINE_SIZE]),
                bitmap,
            };
            dem.so(&format!("chung chi: {}", d.split("  ").next().unwrap().trim()), &py, &tro::day_chung_chi(&cc, 0).len().to_string());
        }
    }
    println!("  {} dong trung, {} dong khac (kich thuoc tuan tu hoa wincode cua kieu du lieu that)", dem.trung - truoc.0, dem.khac - truoc.1);
}

pub fn chay(thu_muc: &str) {
    let tm = Path::new(thu_muc);
    println!("Doi chieu ket qua Python (mo phong cua sach) voi ma Agave v4.5.0. Thu muc: ket-qua/ cua chuong 9.");
    let mut tong = Dem::default();
    let mut thieu = vec![];
    let doc = |ten: &str| std::fs::read_to_string(tm.join(ten)).ok();

    for ten in ["kich_ban_1.txt", "kich_ban_2.txt", "kich_ban_3.txt"] {
        println!();
        println!("== {ten}: phat lai tung buoc tren nam ConsensusPool that (bo loc bls-sigverify that, chu ky BLS that)");
        if tm.join(ten).exists() {
            let mut d = Dem::default();
            kich_ban(&tm.join(ten), &mut d);
            println!("  {} gia tri trung, {} khac, {} buoc khong phat lai", d.trung, d.khac, d.bo_qua);
            tong.trung += d.trung;
            tong.khac += d.khac;
            tong.bo_qua += d.bo_qua;
        } else {
            println!("  khong co tep");
            thieu.push(ten);
        }
    }

    println!();
    println!("== dong bitmap (base2 rank [...], base3 chinh [...], du phong [...]) trong moi tep .txt: so voi solana-signer-store");
    let mut d = Dem::default();
    if let Ok(ds) = std::fs::read_dir(tm) {
        let mut tep: Vec<_> = ds.flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|x| x == "txt")).collect();
        tep.sort();
        for p in tep {
            if let Ok(nd) = std::fs::read_to_string(&p) {
                let truoc = d.trung + d.khac;
                bitmap(&nd, &mut d);
                if d.trung + d.khac > truoc {
                    println!("  {}: {} dong", p.file_name().unwrap().to_string_lossy(), d.trung + d.khac - truoc);
                }
            }
        }
    }
    println!("  {} gia tri trung, {} khac", d.trung, d.khac);
    tong.trung += d.trung;
    tong.khac += d.khac;

    println!();
    println!("== parent_ready.txt, muc 2: ParentReadyTracker that qua ConsensusPool");
    match doc("parent_ready.txt") {
        Some(nd) => {
            let mut d = Dem::default();
            parent_ready(&nd, &mut d);
            println!("  {} ca trung, {} khac, {} ca khong phat lai", d.trung, d.khac, d.bo_qua);
            tong.trung += d.trung;
            tong.khac += d.khac;
            tong.bo_qua += d.bo_qua;
        }
        None => {
            println!("  khong co tep");
            thieu.push("parent_ready.txt");
        }
    }

    println!();
    println!("== timers.csv");
    match doc("timers.csv") {
        Some(nd) => timers(&nd, &mut tong),
        None => {
            println!("  khong co tep");
            thieu.push("timers.csv");
        }
    }

    println!();
    println!("== vet_hai_khoi.txt: phieu cuoi cung cua tung nut so voi nam EventHandler that (kich ban 3)");
    match doc("vet_hai_khoi.txt") {
        Some(nd) => {
            let m = im_lang(kich_ban_3);
            vet(&nd, &m, &mut tong);
        }
        None => {
            println!("  khong co tep");
            thieu.push("vet_hai_khoi.txt");
        }
    }
    println!();
    println!("== vet_lanh_dao_hong.txt: phieu cuoi cung so voi EventHandler that (E ngung, A-D nhan TimeoutCrashedLeader(8))");
    match doc("vet_lanh_dao_hong.txt") {
        Some(nd) => {
            let m = im_lang(|| {
                let mut m = Mang::moi();
                m.ngung[4] = true;
                m.mo_dau();
                m.chay();
                for i in 0..4 {
                    m.su_kien(i, votor_thu::event::VotorEvent::TimeoutCrashedLeader(8));
                }
                m.chay();
                m
            });
            vet(&nd, &m, &mut tong);
        }
        None => {
            println!("  khong co tep");
            thieu.push("vet_lanh_dao_hong.txt");
        }
    }

    println!();
    println!("== kich_thuoc_day.txt: gia tri do bang kieu du lieu that (xem phieu_chung_chi.txt) co mat trong tep hay khong");
    match doc("kich_thuoc_day.txt") {
        Some(nd) => {
            kich_thuoc_day(&nd, &mut tong);
            for (ten, gt) in [("phieu theo slot", "204"), ("phieu theo khoi", "236"), ("bitmap base2 2.000 nut", "253"), ("bitmap base3 2.000 nut", "403"), ("chung chi lon nhat", "647")] {
                let co = nd.split(|c: char| !c.is_ascii_digit()).any(|x| x == gt);
                println!("  {ten} = {gt} byte: {}", if co { "co trong tep" } else { "KHONG thay trong tep" });
                if co {
                    tong.trung += 1;
                } else {
                    tong.khac += 1;
                }
            }
        }
        None => {
            println!("  khong co tep");
            thieu.push("kich_thuoc_day.txt");
        }
    }

    println!();
    println!("== pool_bai_tap.txt: bang phieu mau thuan so voi bo loc that cua bls-sigverify (VotePool::try_add_vote)");
    match doc("pool_bai_tap.txt") {
        Some(nd) => bang_mau_thuan(&nd, &mut tong),
        None => {
            println!("  khong co tep");
            thieu.push("pool_bai_tap.txt");
        }
    }

    println!();
    let da_so = [
        "kich_ban_1.txt", "kich_ban_2.txt", "kich_ban_3.txt", "parent_ready.txt", "timers.csv", "vet_hai_khoi.txt",
        "vet_lanh_dao_hong.txt", "kich_thuoc_day.txt", "pool_bai_tap.txt", "ma_bitmap.txt",
    ];
    let cua_rust = [
        "kiem_thu_ch9.txt", "phieu_chung_chi.txt", "pool_kich_ban.txt", "lich_su_phieu.txt", "parent_ready_agave.txt",
        "mau_thuan.txt", "bo_hen_gio.txt", "doi_chieu_python.txt", "votor_test.txt", "vet_votor.txt",
    ];
    let mut khong_so: Vec<String> = std::fs::read_dir(tm)
        .map(|ds| ds.flatten().map(|e| e.file_name().to_string_lossy().to_string()).collect())
        .unwrap_or_default();
    khong_so.retain(|t| !t.starts_with('.') && !da_so.contains(&t.as_str()) && !cua_rust.contains(&t.as_str()));
    khong_so.sort();
    println!("tep cua phan Python khong doi chieu o day (khong co kich ban tuong ung chay bang ma that, hoac la so lieu RPC): {}", khong_so.join(", "));
    println!("tong: {} gia tri trung, {} khac, {} muc khong phat lai", tong.trung, tong.khac, tong.bo_qua);
    println!("tep chua co: {}", if thieu.is_empty() { "(khong)".to_string() } else { thieu.join(", ") });
    let _ = (hex([0u8]), ten_khoi(&khoi_p()));
}

/// Chạy một kịch bản mạng mà không in vết ra stdout.
fn im_lang(f: impl FnOnce() -> Mang) -> Mang {
    votor_thu::mang::dat_im_lang(true);
    let m = f();
    votor_thu::mang::dat_im_lang(false);
    m
}
