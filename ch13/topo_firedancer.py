"""Đọc src/app/firedancer/topology.c của Firedancer v26.11.3 và lập bảng tile, link.

Đây là kết quả ĐỌC TỪ MÃ (phân tích văn bản tệp C bằng biểu thức chính quy), không phải số đo: Firedancer không được
biên dịch hay chạy trên máy của sách. Mỗi dòng kết quả ghi số dòng của lời gọi trong topology.c.

Bốn loại lời gọi được nhận:
  fd_topob_tile( topo, "tên", ... )                         đăng ký tile
  fd_topob_link( topo, "link", "wksp", depth, mtu, burst )  tạo link
  fd_topob_tile_out( topo, "tile", i, "link", j )           tile ghi vào link
  fd_topob_tile_in ( topo, "tile", i, fseq, "link", j, RELIABLE|UNRELIABLE, POLLED|UNPOLLED )   tile đọc link
và hai hàm bọc của tile mạng: fd_topos_net_rx_link (tile net ghi), fd_topos_tile_in_net (tile net đọc).
Lời gọi nằm trong nhánh if (leader_enabled, rserve_enabled, gui, bundle, ...) vẫn được liệt kê; cột "dieu kien" ghi
biểu thức của các nhánh if bao quanh mà chương trình nhận ra được theo thụt dòng (chỉ là gợi ý, phải đọc lại mã).
"""
import os
import re
import sys

GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
TEP = "src/app/firedancer/topology.c"
DUONG = os.path.join(GOC, "code-solana", "firedancer", TEP)


def doc():
    return open(DUONG, encoding="utf8").read().split("\n")


def dieu_kien(dong, i):
    """Các điều kiện if bao quanh dòng i (chỉ số từ 0), suy theo thụt dòng."""
    kq = []
    thut = len(dong[i]) - len(dong[i].lstrip())
    m = re.match(r"\s*if\(\s*(.*?)\s*\)\s+(?:FOR|fd_topo)", dong[i])
    if m:
        kq.append(m.group(1))
    for j in range(i - 1, -1, -1):
        d = dong[j]
        if not d.strip():
            continue
        t = len(d) - len(d.lstrip())
        if t < thut:
            m = re.match(r"\s*(?:\}\s*else\s+)?if\(\s*(.*)\)\s*\{\s*$", d)
            if m:
                kq.append(m.group(1).strip())
            elif re.match(r"\s*\}?\s*else\s*\{", d):
                kq.append("else")
            thut = t
        if t == 0:
            break
    kq = [re.sub(r"FD_(UN)?LIKELY\(\s*(.*?)\s*\)$", r"\2", k).strip() for k in kq]
    return " && ".join(reversed(kq))


def phan_tich():
    dong = doc()
    tile, link, ghi, doc_ = [], [], [], []
    bat_dau = next(i for i, d in enumerate(dong) if d.startswith("fd_topo_initialize("))
    for i in range(bat_dau, len(dong)):
        d = dong[i]
        if d.startswith("}"):
            ket_thuc = i
            break
        dk = dieu_kien(dong, i)
        lap = re.search(r"FOR\(\s*([\w\-+ ]+?)\s*\)", d)
        lap = lap.group(1) if lap else "1"
        for m in re.finditer(r'fd_topob_tile\(\s*topo,\s*"(\w+)",\s*"(\w+)",\s*"(\w+)",\s*[^,]+,\s*([^,]+),\s*([^,]+),'
                             r'\s*([^)]+?)\s*\)', d):
            tile.append(dict(ten=m.group(1), dong=i + 1, so_ban=lap, id_ks=m.group(4).strip(), av_ks=m.group(5).strip(),
                             waker=m.group(6).strip(), dk=dk))
        for m in re.finditer(r'fd_topob_link\(\s*topo,\s*"(\w+)",\s*"(\w+)",\s*(.+)$', d):
            phan = m.group(3)
            link.append(dict(ten=m.group(1), wksp=m.group(2), dong=i + 1, so_ban=lap, dk=dk,
                             depth=phan.split(",")[0].strip()))
        for m in re.finditer(r'fd_topob_tile_out\(\s*topo,\s*"(\w+)",\s*([^,]+),\s*"(\w+)"', d):
            ghi.append(dict(tile=m.group(1), link=m.group(3), dong=i + 1, dk=dk))
        for m in re.finditer(r'fd_topob_tile_in\s*\(\s*topo,\s*"(\w+)",\s*([^,]+),\s*"(\w+)",\s*"(\w+)",\s*([^,]+),'
                             r'\s*(\w+),\s*(\w+)', d):
            doc_.append(dict(tile=m.group(1), link=m.group(4), dong=i + 1, dk=dk,
                             tin_cay=m.group(6).replace("FD_TOPOB_", ""), hoi=m.group(7).replace("FD_TOPOB_", "")))
        for m in re.finditer(r'fd_topos_tile_in_net\(\s*topo,\s*"(\w+)",\s*"(\w+)",\s*([^,]+),\s*(\w+),\s*(\w+)', d):
            doc_.append(dict(tile="net", link=m.group(2), dong=i + 1, dk=dk,
                             tin_cay=m.group(4).replace("FD_TOPOB_", ""), hoi=m.group(5).replace("FD_TOPOB_", "")))
        for m in re.finditer(r'fd_topos_net_rx_link\(\s*topo,\s*"(\w+)"', d):
            link.append(dict(ten=m.group(1), wksp="(net rx)", dong=i + 1, so_ban="net_tile_cnt", dk=dk, depth=""))
            ghi.append(dict(tile="net", link=m.group(1), dong=i + 1, dk=dk))
    return dong, bat_dau + 1, ket_thuc + 1, tile, link, ghi, doc_


def gop(ds, khoa):
    """Gộp các mục trùng (tile, link), giữ thứ tự xuất hiện và mọi số dòng."""
    kq, thu_tu = {}, []
    for x in ds:
        k = tuple(x[c] for c in khoa)
        if k not in kq:
            kq[k] = dict(x, dong=[x["dong"]])
            thu_tu.append(k)
        else:
            kq[k]["dong"].append(x["dong"])
    return [kq[k] for k in thu_tu]


def main():
    dong, d0, d1, tile, link, ghi, doc_ = phan_tich()
    print(f"# Topo cua Firedancer v26.11.3, doc tu {TEP} (ham fd_topo_initialize, dong {d0}-{d1};")
    print(f"# tep dai {len(dong) - 1} dong). DOC TU MA, khong phai so do; Firedancer khong duoc bien dich hay chay.")
    print("# Cot 'dieu kien' la cac nhanh if bao quanh, suy theo thut dong: chi de goi y, phai doc lai ma.")
    print()
    print(f"== {len(tile)} loi goi fd_topob_tile (ten | dong | so ban | id_keyswitch, av_keyswitch, waker | dieu kien)")
    for t in tile:
        print(f"{t['ten']:<8} | {t['dong']:>4} | {t['so_ban']:<16} | {t['id_ks']}, {t['av_ks']}, {t['waker']} | {t['dk']}")
    print("   (tile net va netlnk duoc tao trong fd_topos_net_tiles, goi o dong "
          f"{next(i + 1 for i, d in enumerate(dong) if 'fd_topos_net_tiles(' in d and i >= d0)})")
    print()
    ten_link = []
    for x in link:
        if x["ten"] not in ten_link:
            ten_link.append(x["ten"])
    nguoi_ghi, nguoi_doc = {}, {}
    for g in gop(ghi, ("tile", "link")):
        nguoi_ghi.setdefault(g["link"], []).append(g)
    for r in gop(doc_, ("tile", "link")):
        nguoi_doc.setdefault(r["link"], []).append(r)
    print(f"== {len(ten_link)} ten link (link | dong tao | so ban | depth | tile ghi:dong | tile doc:dong[tin cay] | dieu kien tao)")
    for ten in ten_link:
        x = [y for y in link if y["ten"] == ten]
        tao = ",".join(str(y["dong"]) for y in x)
        g = "; ".join(f"{y['tile']}:{'/'.join(map(str, y['dong']))}" for y in nguoi_ghi.get(ten, [])) or "(khong thay)"
        r = "; ".join(f"{y['tile']}:{'/'.join(map(str, y['dong']))}[{y['tin_cay'][0]}{'' if y['hoi'] == 'POLLED' else ',unpolled'}]"
                      for y in nguoi_doc.get(ten, [])) or "(khong thay)"
        print(f"{ten:<14} | {tao:<9} | {x[0]['so_ban']:<16} | {x[0]['depth']:<40} | {g} | {r} | {x[0]['dk']}")
    khac = sorted((set(nguoi_ghi) | set(nguoi_doc)) - set(ten_link))
    print()
    print("== link duoc noi nhung khong thay loi goi tao trong ham (tao o ham khac):", ", ".join(khac) or "khong co")
    for ten in khac:
        g = "; ".join(f"{y['tile']}:{'/'.join(map(str, y['dong']))}" for y in nguoi_ghi.get(ten, [])) or "(khong thay)"
        r = "; ".join(f"{y['tile']}:{'/'.join(map(str, y['dong']))}[{y['tin_cay'][0]}]" for y in nguoi_doc.get(ten, [])) or "(khong thay)"
        print(f"{ten:<14} | ghi {g} | doc {r}")
    print()
    print("== canh tile -> tile (gop theo cap; moi canh ghi ten link)")
    canh = {}
    for ten in ten_link + khac:
        for g in nguoi_ghi.get(ten, []):
            for r in nguoi_doc.get(ten, []):
                canh.setdefault((g["tile"], r["tile"]), []).append(ten + ("" if r["tin_cay"] == "RELIABLE" else "*"))
    for (a, b), ds in sorted(canh.items()):
        print(f"{a:<8} -> {b:<8} : {', '.join(ds)}")
    print("   (* = ben doc noi kieu UNRELIABLE: khong co kiem soat luong, ben doc cham se bi vuot)")
    so_tc = sum(1 for r in gop(doc_, ("tile", "link")) if r["tin_cay"] == "RELIABLE")
    so_ktc = sum(1 for r in gop(doc_, ("tile", "link")) if r["tin_cay"] == "UNRELIABLE")
    print()
    print(f"tong: {len(tile)} loi goi dang ky tile ({len({t['ten'] for t in tile})} ten tile khac nhau), "
          f"{len(ten_link)} ten link, {len(canh)} canh tile->tile; "
          f"{so_tc} cap (tile doc, link) RELIABLE, {so_ktc} cap UNRELIABLE")


if __name__ == "__main__":
    sys.exit(main())
