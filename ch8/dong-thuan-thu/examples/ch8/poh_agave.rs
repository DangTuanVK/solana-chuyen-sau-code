//! Chuỗi PoH thu nhỏ của chương 8 bằng `Poh` thật của Agave (agave:entry/src/poh.rs).
use {
    dong_thuan_thu::*,
    solana_clock as clock,
    solana_entry::{
        entry::{self, Entry, EntrySlice, EntrySliceTickCheck},
        poh::Poh,
    },
    solana_hash::Hash,
};

fn in_slot(ten: &str, s: &Slot) {
    println!("{ten}");
    println!("  lenh goi Poh: {}", s.nhat_ky.join("; "));
    println!("  {:>2} {:>10} {:<5} {:<64} mixin", "#", "num_hashes", "loai", "hash");
    for (i, m) in s.muc.iter().enumerate() {
        println!(
            "  {:>2} {:>10} {:<5} {} {}",
            i,
            m.num_hashes,
            m.loai(),
            hex(m.hash),
            m.mixin.map(hex).unwrap_or_else(|| "-".into())
        );
    }
    let tong: u64 = s.muc.iter().map(|m| m.num_hashes).sum();
    println!(
        "  tong num_hashes = {tong} (= hashes_per_tick x ticks_per_slot = {}); so tick = {}; so lan record tra None = {}",
        HASHES_PER_TICK * TICKS_PER_SLOT,
        s.muc.iter().filter(|m| m.mixin.is_none()).count(),
        s.so_lan_tu_choi
    );
}

pub fn chay() {
    println!("== 1. Hang so PoH (crate solana-clock 4.0.0)");
    println!("DEFAULT_TICKS_PER_SLOT = {}", clock::DEFAULT_TICKS_PER_SLOT);
    println!("DEFAULT_HASHES_PER_SECOND = {}", clock::DEFAULT_HASHES_PER_SECOND);
    for (ten, ns, hpt, tps) in [
        ("400 ms", clock::DEFAULT_NS_PER_SLOT_400_MS, clock::DEFAULT_HASHES_PER_TICK_400_MS, clock::DEFAULT_TICKS_PER_SECOND_400_MS),
        ("350 ms", clock::DEFAULT_NS_PER_SLOT_350_MS, clock::DEFAULT_HASHES_PER_TICK_350_MS, clock::DEFAULT_TICKS_PER_SECOND_350_MS),
        ("300 ms", clock::DEFAULT_NS_PER_SLOT_300_MS, clock::DEFAULT_HASHES_PER_TICK_300_MS, clock::DEFAULT_TICKS_PER_SECOND_300_MS),
        ("250 ms", clock::DEFAULT_NS_PER_SLOT_250_MS, clock::DEFAULT_HASHES_PER_TICK_250_MS, clock::DEFAULT_TICKS_PER_SECOND_250_MS),
        ("200 ms", clock::DEFAULT_NS_PER_SLOT_200_MS, clock::DEFAULT_HASHES_PER_TICK_200_MS, clock::DEFAULT_TICKS_PER_SECOND_200_MS),
    ] {
        println!(
            "slot {ten}: ns_per_slot = {ns}, ns_per_tick = {}, ticks_per_second = {tps}, hashes_per_tick = {hpt}, bam moi slot = {}, bam moi giay = {:.0}",
            ns / clock::DEFAULT_TICKS_PER_SLOT,
            hpt * clock::DEFAULT_TICKS_PER_SLOT,
            (hpt * clock::DEFAULT_TICKS_PER_SLOT) as f64 * 1e9 / ns as f64
        );
    }
    println!(
        "mac dinh cua crate (khong hau to): DEFAULT_NS_PER_SLOT = {}, DEFAULT_HASHES_PER_TICK = {}, DEFAULT_TICKS_PER_SECOND = {}",
        clock::DEFAULT_NS_PER_SLOT,
        clock::DEFAULT_HASHES_PER_TICK,
        clock::DEFAULT_TICKS_PER_SECOND
    );

    println!("\n== 2. Chuoi thu nho: hashes_per_tick = {HASHES_PER_TICK}, ticks_per_slot = {TICKS_PER_SLOT}");
    let h0 = hat_giong();
    println!("h0 = SHA-256(\"{CHUOI_HAT_GIONG}\") = {}", hex(h0));
    println!("m1 = SHA-256(\"{CHUOI_GIAO_DICH_1}\") = {}", hex(mixin(0)));
    println!("m2 = SHA-256(\"{CHUOI_GIAO_DICH_2}\") = {}", hex(mixin(1)));
    println!("chuoi bam thuan h_i = SHA-256(h_(i-1)) (Poh::hash(1) lap lai, che do khong tick):");
    let mut p = Poh::new(h0, None);
    for i in 1..=8 {
        p.hash(1);
        println!("  h{i} = {}", hex(p.hash));
    }
    let khong = dung_slot(h0, &[]);
    in_slot("slot khong co lan ghi nao (hai tick):", &khong);
    let mot = slot_mot_lan_ghi();
    in_slot("slot co mot lan ghi m1 sau 1 bam cua tick dau:", &mot);

    println!("\n== 3. Mot lan ghi m1 o moi vi tri (tick t, sau k bam)");
    println!("  {:>4} {:>3} {:<22} {:<16} hash cua entry ghi", "tick", "k", "ket qua record", "num_hashes cac entry");
    for t in 0..TICKS_PER_SLOT {
        for k in 0..HASHES_PER_TICK {
            let s = dung_slot(h0, &[LanGhi { tick: t, sau_bam: k, mixin: mixin(0) }]);
            let nh: Vec<String> = s.muc.iter().map(|m| format!("{}{}", m.num_hashes, if m.mixin.is_some() { "g" } else { "t" })).collect();
            let g = s.muc.iter().find(|m| m.mixin.is_some());
            println!(
                "  {:>4} {:>3} {:<22} {:<16} {}",
                t,
                k,
                match (s.so_lan_tu_choi, g) {
                    (0, _) => "Some",
                    (_, Some(_)) => "None, ghi lai sau tick",
                    (_, None) => "None, slot da het",
                },
                nh.join(","),
                g.map(|g| hex(g.hash)).unwrap_or_else(|| "- (phai cho slot ke tiep)".into())
            );
            assert!(kiem_chuoi(&h0, &s.muc).iter().all(|x| *x));
        }
    }
    println!("  (g = entry ghi, t = tick; k = 3: remaining_hashes_until_tick = 1 nen Poh::record tra None)");

    println!("\n== 4. Hai lan ghi (bai tap 1)");
    let hai_b = slot_hai_lan_ghi_lien_tiep();
    in_slot("a) m1 sau 1 bam, m2 ngay sau do (hai lan ghi lien tiep trong tick dau):", &hai_b);
    let hai = slot_hai_lan_ghi();
    in_slot("b) m1 sau 2 bam, m2 ngay sau do (bi tu choi vi con 1 bam truoc tick; ghi lai sau tick):", &hai);
    let hai_c = dung_slot(h0, &[LanGhi { tick: 0, sau_bam: 1, mixin: mixin(0) }, LanGhi { tick: 1, sau_bam: 1, mixin: mixin(1) }]);
    in_slot("c) m1 sau 1 bam cua tick dau, m2 sau 1 bam cua tick thu hai:", &hai_c);
    let mut p = Poh::new(h0, Some(HASHES_PER_TICK));
    let day: Vec<bool> = (0..HASHES_PER_TICK).map(|_| p.record(mixin(0)).is_some()).collect();
    println!("{HASHES_PER_TICK} lan record lien tiep tu dau tick: {day:?} (toi da hashes_per_tick - 1 = {} lan ghi giua hai tick)", HASHES_PER_TICK - 1);
    let mut p = Poh::new(h0, Some(HASHES_PER_TICK));
    println!("Poh::hash(100) ngay sau khi tao: tra ve {} (chi bam remaining - 1 = 3 lan); record ngay sau do: {:?}", p.hash(100), p.record(mixin(0)).map(|e| e.num_hashes));

    println!("\n== 5. Kiem chuoi co mixin tho (Poh::new(prev, None); hash(n-1); tick() hoac record(mixin))");
    let dung = kiem_chuoi(&h0, &mot.muc);
    println!("chuoi dung (mot lan ghi): {dung:?}");
    for (ten, i, sua) in [
        ("sua 1 byte hash cua entry 0 (entry ghi)", 0usize, 0u8),
        ("sua 1 byte hash cua entry 1 (tick dau)", 1, 0),
        ("sua 1 byte hash cua entry 2 (tick cuoi)", 2, 0),
        ("doi num_hashes cua entry 1 tu 2 thanh 3", 1, 1),
        ("sua 1 byte mixin cua entry 0", 0, 2),
    ] {
        let mut muc = mot.muc.clone();
        match sua {
            0 => {
                let mut b = muc[i].hash.to_bytes();
                b[0] ^= 1;
                muc[i].hash = Hash::new_from_array(b);
            }
            1 => muc[i].num_hashes += 1,
            _ => {
                let mut b = muc[i].mixin.unwrap().to_bytes();
                b[0] ^= 1;
                muc[i].mixin = Some(Hash::new_from_array(b));
            }
        }
        let kq = kiem_chuoi(&h0, &muc);
        let hong: Vec<usize> = kq.iter().enumerate().filter(|(_, x)| !**x).map(|(i, _)| i).collect();
        println!("{ten}: {kq:?} -> entry hong: {hong:?}");
    }

    println!("\n== 6. Entry that (co giao dich): mixin = hash_transactions = goc Merkle cua chu ky");
    let tx = giao_dich(0);
    println!("chu ky giao dich = {}", tx.signatures[0]);
    println!("mixin = hash_transactions([tx]) = {}", hex(entry::hash_transactions(&[tx.clone().into()])));
    println!("      = hash_signatures([chu ky]) = {}", hex(entry::hash_signatures(&[tx.signatures[0]])));
    let es: Vec<Entry> = slot_entry_that();
    for (i, e) in es.iter().enumerate() {
        println!("  {i} num_hashes={} so_giao_dich={} is_tick={} hash={}", e.num_hashes, e.transactions.len(), e.is_tick(), hex(e.hash));
    }
    let e0 = entry::next_entry(&h0, 2, vec![tx.clone()]);
    println!("entry::next_entry(h0, 2, [tx]).hash == entry 0: {}", e0.hash == es[0].hash);
    println!("entry::next_hash(entry0.hash, 2, []) == entry 1: {}", entry::next_hash(&es[0].hash, 2, &[]) == es[1].hash);
    println!("entry::next_hash(h, 0, []) == h (num_hashes = 0, khong giao dich): {}", entry::next_hash(&h0, 0, &[]) == h0);
    println!("EntrySlice::verify_cpu(h0).status() = {}", es.verify_cpu(&h0).status());
    let mut dem = 0u64;
    println!(
        "EntrySliceTickCheck::verify_tick_hash_count(hashes_per_tick = 4) = {} (dem con lai = {dem}); tick_count = {}",
        es.verify_tick_hash_count(&mut dem, HASHES_PER_TICK),
        es.tick_count()
    );
    let mut dem = 0u64;
    println!("verify_tick_hash_count(hashes_per_tick = 5) = {}", es.verify_tick_hash_count(&mut dem, 5));
    let mut dem = 0u64;
    println!("verify_tick_hash_count(hashes_per_tick = 0: tat kiem) = {}", es.verify_tick_hash_count(&mut dem, 0));
    let tung = |es: &[Entry]| -> Vec<bool> {
        let mut prev = h0;
        es.iter().map(|e| { let ok = e.verify(&prev); prev = e.hash; ok }).collect()
    };
    println!("Entry::verify tung entry: {:?}", tung(&es));
    for (ten, i, sua) in [
        ("sua 1 byte hash cua entry 0", 0usize, 0u8),
        ("sua 1 byte hash cua entry 1", 1, 0),
        ("sua 1 byte hash cua entry 2", 2, 0),
        ("sua 1 byte chu ky giao dich cua entry 0", 0, 1),
        ("doi num_hashes cua entry 2 tu 4 thanh 3", 2, 2),
    ] {
        let mut s = es.clone();
        match sua {
            0 => {
                let mut b = s[i].hash.to_bytes();
                b[31] ^= 0x80;
                s[i].hash = Hash::new_from_array(b);
            }
            1 => {
                let mut b: [u8; 64] = s[i].transactions[0].signatures[0].into();
                b[5] ^= 1;
                s[i].transactions[0].signatures[0] = b.into();
            }
            _ => s[i].num_hashes -= 1,
        }
        let kq = tung(&s);
        let hong: Vec<usize> = kq.iter().enumerate().filter(|(_, x)| !**x).map(|(i, _)| i).collect();
        let mut dem = 0u64;
        println!(
            "{ten}: verify_cpu = {}, Entry::verify tung entry = {kq:?} -> entry hong: {hong:?}; verify_tick_hash_count(4) = {}",
            s.verify_cpu(&h0).status(),
            s.verify_tick_hash_count(&mut dem, HASHES_PER_TICK)
        );
    }

    println!("\n== 7. Che do alpentick: Poh::new(blockhash, None) (nhu sau PohRecorder::enable_alpenglow), ghi m1, m2, mot tick");
    let (bat_dau, muc) = khoi_alpentick();
    println!("bam bat dau = hash cua tick cuoi o muc 2 = {}", hex(bat_dau));
    for (i, m) in muc.iter().enumerate() {
        println!("  {i} num_hashes={} {:<4} {}", m.num_hashes, m.loai(), hex(m.hash));
    }
    println!("kiem tung entry: {:?}; moi num_hashes == 1: {}", kiem_chuoi(&bat_dau, &muc), muc.iter().all(|m| m.num_hashes == 1));
    let mut p = Poh::new(bat_dau, None);
    println!("hashes_per_tick() = {} (u64::MAX: {}); hashes_per_tick_config() = {:?}", p.hashes_per_tick(), p.hashes_per_tick() == u64::MAX, p.hashes_per_tick_config());
    let e = p.tick().unwrap();
    println!("khoi khong co giao dich: mot tick (num_hashes = {}, hash = {})", e.num_hashes, hex(e.hash));

    println!("\n== 8. hash_signatures tren chu ky gia cua phan Python (goc Merkle; la = H(0x00 || ck), nut = H(0x01 || trai || phai))");
    let (c1, c2) = (chu_ky_gia(1), chu_ky_gia(2));
    println!("  mot chu ky : {}", hex(entry::hash_signatures(&[c1])));
    println!("  hai chu ky : {}", hex(entry::hash_signatures(&[c1, c2])));
    println!("  ba chu ky (ck1, ck2, ck1): {}", hex(entry::hash_signatures(&[c1, c2, c1])));
    println!("  khong chu ky: {}", hex(entry::hash_signatures(&[] as &[solana_signature::Signature])));
}
