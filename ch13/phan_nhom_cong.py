"""Phân nhóm các cổng chưa bật trên mạng chính và ghi ket-qua/cong_chua_bat.tsv (nguồn của bảng cổng chưa bật).

Đầu vào: ket-qua/cong-tinh-nang.json (SỐ ĐO qua RPC do cong_tinh_nang.py lưu, kèm slot và giờ UTC) và
feature_map.json của Firedancer. Việc XẾP NHÓM và cột "chuong" là phân loại của sách (viết tay trong bảng NHOM dưới
đây, theo mô tả của cổng trong FEATURE_NAMES và chỗ mã dùng cổng); chương trình dừng nếu một cổng chưa bật không có
trong bảng, để một cổng mới không lọt qua. Số SIMD lấy từ chuỗi mô tả trong FEATURE_NAMES ("SIMD-xxxx: ...");
cổng không ghi số trong mô tả thì lấy từ bảng SIMD_TAY (đã mở tệp SIMD kiểm), còn lại ghi "-".

Cột "hang_so" chỉ điền cho cổng có hiệu ứng số đã đọc lại trong hang_so.py.
"""
import json
import os
import re
import sys

import hang_so as H
from cong_tinh_nang import TEP_JSON

DAY = os.path.dirname(os.path.abspath(__file__))
TEP_TSV = os.path.join(DAY, "ket-qua", "cong_chua_bat.tsv")

# nhóm -> [(tên cổng, chương của sách đã giảng phần đang chạy, mô tả tiếng Việt ngắn)]
NHOM = {
    "thuc thi va syscall": [
        ("blake3_syscall_enabled", 6, "syscall bam BLAKE3"),
        ("libsecp256k1_fail_on_bad_count", 2, "precompile secp256k1 bao loi khi so chu ky sai"),
        ("enable_big_mod_exp_syscall", 6, "syscall luy thua mo-dun so lon"),
        ("remaining_compute_units_syscall_enabled", 6, "syscall doc so CU con lai"),
        ("disable_sbpf_v0_execution", 6, "tat thuc thi chuong trinh SBPF v0"),
        ("reenable_sbpf_v0_execution", 6, "bat lai thuc thi SBPF v0"),
        ("raise_cpi_nesting_limit_to_8", 5, "do sau goi cheo 4 -> 8"),
        ("early_instruction_trace_overflow_detection", 5, "phat hien som tran vet lenh"),
        ("pass_input_metadata_in_vm_r3_r5", 6, "truyen sieu du lieu dau vao qua thanh ghi r3-r5"),
        ("secp256r1_syscall_enabled", 6, "syscall secp256r1"),
        ("single_program_runtime_environment", 6, "mot moi truong runtime duy nhat cho moi chuong trinh"),
        ("invoke_signed_v2", 5, "syscall goi cheo invoke_signed ban 2"),
    ],
    "loader": [
        ("enable_loader_v4", 6, "Loader v4"),
        ("enable_extend_program_checked", 6, "lenh ExtendProgramChecked cua Loader v3"),
        ("unbound_loader_v3_instruction_data", 6, "bo gioi han du lieu lenh cua Loader v3"),
        ("loader_v3_allow_prefunded_programdata", 6, "cho phep tai khoan ProgramData duoc nap tien truoc"),
        ("core_bpf_hash_validation", 6, "kiem ma bam khi chuyen chuong trinh sang Core BPF"),
        ("loader_v3_remove_extend_program", 6, "bo lenh ExtendProgram"),
    ],
    "phi, tien ky gui va gioi han giao dich": [
        ("include_loaded_accounts_data_size_in_fee_calculation", 3, "tinh kich thuoc du lieu nap vao phi co ban"),
        ("set_lamports_per_byte_to_1322", 3, "tien ky gui 1.322 lamport/byte"),
        ("set_lamports_per_byte_to_696", 3, "tien ky gui 696 lamport/byte"),
        ("set_lamports_per_byte_to_6960", 3, "dat lai tien ky gui 6.960 lamport/byte"),
        ("relax_fee_payer_constraint", 3, "noi rang buoc nguoi tra phi hop le cua khoi"),
        ("increase_tx_v1_account_lock_limit", 3, "khoa tai khoan cua giao dich V1: 64 -> 96"),
    ],
    "shred va dong thuan": [
        ("chained_merkle_conflict_duplicate_proofs", 7, "bang chung khoi trung khi goc Merkle chuoi xung dot"),
        ("verify_retransmitter_signature", 7, "kiem chu ky cua nut chuyen tiep Turbine"),
        ("vote_only_retransmitter_signed_fec_sets", 7, "chi bo phieu cho nhom FEC co chu ky nut chuyen tiep"),
        ("deprecate_legacy_vote_ixs", 8, "bo cac lenh phieu cu"),
        ("stricter_shred_validation", 7, "kiem shred chat hon"),
        ("vote_account_initialize_v2", 10, "lenh khoi tao tai khoan phieu ban 2"),
        ("alpenglow_fast_leader_handover", 4, "chuyen giao lanh dao nhanh (UpdateParent)"),
    ],
    "kinh te": [
        ("full_inflation::devnet_and_testnet", 10, "lam phat day du cho devnet va testnet (khong danh cho mang chinh)"),
        ("stake_raise_minimum_delegation_to_1_sol", 10, "muc uy quyen toi thieu 1 SOL"),
        ("block_revenue_sharing", 10, "chia doanh thu khoi cho nguoi uy quyen"),
        ("double_disinflation_rate", 10, "toc do giam lam phat 15% -> 30% moi nam"),
        ("remove_runtime_float_ops", 10, "bo so dau phay dong khoi phep tinh lam phat"),
    ],
    "token va ZK": [
        ("zk_token_sdk_enabled", 12, "chuong trinh ZK Token Proof ban cu va syscall"),
        ("enable_zk_transfer_with_fee", 12, "chuyen co phi cua ZK Token Proof ban cu"),
        ("enable_zk_proof_from_account", 12, "ZK Token Proof doc bang chung tu tai khoan"),
        ("replace_ata_with_p_ata", 12, "thay chuong trinh ATA bang p-ATA"),
    ],
}
# Cổng mà mô tả trong FEATURE_NAMES không ghi đúng số SIMD đặc tả nội dung.
SIMD_TAY = {"alpenglow_fast_leader_handover": "0337 (mo ta trong ma ghi 0326)"}
HANG_SO = {
    "raise_cpi_nesting_limit_to_8": f"MAX_INSTRUCTION_STACK_DEPTH {H.DO_SAU_NGAN_XEP} -> {H.DO_SAU_NGAN_XEP_0268}",
    "set_lamports_per_byte_to_1322": f"lamport/byte {H.GIA_2575} -> {H.GIA_1322}",
    "set_lamports_per_byte_to_696": f"lamport/byte -> {H.GIA_696}",
    "set_lamports_per_byte_to_6960": f"lamport/byte -> {H.GIA_6960}",
    "increase_tx_v1_account_lock_limit": f"khoa tai khoan V1 {H.KHOA_MAC_DINH} -> {H.KHOA_V1_0596}",
    "double_disinflation_rate": f"taper 0.15 -> {H.TAPER_0550}",
    "alpenglow_fast_leader_handover": f"dau UpdateParent {H.SIMD_TRONG_KHOI} byte trong khoi",
}


def bang():
    kq = json.load(open(TEP_JSON, encoding="utf8"))
    chua = {c["ten"]: c for c in kq["cong"] if c["trang_thai"] != "da-bat"}
    da_xep = {ten for ds in NHOM.values() for ten, _, _ in ds}
    thieu, thua = sorted(set(chua) - da_xep), sorted(da_xep - set(chua))
    if thieu:
        raise SystemExit(f"cong chua bat nhung chua duoc xep nhom: {thieu} (sua bang NHOM)")
    fd = {x["pubkey"]: x for x in H.BAN_DO_CONG_FD}
    hang = []
    for nhom, ds in NHOM.items():
        for ten, chuong, viet in ds:
            if ten in thua:
                continue        # cổng đã bật kể từ lần xếp nhóm: bỏ khỏi bảng, báo ở dưới
            c = chua[ten]
            m = re.match(r"SIMD-(\d{4}(?:-\d)?)", c["mo_ta"])
            simd = SIMD_TAY.get(ten, m.group(1) if m else "-")
            x = fd.get(c["dia_chi"])
            fd_tt = "khong co muc" if x is None else f"implemented {x['implemented']}"
            hang.append((nhom, ten, c["trang_thai"], simd, chuong, c["dia_chi"], c["dong"], fd_tt,
                         HANG_SO.get(ten, "-"), viet, c["mo_ta"]))
    return kq, hang, thua


def main():
    kq, hang, thua = bang()
    cot = ["nhom", "ten", "trang_thai", "simd", "chuong", "dia_chi", "agave_dong", "firedancer", "hang_so", "mo_ta_viet",
           "mo_ta_FEATURE_NAMES"]
    with open(TEP_TSV, "w", encoding="utf8") as f:
        f.write(f"# Cong chua bat tren mang chinh, xep nhom. Trang thai la SO DO qua RPC: {kq['nguon']}; slot {kq['slot']}; "
                f"epoch {kq['epoch']}; lay luc {kq['gio_utc']}.\n")
        f.write("# Cot nhom, chuong, mo_ta_viet la PHAN LOAI CUA SACH (code/ch13/phan_nhom_cong.py); cot agave_dong la dong "
                "declare_id! trong agave:feature-set/src/lib.rs; cot firedancer doc tu feature_map.json.\n")
        f.write("\t".join(cot) + "\n")
        for h in hang:
            f.write("\t".join(str(x) for x in h) + "\n")
    print("# Phan nhom cong chua bat. Trang thai la SO DO qua RPC; nhom la phan loai cua sach (tinh tay tren tep ket qua).")
    print(f"# nguon trang thai: {kq['nguon']}; slot {kq['slot']}; epoch {kq['epoch']}; lay luc {kq['gio_utc']}")
    print(f"da ghi ket-qua/cong_chua_bat.tsv: {len(hang)} cong")
    if thua:
        print(f"cong co trong bang NHOM nhung KHONG CON o trang thai chua bat (da bat?): {thua}")
    print()
    print("nhom | so cong | chua-dang-ky | khong-co-tai-khoan | cho-bat | Firedancer implemented 1 / 0 / khong co muc")
    for nhom in NHOM:
        ds = [h for h in hang if h[0] == nhom]
        dem = lambda i, v: sum(1 for h in ds if h[i] == v)  # noqa: E731
        print(f"{nhom} | {len(ds)} | {dem(2, 'chua-dang-ky')} | {dem(2, 'khong-co-tai-khoan')} | {dem(2, 'cho-bat')} | "
              f"{dem(7, 'implemented 1')} / {dem(7, 'implemented 0')} / {dem(7, 'khong co muc')}")
    print(f"tong | {len(hang)} | {sum(1 for h in hang if h[2] == 'chua-dang-ky')} | "
          f"{sum(1 for h in hang if h[2] == 'khong-co-tai-khoan')} | {sum(1 for h in hang if h[2] == 'cho-bat')} |")
    print()
    print("so cong co so SIMD trong mo ta:", sum(1 for h in hang if h[3] != "-"), "/", len(hang))
    print("so cong theo chuong:", {c: sum(1 for h in hang if h[4] == c) for c in sorted({h[4] for h in hang})})
    print()
    print("nhom | ten | trang thai | SIMD | chuong | Firedancer | hang so")
    for h in hang:
        print(f"{h[0]} | {h[1]} | {h[2]} | {h[3]} | {h[4]} | {h[7]} | {h[8]}")


if __name__ == "__main__":
    sys.exit(main())
