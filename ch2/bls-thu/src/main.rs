//! Chữ ký gộp BLS như Agave v4.5.0 dùng cho phiếu Alpenglow: dẫn xuất khóa, bằng chứng sở
//! hữu (PoP), ký một phiếu, gộp chữ ký và kiểm bằng khóa gộp theo bitmap.
//! Gọi thẳng: solana-bls-signatures 4.0.2 (crates.io), agave-votor-messages (dãy byte của
//! phiếu) và agave-bls-cert-verify (`verify_base2`) của Agave v4.5.0.
use {
    agave_bls_cert_verify::cert_verify::verify_base2,
    agave_votor_messages::{
        consensus_message::{BLS_KEYPAIR_DERIVE_SEED, Block, BlockId},
        vote::Vote,
        wire::get_vote_payload_to_sign,
    },
    bitvec::prelude::*,
    solana_bls_signatures::{
        BLS_PROOF_OF_POSSESSION_AFFINE_SIZE, BLS_PROOF_OF_POSSESSION_COMPRESSED_SIZE,
        BLS_PUBLIC_KEY_AFFINE_SIZE, BLS_PUBLIC_KEY_COMPRESSED_SIZE, BLS_SECRET_KEY_SIZE,
        BLS_SIGNATURE_AFFINE_SIZE, BLS_SIGNATURE_COMPRESSED_SIZE, Keypair as KhoaBls,
        PubkeyProjective, SignatureProjective, VerifiableProofOfPossession, VerifySignature,
        hash::HASH_TO_POINT_DST, proof_of_possession::POP_DST,
    },
    solana_hash::Hash,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_signer::Signer,
    solana_signer_store::encode_base2,
};

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn ket_qua<T, E: std::fmt::Debug>(kq: &Result<T, E>) -> String {
    match kq {
        Ok(_) => "hop le".to_string(),
        Err(e) => format!("bi loai ({e:?})"),
    }
}

/// Thông điệp PoP của chương trình bỏ phiếu: "ALPENGLOW" nối khóa tài khoản bỏ phiếu (41 byte).
/// Viết lại theo `generate_pop_message` (programs/vote/src/vote_state/mod.rs:1021–1040), là
/// hàm `pub(crate)`. Thư viện BLS nối tiếp 48 byte khóa BLS nén trước khi băm vào G2.
fn thong_diep_pop(tai_khoan_bo_phieu: &Pubkey) -> [u8; 41] {
    let mut m = [0u8; 41];
    m[..9].copy_from_slice(b"ALPENGLOW");
    m[9..].copy_from_slice(tai_khoan_bo_phieu.as_ref());
    m
}

fn main() {
    println!("== kich thuoc (byte)");
    println!("khoa bi mat: {BLS_SECRET_KEY_SIZE}");
    println!("khoa cong khai (G1): nen {BLS_PUBLIC_KEY_COMPRESSED_SIZE}, khong nen {BLS_PUBLIC_KEY_AFFINE_SIZE}");
    println!("chu ky (G2): nen {BLS_SIGNATURE_COMPRESSED_SIZE}, khong nen {BLS_SIGNATURE_AFFINE_SIZE}");
    println!("bang chung so huu PoP (G2): nen {BLS_PROOF_OF_POSSESSION_COMPRESSED_SIZE}, khong nen {BLS_PROOF_OF_POSSESSION_AFFINE_SIZE}");
    println!("== the tach mien (DST)");
    println!("chu ky: {}", str::from_utf8(HASH_TO_POINT_DST).unwrap());
    println!("PoP:    {}", str::from_utf8(POP_DST).unwrap());

    // Bốn trình xác thực. Khóa Ed25519 của authorized voter sinh từ hạt giống cố định; khóa BLS
    // dẫn xuất như `get_or_insert_bls_keypair` (votor/src/voting_utils.rs:134–150): ký thông
    // điệp "bls-key-derive-" + "alpenglow" bằng Ed25519, lấy 64 byte chữ ký làm đầu vào của
    // `blst_keygen` (solana-bls-signatures, src/secret_key.rs:73–108).
    println!("== dan xuat khoa: Ed25519 ky \"bls-key-derive-{}\", chu ky la dau vao cua blst_keygen",
        str::from_utf8(BLS_KEYPAIR_DERIVE_SEED).unwrap());
    let ed: Vec<Keypair> = (0..4u8).map(|i| Keypair::new_from_array([11 + i; 32])).collect();
    let bls: Vec<KhoaBls> = ed
        .iter()
        .map(|k| KhoaBls::derive_from_signer(k, BLS_KEYPAIR_DERIVE_SEED).unwrap())
        .collect();
    for (i, (e, b)) in ed.iter().zip(&bls).enumerate() {
        println!("[{i}] ed25519={} bls={}", e.pubkey(), hex(&b.public.to_bytes_compressed()));
    }
    let lai = KhoaBls::derive_from_signer(&ed[0], BLS_KEYPAIR_DERIVE_SEED).unwrap();
    println!("dan xuat lai khoa [0] cho cung ket qua: {}", lai.public == bls[0].public);

    // Dãy byte được ký: `get_vote_payload_to_sign` (votor-messages/src/wire.rs:555–558).
    println!("== day byte duoc ky cua phieu (shred_version = 123)");
    let khoi = Block { slot: 42, block_id: BlockId::from(Hash::new_from_array([0xab; 32])) };
    let phien_ban_shred: u16 = 123;
    let notar = get_vote_payload_to_sign(Vote::new_notarization_vote(khoi), phien_ban_shred);
    let skip = get_vote_payload_to_sign(Vote::new_skip_vote(42), phien_ban_shred);
    let cuoi = get_vote_payload_to_sign(Vote::new_finalization_vote(42), phien_ban_shred);
    println!("Notarize (slot 42, block_id = 32 byte 0xab): {} byte = {}", notar.len(), hex(&notar));
    println!("Skip (slot 42):     {} byte = {}", skip.len(), hex(&skip));
    println!("Finalize (slot 42): {} byte = {}", cuoi.len(), hex(&cuoi));
    // Tự nối: thẻ u8, slot u64 little-endian, block_id, shred_version u16 little-endian.
    let mut tay = vec![1u8];
    tay.extend_from_slice(&42u64.to_le_bytes());
    tay.extend_from_slice(&[0xab; 32]);
    tay.extend_from_slice(&phien_ban_shred.to_le_bytes());
    println!("noi tay the 1 | slot | block_id | shred_version khop Notarize: {}", tay == notar);

    println!("== bon nguoi ky cung phieu Notarize");
    let chu_ky: Vec<SignatureProjective> = bls.iter().map(|k| k.sign(&notar)).collect();
    for (i, (k, s)) in bls.iter().zip(&chu_ky).enumerate() {
        println!("[{i}] chu ky rieng: {}; {}...", ket_qua(&k.public.verify_signature(s, &notar)),
            &hex(&s.to_bytes_compressed())[..32]);
    }
    let gop = SignatureProjective::aggregate(chu_ky.iter()).unwrap();
    println!("chu ky gop (nen, {} byte): {}", gop.to_bytes_compressed().len(), hex(&gop.to_bytes_compressed()));
    let khoa_gop = PubkeyProjective::aggregate(bls.iter().map(|k| &k.public)).unwrap();
    println!("khoa gop (nen, {} byte): {}", khoa_gop.to_bytes_compressed().len(), hex(&khoa_gop.to_bytes_compressed()));
    println!("kiem chu ky gop bang khoa gop: {}", ket_qua(&khoa_gop.verify_signature(&gop, &notar)));
    println!("kiem chu ky gop voi phieu Skip: {}", ket_qua(&khoa_gop.verify_signature(&gop, &skip)));

    // Kiểm theo bitmap bằng `verify_base2` của Agave (bls-cert-verify/src/cert_verify.rs:144).
    // Bảng thứ hạng: thứ hạng i ứng với khóa bls[i]. Bit i của bitmap bằng 1 nếu người i ký.
    println!("== kiem bang verify_base2 voi bitmap (bit i = nguoi thu hang i)");
    let kiem = |ten: &str, bit: [bool; 4], cac_chu_ky: &[usize]| {
        let bitmap: BitVec<u8, Lsb0> = bit.iter().collect();
        let ma_hoa = encode_base2(&bitmap).unwrap();
        let gop = SignatureProjective::aggregate(cac_chu_ky.iter().map(|&i| &chu_ky[i])).unwrap();
        let kq = verify_base2(&notar, &gop, &ma_hoa, 4, |i| bls.get(i).map(|k| k.public), None);
        let chuoi: String = bit.iter().map(|&b| if b { '1' } else { '0' }).collect();
        println!("{ten}: bitmap {chuoi} ma hoa = {}, gop chu ky cua {cac_chu_ky:?}: {}",
            hex(&ma_hoa), ket_qua(&kq));
    };
    kiem("du bon nguoi", [true; 4], &[0, 1, 2, 3]);
    kiem("bo nguoi thu hai", [true, false, true, true], &[0, 2, 3]);
    kiem("bitmap 1011 nhung gop ca bon chu ky", [true, false, true, true], &[0, 1, 2, 3]);
    kiem("bitmap 1111 nhung thieu chu ky [1]", [true; 4], &[0, 2, 3]);

    // PoP như chương trình bỏ phiếu: `verify_bls_proof_of_possession`
    // (programs/vote/src/vote_state/mod.rs:1042–1058) nhận khóa và PoP ở dạng nén.
    println!("== bang chung so huu (PoP)");
    let tai_khoan = Pubkey::new_from_array([21; 32]);
    let thong_diep = thong_diep_pop(&tai_khoan);
    println!("thong diep PoP: {} byte = \"ALPENGLOW\" | khoa tai khoan bo phieu {tai_khoan}; thu vien noi them {} byte khoa BLS nen",
        thong_diep.len(), BLS_PUBLIC_KEY_COMPRESSED_SIZE);
    let khoa0 = bls[0].public.to_bytes_compressed();
    let khoa1 = bls[1].public.to_bytes_compressed();
    let pop0 = bls[0].proof_of_possession(Some(&thong_diep)).to_bytes_compressed();
    let pop1 = bls[1].proof_of_possession(Some(&thong_diep)).to_bytes_compressed();
    println!("PoP cua khoa [0] ({} byte): {}", pop0.len(), hex(&pop0));
    println!("PoP [0] voi khoa [0]: {}", ket_qua(&pop0.verify(&khoa0, Some(&thong_diep))));
    println!("PoP [1] voi khoa [0]: {}", ket_qua(&pop1.verify(&khoa0, Some(&thong_diep))));
    println!("PoP [0] voi khoa [1]: {}", ket_qua(&pop0.verify(&khoa1, Some(&thong_diep))));
    let khac = thong_diep_pop(&Pubkey::new_from_array([22; 32]));
    println!("PoP [0] voi tai khoan bo phieu khac: {}", ket_qua(&pop0.verify(&khoa0, Some(&khac))));
    // Hai thẻ tách miền khác nhau: một chữ ký thường trên cùng dãy byte không dùng làm PoP được.
    let mut day_byte = thong_diep.to_vec();
    day_byte.extend_from_slice(&khoa0);
    let chu_ky_thuong = bls[0].sign(&day_byte).to_bytes_compressed();
    println!("chu ky thuong tren thong diep PoP | khoa BLS, dem lam PoP: {}",
        ket_qua(&chu_ky_thuong.verify(&khoa0, Some(&thong_diep))));
}
