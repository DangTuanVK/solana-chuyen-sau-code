"""Dựng và ký một giao dịch chuyển 0,01 SOL bằng solders, in kích thước và các thành phần.

Khóa lấy từ hạt giống cố định (giống ví dụ Rust của svm-thu) nên kết quả lặp lại được.
Không gửi giao dịch đi đâu. Chạy: python3 chuyen_sol.py > ket-qua/chuyen_sol_byte.txt"""
from solders.hash import Hash
from solders.keypair import Keypair
from solders.message import Message
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction

a = Keypair.from_seed(bytes([1] * 32))
b = Keypair.from_seed(bytes([2] * 32))
blockhash = Hash.from_bytes(bytes([7] * 32))  # giá trị đặt tay; trên mạng thật là băm của một khối gần đây
lenh = transfer(TransferParams(from_pubkey=a.pubkey(), to_pubkey=b.pubkey(), lamports=10_000_000))
gd = Transaction([a], Message([lenh], a.pubkey()), blockhash)
byte = bytes(gd)
tb = gd.message
print("nguoi gui A:", a.pubkey())
print("nguoi nhan B:", b.pubkey())
print("so chu ky:", len(gd.signatures), "- chu ky dau (ma giao dich):", gd.signatures[0])
print("tieu de thong diep (so chu ky bat buoc, chi doc co ky, chi doc khong ky):",
      tb.header.num_required_signatures, tb.header.num_readonly_signed_accounts, tb.header.num_readonly_unsigned_accounts)
print("tai khoan:", [str(k) for k in tb.account_keys])
print("so lenh:", len(tb.instructions), "- du lieu lenh:", bytes(tb.instructions[0].data).hex())
print("kich thuoc giao dich:", len(byte), "byte (gioi han mot goi tin: 1232 byte)")
print("kiem chu ky:", gd.verify() is None)
