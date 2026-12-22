//! Đối chiếu kết quả của phần Python (poh_thu_nho.txt, thap_phieu.txt trong thư mục kết quả) với
//! mã thật của Agave. Tham số: đường dẫn thư mục kết quả. Thiếu tệp nào thì ghi rõ.
use {
    dong_thuan_thu::*,
    solana_core::consensus::Tower,
    solana_entry::{entry, poh::Poh},
    solana_vote_program::vote_state::{LandedVote, Lockout, handler::VoteStateHandler},
    std::collections::{BTreeMap, BTreeSet, HashSet},
};

/// Mọi chuỗi 64 chữ số hex trong văn bản.
fn hex64(s: &str) -> BTreeSet<String> {
    let mut kq = BTreeSet::new();
    let mut tu = String::new();
    for c in s.chars().chain(std::iter::once(' ')) {
        if c.is_ascii_hexdigit() && !c.is_ascii_uppercase() {
            tu.push(c);
        } else {
            if tu.len() == 64 {
                kq.insert(tu.clone());
            }
            tu.clear();
        }
    }
    kq
}

/// Đọc tháp dạng "[(1,4),(2,3)]" bắt đầu tại vị trí `i` của dòng.
fn doc_thap(d: &str) -> Option<(Thap, usize)> {
    let a = d.find("[(")?;
    let b = a + d[a..].find(")]")? + 2;
    let mut t = vec![];
    for cap in d[a + 1..b - 1].split("),(") {
        let cap = cap.trim_matches(|c| c == '(' || c == ')');
        let (s, c) = cap.split_once(',')?;
        t.push((s.trim().parse().ok()?, c.trim().parse().ok()?));
    }
    Some((t, b))
}

fn handler_tu(t: &Thap) -> VoteStateHandler {
    let mut h = VoteStateHandler::default_v4();
    h.set_votes(t.iter().map(|&(s, c)| LandedVote { latency: 1, lockout: Lockout::new_with_confirmation_count(s, c) }).collect());
    h
}

pub fn chay(thu_muc: &str) {
    let mut tong = (0usize, 0usize);

    println!("== 1. poh_thu_nho.txt: moi gia tri bam 64 hex cua tep duoc tinh lai bang ma that");
    match std::fs::read_to_string(format!("{thu_muc}/poh_thu_nho.txt")) {
        Err(_) => println!("khong co tep poh_thu_nho.txt (chay ../chay.sh cua phan Python truoc)"),
        Ok(noi_dung) => {
            let mut that: BTreeMap<String, String> = BTreeMap::new();
            let mut them = |ten: String, h: solana_hash::Hash| {
                that.entry(hex(h)).or_insert(ten);
            };
            let h0 = hat_giong();
            them("h0 (hat giong)".into(), h0);
            them("m1".into(), mixin(0));
            them("m2".into(), mixin(1));
            let mut p = Poh::new(h0, None);
            for i in 1..=8 {
                p.hash(1);
                them(format!("chuoi thuan h{i}"), p.hash);
            }
            for (ten, s) in [
                ("slot khong ghi", dung_slot(h0, &[])),
                ("slot mot lan ghi", slot_mot_lan_ghi()),
                ("slot hai lan ghi lien tiep", slot_hai_lan_ghi_lien_tiep()),
                ("slot hai lan ghi, lan hai bi tu choi", slot_hai_lan_ghi()),
            ] {
                for (i, v) in s.vet.iter().enumerate() {
                    them(format!("{ten}: bam thu {}", i + 1), *v);
                }
            }
            for t in 0..TICKS_PER_SLOT {
                for k in 0..HASHES_PER_TICK {
                    let s = dung_slot(h0, &[LanGhi { tick: t, sau_bam: k, mixin: mixin(0) }]);
                    for (i, v) in s.vet.iter().enumerate() {
                        them(format!("mot lan ghi o tick {t} sau {k} bam: bam thu {}", i + 1), *v);
                    }
                }
            }
            let mut p = Poh::new(h0, Some(HASHES_PER_TICK));
            p.hash(100);
            them("tick sau hash(100)".into(), p.tick().unwrap().hash);
            them("record m1 ngay sau tick dau".into(), p.record(mixin(0)).unwrap().hash);
            let (bat_dau, muc) = khoi_alpentick();
            for (i, m) in muc.iter().enumerate() {
                them(format!("khoi alpentick: entry {i}"), m.hash);
            }
            them("khoi alpentick rong: tick".into(), Poh::new(bat_dau, None).tick().unwrap().hash);
            let (c1, c2) = (chu_ky_gia(1), chu_ky_gia(2));
            them("hash_signatures 1 chu ky".into(), entry::hash_signatures(&[c1]));
            them("hash_signatures 2 chu ky".into(), entry::hash_signatures(&[c1, c2]));
            them("hash_signatures 3 chu ky".into(), entry::hash_signatures(&[c1, c2, c1]));
            them("Hash::default()".into(), solana_hash::Hash::default());

            let py = hex64(&noi_dung);
            let mut trung = 0;
            for h in &py {
                match that.get(h) {
                    Some(ten) => {
                        trung += 1;
                        println!("  trung  {h}  {ten}");
                    }
                    None => println!("  KHAC   {h}  (ma that khong sinh gia tri nay trong cac kich ban da chay)"),
                }
            }
            println!("poh_thu_nho.txt: {trung}/{} gia tri bam 64 hex trung voi ma that", py.len());
            tong.0 += trung;
            tong.1 += py.len();
        }
    }

    println!("\n== 2. thap_phieu.txt");
    match std::fs::read_to_string(format!("{thu_muc}/thap_phieu.txt")) {
        Err(_) => println!("khong co tep thap_phieu.txt (chay ../chay.sh cua phan Python truoc)"),
        Ok(noi_dung) => {
            // (a) Dòng "phieu S: ... -> [thap], goc = G": áp phiếu S lên tháp của dòng trước (hoặc tháp nêu
            // trong tiêu đề mục, hoặc tháp rỗng) bằng VoteStateHandler::process_next_vote_slot và so.
            let (mut dung, mut sai) = (0usize, 0usize);
            let mut truoc: Thap = vec![];
            let mut goc: Option<u64> = None;
            // (b) Dòng "slot S tren nhanh moi: thap thu = [thap] -> bi khoa|khong bi khoa".
            let (mut khoa_dung, mut khoa_sai) = (0usize, 0usize);
            let mut tower4 = Tower::default();
            bo_phieu(&mut tower4, &[1, 2, 3, 4]);
            // (c) Dòng "  d | c": credit theo độ trễ.
            let (mut cr_dung, mut cr_sai) = (0usize, 0usize);
            let (mut goc_dung, mut goc_sai) = (0usize, 0usize);
            let mut tieu_de: Vec<u64> = vec![];
            for d in noi_dung.lines() {
                let g = d.trim();
                if g.starts_with("## ") {
                    truoc = doc_thap(g).map(|x| x.0).unwrap_or_default();
                    goc = None;
                    // Tiêu đề có thể liệt kê dãy phiếu ("...: phieu 1, 2, 3, 4, 9, 10"); các dòng in ra
                    // có thể bắt đầu giữa dãy, khi đó các phiếu đứng trước được áp bằng mã thật.
                    tieu_de = match (g.rfind("phieu "), truoc.is_empty()) {
                        (Some(i), true) => g[i + 6..].split(',').filter_map(|x| x.trim().parse().ok()).collect(),
                        _ => vec![],
                    };
                    continue;
                }
                // (d) Dòng "phieu N: goc moi = R; ... day (slot A, conf B": N phiếu liên tiếp 1..N.
                if let Some(con) = g.strip_prefix("phieu ")
                    && let Some((so, sau)) = con.split_once(": goc moi = ")
                    && let Ok(n) = so.trim().parse::<u64>()
                    && let Some(r) = sau.split(';').next().and_then(|x| x.trim().parse::<u64>().ok())
                    && let Some(i) = sau.find("day (slot ")
                {
                    let so: Vec<u64> = sau[i..].split(|c: char| !c.is_ascii_digit()).filter_map(|x| x.parse().ok()).take(2).collect();
                    let mut t = Tower::default();
                    bo_phieu(&mut t, &(1..=n).collect::<Vec<u64>>());
                    let day = thap_cua(&t)[0];
                    if t.root() == r && so == [day.0, day.1 as u64] {
                        goc_dung += 1;
                    } else {
                        goc_sai += 1;
                        println!("  KHAC  dong \"{g}\": ma that cho goc {} day {day:?}", t.root());
                    }
                    continue;
                }
                if let Some(con) = g.strip_prefix("phieu ")
                    && let Some((so, sau)) = con.split_once(':')
                    && let Ok(slot) = so.trim().parse::<u64>()
                    && let Some(vt) = sau.find("-> ")
                    && let Some((thap, het)) = doc_thap(&sau[vt..])
                {
                    let mut h = handler_tu(&truoc);
                    h.set_root_slot(goc);
                    for s in std::mem::take(&mut tieu_de).into_iter().take_while(|s| *s < slot) {
                        h.process_next_vote_slot(s, 0, s + 1);
                    }
                    h.process_next_vote_slot(slot, 0, slot + 1);
                    let goc_py = sau[vt + het..].split("goc = ").nth(1).map(|x| x.trim().parse::<u64>().ok());
                    let ok = thap_cua_handler(&h) == thap && goc_py.map(|g| g == h.root_slot()).unwrap_or(true);
                    if ok {
                        dung += 1;
                    } else {
                        sai += 1;
                        println!("  KHAC  dong \"{g}\": ma that cho {} goc {:?}", in_thap(&thap_cua_handler(&h)), h.root_slot());
                    }
                    truoc = thap;
                    goc = h.root_slot();
                    continue;
                }
                if let Some(con) = g.strip_prefix("slot ")
                    && let Some((so, sau)) = con.split_once(" tren nhanh moi:")
                    && let Ok(slot) = so.trim().parse::<u64>()
                    && let Some((thap, _)) = doc_thap(sau)
                {
                    let mut h = handler_tu(&thap_cua(&tower4));
                    h.process_next_vote_slot(slot, 0, slot + 1);
                    let to_tien: HashSet<u64> = [0, 1, 2].into_iter().collect();
                    let khoa = tower4.is_locked_out(slot, &to_tien);
                    let khoa_py = !sau.contains("khong bi khoa");
                    if thap_cua_handler(&h) == thap && khoa == khoa_py {
                        khoa_dung += 1;
                    } else {
                        khoa_sai += 1;
                        println!("  KHAC  dong \"{g}\": ma that cho {} is_locked_out = {khoa}", in_thap(&thap_cua_handler(&h)));
                    }
                    continue;
                }
                if let Some((a, b)) = g.split_once('|')
                    && let (Ok(tre), Ok(cr)) = (a.trim().parse::<u64>(), b.trim().parse::<u64>())
                {
                    if credit_theo_do_tre(tre) == cr {
                        cr_dung += 1;
                    } else {
                        cr_sai += 1;
                        println!("  KHAC  do tre {tre}: Python {cr}, ma that {}", credit_theo_do_tre(tre));
                    }
                }
            }
            println!("  (a) buoc bo phieu \"phieu S: ... -> thap, goc\": {dung}/{} trung (VoteStateHandler::process_next_vote_slot)", dung + sai);
            println!("  (b) dong \"slot S tren nhanh moi\": {khoa_dung}/{} trung (thap thu va Tower::is_locked_out)", khoa_dung + khoa_sai);
            println!("  (c) bang credit theo do tre: {cr_dung}/{} trung (credit cong khi phieu thanh goc)", cr_dung + cr_sai);
            println!("  (d) dong \"phieu N: goc moi = R; day (slot, conf)\" sau N phieu lien tiep: {goc_dung}/{} trung (Tower::record_vote)", goc_dung + goc_sai);
            let t = dung + khoa_dung + cr_dung + goc_dung;
            let m = t + sai + khoa_sai + cr_sai + goc_sai;
            println!("thap_phieu.txt: {t}/{m} gia tri trung voi ma that");
            tong.0 += t;
            tong.1 += m;
        }
    }
    println!("\ntong: {}/{} gia tri cua phan Python trung voi ma Agave v4.5.0", tong.0, tong.1);
}
