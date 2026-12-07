import html
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1])
TAB = ROOT / "analise" / "resultados" / "tabelas"
FIG = ROOT / "analise" / "resultados" / "figuras"
ANU = ROOT / "datasets" / "aeplan_anuario_estatistico"
COMVEST = ROOT / "datasets" / "comvest_perfil_socioeconomico" / "consulta_estatica_renda"
EDAT = ROOT / "datasets" / "edat_indicadores_estrategicos" / "tabelas"
TAB.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

DARK, TXT, TXT2 = "#3B1F4A", "#1F1A24", "#5f5a66"
PURPLE, RED, TEAL, GOLD, GRAYL = "#7A3E9D", "#C2412D", "#2A9D8F", "#E0A030", "#D3CFD8"
for arq in matplotlib.font_manager.findSystemFonts():
    if "carlito" in arq.lower():
        matplotlib.font_manager.fontManager.addfont(arq)
FONTE = "Carlito" if any(f.name == "Carlito" for f in matplotlib.font_manager.fontManager.ttflist) else "Liberation Sans"
plt.rcParams.update({"font.family": FONTE, "font.size": 16, "text.color": TXT})

def pct(v, casas=1):
    return f"{v:.{casas}f}%".replace(".", ",")

def mil(v):
    return f"{int(round(v)):,}".replace(",", ".")

def clean(ax, grid="y"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#bdbdbd")
    ax.tick_params(length=0, colors=TXT, labelsize=14)
    if grid:
        ax.grid(axis=grid, color="#ececec", lw=1)
    ax.set_axisbelow(True)

def nota(fig, s):
    fig.text(0.01, 0.012, s, fontsize=11.5, color=TXT2, ha="left", va="bottom")

def save(fig, nome):
    fig.savefig(FIG / nome, dpi=200, facecolor="white")
    plt.close(fig)
    print(nome)

def texto_pdf(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout

def num(tok):
    tok = re.sub(r"\(\d+\)$", "", tok.strip())
    return np.nan if tok in ("-", "–") else float(tok.replace(".", "").replace(",", "."))

def trecho(txt, ini, fim):
    a = txt.rfind(ini)
    b = txt.find(fim, a + 1)
    assert a >= 0 and b > a, (ini, fim)
    return txt[a:b]

TOKEN = r"(?:-|[\d.]+(?:\(\d+\))?)"

def linha(txt, rotulo, n=10):
    pat = re.compile(r"^\s*" + re.escape(rotulo) + r"(?:\s*\(\d+\))?\s+((?:" + TOKEN + r"\s+){%d}" % (n - 1) + TOKEN + r")\s*$", re.M)
    achados = pat.findall(txt)
    assert len(achados) == 1, (rotulo, len(achados))
    return [num(t) for t in achados[0].split()]

def renda_comvest(arquivo):
    h = arquivo.read_text(encoding="utf-8", errors="replace")
    t = html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)))
    cells = [c.strip() for c in t.split("|") if c.strip()]
    i0 = next((i for i, c in enumerate(cells) if "renda mensal" in c.lower()), None)
    if i0 is None:
        return None
    faixas = {}
    i = i0 + 1
    while i < len(cells) - 1:
        rot = cells[i].lower()
        if rot.startswith("total"):
            faixas["total"] = int(cells[i + 1].replace(".", ""))
            break
        if re.fullmatch(r"\d+", cells[i + 1].replace(".", "")):
            faixas[rot] = int(cells[i + 1].replace(".", ""))
            i += 2
            while i < len(cells) and re.fullmatch(r"[\d.,]+%", cells[i]):
                i += 1
        else:
            i += 1
    if "total" not in faixas:
        return None
    branco = sum(v for k, v in faixas.items() if "branco" in k)
    baixa = sum(v for k, v in faixas.items() if k.startswith(("inferior a 01", "entre 01 e 02", "entre 02 e 03")))
    return faixas["total"] - branco, baixa

ANOS_DEAPE = list(range(2016, 2026))
an26 = texto_pdf(ANU / "anuario_2026.pdf")
t911 = trecho(an26, "Tabela 9.11 - BOLSAS", "Tabela 9.12 - ALUNOS ATENDIDOS")
t912 = trecho(an26, "Tabela 9.12 - ALUNOS ATENDIDOS", "Tabela 9.13 - AUXÍLIOS")
t916 = trecho(an26, "Tabela 9.16 - SERVIÇO DE ASSISTÊNCIA PSICOLÓGICA", "DESCRIÇÃO DOS PROCEDIMENTOS")
t918 = trecho(an26, "Tabela 9.18 - MORADORES", "Fonte: PME")

itens = {
    ("9.11", "vagas_bolsa_auxilio_social"): linha(t911, "Bolsa Auxílio Social"),
    ("9.11", "vagas_bolsa_auxilio_moradia"): linha(t911, "Bolsa Auxílio Moradia - CAMPINAS/FCA/FOP/FT"),
    ("9.11", "vagas_isencao_alimentacao_bita"): linha(t911, "Benefício de Isenção da Taxa de Alimentação - BITA"),
    ("9.12", "atendidos_bolsa_auxilio_social"): linha(t912, "Alunos atendidos com Bolsa Auxílio Social"),
    ("9.12", "atendidos_bolsa_auxilio_moradia"): linha(t912, "Alunos atendidos com Bolsa Auxílio Moradia - CAMPINAS/FCA/FOP/FT"),
    ("9.16", "alunos_que_procuraram_o_sappe"): linha(t916, "Total de Alunos que procuraram pelo Serviço"),
}
moradores = {int(a): num(g) for a, g in re.findall(r"^\s*(20\d\d)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+\s*$", t918, re.M)}
assert sorted(moradores) == ANOS_DEAPE, moradores
itens[("9.18", "moradores_graduacao_moradia")] = [moradores[a] for a in ANOS_DEAPE]

m = re.search(r"(\d+) profissionais em 2020, (\d+) em 2021 e (\d+) em 2022", an26)
assert m
SAPPE_EQUIPE = {2020: int(m.group(1)), 2021: int(m.group(2)), 2022: int(m.group(3))}

casas = {}
for ed in range(2016, 2027):
    mm = re.search(r"Número total de habitações\s+(\d+)", texto_pdf(ANU / f"anuario_{ed}.pdf"))
    casas[ed - 1] = int(mm.group(1)) if mm else np.nan

longo = [{"tabela": t, "item": i, "ano": a, "valor": v} for (t, i), vals in itens.items() for a, v in zip(ANOS_DEAPE, vals)]
longo += [{"tabela": "9.16 (nota 1)", "item": "equipe_psicologia_sappe", "ano": a, "valor": v} for a, v in SAPPE_EQUIPE.items()]
longo += [{"tabela": "9.17", "item": "habitacoes_moradia", "ano": a, "valor": v} for a, v in casas.items()]
pd.DataFrame(longo).to_csv(TAB / "deape_permanencia_2016_2025.csv", index=False)

an = pd.read_csv(TAB / "evasao_graduacao_por_curso_2015_2025.csv")
ev = an[an.curso.str.contains("TOTAL GERAL")].sort_values("ano")
ev = ev.rename(columns={"mat": "matriculados", "mat_abandono": "abandono", "mat_cancel_unicamp": "cancelamento_unicamp",
                        "mat_remanejados": "mudanca_de_curso", "mat_transferidos": "transferencia", "mat_total": "total"})
ev = ev[["ano", "matriculados", "abandono", "cancelamento_unicamp", "mudanca_de_curso", "transferencia", "total"]].reset_index(drop=True)
TIPOS = ["abandono", "cancelamento_unicamp", "mudanca_de_curso", "transferencia"]
assert (ev[TIPOS].sum(axis=1) == ev.total).all()
ev["taxa_total_pct"] = 100 * ev.total / ev.matriculados
for t in TIPOS:
    ev[f"taxa_{t}_pct"] = 100 * ev[t] / ev.matriculados
ev["saidas_da_unicamp"] = ev.total - ev.mudanca_de_curso
ev["pct_cancelamento_entre_saidas_da_unicamp"] = 100 * ev.cancelamento_unicamp / ev.saidas_da_unicamp
ev.round(2).to_csv(TAB / "p1_p2_evasao_no_tempo_por_tipo.csv", index=False)

resumo = []
for rotulo, base in (("2015-2025", ev), ("2015-2025 sem 2022", ev[ev.ano != 2022])):
    tot, fora = base.total.sum(), base.saidas_da_unicamp.sum()
    for t in TIPOS:
        resumo.append({"periodo": rotulo, "tipo": t, "saidas": int(base[t].sum()), "pct_de_todas_as_saidas": 100 * base[t].sum() / tot,
                       "pct_das_saidas_da_unicamp": np.nan if t == "mudanca_de_curso" else 100 * base[t].sum() / fora})
resumo = pd.DataFrame(resumo)
resumo.round(1).to_csv(TAB / "p2_quem_decide_resumo.csv", index=False)
r = resumo[resumo.periodo == "2015-2025"].set_index("tipo")

indice = pd.read_csv(COMVEST / "indice.csv", dtype={"codigo": str})
com = {}
for ano, arquivo in zip(indice.ano, indice.arquivo):
    res = renda_comvest(COMVEST / arquivo)
    if res:
        a = com.setdefault(int(ano), [0, 0])
        a[0] += res[0]
        a[1] += res[1]
com = pd.DataFrame(com, index=["respondentes", "baixa_renda_ate3sm"]).T
pol = pd.DataFrame({"ano": range(2014, 2026)}).set_index("ano")
pol["pct_entrantes_renda_ate_3sm_comvest"] = 100 * com.baixa_renda_ate3sm / com.respondentes
pol["entrantes_renda_ate_3sm_comvest"] = com.baixa_renda_ate3sm
for (_, item), vals in itens.items():
    pol.loc[ANOS_DEAPE, item] = vals
pol["equipe_psicologia_sappe"] = pd.Series(SAPPE_EQUIPE)
pol["habitacoes_moradia"] = pd.Series(casas)
pol["matriculados_graduacao"] = ev.set_index("ano").matriculados
pol["abandono_por_100_matriculados"] = 100 * ev.set_index("ano").abandono / ev.set_index("ano").matriculados
pol.reset_index().round(2).to_csv(TAB / "p3_politicas_no_tempo.csv", index=False)

bol = pd.read_csv(EDAT / "grafico_988.csv")
bol = bol[bol.Ano.between(2019, 2025)]
NOMES = {"BAS - Bolsa Auxílio Social": "Auxílio Social (BAS)", "BAM - Bolsa Auxílio Moradia": "Auxílio Moradia (BAM)",
         "BITA - Bolsa Isenção Taxa Alimentação": "Alimentação (BITA)", "BAT - Benefício de Auxílio Transporte": "Transporte (BAT)",
         "PME - Programa de Moradia Estudantil - Casa": "Moradia estudantil", "Emergência": "Emergência",
         "Emergência - Alimentação": "Emergência: alimentação"}
pool = bol.groupby("Tipo de Bolsa")[["Total de Bolsistas", "Total de Evasão"]].sum()
pool["taxa_pct"] = 100 * pool["Total de Evasão"] / pool["Total de Bolsistas"]
pool["no_grafico"] = pool.index.isin(NOMES)
turno = pd.read_csv(EDAT / "grafico_1706.csv")
turno = turno[turno.Ano.between(2019, 2025)]
mat_edat, eva_edat = turno["Total de Alunos Matriculados"].sum(), turno["Total de Alunos Evadidos"].sum()
taxa_geral = 100 * eva_edat / mat_edat
painel = pd.read_csv(EDAT / "grafico_1733.csv").set_index("Ano")
tot_ano = turno.groupby("Ano")["Total de Alunos Matriculados"].sum()
evad_bolsistas_painel = (painel.loc[2019:2025, "% Total Bolsistas Evadidos"] * tot_ano).sum()
taxa_painel = 100 * evad_bolsistas_painel / mat_edat
saida = pool.reset_index().rename(columns={"Tipo de Bolsa": "tipo", "Total de Bolsistas": "bolsistas_ano", "Total de Evasão": "evadidos"})
saida = pd.concat([saida, pd.DataFrame([
    {"tipo": "Unicamp, todos os estudantes (EDAT)", "bolsistas_ano": mat_edat, "evadidos": eva_edat, "taxa_pct": taxa_geral, "no_grafico": True},
    {"tipo": "O que o painel mostra para bolsistas (divide por todos os estudantes)", "bolsistas_ano": mat_edat,
     "evadidos": round(evad_bolsistas_painel), "taxa_pct": taxa_painel, "no_grafico": False}])])
saida.round(2).to_csv(TAB / "p3_evasao_bolsistas_2019_2025.csv", index=False)

fig, ax = plt.subplots(figsize=(12, 3.7))
fig.subplots_adjust(left=0.05, right=0.99, top=0.97, bottom=0.18)
destaque = {2020: DARK, 2021: DARK, 2022: DARK}
cores = [destaque.get(a, GRAYL) for a in ev.ano]
ax.bar(ev.ano, ev.taxa_total_pct, width=0.66, color=cores, edgecolor="white", linewidth=2)
for a, v in zip(ev.ano, ev.taxa_total_pct):
    ax.text(a, v + 0.25, pct(v), ha="center", va="bottom", fontsize=15, color=TXT if a in destaque else TXT2,
            fontweight="bold" if a in destaque else "normal")
ax.set_ylim(0, 12.4)
ax.set_yticks([0, 4, 8, 12])
ax.yaxis.set_major_formatter(lambda v, _: pct(v, 0))
ax.set_xticks(ev.ano)
ax.set_xlim(2014.4, 2025.6)
clean(ax)
nota(fig, "AEPLAN, Anuários Estatísticos 2016-2026, Tabela 3.9: saídas do curso divididas pelos matriculados. A “evasão” oficial inclui mudança de curso.")
save(fig, "fig_p1_evasao_no_tempo.png")

fig, ax = plt.subplots(figsize=(8.0, 4.95))
fig.subplots_adjust(left=0.085, right=0.99, top=0.66, bottom=0.155)
serie = [("abandono", PURPLE, "Abandono (a pedido ou sem renovar)"),
         ("cancelamento_unicamp", RED, "Cancelamento pela Unicamp (normas)"),
         ("mudanca_de_curso", TEAL, "Mudança de curso"),
         ("transferencia", GOLD, "Transferência")]
base = np.zeros(len(ev))
for col, cor, rot in serie:
    ax.bar(ev.ano, ev[col], bottom=base, width=0.7, color=cor, edgecolor="white", linewidth=1.5)
    base += ev[col].values
for a, v in zip(ev.ano, ev.total):
    ax.text(a, v + 25, mil(v), ha="center", va="bottom", fontsize=12.5, color=TXT2)
ax.set_ylim(0, 2450)
ax.set_yticks([0, 500, 1000, 1500, 2000])
ax.yaxis.set_major_formatter(lambda v, _: mil(v))
ax.set_xticks(ev.ano)
ax.set_xticklabels([str(a) if a in (2015, 2020, 2022, 2025) else f"'{str(a)[2:]}" for a in ev.ano])
clean(ax)
y0 = 0.925
for i, (col, cor, rot) in enumerate(serie):
    x, y = 0.02, y0 - 0.068 * i
    fig.patches.append(FancyBboxPatch((x, y - 0.022), 0.022, 0.036, boxstyle="round,pad=0,rounding_size=0.004",
                                      transform=fig.transFigure, fc=cor, ec="none"))
    fig.text(x + 0.035, y - 0.004, rot, fontsize=14.5, va="center", color=TXT)
    fig.text(0.985, y - 0.004, f'{mil(r.loc[col, "saidas"])} ({pct(r.loc[col, "pct_de_todas_as_saidas"])})',
             fontsize=14.5, va="center", ha="right", color=TXT, fontweight="bold")
fig.text(0.985, y0 + 0.045, "de 2015 a 2025", fontsize=12, va="center", ha="right", color=TXT2)
nota(fig, "AEPLAN, Anuários 2016-2026, Tabela 3.9. Soma de 2015 a 2025: " + mil(ev.total.sum()) + " saídas\n(as porcentagens somam 100,1% por arredondamento).")
save(fig, "fig_p2_quem_decide_a_saida.png")

fig, axs = plt.subplots(1, 3, figsize=(12, 3.75))
fig.subplots_adjust(left=0.035, right=0.985, top=0.78, bottom=0.17, wspace=0.28)
paineis = [
    ("Quem entra com renda familiar\nde até 3 salários mínimos", [("pct_entrantes_renda_ate_3sm_comvest", DARK, None)], True, (2014, 2023)),
    ("Vagas de bolsa por ano", [("vagas_bolsa_auxilio_social", PURPLE, "Auxílio Social"),
                                ("vagas_bolsa_auxilio_moradia", TEAL, "Auxílio Moradia")], False, (2016, 2025)),
    ("Graduandos morando na Moradia\n(as mesmas 253 casas desde 2015)", [("moradores_graduacao_moradia", RED, None)], False, (2016, 2025)),
]
for ax, (titulo, linhas, ehpct, (a0, a1)) in zip(axs, paineis):
    topo = 0
    for col, cor, rot in linhas:
        s = pol.loc[a0:a1, col].dropna()
        ax.plot(s.index, s.values, color=cor, lw=2.6, marker="o", ms=5.5, mec="white", mew=1.2)
        fmt = (lambda v: pct(v, 0)) if ehpct else mil
        ax.text(s.index[0] - 0.25, s.iloc[0], fmt(s.iloc[0]), ha="right", va="center", fontsize=14, color=TXT, fontweight="bold")
        ax.text(s.index[-1] + 0.25, s.iloc[-1], fmt(s.iloc[-1]), ha="left", va="center", fontsize=14, color=TXT, fontweight="bold")
        if rot == "Auxílio Social":
            ax.text(s.index[-1] - 0.3, s.iloc[-1] * 1.07, rot, ha="right", va="bottom", fontsize=13.5, color=TXT, fontweight="bold")
        elif rot:
            ax.text(2021.2, s.loc[2021] * 0.8, rot, ha="center", va="top", fontsize=13.5, color=TXT, fontweight="bold")
        topo = max(topo, s.max())
    ax.set_ylim(0, topo * 1.3)
    ax.set_xlim(a0 - 1.9, a1 + 1.9)
    ax.set_xticks([a0, a1])
    ax.set_yticks([])
    clean(ax, grid=None)
    ax.set_title(titulo, loc="left", fontsize=15.5, fontweight="bold", color=TXT, pad=10)
nota(fig, "Comvest, consulta estática (matriculados que responderam, 2014-2023). AEPLAN, Anuário 2026: Tabelas 9.11 (vagas), 9.17 e 9.18 (Moradia).")
save(fig, "fig_p3_politicas_no_tempo.png")

g = pool[pool.no_grafico].copy()
g.index = [NOMES[i] for i in g.index]
g = g.sort_values("taxa_pct")
fig, ax = plt.subplots(figsize=(8.0, 4.95))
fig.subplots_adjust(left=0.265, right=0.985, top=0.97, bottom=0.2)
y = np.arange(len(g))
ax.barh(y, g.taxa_pct, height=0.62, color=PURPLE, edgecolor="white")
for yi, (v, ev_, n) in zip(y, zip(g.taxa_pct, g["Total de Evasão"], g["Total de Bolsistas"])):
    ax.text(v + 0.12, yi, pct(v), va="center", fontsize=14.5, color=TXT, fontweight="bold")
    ax.text(v + 0.95, yi, f"({mil(ev_)} de {mil(n)})", va="center", fontsize=12.5, color=TXT2)
ax.axvline(taxa_geral, color=RED, lw=2.2, ls=(0, (4, 3)))
ax.text(taxa_geral + 0.15, len(g) - 0.7, f"todos os\nestudantes:\n{pct(taxa_geral)}", ha="left", va="top", fontsize=14.5,
        color=RED, fontweight="bold", linespacing=1.1)
ax.set_yticks(y)
ax.set_yticklabels(g.index, fontsize=14.5)
ax.set_xlim(0, 7.9)
ax.set_xticks([0, 2, 4, 6])
ax.xaxis.set_major_formatter(lambda v, _: pct(v, 0))
clean(ax, grid="x")
nota(fig, "Painel EDAT, 2019-2025 somados: saídas no ano divididas por quem tinha a bolsa no ano. Uma pessoa pode ter\nmais de uma bolsa. Sem o ProFIS (curso de 2 anos, com regras próprias) e sem bolsas com menos de 50 pessoas.")
save(fig, "fig_p3_evasao_de_bolsistas.png")
