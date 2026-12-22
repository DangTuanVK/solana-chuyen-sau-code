//! Chương 12: lệnh trong (inner instructions) của lô giao dịch vừa thực thi.
//!
//! `thuc_thi_byte` bật `enable_cpi_recording` và gọi `ghi` ngay sau lời gọi SVM. SVM dựng danh
//! sách này từ vết lệnh của giao dịch (`inner_instructions_list_from_instruction_trace`,
//! svm/src/transaction_processor.rs); việc ghi không đổi kết quả thực thi hay số CU. Kết quả
//! được giữ theo luồng (thread_local) để `KetQua` và số dòng của `lib.rs` không đổi.
use {
    solana_svm::transaction_processing_result::{
        ProcessedTransaction, TransactionProcessingResult,
    },
    std::cell::RefCell,
};

/// Một lệnh trong: lệnh mức giao dịch đã sinh ra lệnh này, độ cao ngăn xếp lệnh (lệnh mức
/// giao dịch có độ cao 1, lệnh gọi chéo trực tiếp có độ cao 2), chỉ số chương trình và chỉ số
/// các tài khoản trong danh sách khóa của giao dịch, dữ liệu lệnh.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LenhTrong {
    pub lenh_ngoai: usize,
    pub do_cao: u8,
    pub chuong_trinh: u8,
    pub tai_khoan: Vec<u8>,
    pub du_lieu: Vec<u8>,
}

thread_local! {
    static LO_CUOI: RefCell<Vec<Vec<LenhTrong>>> = const { RefCell::new(Vec::new()) };
}

/// Lưu lệnh trong của từng giao dịch đã vào SVM (theo thứ tự trong lô; giao dịch bị loại
/// trước khi vào SVM không có mục). Giao dịch không được thực thi nhận danh sách rỗng.
pub fn ghi(ket_qua: &[TransactionProcessingResult]) {
    let lo = ket_qua
        .iter()
        .map(|kq| match kq {
            Ok(ProcessedTransaction::Executed(tt)) => tt
                .execution_details
                .inner_instructions
                .iter()
                .flatten()
                .enumerate()
                .flat_map(|(i, ds)| {
                    ds.iter().map(move |l| LenhTrong {
                        lenh_ngoai: i,
                        do_cao: l.stack_height,
                        chuong_trinh: l.instruction.program_id_index,
                        tai_khoan: l.instruction.accounts.clone(),
                        du_lieu: l.instruction.data.clone(),
                    })
                })
                .collect(),
            _ => Vec::new(),
        })
        .collect();
    LO_CUOI.with(|o| *o.borrow_mut() = lo);
}

/// Lệnh trong của lô giao dịch gần nhất do luồng hiện tại thực thi.
pub fn lo_cuoi() -> Vec<Vec<LenhTrong>> {
    LO_CUOI.with(|o| o.borrow().clone())
}
