//! Đo số băm SHA-256 mỗi giây của máy bằng `Poh::hash` (không tất định, không đưa vào kiểm thử).
use {
    solana_clock::{DEFAULT_HASHES_PER_SECOND, DEFAULT_HASHES_PER_TICK_200_MS, DEFAULT_TICKS_PER_SLOT},
    solana_entry::poh::{Poh, compute_hash_time},
    std::time::{Duration, Instant},
};

fn main() {
    let cpu = std::fs::read_to_string("/proc/cpuinfo")
        .ok()
        .and_then(|s| s.lines().find(|l| l.starts_with("model name")).map(|l| l.split(':').nth(1).unwrap_or("").trim().to_string()))
        .unwrap_or_else(|| "khong ro".into());
    println!("CPU: {cpu}");
    println!("ban dung: {}", if cfg!(debug_assertions) { "debug (khong toi uu)" } else { "release (opt-level 3)" });
    let mut poh = Poh::new(solana_sha256_hasher::hash(b"solana chuyen sau ch8"), None); // che do khong tick: hash() khong bi chan boi tick
    let lo = 10_000u64;
    let t0 = Instant::now();
    let mut n = 0u64;
    while t0.elapsed() < Duration::from_secs(1) {
        poh.hash(lo);
        n += lo;
    }
    let giay = t0.elapsed().as_secs_f64();
    let toc_do = n as f64 / giay;
    println!("Poh::hash trong {giay:.3} s: {n} bam -> {toc_do:.0} bam/giay (mot nhan)");
    let d = compute_hash_time(1_000_000);
    println!("compute_hash_time(1_000_000) = {:.1} ms -> {:.0} bam/giay", d.as_secs_f64() * 1e3, 1e6 / d.as_secs_f64());
    println!("DEFAULT_HASHES_PER_SECOND = {DEFAULT_HASHES_PER_SECOND}; ti le may nay / chuan = {:.2}", toc_do / DEFAULT_HASHES_PER_SECOND as f64);
    let slot = DEFAULT_HASHES_PER_TICK_200_MS * DEFAULT_TICKS_PER_SLOT;
    println!("mot slot 200 ms can {slot} bam: may nay sinh trong {:.1} ms", slot as f64 / toc_do * 1e3);
}
