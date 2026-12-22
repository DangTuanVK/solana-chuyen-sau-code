//! Chương 7: đưa shred hợp lệ và các bản hỏng qua `ShredFilterContext::should_discard_shred`
//! của Agave v4.5.0 (ledger/src/shred/filter.rs:299) và đọc bộ đếm `ShredFetchStats`.
use {
    agave_feature_set as fs,
    agave_shred_wire_format::constants::*,
    shred_thu::*,
    solana_ledger::shred::filter::ShredFilterContext,
};

fn dat(b: &mut [u8], dau: usize, gia_tri: u64, dai: usize) {
    b[dau..dau + dai].copy_from_slice(&gia_tri.to_le_bytes()[..dai]);
}

fn main() {
    let nhom = nhom_mau();
    let dl5 = nhom[5].payload().to_vec(); // shred du lieu, index 5
    let dl31 = nhom[31].payload().to_vec(); // shred du lieu cuoi nhom, flags 0xc1
    let ma3 = nhom[35].payload().to_vec(); // shred ma, index 3, position 3
    let nho = cat(&du_lieu(100), true, goc_dau(), 0, 0);
    let rong = nho[7].payload().to_vec(); // shred du lieu rong (size = 88)

    type Sua = Box<dyn Fn(&mut Vec<u8>)>;
    let s = |f: fn(&mut Vec<u8>)| -> Sua { Box::new(f) };
    let cac_truong_hop: Vec<(&str, &Vec<u8>, Sua)> = vec![
        ("shred du lieu hop le (index 5)", &dl5, s(|_| {})),
        ("shred du lieu cuoi nhom (index 31, flags 0xc1)", &dl31, s(|_| {})),
        ("shred ma hop le (index 3)", &ma3, s(|_| {})),
        ("cat con 70 byte", &dl5, s(|b| b.truncate(70))),
        ("cat con 80 byte", &dl5, s(|b| b.truncate(80))),
        ("version 0x1235", &dl5, s(|b| dat(b, OFFSET_OF_VERSION, 0x1235, 2))),
        ("variant 0xa5 (legacy data)", &dl5, s(|b| b[OFFSET_OF_VARIANT] = 0xa5)),
        ("variant 0x5a (legacy code)", &ma3, s(|b| b[OFFSET_OF_VARIANT] = 0x5a)),
        ("variant 0x86 (data khong chained)", &dl5, s(|b| b[OFFSET_OF_VARIANT] = 0x86)),
        ("variant 0x46 (code khong chained)", &ma3, s(|b| b[OFFSET_OF_VARIANT] = 0x46)),
        ("variant 0xb6 (data resigned), shred day", &dl5, s(|b| b[OFFSET_OF_VARIANT] = 0xb6)),
        ("variant 0xb6 (data resigned), shred rong", &rong, s(|b| b[OFFSET_OF_VARIANT] = 0xb6)),
        ("variant 0x76 (code resigned)", &ma3, s(|b| b[OFFSET_OF_VARIANT] = 0x76)),
        ("variant 0x95 (proof 5), slot 1000", &rong, s(|b| b[OFFSET_OF_VARIANT] = 0x95)),
        ("variant 0x95 (proof 5), slot 10 (epoch 0)", &rong, s(|b| { b[OFFSET_OF_VARIANT] = 0x95; dat(b, OFFSET_OF_SLOT, 10, 8) })),
        ("variant 0x97 (proof 7), slot 1000", &rong, s(|b| b[OFFSET_OF_VARIANT] = 0x97)),
        ("slot = goc + 30000", &dl5, s(|b| dat(b, OFFSET_OF_SLOT, 30_000, 8))),
        ("slot = goc + 30001", &dl5, s(|b| dat(b, OFFSET_OF_SLOT, 30_001, 8))),
        ("data: index 16383, fec_set_index 16352", &dl5, s(|b| { dat(b, OFFSET_OF_INDEX, 16_383, 4); dat(b, OFFSET_OF_FEC_SET_INDEX, 16_352, 4) })),
        ("data: index 16384, fec_set_index 16384", &dl5, s(|b| { dat(b, OFFSET_OF_INDEX, 16_384, 4); dat(b, OFFSET_OF_FEC_SET_INDEX, 16_384, 4) })),
        ("code: index 16384, fec_set_index 16384", &ma3, s(|b| { dat(b, OFFSET_OF_INDEX, 16_384, 4); dat(b, OFFSET_OF_FEC_SET_INDEX, 16_384, 4) })),
        ("data: fec_set_index 1 (khong la boi cua 32)", &dl5, s(|b| dat(b, OFFSET_OF_FEC_SET_INDEX, 1, 4))),
        ("data: index 40, fec_set_index 0", &dl5, s(|b| dat(b, OFFSET_OF_INDEX, 40, 4))),
        ("data: index 5, fec_set_index 32", &dl5, s(|b| dat(b, OFFSET_OF_FEC_SET_INDEX, 32, 4))),
        ("data: parent_offset 0", &dl5, s(|b| dat(b, OFFSET_OF_PARENT_OFFSET, 0, 2))),
        ("data: parent_offset 1001 (> slot)", &dl5, s(|b| dat(b, OFFSET_OF_PARENT_OFFSET, 1001, 2))),
        ("data: slot 0, parent_offset 0", &dl5, s(|b| { dat(b, OFFSET_OF_SLOT, 0, 8); dat(b, OFFSET_OF_PARENT_OFFSET, 0, 2) })),
        ("data: flags 0x81 (bit 7 khong kem bit 6)", &dl5, s(|b| b[OFFSET_OF_FLAGS] = 0x81)),
        ("data: flags 0x41 (DATA_COMPLETE) o index 5", &dl5, s(|b| b[OFFSET_OF_FLAGS] = 0x41)),
        ("data: flags 0xc1 (LAST_IN_SLOT) o index 5", &dl5, s(|b| b[OFFSET_OF_FLAGS] = 0xc1)),
        ("data: flags 0x01 o index 31 (bo DATA_COMPLETE)", &dl31, s(|b| b[OFFSET_OF_FLAGS] = 0x01)),
        ("data: flags 0xc1, index 32, fec_set_index 1", &dl5, s(|b| { b[OFFSET_OF_FLAGS] = 0xc1; dat(b, OFFSET_OF_INDEX, 32, 4); dat(b, OFFSET_OF_FEC_SET_INDEX, 1, 4) })),
        ("data: size 50 (< 88)", &dl5, s(|b| dat(b, OFFSET_OF_DATA_SIZE, 50, 2))),
        ("data: size 1052 (> 1051)", &dl5, s(|b| dat(b, OFFSET_OF_DATA_SIZE, 1052, 2))),
        ("code: num_data_shreds 31", &ma3, s(|b| dat(b, OFFSET_OF_NUM_DATA_SHREDS, 31, 2))),
        ("code: num_coding_shreds 33", &ma3, s(|b| dat(b, OFFSET_OF_NUM_CODE_SHREDS, 33, 2))),
        ("code: position 4 (index - fec_set_index = 3)", &ma3, s(|b| dat(b, OFFSET_OF_POSITION, 4, 2))),
        ("code: slot 0 (<= goc)", &ma3, s(|b| dat(b, OFFSET_OF_SLOT, 0, 8))),
        ("data: sua 1 byte than (byte 500)", &dl5, s(|b| b[500] ^= 1)),
        ("data: sua 1 byte chu ky (byte 10)", &dl5, s(|b| b[10] ^= 1)),
    ];

    for (ten_ngu_canh, tat) in [
        ("A: nhu mang chinh (stricter_shred_validation tat)", vec![fs::stricter_shred_validation::id()]),
        ("B: moi cong bat (khoi nguyen thuy kiem thu)", vec![]),
    ] {
        let bank = ngan_hang_goc(&tat);
        let lich = bank.epoch_schedule();
        println!("== ngu canh {ten_ngu_canh}");
        println!("   goc = slot {}, shred version = {PHIEN_BAN:#06x}; lich epoch: slot dau epoch 1 = {}, epoch cua slot {SLOT} = {}",
            bank.slot(), lich.get_first_slot_in_epoch(1), lich.get_epoch(SLOT));
        println!("   {:<48} {:<5} {}", "truong hop", "kq", "bo dem tang");
        for (ten, goc, sua) in &cac_truong_hop {
            let mut b = (*goc).clone();
            sua(&mut b);
            let mut loc = ShredFilterContext::new(bank.clone(), PHIEN_BAN);
            let loai = loc.should_discard_shred(&b);
            let dem: Vec<String> = bo_dem(&loc.stats).into_iter().map(|(t, _)| t).collect();
            println!("   {ten:<48} {:<5} {}", if loai { "LOAI" } else { "nhan" }, dem.join(", "));
        }
        println!();
    }
    println!("ghi chu: should_discard_shred chi doc header; hai hang cuoi (sua than, sua chu ky) duoc nhan o buoc nay va bi");
    println!("         loai o buoc kiem chu ky (xem khoi_phuc.txt). kq 'nhan' kem bo dem invalid_proof_size hoac");
    println!("         misaligned_coding_position la nhanh chi dem, chua loai.");
}
