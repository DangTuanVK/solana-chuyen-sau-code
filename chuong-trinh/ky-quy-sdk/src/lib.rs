//! Chương trình ký quỹ của chương 12, bản dùng `entrypoint!` + `AccountInfo` của SDK.
//! Cùng ba lệnh (khoi_tao/nhan/huy), cùng phép kiểm và mã lỗi `Custom(n)` với bản no_std
//! (../ky-quy); khác ở chỗ runtime giải tuần tự vùng đầu vào thành `&[AccountInfo]` và CPI đi
//! qua `solana_cpi::invoke_signed` (dựng `Instruction` + `AccountMeta`) thay cho `sol_invoke_signed_c`.
#![allow(unexpected_cfgs)]
use {
    solana_account_info::AccountInfo,
    solana_cpi::invoke_signed,
    solana_instruction::{AccountMeta, Instruction},
    solana_program_entrypoint::entrypoint,
    solana_program_error::ProgramError,
    solana_pubkey::Pubkey,
};

entrypoint!(xu_ly);

const TOKEN_ID: Pubkey = Pubkey::from_str_const("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA");
const TRANG_THAI_LEN: usize = 114;
const TK_LEN: usize = 165;
const MINT_LEN: usize = 82;

mod loi {
    pub const NGUOI_BAN_CHUA_KY: u32 = 1;
    pub const CHU_SO_HUU_TRANG_THAI: u32 = 2;
    pub const DA_KHOI_TAO: u32 = 3;
    pub const CHUA_KHOI_TAO: u32 = 4;
    pub const SAI_NGUOI_BAN: u32 = 5;
    pub const SAI_PDA_CHU_QUYEN: u32 = 6;
    pub const SAI_CHUONG_TRINH_TOKEN: u32 = 7;
    pub const THIEU_TAI_KHOAN: u32 = 8;
    pub const SAI_DO_DAI_TRANG_THAI: u32 = 11;
    pub const SAI_TAI_KHOAN_NHAN: u32 = 10;
    pub const TRAN_SO: u32 = 12;
}
fn e(n: u32) -> ProgramError { ProgramError::Custom(n) }

fn xu_ly(program_id: &Pubkey, tk: &[AccountInfo], du_lieu: &[u8]) -> Result<(), ProgramError> {
    match du_lieu.first() {
        Some(0) => khoi_tao(program_id, tk, du_lieu),
        Some(1) => nhan(program_id, tk),
        Some(2) => huy(program_id, tk),
        _ => Err(e(loi::THIEU_TAI_KHOAN)),
    }
}

fn khoi_tao(program_id: &Pubkey, tk: &[AccountInfo], du_lieu: &[u8]) -> Result<(), ProgramError> {
    if tk.len() < 6 || du_lieu.len() < 17 {
        return Err(e(loi::THIEU_TAI_KHOAN));
    }
    let (trang_thai, kho, seller, seller_x, mint_y, token) = (&tk[0], &tk[1], &tk[2], &tk[3], &tk[4], &tk[5]);
    if !seller.is_signer { return Err(e(loi::NGUOI_BAN_CHUA_KY)); }
    if trang_thai.owner != program_id { return Err(e(loi::CHU_SO_HUU_TRANG_THAI)); }
    if token.key != &TOKEN_ID { return Err(e(loi::SAI_CHUONG_TRINH_TOKEN)); }
    if trang_thai.data_len() != TRANG_THAI_LEN { return Err(e(loi::SAI_DO_DAI_TRANG_THAI)); }
    if trang_thai.try_borrow_data()?[0] != 0 { return Err(e(loi::DA_KHOI_TAO)); }
    if kho.owner != &TOKEN_ID || kho.data_len() != TK_LEN { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
    if mint_y.owner != &TOKEN_ID || mint_y.data_len() != MINT_LEN { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
    let (pda, bump) = Pubkey::find_program_address(&[b"authority", trang_thai.key.as_ref()], program_id);
    {
        let kd = kho.try_borrow_data()?;
        if kd[32..64] != pda.to_bytes() { return Err(e(loi::SAI_PDA_CHU_QUYEN)); }
    }
    let amount_x = u64::from_le_bytes(du_lieu[9..17].try_into().unwrap());
    let price_y = u64::from_le_bytes(du_lieu[1..9].try_into().unwrap());
    // CPI Transfer seller_x -> kho, người ký seller.
    cpi_transfer(token.key, seller_x, kho, seller, amount_x, &[])?;
    let mint_x = { let kd = kho.try_borrow_data()?; let mut m = [0u8; 32]; m.copy_from_slice(&kd[0..32]); m };
    let mut d = trang_thai.try_borrow_mut_data()?;
    d[0] = 1; d[1] = bump;
    d[2..34].copy_from_slice(seller.key.as_ref());
    d[34..66].copy_from_slice(&mint_x);
    d[66..98].copy_from_slice(mint_y.key.as_ref());
    d[98..106].copy_from_slice(&price_y.to_le_bytes());
    d[106..114].copy_from_slice(&amount_x.to_le_bytes());
    Ok(())
}

fn nhan(program_id: &Pubkey, tk: &[AccountInfo]) -> Result<(), ProgramError> {
    if tk.len() < 9 { return Err(e(loi::THIEU_TAI_KHOAN)); }
    let (trang_thai, kho, authority, buyer, buyer_y, seller_y, buyer_x, seller, token) =
        (&tk[0], &tk[1], &tk[2], &tk[3], &tk[4], &tk[5], &tk[6], &tk[7], &tk[8]);
    if trang_thai.owner != program_id { return Err(e(loi::CHU_SO_HUU_TRANG_THAI)); }
    if trang_thai.data_len() != TRANG_THAI_LEN { return Err(e(loi::SAI_DO_DAI_TRANG_THAI)); }
    let (bump, price_y, amount_x, mint_y, mint_x, nguoi_ban) = {
        let d = trang_thai.try_borrow_data()?;
        if d[0] != 1 { return Err(e(loi::CHUA_KHOI_TAO)); }
        (d[1], u64::from_le_bytes(d[98..106].try_into().unwrap()), u64::from_le_bytes(d[106..114].try_into().unwrap()),
         <[u8;32]>::try_from(&d[66..98]).unwrap(), <[u8;32]>::try_from(&d[34..66]).unwrap(), <[u8;32]>::try_from(&d[2..34]).unwrap())
    };
    if token.key != &TOKEN_ID { return Err(e(loi::SAI_CHUONG_TRINH_TOKEN)); }
    if seller.key.as_ref() != nguoi_ban { return Err(e(loi::SAI_NGUOI_BAN)); }
    // seller_y: (a) token account, (b) mint Y, (c) chủ token = người bán.
    {
        let sy = seller_y.try_borrow_data()?;
        let kd = kho.try_borrow_data()?;
        if seller_y.owner != &TOKEN_ID || sy.len() != TK_LEN { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
        if kho.owner != &TOKEN_ID || kd.len() != TK_LEN { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
        if sy[0..32] != mint_y { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
        if sy[32..64] != nguoi_ban { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
        if kd[0..32] != mint_x { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
    }
    let pda = Pubkey::create_program_address(&[b"authority", trang_thai.key.as_ref(), &[bump]], program_id).map_err(|_| e(loi::SAI_PDA_CHU_QUYEN))?;
    if authority.key != &pda { return Err(e(loi::SAI_PDA_CHU_QUYEN)); }
    let hat: &[&[u8]] = &[b"authority", trang_thai.key.as_ref(), &[bump]];
    cpi_transfer(token.key, buyer_y, seller_y, buyer, price_y, &[])?;
    cpi_transfer(token.key, kho, buyer_x, authority, amount_x, &[hat])?;
    cpi_close(token.key, kho, seller, authority, &[hat])?;
    dong(trang_thai, seller)
}

fn huy(program_id: &Pubkey, tk: &[AccountInfo]) -> Result<(), ProgramError> {
    if tk.len() < 6 { return Err(e(loi::THIEU_TAI_KHOAN)); }
    let (trang_thai, kho, authority, seller, seller_x, token) = (&tk[0], &tk[1], &tk[2], &tk[3], &tk[4], &tk[5]);
    if trang_thai.owner != program_id { return Err(e(loi::CHU_SO_HUU_TRANG_THAI)); }
    if trang_thai.data_len() != TRANG_THAI_LEN { return Err(e(loi::SAI_DO_DAI_TRANG_THAI)); }
    let (bump, amount_x, mint_x, nguoi_ban) = {
        let d = trang_thai.try_borrow_data()?;
        if d[0] != 1 { return Err(e(loi::CHUA_KHOI_TAO)); }
        (d[1], u64::from_le_bytes(d[106..114].try_into().unwrap()), <[u8;32]>::try_from(&d[34..66]).unwrap(), <[u8;32]>::try_from(&d[2..34]).unwrap())
    };
    if !seller.is_signer { return Err(e(loi::NGUOI_BAN_CHUA_KY)); }
    if seller.key.as_ref() != nguoi_ban { return Err(e(loi::SAI_NGUOI_BAN)); }
    if token.key != &TOKEN_ID { return Err(e(loi::SAI_CHUONG_TRINH_TOKEN)); }
    { let kd = kho.try_borrow_data()?;
      if kho.owner != &TOKEN_ID || kd.len() != TK_LEN { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); }
      if kd[0..32] != mint_x { return Err(e(loi::SAI_TAI_KHOAN_NHAN)); } }
    let pda = Pubkey::create_program_address(&[b"authority", trang_thai.key.as_ref(), &[bump]], program_id).map_err(|_| e(loi::SAI_PDA_CHU_QUYEN))?;
    if authority.key != &pda { return Err(e(loi::SAI_PDA_CHU_QUYEN)); }
    let hat: &[&[u8]] = &[b"authority", trang_thai.key.as_ref(), &[bump]];
    cpi_transfer(token.key, kho, seller_x, authority, amount_x, &[hat])?;
    cpi_close(token.key, kho, seller, authority, &[hat])?;
    dong(trang_thai, seller)
}

fn cpi_transfer<'a>(token: &Pubkey, nguon: &AccountInfo<'a>, dich: &AccountInfo<'a>, authority: &AccountInfo<'a>, so: u64, hat: &[&[&[u8]]]) -> Result<(), ProgramError> {
    let mut d = vec![3u8]; d.extend_from_slice(&so.to_le_bytes());
    let ix = Instruction {
        program_id: *token,
        accounts: vec![AccountMeta::new(*nguon.key, false), AccountMeta::new(*dich.key, false), AccountMeta::new_readonly(*authority.key, true)],
        data: d,
    };
    invoke_signed(&ix, &[nguon.clone(), dich.clone(), authority.clone()], hat)
}

fn cpi_close<'a>(token: &Pubkey, kho: &AccountInfo<'a>, toi: &AccountInfo<'a>, authority: &AccountInfo<'a>, hat: &[&[&[u8]]]) -> Result<(), ProgramError> {
    let ix = Instruction {
        program_id: *token,
        accounts: vec![AccountMeta::new(*kho.key, false), AccountMeta::new(*toi.key, false), AccountMeta::new_readonly(*authority.key, true)],
        data: vec![9u8],
    };
    invoke_signed(&ix, &[kho.clone(), toi.clone(), authority.clone()], hat)
}

fn dong(trang_thai: &AccountInfo, toi: &AccountInfo) -> Result<(), ProgramError> {
    let so = trang_thai.lamports();
    **toi.try_borrow_mut_lamports()? = toi.lamports().checked_add(so).ok_or(e(loi::TRAN_SO))?;
    **trang_thai.try_borrow_mut_lamports()? = 0;
    for b in trang_thai.try_borrow_mut_data()?.iter_mut() { *b = 0; }
    Ok(())
}
