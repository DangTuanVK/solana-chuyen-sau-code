//! Chương 7: mã xóa Reed-Solomon bằng chính crate reed-solomon-erasure 6.0.0 (galois_8) mà
//! Agave dùng (ledger/src/shred/merkle.rs: REED_SOLOMON = ReedSolomon::new(32, 32)).
//!   rs_doi_chieu [hex manh 0] [hex manh 1]     (mac dinh 010280ff va 050653ca, du lieu cua ../rs_gf256.py)
use {
    reed_solomon_erasure::galois_8::{self, ReedSolomon},
    shred_thu::{du_lieu, hex},
};

fn tu_hex(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}

fn main() {
    let ts: Vec<String> = std::env::args().skip(1).collect();
    let d0 = ts.first().map(|s| tu_hex(s)).unwrap_or(vec![0x01, 0x02, 0x80, 0xff]);
    let d1 = ts.get(1).map(|s| tu_hex(s)).unwrap_or(vec![0x05, 0x06, 0x53, 0xca]);
    assert_eq!(d0.len(), d1.len());
    let n = d0.len();

    println!("== truong GF(2^8) cua crate (galois_8, da thuc sinh 0x11d = x^8 + x^4 + x^3 + x^2 + 1)");
    println!("add(0x53, 0xca) = {:#04x}   (cong la XOR)", galois_8::add(0x53, 0xca));
    println!("mul(0x02, 0x80) = {:#04x}   (x . x^7 = x^8 = x^4 + x^3 + x^2 + 1)", galois_8::mul(2, 0x80));
    println!("mul(0x03, 0x07) = {:#04x}", galois_8::mul(3, 7));
    println!("div(0x01, 0x02) = {:#04x}   (nghich dao cua 2)", galois_8::div(1, 2));
    println!("exp(0x02, 8)    = {:#04x}", galois_8::exp(2, 8));

    println!();
    println!("== ma (4,2): 2 manh du lieu, 2 manh ma");
    let rs = ReedSolomon::new(2, 2).unwrap();
    // Ma tran ma hoa: ma hoa hai vecto don vi (moi manh dai 1 byte).
    println!("ma tran ma hoa 4x2 (suy tu viec ma hoa cac vecto don vi; hang i la manh i):");
    let mut cot = vec![];
    for j in 0..2 {
        let mut m: Vec<Vec<u8>> = (0..4).map(|i| vec![u8::from(i == j)]).collect();
        rs.encode(&mut m).unwrap();
        cot.push(m.iter().map(|x| x[0]).collect::<Vec<u8>>());
    }
    for i in 0..4 {
        println!("  hang {i}: {:02x} {:02x}", cot[0][i], cot[1][i]);
    }
    let mut manh = vec![d0.clone(), d1.clone(), vec![0; n], vec![0; n]];
    rs.encode(&mut manh).unwrap();
    for (i, m) in manh.iter().enumerate() {
        println!("manh {i} ({}): {}", if i < 2 { "du lieu" } else { "ma" }, hex(m).as_bytes().chunks(2).map(|c| std::str::from_utf8(c).unwrap()).collect::<Vec<_>>().join(" "));
    }
    // Kiem tay byte dau: p = a.d0 + b.d1 tren GF(2^8).
    for (h, i) in [(2usize, 2usize), (3, 3)] {
        let p = galois_8::add(galois_8::mul(cot[0][h], d0[0]), galois_8::mul(cot[1][h], d1[0]));
        println!("kiem byte 0 cua manh {i}: {:02x}.{:02x} + {:02x}.{:02x} = {:02x} (crate tra {:02x})", cot[0][h], d0[0], cot[1][h], d1[0], p, manh[i][0]);
    }
    println!("verify = {:?}", rs.verify(&manh));
    println!("khoi phuc khi mat 2 trong 4 manh (moi to hop):");
    for a in 0..4 {
        for b in a + 1..4 {
            let mut con: Vec<Option<Vec<u8>>> = manh.iter().cloned().map(Some).collect();
            con[a] = None;
            con[b] = None;
            let kq = rs.reconstruct(&mut con);
            let dung = con.iter().zip(&manh).all(|(x, y)| x.as_ref() == Some(y));
            println!("  mat manh {a},{b}: {kq:?}, trung ban goc: {dung}");
        }
    }
    let mut con: Vec<Option<Vec<u8>>> = manh.iter().cloned().map(Some).collect();
    (con[0], con[1], con[3]) = (None, None, None);
    println!("  mat manh 0,1,3: {:?}", rs.reconstruct(&mut con));

    println!();
    println!("== ma (64,32) nhu Agave: 32 manh du lieu + 32 manh ma, moi manh 987 byte");
    let rs = ReedSolomon::new(32, 32).unwrap();
    let goc = du_lieu(32 * 987);
    let mut manh: Vec<Vec<u8>> = goc.chunks(987).map(<[u8]>::to_vec).collect();
    manh.resize(64, vec![0u8; 987]);
    rs.encode(&mut manh).unwrap();
    println!("so manh = {}, do dai moi manh = {}", manh.len(), manh[0].len());
    println!("manh ma 32, 8 byte dau: {}", hex(&manh[32][..8]));
    println!("manh ma 63, 8 byte dau: {}", hex(&manh[63][..8]));
    let mut hs: Vec<Vec<u8>> = (0..64).map(|i| vec![u8::from(i == 0)]).collect();
    rs.encode(&mut hs).unwrap();
    println!("he so cua manh du lieu 0 trong 4 manh ma dau (hang 32..35, cot 0): {}", hex(&hs[32..36].iter().map(|x| x[0]).collect::<Vec<_>>()));
    let thu = |ten: &str, mat: Vec<usize>| {
        let mut con: Vec<Option<Vec<u8>>> = manh.iter().cloned().map(Some).collect();
        for &i in &mat {
            con[i] = None;
        }
        let kq = rs.reconstruct(&mut con);
        let dung = con.iter().zip(&manh).all(|(x, y)| x.as_ref() == Some(y));
        println!("  mat {:>2} manh ({ten}): {kq:?}, trung ban goc: {dung}", mat.len());
    };
    thu("ca 32 manh du lieu 0..31", (0..32).collect());
    thu("ca 32 manh ma 32..63", (32..64).collect());
    thu("cac manh chi so chan", (0..64).step_by(2).collect());
    thu("i sao cho (7 i + 3) mod 64 < 32", (0..64).filter(|i| (7 * i + 3) % 64 < 32).collect());
    thu("manh 0..32", (0..33).collect());
    thu("manh 31..63", (31..64).collect());
    thu("chi so chan va manh 1", (0..64).filter(|i| i % 2 == 0 || *i == 1).collect());
    println!("ReedSolomon::new(128, 129) = {:?}", ReedSolomon::new(128, 129).map(|_| ()));
}
