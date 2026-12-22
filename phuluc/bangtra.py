"""Sinh bảng tra của phụ lục "Bảng tra từ tệp mã về mục của sách".

Chạy từ thư mục gốc của sách, sau nguonma.py và trước khi biên dịch:

    python3 code/phuluc/bangtra.py > chapters/phuluc-e/bang.tex

Script quét mọi dòng \\nguonma, \\nguonmatiep (khối mã trích), \\nguonalg (giả mã) và \\nguondn
(bảng hoặc hình mô tả một cấu trúc) trong các chương và phụ lục, gom theo kho -> tệp -> mục
của sách. Mỗi dòng của bảng ghi một tệp, các số dòng được trích hoặc được dẫn, mục và trang
bắt đầu của mục. Số dòng in nghiêng là dòng của giả mã hoặc của định nghĩa cấu trúc; số dòng
in đứng là dòng đầu của một khối mã trích. Tệp không còn tồn tại ở phiên bản của sách làm
script dừng với mã lỗi 1.
"""
import collections
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kho import ROOTS  # noqa: E402

TEN_KHO = {
    "agave": "agave", "sbpf": "sbpf", "sdk": "solana-sdk", "docs": "docs.anza.xyz",
    "simd": "solana-improvement-documents", "token": "token", "tokenext": "token-2022",
    "stake": "stake", "anchor": "anchor", "fd": "firedancer", "sach": "mã ví dụ của sách",
}
THU_TU = list(TEN_KHO)
MAU = re.compile(r"\\(nguonma|nguonmatiep|nguonalg|nguondn)\{([a-z]+)\}\{([^}]*)\}(?:\{(.*)\})?\{(\d+)\}\s*$")
NHAN = re.compile(r"\\label\{((?:sec|ch|app):[^}]*)\}")


def cac_tep_sach():
    def khoa(p):
        m = re.search(r"/ch(\d+)/", p)
        return (0, int(m.group(1))) if m else (1, p)
    tep = glob.glob("chapters/ch*/main.tex") + glob.glob("chapters/phuluc-[a-d]/main.tex")
    return sorted(tep, key=khoa)


def tex(s):
    """Đường dẫn -> chữ đánh máy ngắt được ở / và _."""
    return s.replace("_", r"\_\allowbreak ").replace("/", r"/\allowbreak ")


def main():
    bang = collections.OrderedDict()  # (kho, tệp) -> {nhãn mục: [(dòng, loại)]}
    thu_tu_muc = {}
    loi = 0
    for tep in cac_tep_sach():
        nhan = None
        for dong in open(tep, encoding="utf8"):
            m = NHAN.search(dong)
            if m:
                nhan = m.group(1)
                thu_tu_muc.setdefault(nhan, len(thu_tu_muc))
            m = MAU.search(dong.strip())
            if not m or dong.lstrip().startswith("%"):
                continue
            loai, kho, duong, _, so = m.groups()
            if not os.path.exists(os.path.join(ROOTS[kho], duong)):
                print(f"KHONG CO TEP: {kho}:{duong} ({tep})", file=sys.stderr)
                loi += 1
            bang.setdefault((kho, duong), collections.OrderedDict()).setdefault(nhan, []).append(
                (int(so), loai in ("nguonma", "nguonmatiep")))
    if loi:
        sys.exit(1)

    so_khoi = sum(1 for v in bang.values() for ds in v.values() for _, k in ds if k)
    so_khac = sum(1 for v in bang.values() for ds in v.values() for _, k in ds if not k)
    ra = [
        "% Sinh bởi code/phuluc/bangtra.py. Không sửa tay.",
        f"% {len(bang)} tệp, {so_khoi} khối mã trích, {so_khac} giả mã và định nghĩa.",
        r"\begingroup\footnotesize\setlength{\tabcolsep}{4pt}",
        r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.47\textwidth}"
        r">{\raggedright\arraybackslash}p{0.24\textwidth}lr@{}}",
        r"\caption{Bảng tra từ tệp mã nguồn về mục của sách}\label{tab:tra-tep}\\",
        r"\toprule",
        r"\textbf{Tệp} & \textbf{Dòng} & \textbf{Mục} & \textbf{Trang} \\",
        r"\midrule",
        r"\endfirsthead",
        r"\toprule",
        r"\textbf{Tệp} & \textbf{Dòng} & \textbf{Mục} & \textbf{Trang} \\",
        r"\midrule",
        r"\endhead",
        r"\bottomrule",
        r"\endfoot",
    ]
    for kho in THU_TU:
        cac = sorted(d for (k, d) in bang if k == kho)
        if not cac:
            continue
        ra.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{Kho \texttt{{{TEN_KHO[kho]}}}}} ({len(cac)} tệp)}} \\*")
        ra.append(r"\midrule")
        for duong in cac:
            muc = bang[(kho, duong)]
            dau = True
            for nhan in sorted(muc, key=lambda n: thu_tu_muc[n]):
                ds = sorted(set(muc[nhan]))
                so = ", ".join(
                    rf"\malk{{{kho}}}{{{duong}}}{{{n}}}{{{n}}}" if k
                    else rf"\malk{{{kho}}}{{{duong}}}{{{n}}}{{\textit{{{n}}}}}"
                    for n, k in ds)
                ten = rf"\texttt{{{tex(duong)}}}" if dau else ""
                ra.append(rf"{ten} & {so} & \ref{{{nhan}}} & \pageref{{{nhan}}} \\")
                dau = False
        ra.append(r"\addlinespace")
    ra += [r"\end{longtable}", r"\endgroup"]
    print("\n".join(ra))
    print(f"{len(bang)} tệp, {so_khoi} khối mã trích, {so_khac} giả mã và định nghĩa", file=sys.stderr)


if __name__ == "__main__":
    main()
