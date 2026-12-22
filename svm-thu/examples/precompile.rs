//! Ba precompile kiểm chữ ký (Ed25519, secp256k1, secp256r1) chạy qua SVM của Agave v4.5.0.
//! Mỗi trường hợp là một giao dịch; in trạng thái, CU, phí và phần đầu dữ liệu lệnh.
//! Cách dựng lệnh theo kiểm thử của Agave: precompiles/src/{ed25519,secp256k1,secp256r1}.rs.
//! Dùng: cargo run --example precompile
use {
    openssl::{
        bn::{BigNum, BigNumContext},
        ec::{EcGroup, EcKey, EcPoint, PointConversionForm},
        nid::Nid,
    },
    solana_ed25519_program::new_ed25519_instruction_with_signature,
    solana_instruction::Instruction,
    solana_keypair::Keypair,
    solana_pubkey::Pubkey,
    solana_secp256k1_program::{
        eth_address_from_pubkey, new_secp256k1_instruction_with_signature,
    },
    solana_secp256r1_program::new_secp256r1_instruction_with_signature,
    solana_signer::Signer,
    solana_system_interface::instruction as system_instruction,
    solana_transaction::Transaction,
    svm_thu::{MoiTruong, in_ket_qua},
};

const THONG_DIEP: &[u8] = b"Solana chuyen sau";

/// Lệnh Ed25519: khóa `[2; 32]` ký `THONG_DIEP`; chữ ký, khóa và thông điệp nằm ngay trong lệnh.
fn lenh_ed25519() -> Instruction {
    let khoa = Keypair::new_from_array([2; 32]);
    let chu_ky: [u8; 64] = khoa.sign_message(THONG_DIEP).into();
    new_ed25519_instruction_with_signature(THONG_DIEP, &chu_ky, &khoa.pubkey().to_bytes())
}

/// Lệnh secp256k1: khóa bí mật `[3; 32]`; lệnh mang địa chỉ Ethereum 20 byte, không mang khóa.
fn lenh_secp256k1() -> Instruction {
    let bi_mat = [3u8; 32];
    let cong_khai = libsecp256k1::PublicKey::from_secret_key(
        &libsecp256k1::SecretKey::parse(&bi_mat).unwrap(),
    );
    let dia_chi = eth_address_from_pubkey(&cong_khai.serialize()[1..].try_into().unwrap());
    let (chu_ky, ma_khoi_phuc) =
        solana_secp256k1_program::sign_message(&bi_mat, THONG_DIEP).unwrap();
    new_secp256k1_instruction_with_signature(THONG_DIEP, &chu_ky, ma_khoi_phuc, &dia_chi)
}

/// Lệnh secp256r1: khóa bí mật `[4; 32]`, khóa công khai nén 33 byte. OpenSSL chọn số ngẫu
/// nhiên cho mỗi lần ký ECDSA nên chữ ký đổi theo lần chạy; kết quả kiểm không đổi.
fn lenh_secp256r1() -> Instruction {
    let nhom = EcGroup::from_curve_name(Nid::X9_62_PRIME256V1).unwrap();
    let mut ngu_canh = BigNumContext::new().unwrap();
    let bi_mat = BigNum::from_slice(&[4u8; 32]).unwrap();
    let mut diem = EcPoint::new(&nhom).unwrap();
    diem.mul_generator2(&nhom, &bi_mat, &mut ngu_canh).unwrap();
    let khoa = EcKey::from_private_components(&nhom, &bi_mat, &diem).unwrap();
    let chu_ky =
        solana_secp256r1_program::sign_message(THONG_DIEP, &khoa.private_key_to_der().unwrap())
            .unwrap();
    let cong_khai = diem
        .to_bytes(&nhom, PointConversionForm::COMPRESSED, &mut ngu_canh)
        .unwrap();
    new_secp256r1_instruction_with_signature(THONG_DIEP, &chu_ky, &cong_khai.try_into().unwrap())
}

fn main() {
    let mt = MoiTruong::mainnet();
    let a = Keypair::new_from_array([1; 32]);
    let b = Pubkey::new_from_array([5; 32]);
    mt.nap(a.pubkey(), 1_000_000_000);

    let ed = lenh_ed25519();
    println!(
        "lenh ed25519: {} byte; dau = {:02x?}",
        ed.data.len(),
        &ed.data[..16]
    );
    let k1 = lenh_secp256k1();
    println!(
        "lenh secp256k1: {} byte; dau = {:02x?}",
        k1.data.len(),
        &k1.data[..12]
    );
    let r1 = lenh_secp256r1();
    println!(
        "lenh secp256r1: {} byte; dau = {:02x?}",
        r1.data.len(),
        &r1.data[..16]
    );

    // Sửa một byte của thông điệp (byte cuối của lệnh) để chữ ký không còn khớp.
    let mut ed_sai = ed.clone();
    *ed_sai.data.last_mut().unwrap() ^= 1;
    // Bật bit cao nhất của S (byte thứ 64 của chữ ký): bị chặn trước khi đọc khóa.
    let mut ed_s_cao = ed.clone();
    let vi_tri_chu_ky = u16::from_le_bytes([ed.data[2], ed.data[3]]) as usize;
    ed_s_cao.data[vi_tri_chu_ky + 63] |= 0x80;
    // Lệnh Ed25519 không mang dữ liệu nào: chỉ 2 byte đầu, số chữ ký bằng 0.
    let ed_rong = Instruction::new_with_bytes(ed.program_id, &[0, 0], vec![]);
    // Hai lệnh Ed25519 giống nhau trong một giao dịch: phí tính theo tổng số chữ ký.
    let chuyen = system_instruction::transfer(&a.pubkey(), &b, 1_000_000);

    let cac_truong_hop: Vec<(&str, Vec<Instruction>)> = vec![
        ("ed25519_dung", vec![ed.clone()]),
        ("ed25519_thong_diep_sai", vec![ed_sai]),
        ("ed25519_s_cao", vec![ed_s_cao]),
        ("ed25519_0_chu_ky", vec![ed_rong]),
        ("ed25519_va_chuyen_sol", vec![ed.clone(), chuyen.clone()]),
        ("hai_lenh_ed25519", vec![ed.clone(), ed.clone()]),
        ("chuyen_sol_truoc_ed25519_sai", {
            let mut sai = ed.clone();
            *sai.data.last_mut().unwrap() ^= 1;
            // Lệnh precompile đứng thứ hai trỏ tới chính mình bằng chỉ số u16::MAX.
            vec![chuyen, sai]
        }),
        ("secp256k1_dung", vec![k1]),
        ("secp256r1_dung", vec![r1]),
    ];
    // Mã lỗi Custom(n) là thứ tự biến thể của `PrecompileError` (solana-precompile-error 3.0.0):
    println!("ma loi: 0 InvalidPublicKey, 1 InvalidRecoveryId, 2 InvalidSignature, 3 InvalidDataOffsets, 4 InvalidInstructionDataSize");
    for (ten, lenh) in cac_truong_hop {
        let truoc = mt.so_du(&a.pubkey());
        let gd = Transaction::new_signed_with_payer(&lenh, Some(&a.pubkey()), &[&a], mt.blockhash);
        let kq = mt.thuc_thi(vec![gd]);
        print!("{}", in_ket_qua(ten, &kq[0]));
        println!(
            "  so_du_nguoi_tra_phi: {} -> {}",
            truoc,
            mt.so_du(&a.pubkey())
        );
    }
}
