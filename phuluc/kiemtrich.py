"""Kiểm tra các khối mã trích từ kho ngoài có đúng nguyên văn hay không.

Với mỗi khối minted có dòng \\nguonma trỏ tới kho ngoài, mọi dòng mã (bỏ chú thích và khoảng
trắng) phải xuất hiện liên tiếp trong tệp nguồn, theo đúng thứ tự. Được phép: ngắt dòng khác,
thụt lề khác, chú thích của sách, và dòng `// ...` hoặc `# ...` đánh dấu đoạn lược.

Chạy từ thư mục gốc của sách:

    python3 code/phuluc/kiemtrich.py         # chỉ báo cáo
    python3 code/phuluc/kiemtrich.py --sua   # chèn dòng `// ...` ở chỗ lược chưa đánh dấu

Mỗi hàm hoặc khai báo ở cột đầu, đứng sau một dòng trống, được tìm lại từ đầu tệp."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kho import ROOTS, TEP_TRICH, THANG

KY_TU = re.compile(r"'(\\.[^']*|[^'\\])'")  # hằng ký tự của Rust và C; 'a (lifetime) không khớp


def strip(line, lang):
    """Bỏ chú thích và khoảng trắng của một dòng."""
    out, quote, i = "", "", 0
    while i < len(line):
        c = line[i]
        if quote:
            out += c
            if c == "\\" and i + 1 < len(line):
                out += line[i + 1]
                i += 1
            elif c == quote:
                quote = ""
        elif c == "'" and lang != "python":
            m = KY_TU.match(line, i)  # 'x' là hằng ký tự; 'a của Rust là lifetime, chép như chữ thường
            if m:
                out += m.group()
                i = m.end() - 1
            else:
                out += c
        elif c == '"' or (c == "'" and lang == "python"):
            quote = c
            out += c
        elif (lang in THANG and c == "#") or (lang not in THANG and line.startswith("//", i)):
            break
        elif not c.isspace():
            out += c
        i += 1
    return out


def source(path, lang):
    """Mã của cả tệp, đã bỏ chú thích, kèm vị trí bắt đầu của từng dòng."""
    text, starts = "", []
    block = False
    for line in open(path, encoding="utf8"):
        starts.append(len(text))
        if lang in THANG:
            s = line.strip()
            if '"""' in s:  # chuỗi tài liệu mở hoặc đóng ở dòng này (đóng có thể nằm cuối dòng)
                block = not block if s.count('"""') % 2 == 1 else block
                continue
            if block:
                continue
        text += strip(line.rstrip("\n"), lang)
    return text, starts


SUA = "--sua" in sys.argv


def check(block, lang, refs):
    """Trả về (danh sách lỗi, khối đã chèn dấu lược)."""
    srcs = [source(f"{ROOTS[r]}/{f}", lang) for r, f, n in refs]
    err, out = [], []
    which = 0
    at = srcs[0][1][int(refs[0][2]) - 1]
    marked, first, fresh = False, True, False
    mark = "# ..." if lang in THANG else "// ..."
    doc = False
    for line in block:
        if lang in THANG and '"""' in line:  # chuỗi tài liệu: bỏ qua như phía nguồn
            doc = not doc if line.count('"""') % 2 == 1 else doc
            out.append(line)
            continue
        if doc:
            out.append(line)
            continue
        if not line.strip():
            out.append(line)
            fresh = True
            continue
        code = strip(line, lang)
        if not code:
            m = re.match(r"\s*(?://|#) ([\w/.-]+\.(rs|c|h|py))", line)  # chú thích nêu tên tệp: chuyển sang nguồn đó
            for w, (r, f, n) in enumerate(refs if m else []):
                if f.endswith(m.group(1)):
                    which, at, marked, fresh, first = w, srcs[w][1][int(n) - 1], True, False, True
            if "..." in line:
                marked = True
            out.append(line)
            continue
        text = srcs[which][0]
        signature = re.match(r"(pub(\([^)]*\))? )?(unsafe )?(fn|def) .*[^{:]$", line.split("//")[0].rstrip()) is not None  # chỉ nêu chữ ký hàm
        if (fresh or signature) and not line[0].isspace() and len(code) > 4:  # khai báo mới ở cột đầu
            for w, (t, st) in enumerate(srcs):
                q = t.find(code, at if w == which else st[int(refs[w][2]) - 1])
                if w == which and text.startswith(code, at):
                    break
                if q < 0 and w == which:
                    q = t.find(code)
                if q >= 0:
                    which, at, marked, text = w, q, True, t
                    break
        fresh = False
        if text.startswith(code, at):
            at += len(code)
        else:
            q = text.find(code, at)
            if q < 0:
                err.append("KHÁC NGUỒN  " + line.strip())
            else:
                if first and q - at > 400:
                    err.append(f"dòng ghi {refs[0][2]} cách xa đầu khối")
                elif not first and not marked:
                    err.append("lược chưa đánh dấu trước  " + line.strip())
                    out.append(re.match(r"\s*", line).group() + mark)
                at = q + len(code)
        out.append(line)
        marked = bool(re.search(r"(//|#).*\.\.\.", line))
        first = False
    return err, out


bad = total = 0
for path in TEP_TRICH:
    ch = path.split("/")[1]
    L = open(path, encoding="utf8").read().split("\n")
    i = 0
    while i < len(L):
        m = re.search(r"begin\{minted\}(\[.*\])?\{(rust|c|python)\}", L[i])
        i += 1
        if not m:
            continue
        lang, j = m.group(2), i
        while "end{minted}" not in L[j]:
            j += 1
        refs, k = [], j + 1
        while L[k].startswith("\\nguonma"):
            refs.append(re.findall(r"\{([^}]*)\}", L[k]))
            k += 1
        refs = [x for x in refs if x[0] in ROOTS]
        if not refs:
            continue
        total += 1
        err, out = check(L[i:j], lang, refs)
        if err:
            bad += 1
            print(f"{ch}:{i} {refs[0][1]}:{refs[0][2]}")
            for e in err:
                print("    ", e)
        if SUA:
            L[i:j] = out
            j = i + len(out)
        i = j
    if SUA:
        open(path, "w", encoding="utf8").write("\n".join(L))
print(f"{total - bad}/{total} khối trích đúng nguyên văn")
sys.exit(bad > 0)
