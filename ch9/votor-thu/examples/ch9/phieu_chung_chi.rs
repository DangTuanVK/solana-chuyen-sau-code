//! Phiếu, chứng chỉ, bitmap theo rank và kích thước trên dây, đo bằng kiểu dữ liệu của Agave.
use {
    agave_votor_messages::{
        certificate::{Certificate, CertificateType},
        consensus_message::Block,
        fraction::Fraction,
        migration::GENESIS_VOTE_THRESHOLD,
        stake::{NonZeroStake, Stake},
        vote::Vote,
        wire::{VotePayloadToSign, get_vote_payload_to_sign},
    },
    bitvec::vec::BitVec,
    solana_bls_signatures::{BLS_SIGNATURE_AFFINE_SIZE, Signature as BLSSignature},
    solana_signer_store::{encode_base2, encode_base3},
    std::sync::Arc,
    votor_thu::{
        CO_PHAN, TEN, aggregate_accumulator::AggregateAccumulator, cum::Cum, giai_ma_bitmap, hex, khoi_b, khoi_b_phay,
        ten_chung_chi, ten_loai_chung_chi, ten_phieu, tro,
    },
};

pub fn sau_phieu() -> [Vote; 6] {
    let b = khoi_b();
    [
        Vote::new_notarization_vote(b),
        Vote::new_finalization_vote(b.slot),
        Vote::new_skip_vote(b.slot),
        Vote::new_notarization_fallback_vote(b),
        Vote::new_skip_fallback_vote(b.slot),
        Vote::new_genesis_vote(b),
    ]
}

pub fn sau_chung_chi() -> [CertificateType; 6] {
    let b = khoi_b();
    [
        CertificateType::Notarize(b),
        CertificateType::NotarizeFallback(b),
        CertificateType::Skip(b.slot),
        CertificateType::Finalize(b.slot),
        CertificateType::FinalizeFast(b),
        CertificateType::Genesis(b),
    ]
}

fn bits(n: usize, dat: &[usize]) -> BitVec<u8> {
    let mut v: BitVec<u8> = BitVec::repeat(false, n);
    for &i in dat {
        v.set(i, true);
    }
    v
}

pub fn chay() {
    let cum = Cum::chuong();
    let goc = Arc::new(cum.bank_goc());
    let sv = cum.shred_version;

    println!("== 1. Cum cua chuong va bang rank (BLSPubkeyToRankMap cua Bank goc, epoch 0)");
    let bang = Cum::bang_rank(&goc, 8);
    println!("so muc: {}; tong co phan W = {} lamport", bang.len(), bang.total_stake().get());
    for (r, e) in bang.iter() {
        let i = (0..cum.so_nut()).find(|&i| cum.rank(&goc, i) == r).unwrap();
        println!(
            "rank {r}: nut {} co phan {} ({} %), khoa BLS (nen, 8 byte dau) {}",
            TEN[i],
            e.stake.get(),
            e.stake.get().get() * 100 / bang.total_stake().get().get(),
            &hex(cum.khoa_bls(i).public.to_bytes_compressed())[..16]
        );
    }
    println!("khoi b = slot {}, ma khoi {}", khoi_b().slot, hex(khoi_b().block_id.as_bytes()));
    println!("khoi b' = slot {}, ma khoi {}", khoi_b_phay().slot, hex(khoi_b_phay().block_id.as_bytes()));

    println!();
    println!("== 2. Sau loai phieu (enum Vote) va noi dung ky VotePayloadToSign");
    println!("cot: phieu | slot | co ma khoi | tinh thuong | the (tag) | so byte ky | byte ky voi shred_version = 0x0102");
    for v in sau_phieu() {
        let p = get_vote_payload_to_sign(v, 0x0102);
        let ten = ten_phieu(&v);
        println!(
            "{ten:<20} | {} | {:<5} | {:<5} | {} | {:>2} | {}",
            v.slot(),
            v.block_id().is_some(),
            v.counts_for_rewards(),
            p[0],
            p.len(),
            hex(&p)
        );
        // to_hashed_msg ghi cùng các byte vào bộ đệm 43 byte trước khi băm lên đường cong.
        let _ = VotePayloadToSign::new_from_vote(v, 0x0102).to_hashed_msg();
    }
    println!("bo cuc: the 1 byte + slot 8 byte LE [+ ma khoi 32 byte] + shred_version 2 byte LE = 11 hoac 43 byte");
    println!("size_of::<Vote>() = {} byte; size_of::<VotePayloadToSign>() = {} byte (trong bo nho)", size_of::<Vote>(), size_of::<VotePayloadToSign>());

    println!();
    println!("== 3. Nguong cua sau loai chung chi (CertificateType::threshold)");
    for c in sau_chung_chi() {
        let t = c.threshold();
        println!("{:<20} | {t:?} | {t}", ten_loai_chung_chi(&c));
    }
    println!("GENESIS_VOTE_THRESHOLD = {GENESIS_VOTE_THRESHOLD:?}");
    let w = NonZeroStake::new(100).unwrap();
    println!("so sanh tren Fraction (nhan cheo, khong dung so thuc), W = 100:");
    for (s, pct) in [(59, 60), (60, 60), (79, 80), (80, 80), (81, 82), (82, 82)] {
        println!("  {s}/100 >= {pct} % : {}", w.fraction(Stake(s)) >= Fraction::from_percentage(pct));
    }
    let w3 = NonZeroStake::new(3).unwrap();
    println!("  2/3 >= 60 % : {}; 2/3 >= 80 % : {}", w3.fraction(Stake(2)) >= Fraction::from_percentage(60), w3.fraction(Stake(2)) >= Fraction::from_percentage(80));

    println!();
    println!("== 4. Thong diep phieu tren day (VersionedWireConsensusMessage, wincode), shred_version = {sv}");
    println!("cot: phieu | so byte | 2 byte dau (phien ban, the) | 2 byte cuoi (shred_version)");
    let mut kich_thuoc_phieu = vec![];
    for v in sau_phieu() {
        let msg = cum.ky(&goc, 0, v);
        let d = tro::day_phieu(&msg, sv);
        println!("{:<20} | {:>3} | {} | {}", ten_phieu(&v), d.len(), hex(&d[..2]), hex(&d[d.len() - 2..]));
        kich_thuoc_phieu.push(d.len());
    }
    println!("chu ky BLS tren day: {} byte (G2 khong nen); phieu theo slot = 1 + 1 + 8 + {} + 2; phieu theo khoi them 32 byte ma khoi", BLS_SIGNATURE_AFFINE_SIZE, BLS_SIGNATURE_AFFINE_SIZE);

    println!();
    println!("== 5. Bitmap cua solana-signer-store 0.1.0");
    let b012 = encode_base2(&bits(3, &[0, 1, 2])).unwrap();
    println!("base2, rank 0,1,2 (do dai 3 bit): {} ({} byte) = phien ban 00 | so bit 0300 (u16 LE) | bit 07", hex(&b012), b012.len());
    let b5 = encode_base2(&bits(5, &[0, 1, 2, 3, 4])).unwrap();
    println!("base2, rank 0..4: {} ({} byte)", hex(&b5), b5.len());
    let b04 = encode_base2(&bits(5, &[0, 4])).unwrap();
    println!("base2, rank 0 va 4: {} ({} byte)", hex(&b04), b04.len());
    let t = encode_base3(&bits(5, &[0, 1]), &bits(5, &[2, 3, 4])).unwrap();
    println!("base3, chinh 0,1; du phong 2,3,4 (5 nut): {} ({} byte); chu so tam phan 1,1,2,2,2 -> 1 + 3 + 18 + 54 + 162 = {}", hex(&t), t.len(), t[3]);
    let t2 = encode_base3(&bits(5, &[3, 4]), &bits(5, &[0, 1, 2])).unwrap();
    println!("base3, chinh 3,4; du phong 0,1,2: {} ({} byte)", hex(&t2), t2.len());
    println!("giai ma {} -> {:?}", hex(&t), giai_ma_bitmap(&t, 5));
    println!("encode_base3 voi cung mot rank o ca hai vecto: {:?}", encode_base3(&bits(5, &[0]), &bits(5, &[0])));
    println!("decode voi max_len = 2 cho bitmap 3 bit: {:?}", solana_signer_store::decode(&b012, 2));
    for n in [5usize, 100, 1000, 2000, 65535] {
        let tat_ca: Vec<usize> = (0..n).collect();
        let l2 = encode_base2(&bits(n, &tat_ca)).unwrap().len();
        let l3 = encode_base3(&bits(n, &tat_ca), &bits(n, &[])).unwrap().len();
        println!("n = {n:>5}: base2 {l2:>5} byte (3 + ceil(n/8)); base3 {l3:>5} byte (3 + ceil(n/5))");
    }

    println!();
    println!("== 6. Chung chi tren day voi 2.000 nut (chu ky gia toan 0; kich thuoc khong phu thuoc chu ky)");
    let n = 2000;
    let tat_ca: Vec<usize> = (0..n).collect();
    let bm2 = encode_base2(&bits(n, &tat_ca)).unwrap();
    let bm3 = encode_base3(&bits(n, &tat_ca), &bits(n, &[])).unwrap();
    let ck0 = BLSSignature([0; BLS_SIGNATURE_AFFINE_SIZE]);
    println!("cot: chung chi | bitmap | so byte tren day");
    let mut lon_nhat = 0;
    for c in sau_chung_chi() {
        let base3 = matches!(c, CertificateType::Skip(_) | CertificateType::NotarizeFallback(_));
        for (ten, bm) in [("base2", &bm2), ("base3", &bm3)] {
            if ten == "base3" && !base3 {
                continue;
            }
            let d = tro::day_chung_chi(&Certificate { cert_type: c, signature: ck0, bitmap: bm.clone() }, sv);
            println!("{:<20} | {ten} {:>3} byte | {:>3}", ten_loai_chung_chi(&c), bm.len(), d.len());
            lon_nhat = lon_nhat.max(d.len());
        }
    }
    println!("chung chi lon nhat voi 2.000 nut: {lon_nhat} byte (dan y so voi moc 1.280 byte)");
    println!("chung chi theo khoi = 1 + 1 + 8 + 32 + {BLS_SIGNATURE_AFFINE_SIZE} + 8 (do dai Vec, u64 LE) + bitmap + 2");

    println!();
    println!("== 7. Chung chi Notarize(b) do rank 0, 1, 2 ky (AggregateAccumulator, khoa BLS that)");
    let w = bang.total_stake();
    let b = khoi_b();
    let mut acc = AggregateAccumulator::new(bang.len());
    for i in 0..3 {
        let msg = cum.ky(&goc, i, Vote::new_notarization_vote(b));
        let tong = acc.add_own_vote_message(&msg).unwrap();
        let nhanh = acc.try_build_base2_cert(CertificateType::FinalizeFast(b), w).unwrap().is_some();
        let cham = acc.try_build_base2_cert(CertificateType::Notarize(b), w).unwrap().is_some();
        println!(
            "them phieu cua {} (rank {}, chu ky {}..): co phan cong don {} = {} %; dung duoc Notarize: {cham}; FinalizeFast: {nhanh}",
            TEN[i],
            msg.rank,
            &hex(BLSSignature::from(msg.signature).0)[..16],
            tong,
            tong.0 * 100 / w.get().get()
        );
    }
    let cc = acc.try_build_base2_cert(CertificateType::Notarize(b), w).unwrap().unwrap();
    println!("chung chi: {}", ten_chung_chi(&cc));
    println!("chu ky gop ({} byte): {}", cc.signature.0.len(), hex(cc.signature.0));
    let day = tro::day_chung_chi(&cc, sv);
    println!("tren day: {} byte: {}", day.len(), hex(&day));
    println!("  phien ban {} | the {} (NotarCert) | slot {} | ma khoi 32 byte | chu ky {} byte | do dai bitmap {} | bitmap {} | shred_version {}",
        hex(&day[..1]), day[1], hex(&day[2..10]), BLS_SIGNATURE_AFFINE_SIZE, hex(&day[42 + BLS_SIGNATURE_AFFINE_SIZE..50 + BLS_SIGNATURE_AFFINE_SIZE]),
        hex(&day[50 + BLS_SIGNATURE_AFFINE_SIZE..day.len() - 2]), hex(&day[day.len() - 2..]));
    println!("phieu Notarize va chung chi Notarize, FinalizeFast ky cung noi dung: {}",
        hex(get_vote_payload_to_sign(Vote::new_notarization_vote(b), sv)));

    println!();
    println!("== 8. Kiem bang agave_bls_cert_verify::verify_certificate");
    let ok = tro::kiem(&goc, tro::chua_kiem(&cc, sv));
    println!("Notarize(b) [A,B,C] (75 % >= 60 %): {}", tro::ten_kq_kiem(&ok));
    let nhanh = Certificate { cert_type: CertificateType::FinalizeFast(b), ..cc.clone() };
    println!("cung chu ky va bitmap, khai la FinalizeFast(b) (75 % < 80 %): {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&nhanh, sv))));
    let abcd = tro::cc_base2(&cum, &goc, CertificateType::FinalizeFast(b), &[0, 1, 2, 3]);
    println!("FinalizeFast(b) [A,B,C,D] (90 %): bitmap {} -> {}", hex(&abcd.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, abcd)));
    let abde = tro::cc_base2(&cum, &goc, CertificateType::FinalizeFast(b), &[0, 1, 3, 4]);
    println!("FinalizeFast(b) [A,B,D,E] (dung 80 %): bitmap {} -> {}", hex(&abde.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, abde)));
    let ace = tro::cc_base2(&cum, &goc, CertificateType::Notarize(b), &[0, 2, 4]);
    println!("Notarize(b) [A,C,E] (dung 60 %): bitmap {} -> {}", hex(&ace.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, ace)));
    let ab = tro::cc_base2(&cum, &goc, CertificateType::Notarize(b), &[0, 1]);
    println!("Notarize(b) [A,B] (55 %): bitmap {} -> {}", hex(&ab.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, ab)));
    // Sửa một bit bitmap: thêm rank 3 (D) không có chữ ký.
    let mut sai = cc.clone();
    sai.bitmap = encode_base2(&bits(4, &[0, 1, 2, 3])).unwrap();
    println!("sua bitmap thanh {} (them D, chu ky cu): {}", hex(&sai.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    let mut sai = cc.clone();
    sai.bitmap = encode_base2(&bits(3, &[0, 1])).unwrap();
    println!("sua bitmap thanh {} (bo C, chu ky cu): {}", hex(&sai.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    let mut sai = cc.clone();
    sai.bitmap = encode_base2(&bits(3, &[0, 2])).unwrap();
    println!("sua bitmap thanh {} (bo B: 50 %): {}", hex(&sai.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    let mut sai = cc.clone();
    sai.signature.0[BLS_SIGNATURE_AFFINE_SIZE - 1] ^= 1;
    println!("dao mot bit o byte cuoi cua chu ky: {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    let mut sai = cc.clone();
    sai.bitmap = encode_base2(&bits(6, &[0, 1, 2, 5])).unwrap();
    println!("bitmap 6 bit (rank 5 khong ton tai): {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    let mut sai = cc.clone();
    sai.bitmap = encode_base3(&bits(3, &[0, 1, 2]), &bits(3, &[])).unwrap();
    println!("bitmap base3 cho chung chi Notarize: {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&sai, sv))));
    println!("kiem voi shred_version khac (1): {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&cc, 1))));
    let khac = Certificate { cert_type: CertificateType::Notarize(khoi_b_phay()), ..cc.clone() };
    println!("cung chu ky, khai la Notarize(b'): {}", tro::ten_kq_kiem(&tro::kiem(&goc, tro::chua_kiem(&khac, sv))));

    println!();
    println!("== 9. Chung chi base3 (hai noi dung ky)");
    let nf = tro::cc_base3(&cum, &goc, CertificateType::NotarizeFallback(b), &[0, 1], &[2, 3, 4]);
    println!("NotarizeFallback(b), chinh A,B ky Notarize(b); du phong C,D,E ky NotarizeFallback(b): bitmap {} -> {}", hex(&nf.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, nf.clone())));
    println!("  tren day: {} byte", tro::day_chung_chi(&tro::bo_kiem(&nf), sv).len());
    let sk = tro::cc_base3(&cum, &goc, CertificateType::Skip(8), &[3, 4], &[0, 1, 2]);
    println!("Skip(8), chinh D,E ky Skip; du phong A,B,C ky SkipFallback: bitmap {} -> {}", hex(&sk.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, sk)));
    let sk2 = tro::cc_base2(&cum, &goc, CertificateType::Finalize(8), &[0, 1, 2]);
    println!("Finalize(8) [A,B,C]: bitmap {} -> {}", hex(&sk2.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, sk2)));
    let chi_du_phong = tro::cc_base3(&cum, &goc, CertificateType::Skip(8), &[], &[0, 1, 2]);
    println!("Skip(8) chi co phieu du phong A,B,C (75 %): bitmap {} -> {}", hex(&chi_du_phong.bitmap), tro::ten_kq_kiem(&tro::kiem(&goc, chi_du_phong)));
    let _ = CO_PHAN;
    let _ = Block::default();
}
