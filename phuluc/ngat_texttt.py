"""Chèn điểm ngắt dòng (\\allowbreak) vào nội dung \\texttt{...} dài trong các chương.

Tên hàm, đường dẫn và tham số dòng lệnh trong \\texttt không có dấu cách nên LaTeX không ngắt
được, gây Overfull hbox. Chương trình chèn \\allowbreak sau `/`, `\\_`, `::`, `.`, `=`, `:` và
`,`, và giữa hai từ của một tên CamelCase dài từ 18 ký tự trở lên. Không đụng tới khối minted,
tham số đường dẫn của \\malk/\\nguonma/\\nguondn/\\nguonalg, \\label, \\ref và \\cite.
Chạy lại nhiều lần không chèn thêm.

    python3 code/phuluc/ngat_texttt.py chapters/ch1/main.tex [...]
"""
import re
import sys

AB = r"\allowbreak "


def ngat(noi_dung):
    if "\\allowbreak" in noi_dung or "$" in noi_dung or len(noi_dung) < 12:
        return noi_dung
    s = noi_dung
    for tach in ("\\_", "::", "/", "=", ","):
        s = s.replace(tach, tach + "\x00")
    s = re.sub(r"(?<=[a-z0-9])\.(?=[A-Za-z])", ".\x00", s)
    s = re.sub(r"(?<=[A-Za-z0-9]):(?=[0-9A-Za-z])", ":\x00", s)
    s = re.sub(r"(?<=[a-z0-9])-(?=[a-z0-9])", "-\x00", s)  # mã lỗi như bad-txns-in-belowout

    def camel(m):
        tu = m.group(0)
        if len(tu) < 18:
            return tu
        return re.sub(r"(?<=[a-z])(?=[A-Z])", "\x00", tu)

    s = re.sub(r"[A-Za-z][A-Za-z0-9]*", camel, s)
    s = s.rstrip("\x00")
    s = s.replace("\x00 ", " ")  # trước dấu cách đã ngắt được; \allowbreak sẽ nuốt mất dấu cách
    return s.replace("\x00", AB).replace(AB + "}", "}")


def xu_ly(van_ban):
    ra, i = [], 0
    trong_minted = False
    trong_toan = False
    MOI_TRUONG_TOAN = r"\\(begin|end)\{(equation|align|gather|multline|displaymath)\*?\}"
    for dong in van_ban.split("\n"):
        if re.search(r"\\begin\{minted\}", dong):
            trong_minted = True
        m_toan = re.search(MOI_TRUONG_TOAN, dong)
        if m_toan and m_toan.group(1) == "begin":
            trong_toan = True
        if trong_toan or trong_minted or dong.lstrip().startswith(("\\nguonma", "\\nguondn", "\\nguonalg")):
            if m_toan and m_toan.group(1) == "end":
                trong_toan = False
            ra.append(dong)
            if "\\end{minted}" in dong:
                trong_minted = False
            continue
        ra.append(_xu_ly_dong(dong))
    return "\n".join(ra)


def _xu_ly_dong(dong):
    out, i = [], 0
    while True:
        j = dong.find("\\texttt{", i)
        if j < 0:
            out.append(dong[i:])
            break
        k = j + len("\\texttt{")
        # bỏ qua \texttt nằm trong công thức $...$ (số dấu $ chưa thoát đứng trước là lẻ)
        trong_dollar = len(re.findall(r"(?<!\\)\$", dong[:j])) % 2 == 1
        sau, d = k, 1
        while sau < len(dong) and d:
            if dong[sau] == "{" and dong[sau - 1] != "\\":
                d += 1
            elif dong[sau] == "}" and dong[sau - 1] != "\\":
                d -= 1
            sau += 1
        if d:  # \texttt kéo sang dòng sau: giữ nguyên
            out.append(dong[i:])
            break
        out.append(dong[i:k])
        out.append(dong[k:sau - 1] if trong_dollar else ngat(dong[k:sau - 1]))
        out.append("}")
        i = sau
    return "".join(out)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        cu = open(p, encoding="utf8").read()
        moi = xu_ly(cu)
        if moi != cu:
            open(p, "w", encoding="utf8").write(moi)
            print(f"{p}: đã chèn điểm ngắt")
