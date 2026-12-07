import csv
import html
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.comvest.unicamp.br/estatisticas/{ano}/quest/"
UA = "Mozilla/5.0 (X11; Linux x86_64) pesquisa-academica"
PAUSA_S = 1.0

def get(url: str, data: dict | None = None) -> str:
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Referer": url})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")

def selects(form_html: str) -> dict:
    out = {}
    for name, body in re.findall(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', form_html, re.S):
        opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', body, re.S)
        out[name] = [(v, re.sub(r"\s+", " ", html.unescape(t)).strip()) for v, t in opts]
    return out

def main(pasta: Path, ano_ini: int, ano_fim: int) -> None:
    out_dir = pasta / "consulta_estatica_renda"
    out_dir.mkdir(parents=True, exist_ok=True)
    indice = out_dir / "indice.csv"
    feitos = set()
    if indice.exists():
        with open(indice, encoding="utf-8") as f:
            feitos = {(r["ano"], r["codigo"]) for r in csv.DictReader(f)}
    novo = not indice.exists()
    with open(indice, "a", encoding="utf-8", newline="") as fidx:
        w = csv.writer(fidx)
        if novo:
            w.writerow(["ano", "codigo", "curso", "questao", "processo", "arquivo"])
        for ano in range(ano_ini, ano_fim + 1):
            url1 = BASE.format(ano=ano) + "quest1.php"
            try:
                page = get(url1)
            except Exception as e:
                print(ano, "falhou quest1:", e)
                continue
            forms = re.findall(r"<form.*?</form>", page, re.S | re.I)
            form = next((f for f in forms if "quest2" in f), forms[0] if forms else "")
            action = re.search(r'action="([^"]+)"', form)
            url2 = urllib.parse.urljoin(url1, action.group(1) if action else "quest2.php")
            sel = selects(form)
            questao = next((v for v, t in sel.get("questao", []) if "renda" in t.lower() and "mensal" in t.lower()), None)
            if not questao:
                print(ano, "sem questão de renda; opções:", sel.get("questao", [])[:5])
                continue
            data = {name: (opts[0][0] if opts else "") for name, opts in sel.items()}
            for k in list(data):
                if k.endswith("opcao") or k.endswith("cid_inscricao") or k in ("publico", "ve_publico"):
                    data[k] = "all"
            processo = None
            if "processo" in sel:
                processo = next((v for v, t in sel["processo"] if v.lower().startswith("todos")), sel["processo"][1][0])
                data["processo"] = processo
            for g in ("grupo", "grupo_todos"):
                if g in sel:
                    data[g] = next(v for v, t in sel[g] if t.lower().startswith("matriculados"))
            data["questao"] = questao
            data["Executar"] = "Executar"
            cursos = [(v, t) for v, t in sel.get("opcao", []) if v != "all"]
            print(ano, "cursos:", len(cursos), "questão:", questao, "processo:", processo, flush=True)
            for cod, nome in cursos:
                if (str(ano), cod) in feitos:
                    continue
                d = dict(data, opcao=cod)
                arq = out_dir / f"{ano}_{cod}.html"
                for tentativa in range(3):
                    try:
                        arq.write_text(get(url2, d), encoding="utf-8")
                        break
                    except Exception as e:
                        print("  erro", ano, cod, e, flush=True)
                        time.sleep(5 * (tentativa + 1))
                else:
                    continue
                w.writerow([ano, cod, nome, questao, processo or "", arq.name])
                fidx.flush()
                time.sleep(PAUSA_S)

if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
