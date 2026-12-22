"""Trích các mũi tên của sơ đồ khối TikZ trong từng chương thành cặp (A, B) để đối chiếu với mã.

    python3 code/phuluc/muiten.py                 # in bảng cho mọi chương
    python3 code/phuluc/muiten.py --json ra.json  # ghi JSON: {chương: {nodes, edges}}

Mỗi chương lấy hình có nhãn fig:chN-so-do-khoi (chương 1: fig:ch1-ban-do). Mũi tên là \\draw có
-> hoặc <-; điểm đầu và điểm cuối là nút đầu tiên và nút cuối cùng nêu trong lệnh vẽ. Cột kiểu
ghi dashed/dotted; cột nhãn ghi các node[...] {…} gắn trên mũi tên. Danh sách cặp đưa vào
công cụ kiểm hàng loạt (ví dụ check_call_edges của ScanPulse), sau đó đọc lại mã các cặp
không gọi trực tiếp hoặc không chắc chắn.
"""
import json
import os
import re
import sys

SACH = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NGOAC = r'\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}'


def trich(ch):
    s = open(os.path.join(SACH, f"chapters/ch{ch}/main.tex"), encoding="utf8").read()
    nhan = "fig:ch1-ban-do" if ch == 1 else f"fig:ch{ch}-so-do-khoi"
    if "\\label{" + nhan + "}" not in s:
        return None
    cuoi = s.index("\\label{" + nhan + "}")
    hinh = s[s.rindex("\\begin{tikzpicture}", 0, cuoi):cuoi]
    nut = {}
    for m in re.finditer(r'\\node\[[^\]]*\]\s*\(([\w-]+)\)\s*(?:at\s*\([^)]*\)\s*)?' + NGOAC, hinh):
        nut.setdefault(m.group(1), " ".join(m.group(2).split()))
    # Khai triển \\foreach \\a/\\b in {x/y, ...} \\draw... (\\a) -- (\\b); thành từng lệnh \\draw.
    def mo(m):
        bien = m.group(1).split("/")
        ra = []
        for bo in m.group(2).split(","):
            gt = [g.strip() for g in bo.strip().split("/")]
            lenh = m.group(3)
            for v, g in zip(bien, gt):
                lenh = lenh.replace(v, g)
            ra.append(lenh)
        return "\n".join(ra)
    hinh = re.sub(r'\\foreach\s+((?:\\\w+/?)+)\s+in\s+\{([^}]*)\}\s*(\\draw[^;]*;)', mo, hinh)
    canh, boqua = [], 0
    for m in re.finditer(r'\\draw\[([^\]]*)\]([^;]*);', hinh):
        tuychon, than = m.groups()
        if "->" not in tuychon and "<-" not in tuychon and not tuychon.startswith("l"):
            continue
        # Mỗi cặp ngoặc là một điểm: (ô), (ô.neo), ([xshift=..]ô.neo), (ô1.neo |- ô2.neo); bỏ ngoặc của node[..]{..}.
        diem = []
        for ng in re.findall(r'\(((?:\[[^\]]*\])?[^()]*)\)', re.sub(r'node\[[^\]]*\]\s*' + NGOAC, '', than)):
            ng = re.sub(r'^\[[^\]]*\]', '', ng)
            ds = [re.split(r'\.', x.strip())[0].strip() for x in re.split(r'\|-|-\|', ng)]
            ds = [x for x in ds if x in nut]
            if ds:
                diem.append(ds)
        ten = ([diem[0][0]] + [d[-1] for d in diem[1:]]) if diem else []
        if len(ten) < 2:
            boqua += 1  # đầu mút là tọa độ thuần: không xác định được ô, phải đọc tay
            continue
        a, b = ten[0], ten[-1]
        if "<-" in tuychon and "->" not in tuychon:
            a, b = b, a
        canh.append({"tu": nut[a], "den": nut[b],
                     "kieu": "dashed" if "dashed" in tuychon else "dotted" if "dotted" in tuychon else "",
                     "nhan": re.findall(r'node\[[^\]]*\]\s*\{([^}]*)\}', than)})
    return {"nodes": nut, "edges": canh, "boqua": boqua}


if __name__ == "__main__":
    ra = {ch: r for ch in range(1, 40) if os.path.exists(os.path.join(SACH, f"chapters/ch{ch}/main.tex"))
          for r in [trich(ch)] if r}
    if "--json" in sys.argv:
        json.dump(ra, open(sys.argv[sys.argv.index("--json") + 1], "w"), ensure_ascii=False, indent=1)
    for ch, r in ra.items():
        print(f"== Chương {ch}: {len(r['nodes'])} ô, {len(r['edges'])} mũi tên"
              + (f", {r['boqua']} mũi tên có đầu mút là tọa độ (đọc tay)" if r['boqua'] else ""))
        for i, e in enumerate(r["edges"], 1):
            print(f"  {ch}.{i}  {e['tu']}  ->  {e['den']}  {e['kieu']}  {'; '.join(e['nhan'])}")
