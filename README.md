# Análise - Quem entra e quem sai da Unicamp?

Código e resultados do relatório final de MO810BC (Feminismo de Dados). Os dados de entrada ficam em `../datasets/`.

## Como rodar

Na raiz do projeto, nesta ordem:

```bash
python3 -I analise/scripts/01_extrair_inep_unicamp.py datasets/inep_censo_educacao_superior
python3 -I analise/scripts/02_coletar_comvest_renda.py datasets/comvest_perfil_socioeconomico 2014 2023
python3 -I analise/scripts/03_extrair_anuario_evasao.py datasets/aeplan_anuario_estatistico analise/resultados/tabelas
python3 -I analise/scripts/04_coletar_edat.py datasets/edat_indicadores_estrategicos
python3 -I analise/scripts/05_perguntas_p1_p3.py .
```

| Script | O que faz |
|---|---|
| 01 | Separa os cursos da Unicamp nos microdados do Censo do INEP (2010 a 2024) |
| 02 | Baixa a renda familiar dos matriculados na consulta estática da Comvest (2014 a 2023, cerca de 15 minutos) |
| 03 | Extrai a Tabela 3.9 (evasão por curso e tipo de saída) dos Anuários de 2016 a 2026 |
| 04 | Baixa os dados e a regra de contagem dos 17 gráficos do painel de evasão do EDAT |
| 05 | Extrai o capítulo 9 do Anuário 2026 e gera as tabelas e figuras das perguntas P1 a P3 |

Dependências: Python 3 com pandas, numpy e matplotlib; pdftotext e pdfinfo (Poppler).

## Resultados

| Arquivo | Conteúdo |
|---|---|
| `resultados/figuras/fig_p1_evasao_no_tempo.png` | P1: taxa de evasão por ano |
| `resultados/figuras/fig_p2_quem_decide_a_saida.png` | P2: saídas por tipo |
| `resultados/figuras/fig_p3_politicas_no_tempo.png` | P3: renda de quem entra, vagas de bolsa e moradores da Moradia |
| `resultados/figuras/fig_p3_evasao_de_bolsistas.png` | P3: evasão de quem tem cada bolsa |
| `resultados/tabelas/evasao_graduacao_por_curso_2015_2025.csv` | Tabela 3.9 dos Anuários: evasão por curso e tipo de saída, 2015 a 2025 |
| `resultados/tabelas/deape_permanencia_2016_2025.csv` | Capítulo 9 do Anuário 2026: bolsas, SAPPE e Moradia, 2016 a 2025 |
| `resultados/tabelas/p1_p2_evasao_no_tempo_por_tipo.csv` | Evasão por ano e tipo de saída, 2015 a 2025 |
| `resultados/tabelas/p2_quem_decide_resumo.csv` | Saídas por tipo somadas, com e sem 2022 |
| `resultados/tabelas/p3_politicas_no_tempo.csv` | Renda de quem entra, bolsas, Moradia e SAPPE por ano |
| `resultados/tabelas/p3_evasao_bolsistas_2019_2025.csv` | Evasão por tipo de bolsa, 2019 a 2025 somados |

## Definições

- Taxa de evasão (Anuário): saídas do ano divididas pelos matriculados. Saídas da Unicamp são todas menos a mudança de curso.
- Baixa renda (Comvest): renda familiar de até 3 salários mínimos, entre quem respondeu.
- Evasão no painel do EDAT: estudantes com ano de saída igual ao ano analisado e motivo de saída fora dos códigos 0, 9 e 36 (0 e 9 nos gráficos de bolsas).
- Evasão de bolsistas: 2019 a 2025 somados, sem o ProFIS e sem bolsas com menos de 50 pessoas. O gráfico de bolsas do painel divide os bolsistas que evadiram pelo total de estudantes.
