#!/usr/bin/env python3
"""Check a PDF for broken ligatures (fi, ti, ft, fk...) that make ATS systems miss keywords.

1. Extracts the text and checks that keywords are found whole.
2. Looks for Unicode ligature characters (U+FB00-U+FB06).
3. Checks that every font has a ToUnicode map.

Text is extracted with pdftotext (poppler) when it is installed, the way many
ATS read PDFs; otherwise with pypdf. Fonts are always checked with pypdf.

Install:  pip install pypdf
Optional: poppler (apt install poppler-utils / brew install poppler / scoop install poppler)

Usage:
    python check_pdf_ligatures.py resume.pdf
    python check_pdf_ligatures.py resume.pdf -w Kafka Istio Terraform
    python check_pdf_ligatures.py *.pdf

Exit code: 0 = clean, 1 = problems or missing keywords, 2 = usage error.
"""
import argparse
import re
import shutil
import subprocess
import sys

try:
    from pypdf import PdfReader
except ImportError:
    sys.exit("pypdf is not installed. Run: pip install pypdf")

DEFAULT_WORDS = [
    "Kafka", "Istio", "Actions", "Workflows", "Terraform", "Kubernetes",
    "certificates", "practice", "configuration", "virtualization",
    "replication", "automation", "migration", "artifact", "Artifactory",
    "Software", "Microsoft", "OpenShift", "office", "profile", "Uptime",
]
LIGATURE_RE = re.compile(r"\S*[ﬀ-ﬆ]\S*")

USE_COLOR = sys.stdout.isatty()


def color(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


OK = color("OK      ", 32)
MISSING = color("MISSING ", 33)
PROBLEM = color("PROBLEM ", 31)


def extract_text(path):
    if shutil.which("pdftotext"):
        result = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", path, "-"],
            capture_output=True, check=True,
        )
        return result.stdout.decode("utf-8", errors="replace"), "pdftotext"
    reader = PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages), "pypdf"


def font_report(path):
    """Return {font name: has ToUnicode map} for all fonts in the PDF."""
    fonts = {}
    reader = PdfReader(path)
    for page in reader.pages:
        resources = page.get("/Resources")
        if resources is None:
            continue
        font_dict = resources.get_object().get("/Font")
        if font_dict is None:
            continue
        for ref in font_dict.get_object().values():
            font = ref.get_object()
            name = str(font.get("/BaseFont", "?")).lstrip("/")
            has_map = "/ToUnicode" in font
            fonts[name] = fonts.get(name, False) or has_map
    return fonts


def check(path, words):
    print(color(f"\n### {path}", 1))
    text, engine = extract_text(path)
    problems = 0
    missing = 0

    print(color(f"== 1. Keywords (text extracted with {engine}) ==", 36))
    for word in words:
        if word in text:
            print(f"  {OK} {word}")
        else:
            missing += 1
            print(f"  {MISSING} {word}  (absent from the CV, or broken)")

    print(color("\n== 2. Unicode ligature characters (U+FB00-U+FB06) ==", 36))
    found = sorted(set(LIGATURE_RE.findall(text)))
    if not found:
        print(f"  {OK} none found")
    else:
        problems += 1
        print(f"  {PROBLEM} {len(found)} word(s) contain ligature characters:")
        for item in found:
            print(f"           {item}")

    print(color("\n== 3. Fonts (each needs a ToUnicode map) ==", 36))
    for name, has_map in sorted(font_report(path).items()):
        if has_map:
            print(f"  {OK} {name}")
        else:
            problems += 1
            print(f"  {PROBLEM} {name}  (no ToUnicode map, text may extract wrong)")

    print()
    if problems == 0 and missing == 0:
        print(color("Result: no ligature problems found.", 32))
    elif problems == 0:
        print(color(
            f"Result: no ligature characters, but {missing} keyword(s) missing. "
            "If they are in your CV, the PDF lost letters: re-export it.", 33))
    else:
        print(color(
            f"Result: {problems} problem(s) found. "
            "Re-export the PDF with ligatures off or with a different font (e.g. Arial).", 31))
    return problems == 0 and missing == 0


def main():
    parser = argparse.ArgumentParser(description="Check PDF resumes for broken ligatures.")
    parser.add_argument("pdf", nargs="+", help="PDF file(s) to check")
    parser.add_argument("-w", "--words", nargs="+", default=DEFAULT_WORDS,
                        help="keywords that must be found whole")
    args = parser.parse_args()

    all_clean = True
    for path in args.pdf:
        try:
            all_clean &= check(path, args.words)
        except FileNotFoundError:
            print(color(f"File not found: {path}", 31))
            all_clean = False
    sys.exit(0 if all_clean else 1)


if __name__ == "__main__":
    main()
