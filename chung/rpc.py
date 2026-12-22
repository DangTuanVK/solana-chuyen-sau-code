"""Gọi JSON-RPC của Solana bằng thư viện chuẩn. Mặc định dùng điểm RPC công khai của mạng chính;
đổi bằng biến môi trường SOLANA_RPC. Mọi số liệu lấy qua đây phải in kèm slot và ngày lấy."""
import datetime
import json
import os
import time
import urllib.request

URL = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")


def rpc(phuong_thuc, tham_so=None, thu_lai=4):
    than = json.dumps({"jsonrpc": "2.0", "id": 1, "method": phuong_thuc, "params": tham_so or []}).encode()
    for lan in range(thu_lai):
        try:
            yc = urllib.request.Request(URL, than, {"content-type": "application/json"})
            tra = json.load(urllib.request.urlopen(yc, timeout=60))
            if "error" in tra:
                raise RuntimeError(tra["error"])
            return tra["result"]
        except Exception:
            if lan == thu_lai - 1:
                raise
            time.sleep(2 * (lan + 1))  # điểm RPC công khai giới hạn tần suất


def dau_trang():
    """Dòng ghi nguồn số liệu: điểm RPC, slot hiện tại, epoch và ngày lấy (UTC)."""
    ei = rpc("getEpochInfo")
    ngay = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    return f"# nguon: {URL}; slot {ei['absoluteSlot']}; epoch {ei['epoch']}; lay luc {ngay}", ei


def cham(n):
    """Viết số nguyên với dấu chấm ngăn hàng nghìn, như trong sách."""
    return f"{n:,}".replace(",", ".")
