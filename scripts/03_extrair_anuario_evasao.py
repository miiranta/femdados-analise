import csv
import re
import subprocess
import sys
from pathlib import Path
from statistics import median

COLS = ["ing", "ing_abandono", "ing_remanejados", "ing_cancel_unicamp", "ing_transferidos", "ing_total",
        "mat", "mat_abandono", "mat_remanejados", "mat_cancel_unicamp", "mat_transferidos", "mat_total"]
MARK = re.compile(r"\((D|N|I|D/N)\)")
NUM = re.compile(r"(?<![\w,.%])(\d{1,3}(?:[.,]\d{3})+|\d+|-)(?![\w,%])")
HEADER_WORDS = ("EVASÃO", "ABANDONO", "INGRESSANTES", "CANCELADO", "REMANEJADOS", "PERÍODO", "UNIDADES",
                "(REGULARES)", "PELO ALUNO", "UNICAMP (3)", "OUTRAS INST", "MATRICULADOS", "TRANSFERIDOS",
                "Fonte:", "GRADUAÇÃO E PÓS", "Tabela", "CN =", "Consideradas", "Processo Seletivo", "de vaga")
UNIT_ONLY = re.compile(r"^\s*[A-Z]{2,}(/[A-Z]*)?\s*$")
UNIT_PREFIX = re.compile(r"^\s*([A-Z]{2,}(?:/[A-Z]*)?)\s{2,}(?=\S)")

def page_texts(pdf: Path, ano_base: int):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    alvo = f"EVASÃO NA GRADUAÇÃO EM {ano_base}"
    for p in range(1, min(n, 200) + 1):
        t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-layout", str(pdf), "-"],
                           capture_output=True, text=True).stdout
        if alvo in t.upper() and "......" not in t:
            yield p, t

def to_int(tok: str) -> int:
    return 0 if tok == "-" else int(tok.replace(".", "").replace(",", ""))

def parse_page(text: str):
    lines = text.split("\n")
    rows = []
    for i, line in enumerate(lines):
        m = MARK.search(line)
        if not m and "TOTAL" not in line:
            continue
        if m:
            left, right, off = line[:m.start()], line[m.end():], m.end()
            period = m.group(1)
        else:
            k = line.index("TOTAL")
            left, right, off, period = line[:k + 5] + (" GERAL" if "TOTAL GERAL" in line else ""), line[k + 5:], k + 5, ""
            if "TOTAL GERAL" in line:
                right = line[k + 11:]
                off = k + 11
        right = re.sub(r"(?<![\d.,])(\d+),00(?![\d,])(?!\s*%)",
                       lambda mm: " " * (len(mm.group(0)) - len(mm.group(1))) + mm.group(1), right)
        pct = re.compile(r"\d+[,.]\d+\s*%|\d+\s*%")
        n_pct = len(pct.findall(right))
        right_nopct = pct.sub(lambda mm: " " * len(mm.group(0)), right)
        toks = [(mm.group(1), off + mm.end()) for mm in NUM.finditer(right_nopct)]
        if len(toks) < 6:
            continue
        unit = ""
        mu = UNIT_PREFIX.match(left)
        if mu and not left.strip().startswith("TOTAL"):
            unit = mu.group(1)
            left = left[mu.end():]
        rows.append({"i": i, "name": left.strip(), "unit_inline": unit, "period": period, "toks": toks,
                     "n_pct": n_pct})
    full = [r for r in rows if len(r["toks"]) == 12 and r["n_pct"] == 2] or [r for r in rows if len(r["toks"]) == 12]
    if not full:
        return [], lines
    edges = [median(r["toks"][c][1] for r in full) for c in range(12)]
    limite = edges[11] + (edges[11] - edges[10]) / 2
    for r in rows:
        vals = [0] * 12
        toks = [(t, e) for t, e in r["toks"] if e <= limite]
        r["toks_usados"] = len(toks)
        used = set()
        for t, e in toks:
            livres = [c for c in range(12) if c not in used]
            if not livres:
                break
            c = min(livres, key=lambda c: abs(edges[c] - e))
            used.add(c)
            vals[c] = to_int(t)
        r["vals"] = vals
    return rows, lines

def is_text_only(line: str) -> bool:
    s = line.strip()
    if not s or UNIT_ONLY.match(line) or MARK.search(line) or "TOTAL" in s:
        return False
    if any(w in s for w in HEADER_WORDS) or re.match(r"^\(\d\)", s) or re.match(r"^\d+\s", s):
        return False
    return bool(re.search(r"[a-zà-ú]", s))

def attach_names(rows, lines):
    by_line = {r["i"]: r for r in rows}
    unit = ""
    data_lines = sorted(by_line)
    for i, line in enumerate(lines):
        if UNIT_ONLY.match(line):
            unit = line.strip()
            for j in data_lines:
                if j > i:
                    by_line[j].setdefault("unit_from", unit)
        if i in by_line:
            by_line[i]["unit"] = by_line[i]["unit_inline"] or unit
    for i, line in enumerate(lines):
        if not is_text_only(line):
            continue
        frag = line.strip()
        mu = UNIT_PREFIX.match(line)
        if mu:
            frag = line[mu.end():].strip()
        above = by_line.get(i - 1)
        below = by_line.get(i + 1)
        incomplete = lambda r: (not r["name"]) or re.search(r"(\s(e|de|da|do)|[/–-])$", r["name"])
        if below and (incomplete(below) or not above):
            below.setdefault("pre", []).append(frag)
        elif above:
            above.setdefault("post", []).append(frag)
    for r in rows:
        parts = r.get("pre", []) + ([r["name"]] if r["name"] else []) + r.get("post", [])
        name = ""
        for p in parts:
            if name.endswith("-") and not name.endswith(" -"):
                name = name[:-1] + p
            else:
                name = (name + " " + p).strip()
        r["fullname"] = re.sub(r"\s+", " ", name)

def main(pasta: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "evasao_graduacao_por_curso_2015_2025.csv"
    registros = []
    for pdf in sorted(pasta.glob("anuario_*.pdf")):
        ed = int(re.search(r"(\d{4})", pdf.name).group(1))
        ano = ed - 1
        n_rows = 0
        for p, text in page_texts(pdf, ano):
            rows, lines = parse_page(text)
            attach_names(rows, lines)
            for r in rows:
                v = r["vals"]
                ok = (sum(v[1:5]) == v[5]) and (sum(v[7:11]) == v[11])
                registros.append({"ano": ano, "edicao": ed, "pagina": p, "unidade": r.get("unit", ""),
                                  "curso": r["fullname"], "periodo": r["period"], **dict(zip(COLS, v)),
                                  "soma_confere": int(ok)})
                n_rows += 1
        print(f"edição {ed} (ano {ano}): {n_rows} linhas")
    for k, r in enumerate(registros):
        if r["unidade"] == "AA" and k > 0 and registros[k - 1]["curso"].endswith("Modalidade"):
            registros[k - 1]["curso"] += " AA"
            r["unidade"] = registros[k - 1]["unidade"]
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(registros[0]))
        w.writeheader()
        w.writerows(registros)
    print("gravado:", out, len(registros))

if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
