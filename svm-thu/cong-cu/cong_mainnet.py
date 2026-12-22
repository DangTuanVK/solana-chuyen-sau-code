"""Sinh du-lieu/cong-mainnet.tsv (dia chi, slot kich hoat, ten cong) tu
phan-tich/cong-tinh-nang.txt va agave/feature-set/src/lib.rs. Khong goi mang."""
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
goc = os.path.join(here, "../../..")
s = open(os.path.join(goc, "code-solana/agave/feature-set/src/lib.rs")).read()
def dia_chi(ten):
    pos = 0
    for part in ten.split("::"):
        m = re.compile(r'^\s*pub mod ' + part + r' \{', re.M).search(s, pos)
        if not m: sys.exit("khong tim thay module cua cong " + ten)
        pos = m.end()
    return re.compile(r'declare_id!\(\s*"(\w+)"').search(s, pos).group(1)
txt = open(os.path.join(goc, "phan-tich/cong-tinh-nang.txt")).read().splitlines()
dau = next(l for l in txt if l.startswith("lay luc slot"))
i = next(k for k, l in enumerate(txt) if l.startswith("== da kich hoat"))
out = ["# Cong tinh nang da bat tren mang chinh; " + dau + " (ngay 22/12/2026)",
       "# dia_chi\tslot_kich_hoat\tten"]
for l in txt[i + 1:]:
    m = re.match(r"(\d+) ep \d+ (\S+) \|", l)
    if m: out.append("%s\t%s\t%s" % (dia_chi(m.group(2)), m.group(1), m.group(2)))
open(os.path.join(here, "../du-lieu/cong-mainnet.tsv"), "w").write("\n".join(out) + "\n")
print(len(out) - 2, "cong")
