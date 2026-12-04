"""Gera as tabelas LaTeX do documento docs/fluxo/fluxo_projeto.tex a partir dos CSVs.

Saídas (em docs/fluxo/):
  tab_tempos.tex     64 instâncias: dados, LB/UB, ótimo, tempo do exato e do BRKGA
  tab_resumo.tex     resumo por método (exato e BRKGA)
  tab_variantes.tex  variantes do decodificador (plano B, reescrita, regra de posição)

Antes, atualize resultados/tabelas/etapa6.csv:
  python scripts/tabelas.py --meta BRKGA=resultados/meta/caixa64.csv:BRKGA-caixa-chave-bf-lam
Depois: python scripts/gerar_tex_tabelas.py
"""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
TAB = RAIZ / "resultados" / "tabelas"
META = RAIZ / "resultados" / "meta"
OUT = RAIZ / "docs" / "fluxo"
ARQ_META = "caixa64.csv"
ESCOLHIDA = "BRKGA-caixa-chave-bf-lam"           # decodificador escolhido (Figura 2)
NOMES = {   # config -> (posição, plano B, reescrita), na ordem da tabela
    "BRKGA-caixa-chave-bf-lam":       ("por chave (BL/BSSF)", "BF", "sim"),
    "BRKGA-caixa-chave-seguinte-lam": ("por chave (BL/BSSF)", "caixa seguinte", "sim"),
    "BRKGA-caixa-chave-bf-semlam":    ("por chave (BL/BSSF)", "BF", "não"),
    "BRKGA-caixa-chave-nova":         ("por chave (BL/BSSF)", "caixa nova direto", "--"),
}


def num(x, d=2):
    return f"{x:.{d}f}".replace(".", "{,}")


def otimos():
    ex = pd.read_csv(RAIZ / "resultados" / "ampl" / "resultados.csv", sep=";")
    return ex, ex.set_index("instancia")["caixas"]


def tab_tempos():
    t5 = pd.read_csv(TAB / "etapa5.csv", sep=";")
    t6 = pd.read_csv(TAB / "etapa6.csv", sep=";")
    df = t5.merge(t6, on=["Inst.", "Ótimo"])
    linhas = []
    for _, r in df.iterrows():
        marca = r"$^\ast$" if r["Ótimo"] > r["LB"] else ""
        destaque = r["Inst."] in (48, 53, 55)
        cel = [f"{r['Inst.']}{marca}", str(r["W=H"]), r["Tipo"], str(r["D(%)"]),
               str(r["LB"]), str(r["UB guloso"]), str(r["Ótimo"]),
               num(r["Exato T(s)"]), str(r["Cortes"]), str(r["#OPP"]),
               num(r["BRKGA %ót."], 0), num(r["BRKGA T.melhor(s)"], 3)]
        if destaque:
            cel = [r"\textbf{" + c + "}" for c in cel]
        linhas.append(" & ".join(cel) + r" \\")
    tot = (r"\midrule \multicolumn{7}{l}{\textbf{Total / média}} & "
           f"\\textbf{{{num(df['Exato T(s)'].sum(), 1)}}} & {df['Cortes'].sum()} & "
           f"{df['#OPP'].sum()} & {num(df['BRKGA %ót.'].mean(), 1)} & "
           f"{num(df['BRKGA T.melhor(s)'].mean(), 3)} \\\\")
    (OUT / "tab_tempos.tex").write_text("\n".join(linhas) + "\n" + tot + "\n")


def tab_resumo():
    """Resumo por método, calculado sobre as EXECUÇÕES brutas (não sobre médias por instância)."""
    ex, otimo = otimos()
    te = ex["tempo_ampl"]
    L = [f"Exato, AMPL & {len(ex)} (1/inst.) & {(ex['status'] == 'otimo').sum()}/64 (provado) & "
         f"100 & -- & {num(te.mean())} ({num(te.max())}) & {num(te.sum(), 1)} \\\\"]
    d = pd.read_csv(META / ARQ_META, sep=";")
    d = d[d["config"] == ESCOLHIDA].copy()
    d["ok"] = d["caixas"] == d["instancia"].map(otimo)
    n_sem = d.groupby("instancia")["semente"].nunique().max()
    inst_ok = d.groupby("instancia")["ok"].any().sum()
    L.append(f"BRKGA + decodificador & {len(d)} ({n_sem}/inst.) & {inst_ok}/64 & "
             f"{num(100 * d['ok'].mean(), 1)} & {num(d['tempo_melhor'].mean(), 3)} "
             f"({num(d['tempo_melhor'].max(), 2)}) & {num(d['tempo_total'].mean(), 2)} "
             f"({num(d['tempo_total'].max(), 2)}) & "
             f"{num(d.groupby('instancia')['tempo_total'].mean().sum(), 1)} \\\\")   # 1 passada: média das sementes
    (OUT / "tab_resumo.tex").write_text("\n".join(L) + "\n")


def tab_variantes():
    _, otimo = otimos()
    df = pd.read_csv(META / ARQ_META, sep=";")
    df["ok"] = df["caixas"] == df["instancia"].map(otimo)
    L = []
    for cfg, (pos, pb, lam) in NOMES.items():
        d = df[df["config"] == cfg]
        d48 = d[d["instancia"] == "2kdc48"]
        falhas = d.loc[~d["ok"], "instancia"].nunique()
        cel = [pb, lam, num(100 * d["ok"].mean(), 1), num(100 * d48["ok"].mean(), 0),
               str(falhas), num(d["tempo_melhor"].mean(), 3),
               f"{num(100 * d['pb_outra'].mean(), 0)}\\% / {num(100 * d['pb_nova'].mean(), 0)}\\%"]
        if cfg == ESCOLHIDA:
            cel = [r"\textbf{" + c + "}" for c in cel]
            cel[0] = cel[0] + r" \checkmark"
        L.append(" & ".join(cel) + r" \\")
    (OUT / "tab_variantes.tex").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tab_tempos()
    tab_resumo()
    tab_variantes()
    print("tabelas em", OUT)
