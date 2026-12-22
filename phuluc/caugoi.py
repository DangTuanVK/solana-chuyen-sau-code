"""Trích các câu trong văn có động từ "gọi" và ít nhất hai tên hàm/kiểu trong \\texttt{} (tên có chữ hoa hoặc dấu gạch dưới), để rà
khẳng định "A gọi B" với mã nguồn (kể cả điều kiện gọi, thứ tự, trực tiếp hay qua hàm khác).

    python3 code/phuluc/caugoi.py [chapters/chN/main.tex ...]   # mặc định: mọi chương và phụ lục

Bỏ qua khối minted, tikzpicture và dòng chú thích; in "tệp:dòng" và câu đã bỏ \\allowbreak.
"""
import glob
import os
import re
import sys

SACH = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tep = sys.argv[1:] or sorted(glob.glob(os.path.join(SACH, "chapters/*/main.tex")))
dem = 0
for p in tep:
    giu, bo = [], False
    for i, l in enumerate(open(p, encoding="utf8"), 1):
        if re.search(r'\\begin\{(minted|tikzpicture)\}', l):
            bo = True
        if not bo and not l.lstrip().startswith("%"):
            giu.append(f"⟨{i}⟩" + l.rstrip("\n"))
        if re.search(r'\\end\{(minted|tikzpicture)\}', l):
            bo = False
    van = " ".join(giu)
    for cau in re.split(r'(?<=[.!?:;])\s+(?=[A-ZĐÂĂÊÔƠƯ\\])', van):
        sach = cau.replace("\\allowbreak ", "")
        if re.search(r'\bgọi\b', sach) and len(re.findall(r'\\texttt\{(?:[A-Za-z_:]|\\_)*(?:[A-Z]|\\_)(?:[A-Za-z_:]|\\_)*', sach)) >= 2:
            dong = (re.findall(r'⟨(\d+)⟩', cau) or ["?"])[0]
            dem += 1
            gon = re.sub(r'⟨\d+⟩', '', sach).strip()[:500]
            print("[%d] %s:%s\n    %s" % (dem, os.path.relpath(p, SACH), dong, gon))
print(f"# {dem} câu", file=sys.stderr)
