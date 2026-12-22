//! Ví dụ `lthash`: crate solana-lattice-hash thật (agave:lattice-hash/src/lt_hash.rs).
use {
    super::hex,
    solana_lattice_hash::lt_hash::{Checksum, LtHash},
    std::fmt::Write,
};

/// LtHash của một chuỗi byte: BLAKE3 ở chế độ XOF, lấy 2.048 byte (`LtHash::with`).
pub fn lt(du_lieu: &[u8]) -> LtHash {
    let mut h = blake3::Hasher::new();
    h.update(du_lieu);
    LtHash::with(&h)
}

pub fn byte_cua(l: &LtHash) -> &[u8] {
    bytemuck::must_cast_slice(&l.0)
}

/// Bốn phần tử đầu và checksum mà kiểm thử `test_hello_world` của Agave ghi cho "hello"
/// (agave:lattice-hash/src/lt_hash.rs:268).
pub const HELLO_4: [u16; 4] = [0x8fea, 0x3d16, 0x86b3, 0x9282];

pub fn chay(o: &mut String) {
    writeln!(o, "# lthash: crate solana-lattice-hash cua Agave v4.5.0").unwrap();
    writeln!(o, "## 1. Kich thuoc").unwrap();
    writeln!(o, "LtHash::NUM_ELEMENTS = {}", LtHash::NUM_ELEMENTS).unwrap();
    writeln!(o, "size_of::<LtHash>() = {} byte", size_of::<LtHash>()).unwrap();
    writeln!(o, "Checksum::NUM_ELEMENTS = {}", Checksum::NUM_ELEMENTS).unwrap();
    let e = LtHash::identity();
    writeln!(o, "identity: moi phan tu = 0: {}", e.0.iter().all(|&x| x == 0)).unwrap();
    writeln!(o, "checksum(identity) hex    = {}", hex(&e.checksum().0)).unwrap();
    writeln!(o, "checksum(identity) Base58 = {}", e.checksum()).unwrap();
    writeln!(o, "  (kiem thu test_checksum_display cua Agave ghi DoL6fvKuTpTQCyUh83NxQw2ewKzWYtq9gsTKp1eQiGC2)").unwrap();

    writeln!(o, "## 2. Vecto cua kiem thu test_hello_world").unwrap();
    for s in ["hello", "world!"] {
        let l = lt(s.as_bytes());
        writeln!(
            o,
            "LtHash(\"{s}\"): 4 phan tu dau = {:04x?}, 2 phan tu cuoi = {:04x?}",
            &l.0[..4],
            &l.0[1022..]
        )
        .unwrap();
        writeln!(o, "  8 byte dau (little-endian) = {}", hex(&byte_cua(&l)[..8])).unwrap();
        writeln!(o, "  checksum hex    = {}", hex(&l.checksum().0)).unwrap();
        writeln!(o, "  checksum Base58 = {}", l.checksum()).unwrap();
    }
    writeln!(o, "khop 4 phan tu dau cua \"hello\" trong kiem thu Agave: {}", lt(b"hello").0[..4] == HELLO_4).unwrap();
    // 2.048 byte của LtHash là 2.048 byte đầu của luồng XOF BLAKE3; 32 byte đầu là băm BLAKE3 thường.
    let thuong = blake3::hash(b"hello");
    writeln!(o, "32 byte dau cua LtHash(\"hello\") = BLAKE3-256(\"hello\"): {}", &byte_cua(&lt(b"hello"))[..32] == thuong.as_bytes()).unwrap();

    writeln!(o, "## 3. Tinh chat nhom").unwrap();
    let (a, b, c) = (lt(b"hello"), lt(b"world!"), lt(b"solana"));
    let mut ab = a.clone();
    ab.mix_in(&b);
    let mut ba = b.clone();
    ba.mix_in(&a);
    writeln!(o, "giao hoan: a+b == b+a: {}", ab == ba).unwrap();
    let mut ab_c = ab.clone();
    ab_c.mix_in(&c);
    let mut bc = b.clone();
    bc.mix_in(&c);
    let mut a_bc = a.clone();
    a_bc.mix_in(&bc);
    writeln!(o, "ket hop: (a+b)+c == a+(b+c): {}", ab_c == a_bc).unwrap();
    let mut t = ab.clone();
    t.mix_out(&b);
    writeln!(o, "nghich dao: (a+b)-b == a: {}", t == a).unwrap();
    let mut z = a.clone();
    z.mix_out(&a);
    writeln!(o, "a-a == identity: {}", z == LtHash::identity()).unwrap();
    let mut ae = a.clone();
    ae.mix_in(&LtHash::identity());
    writeln!(o, "a+identity == a: {}", ae == a).unwrap();
    writeln!(o, "checksum(a+b) Base58 = {}", ab.checksum()).unwrap();
    writeln!(o, "phan tu 0: a = {}, b = {}, (a+b) mod 65536 = {} (tong chua lay du = {})", a.0[0], b.0[0], ab.0[0], a.0[0] as u32 + b.0[0] as u32).unwrap();

    writeln!(o, "## 4. Dan thu nho n = 4 cua chuong (cung phep cong u16 wrapping)").unwrap();
    // LtHash có 1.024 phần tử; bốn phần tử đầu mang ví dụ của chương, phần còn lại bằng 0.
    let mut x = LtHash::identity();
    let mut y = LtHash::identity();
    x.0[..4].copy_from_slice(&[65530, 3, 40000, 7]);
    y.0[..4].copy_from_slice(&[10, 65535, 30000, 1]);
    let mut xy = x.clone();
    xy.mix_in(&y);
    writeln!(o, "a = {:?}, b = {:?}", &x.0[..4], &y.0[..4]).unwrap();
    writeln!(o, "mix_in:  a+b = {:?}", &xy.0[..4]).unwrap();
    let mut back = xy.clone();
    back.mix_out(&y);
    writeln!(o, "mix_out: (a+b)-b = {:?}", &back.0[..4]).unwrap();
}
