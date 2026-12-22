"""Bảng kho mã dùng chung cho nguonma.py, kiemtrich.py và kiemalg.py.

Tên kho (khóa) trùng với macro \\nguonma@<kho> trong preamble.tex; phiên bản từng kho ghi ở
code-solana/VERSIONS.md. Mọi script chạy từ thư mục gốc của sách."""
import glob

E = "code-solana"
BO = ("benches/", "bench/", "tests/", "test/", "fuzz/", "target/")  # không trích từ mã kiểm thử
# kho -> (thư mục gốc, mẫu tệp, các đoạn đường dẫn bỏ qua)
REPOS = {
    "agave": (f"{E}/agave", ["**/*.rs"], BO),
    "sbpf": (f"{E}/sbpf", ["src/**/*.rs"], ()),
    "sdk": (f"{E}/solana-sdk", ["**/*.rs"], BO),
    "stake": (f"{E}/stake", ["**/*.rs"], BO),
    "token": (f"{E}/token", ["**/*.rs"], BO),
    "tokenext": (f"{E}/token-2022", ["**/*.rs"], BO),
    "anchor": (f"{E}/anchor", ["**/*.rs"], BO),
    "fd": (f"{E}/firedancer", ["src/**/*.c", "src/**/*.h"], ("test_",)),
    "sach": ("code", ["**/*.rs", "**/*.py"], ("phuluc/", "target/")),
}
# Các kho chỉ dùng qua bảng TAY, \\nguonalg hoặc \\nguondn, không dò tự động.
KHAC = {"simd": f"{E}/solana-improvement-documents", "docs": f"{E}/docs.anza.xyz"}
ROOTS = {k: v[0] for k, v in REPOS.items()}
ROOTS.update(KHAC)
# ngôn ngữ của khối minted -> các kho được dò, theo thứ tự ưu tiên
LANG_REPOS = {
    "rust": ("agave", "sbpf", "sdk", "stake", "token", "tokenext", "anchor", "sach"),
    "c": ("fd",),
    "python": ("sach",),
}
THANG = ("python",)  # ngôn ngữ dùng # làm chú thích
SO_CHUONG = 13
# Tệp có khối mã trích: mười ba chương và phụ lục Rust. nguonma.py chỉ dò tự động các chương;
# dòng \\nguonma của phụ lục đặt tay và được kiemtrich.py kiểm.
TEP_TRICH = [f"chapters/ch{c}/main.tex" for c in range(1, SO_CHUONG + 1)] + ["chapters/phuluc-c/main.tex"]


def ngon_ngu(duong_dan):
    return "python" if duong_dan.endswith(".py") else "c" if duong_dan.endswith((".c", ".h")) else "rust"


def cac_tep(kho):
    """Liệt kê (đường dẫn đầy đủ, đường dẫn trong kho) của các tệp được dò trong một kho."""
    goc, mau, bo = REPOS[kho]
    for m in mau:
        for p in sorted(glob.glob(f"{goc}/{m}", recursive=True)):
            rel = p[len(goc) + 1:]
            if not any(("/" + rel).find("/" + b) >= 0 for b in bo):
                yield p, rel
