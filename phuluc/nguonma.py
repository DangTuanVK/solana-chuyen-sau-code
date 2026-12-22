"""Gắn nguồn cho các khối mã trích trong các chương: tìm mỗi khối minted (rust, c, python)
trong các kho mã ở đúng phiên bản của sách và chèn ngay sau khối một dòng

    \\nguonma{kho}{đường dẫn}{dòng bắt đầu}

Chạy từ thư mục gốc của sách:

    python3 code/phuluc/nguonma.py          # chèn hoặc cập nhật
    python3 code/phuluc/nguonma.py --kiem   # chỉ báo cáo, không sửa tệp

Chương trình xóa các dòng \\nguonma cũ trước khi chèn, nên chạy lại được sau khi đổi phiên
bản hoặc sửa nội dung chương. Khối không tìm được nguồn được liệt kê ở cuối. Bảng kho ở kho.py."""
import collections, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kho import KHAC, LANG_REPOS, REPOS, ROOTS, SO_CHUONG, THANG, cac_tep, ngon_ngu

CHECK = "--kiem" in sys.argv


def norm(line, lang):
    """Chuẩn hóa một dòng mã: bỏ chú thích cuối dòng và khoảng trắng thừa."""
    s = line.replace("\t", " ")
    cut = "#" if lang in THANG else "//"
    i = s.find(cut)
    if i >= 0 and (lang not in THANG or s[:i].count('"') % 2 == 0):
        s = s[:i]
    return re.sub(r"\s+", " ", s).strip()


def significant(s):
    if s.startswith(("use ", "#include", "import ", "from ", "#[", "#![")):
        return False  # dòng khuôn mẫu, tệp nào cũng có
    return len(s) >= 10 and "..." not in s and not re.fullmatch(r"[{}()\[\];, ]*", s)


index = collections.defaultdict(lambda: collections.defaultdict(list))  # kho -> dòng -> [(tệp, số dòng)]
for repo in REPOS:
    for path, rel in cac_tep(repo):
        lang = ngon_ngu(rel)
        try:
            lines = open(path, encoding="utf8").read().split("\n")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(lines, 1):
            s = norm(line, lang)
            if significant(s):
                index[repo][s].append((rel, n))


def locate(block, lang):
    sig = [s for s in (norm(l, lang) for l in block) if significant(s)]
    if len(sig) < 2:
        return None, sig
    best = None
    for repo in LANG_REPOS[lang]:
        idx = index[repo]
        per_file = collections.Counter()
        for s in sorted(set(sig)):  # thứ tự cố định, để các lần chạy cho cùng kết quả
            for f in sorted({f for f, _ in idx.get(s, [])}, key=lambda f: f):
                per_file[f] += 1
        for f, cnt in per_file.most_common(3):
            # vị trí bắt đầu: lần xuất hiện của dòng khớp đầu tiên có nhiều dòng sau đó nằm gần nhất
            first = next(s for s in sig if any(g == f for g, _ in idx.get(s, [])))
            cand = [n for g, n in idx[first] if g == f]
            others = [[n for g, n in idx.get(s, []) if g == f] for s in set(sig)]
            gan = len(block) + 10  # trong các vị trí cùng điểm, ưu tiên nơi các dòng nằm sát nhau
            score, _, start = max((sum(any(p <= n <= p + 400 for n in o) for o in others),
                                   sum(any(p <= n <= p + gan for n in o) for o in others), -p) for p in cand)
            key = (score, repo == LANG_REPOS[lang][0])
            if best is None or key > best[0]:
                best = (key, repo, f, -start, score)
    if best is None:
        return None, sig
    _, repo, f, start, score = best
    if score < max(2, (len(set(sig)) + 1) // 2):
        return None, sig
    return (repo, f, start, score, len(set(sig))), sig


# Khối bị rút gọn, ngắt dòng lại, hoặc có dòng đầu quá ngắn để dò tự động:
# (chương, đoạn văn bản có trong khối) -> [(kho, tệp, dấu hiệu, độ dời so với dòng chứa dấu hiệu)].
TAY = {
    (6, "pub fn emit_profile_instruction_count"):
        [("sbpf", "src/jit.rs", "pub fn emit_profile_instruction_count", 0)],
    (6, "pub fn emit_sanitized_load_immediate"):
        [("sbpf", "src/jit.rs", "pub fn emit_sanitized_load_immediate", 0)],
}
da_dung = set()


def manual(ch, block):
    text = "\n".join(block)
    for (c, mark), srcs in TAY.items():
        if c != ch or mark not in text:
            continue
        da_dung.add((c, mark))
        res = []
        for repo, f, m, d in srcs:
            for n, line in enumerate(open(f"{ROOTS[repo]}/{f}", encoding="utf8"), 1):
                if m in line:
                    res.append((repo, f, n + d))
                    break
            else:
                print(f"không tìm được dấu hiệu: ch{ch} {f} {m}", file=sys.stderr)
        return res
    return None


def lui(block, lang, repo, f, start):
    """Lùi dòng bắt đầu qua các dòng đầu khối quá ngắn để dò (vd. kiểu trả về của hàm C đứng riêng
    một dòng), miễn là chúng trùng với các dòng ngay trước trong tệp nguồn."""
    truoc = []
    for l in block:
        s = norm(l, lang)
        if significant(s):
            break
        if s:
            truoc.append(s)
    nguon = open(f"{ROOTS[repo]}/{f}", encoding="utf8").read().split("\n")
    k = start - 2  # chỉ số (từ 0) của dòng ngay trước dòng bắt đầu
    for s in reversed(truoc):
        while k >= 0 and not norm(nguon[k], lang):
            k -= 1
        if k < 0 or norm(nguon[k], lang) != s:
            break
        start, k = k + 1, k - 1
    return start


begin = re.compile(r"\\begin\{minted\}(?:\[[^\]]*\])?\{(\w+)\}")
tag = re.compile(r"^\\nguonma(?:tiep)?\{[^}]*\}\{[^}]*\}\{\d+\}\n", re.M)
total = found = 0
missing = []
for ch in range(1, SO_CHUONG + 1):
    path = f"chapters/ch{ch}/main.tex"
    text = tag.sub("", open(path, encoding="utf8").read())
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        m = begin.search(lines[i])
        out.append(lines[i])
        if not m or m.group(1) not in LANG_REPOS:
            i += 1
            continue
        j = i + 1
        while "\\end{minted}" not in lines[j]:
            out.append(lines[j])
            j += 1
        out.append(lines[j])
        total += 1
        tay = manual(ch, lines[i + 1:j])
        if tay:
            found += 1
            for thu_tu, (repo, f, start) in enumerate(tay):
                lenh = "nguonmatiep" if thu_tu else "nguonma"
                out.append(f"\\{lenh}{{{repo}}}{{{f}}}{{{start}}}")
                if CHECK:
                    print(f"ch{ch}:{i + 1:5d} {repo:4} {f}:{start}  (ánh xạ tay)")
            i = j + 1
            continue
        loc, sig = locate(lines[i + 1:j], m.group(1))
        if loc:
            found += 1
            repo, f, start, score, n = loc
            start = lui(lines[i + 1:j], m.group(1), repo, f, start)
            out.append(f"\\nguonma{{{repo}}}{{{f}}}{{{start}}}")
            if CHECK:
                print(f"ch{ch}:{i + 1:5d} {repo:4} {f}:{start}  ({score}/{n} dòng khớp)")
        else:
            missing.append((ch, i + 1, m.group(1), sig[0] if sig else "(khối quá ngắn)"))
        i = j + 1
    if not CHECK:
        open(path, "w", encoding="utf8").write("\n".join(out))
# Giả mã: \nguonalg{kho}{tệp}{dấu hiệu}{dòng}. Tìm lại dòng đầu tiên chứa dấu hiệu và cập nhật số dòng.
for k in TAY:
    if k not in da_dung:
        print(f"ánh xạ tay không dùng tới: {k}", file=sys.stderr)
alg = re.compile(r"\\(nguonalg|nguondn)\{(\w+)\}\{([^}]*)\}\{([^}]*)\}\{(\d+)\}")
nalg = 0
for ch in range(1, SO_CHUONG + 1):
    path = f"chapters/ch{ch}/main.tex"
    text = open(path, encoding="utf8").read()

    def fix(m):
        global nalg
        cmd, repo, f, mark, old = m.groups()
        key = mark.replace("\\_", "_")
        for n, line in enumerate(open(f"{ROOTS[repo]}/{f}", encoding="utf8"), 1):
            if key in line:
                nalg += 1
                if str(n) != old:
                    print(f"ch{ch}: {f} {mark}: dòng {old} -> {n}", file=sys.stderr)
                return "\\" + cmd + "{" + repo + "}{" + f + "}{" + mark + "}{" + str(n) + "}"
        print(f"không tìm được dấu hiệu: ch{ch} {f} {mark}", file=sys.stderr)
        return m.group(0)

    new = alg.sub(fix, text)
    if new != text and not CHECK:
        open(path, "w", encoding="utf8").write(new)
print(f"{nalg} giả mã có dòng nguồn", file=sys.stderr)
print(f"{found}/{total} khối có nguồn", file=sys.stderr)
for ch, n, lang, first in missing:
    print(f"không tìm được: ch{ch}:{n} ({lang}) {first[:70]}", file=sys.stderr)
