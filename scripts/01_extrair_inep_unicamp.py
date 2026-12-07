import csv
import io
import re
import sys
import zipfile
from pathlib import Path

CO_IES_UNICAMP = "54"

def main(base: Path) -> None:
    zips = sorted((base / "zips").glob("microdados_censo_da_educacao_superior_*.zip"))
    out_dir = base / "unicamp"
    out_dir.mkdir(exist_ok=True)
    rows, all_cols = [], []
    for zp in zips:
        year = re.search(r"(\d{4})\.zip$", zp.name).group(1)
        with zipfile.ZipFile(zp) as z:
            name = next(n for n in z.namelist() if "CADASTRO_CURSOS" in n.upper() and n.upper().endswith(".CSV"))
            with z.open(name) as raw:
                text = io.TextIOWrapper(raw, encoding="latin-1", newline="")
                reader = csv.DictReader(text, delimiter=";")
                for col in reader.fieldnames:
                    if col not in all_cols:
                        all_cols.append(col)
                n = 0
                for r in reader:
                    if r.get("CO_IES") == CO_IES_UNICAMP:
                        rows.append(r)
                        n += 1
        print(f"{year}: {n} cursos da Unicamp")
    years = sorted({r["NU_ANO_CENSO"] for r in rows})
    out = out_dir / f"inep_cursos_unicamp_{years[0]}_{years[-1]}.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=all_cols, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("gravado:", out, len(rows), "linhas")

    doc_dir = base / "documentacao"
    doc_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(zips[-1]) as z:
        for n in z.namelist():
            low = n.lower()
            fname = n.split("/")[-1]
            if fname.startswith("~$") or not fname:
                continue
            if low.endswith(".xlsx") and "dicion" in low or "leia-me" in low and low.endswith(".pdf"):
                target = doc_dir / re.sub(r"[^\w.\- ]", "_", fname)
                target.write_bytes(z.read(n))
                print("documentação:", target.name)

if __name__ == "__main__":
    main(Path(sys.argv[1]))
