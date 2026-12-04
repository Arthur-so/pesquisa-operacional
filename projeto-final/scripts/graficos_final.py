"""Gráficos e tabelas do experimento final (BRKGA, 64 inst. x 100 sementes x 5 s).

Entradas:
  resultados/meta/final_5s_100.csv   execuções do BRKGA (coluna conv = "t:v t:v ...")
  resultados/ampl/resultados.csv     número ótimo de bins (modelo do artigo-base resolvido até o ótimo)
  resultados/artigo_base/tempos_artigo.csv  tempos do exato publicados no artigo-base
                                     (Tabelas 2 e 3, "melhor configuração")
  resultados/tabelas/etapa5.csv      dados das instâncias (W, tipo, densidade, LB)
Saídas (resultados/figuras/final/ e docs/resultados_finais/):
  conv_instancias.png   curvas de convergência das 100 sementes em 3 instâncias
  conv_agregada.png     % das execuções que já acharam o ótimo, ao longo do tempo
  boxplot_tempos.png    tempos por instância: exato x BRKGA
  perf_profile.png      performance profile (tempo até o ótimo)
  caixas_53_brkga.png   desenho dos bins da instância 53 (BRKGA)
  tab_instancias.tex, tab_resumo.tex, numeros.tex
Uso: .venv/bin/python scripts/graficos_final.py
"""
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from bppc.instance import load  # noqa: E402
from bppc.plot import plot_solution  # noqa: E402
from bppc.solution import read_solution, verify  # noqa: E402

FIG = RAIZ / "resultados" / "figuras" / "final"
DOC = RAIZ / "docs" / "resultados_finais"
LIMITE = 5.0
PISO = 1e-3                          # resolução do relógio gravado (0,001 s)
AZUL, LARANJA = "#257de0", "#f47230"   # paleta categórica validada, slots 1 e 2
TINTA, TINTA2, GRADE = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
                     "text.color": TINTA, "axes.labelcolor": TINTA})


def eixos(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TINTA2)
    ax.tick_params(colors=TINTA2, labelcolor=TINTA2)
    ax.grid(True, color=GRADE, lw=0.6)
    ax.set_axisbelow(True)


def num(x, d=2):
    return f"{x:.{d}f}".replace(".", "{,}")


def dados():
    d = pd.read_csv(RAIZ / "resultados/meta/final_5s_100.csv", sep=";")
    ex = pd.read_csv(RAIZ / "resultados/ampl/resultados.csv", sep=";").set_index("instancia")
    t5 = pd.read_csv(RAIZ / "resultados/tabelas/etapa5.csv", sep=";")
    t5["instancia"] = t5["Inst."].map(lambda k: f"2kdc{k:02d}")
    t5 = t5.set_index("instancia")
    art = pd.read_csv(RAIZ / "resultados/artigo_base/tempos_artigo.csv", sep=";")
    ex["tempo_artigo"] = pd.Series(art["t_melhor"].values, index=art["inst"].map(lambda k: f"2kdc{k:02d}"))
    d["otimo"] = d["instancia"].map(ex["caixas"])
    d["ok"] = d["caixas"] == d["otimo"]
    # tempo até achar o ótimo (infinito se não achou)
    d["t_ot"] = np.where(d["ok"], d["tempo_melhor"].clip(lower=PISO), np.inf)
    return d, ex, t5


def curva(conv: str):
    """lista de (tempo, valor) das melhoras."""
    pts = [tuple(map(float, p.split(":"))) for p in str(conv).split()]
    return pts


def fig_conv_instancias(d, ex):
    lb = d.groupby("instancia")["LB"].first()
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.6), sharex=True)
    for ax, nome in zip(axs.flat, ["2kdc48", "2kdc29", "2kdc53"]):
        dd = d[d["instancia"] == nome]
        ot, l = int(ex.loc[nome, "caixas"]), int(lb[nome])
        tit = (f"{nome[4:]}: ótimo = LB = {ot}\n(para ao achar)" if ot == l
               else f"{nome[4:]}: ótimo {ot} > LB {l}\n(roda até 5 s)")
        ax.axhspan(ot, ot + 1, color=AZUL, alpha=0.07, lw=0)
        ax.text(1.15e-3, ot + 0.97, f"faixa do ótimo ({ot} bins)", va="top", ha="left", fontsize=7.5,
                color=TINTA2)
        vmax = []
        for _, r in dd.iterrows():
            pts = [p for p in curva(r["conv"]) if p[0] >= PISO] or curva(r["conv"])[-1:]
            t = [max(p[0], PISO) for p in pts] + [r["tempo_total"]]
            v = [p[1] for p in pts] + [pts[-1][1]]
            vmax.append(v[0])
            ax.step(t, v, where="post", color=AZUL if r["ok"] else LARANJA,
                    lw=0.7 if r["ok"] else 1.2, alpha=0.3 if r["ok"] else 1.0, zorder=3 if not r["ok"] else 2)
        ax.set_ylim(ot - 0.05, max(ot + 1.1, np.percentile(vmax, 95) + 0.05))
        ax.set_xscale("log")
        ax.set_xlim(PISO, LIMITE * 1.05)
        ax.set_title(tit, loc="left")
        eixos(ax)
    for ax in axs:
        ax.set_xlabel("tempo (s, escala log)")
    axs[0].set_ylabel("valor da melhor solução\n(bins + desempate)")
    fig.tight_layout()
    fig.savefig(FIG / "conv_instancias.png", dpi=200)
    plt.close(fig)


def fig_conv_agregada(d):
    ts = np.logspace(-3, np.log10(LIMITE), 300)
    frac = [(d["t_ot"] <= t).mean() * 100 for t in ts]
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.plot(ts, frac, color=AZUL, lw=2)
    for t in (0.1, 1.0, 5.0):
        f = (d["t_ot"] <= t).mean() * 100
        ax.plot([t], [f], "o", color=AZUL, ms=6, mec="white", mew=1.5)
        ax.annotate(f"{num(f, 1).replace('{,}', ',')} % até {str(t).replace('.', ',')} s", (t, f),
                    textcoords="offset points", xytext={0.1: (6, -14), 1.0: (-8, 6), 5.0: (-6, -16)}[t],
                    ha={0.1: "left", 1.0: "right", 5.0: "right"}[t], fontsize=8, color=TINTA)
    ax.set_xscale("log")
    ax.set_xlim(PISO, LIMITE * 1.05)
    ax.set_ylim(0, 102)
    ax.set_xlabel("tempo (s, escala log)")
    ax.set_ylabel("% das execuções\nque já acharam o ótimo")
    eixos(ax)
    fig.tight_layout()
    fig.savefig(FIG / "conv_agregada.png", dpi=200)
    plt.close(fig)


def fig_boxplot(d, ex):
    g = d.groupby("instancia")
    series = [ex["tempo_artigo"].clip(lower=PISO).values, g["tempo_melhor"].mean().clip(lower=PISO).values]
    nomes = ["Exato (artigo-base)\n(até provar o ótimo)", "BRKGA\n(até a melhor solução,\nmédia das 100 sementes)"]
    cores = [AZUL, LARANJA]
    fig, ax = plt.subplots(figsize=(6.0, 3.4))
    bp = ax.boxplot(series, patch_artist=True, widths=0.45, showfliers=False,
                    medianprops=dict(color=TINTA, lw=1.5),
                    whiskerprops=dict(color=TINTA2), capprops=dict(color=TINTA2))
    rng = np.random.default_rng(0)
    for k, (b, c, v) in enumerate(zip(bp["boxes"], cores, series), start=1):
        b.set_facecolor(c); b.set_alpha(0.35); b.set_edgecolor(c)
        ax.scatter(k + rng.uniform(-0.15, 0.15, len(v)), v, s=14, color=c, edgecolor="white", lw=0.6, zorder=3)
    ax.set_xticks([1, 2], nomes)
    ax.set_yscale("log")
    ax.set_ylabel("tempo por instância (s, escala log)")
    eixos(ax)
    fig.tight_layout()
    fig.savefig(FIG / "boxplot_tempos.png", dpi=200)
    plt.close(fig)


def fig_perf_profile(d, ex):
    t_ex = ex["tempo_artigo"].clip(lower=PISO)
    t_br = d.groupby("instancia")["t_ot"].median()          # mediana das 100 sementes
    T = pd.DataFrame({"Exato": t_ex, "BRKGA": t_br})
    melhor = T.min(axis=1)
    R = T.div(melhor, axis=0)
    taus = np.logspace(0, np.log10(R.replace(np.inf, np.nan).max().max() * 1.2), 400)
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    for m, c, ls in (("Exato", AZUL, "-"), ("BRKGA", LARANJA, "--")):
        rho = [(R[m] <= t).mean() for t in taus]
        ax.step(taus, rho, where="post", color=c, lw=2, ls=ls, label=m)
    ax.set_xscale("log")
    ax.set_ylim(0, 1.03)
    ax.set_xlabel(r"$\tau$ (quantas vezes o tempo do mais rápido, escala log)")
    ax.set_ylabel(r"fração das instâncias $\rho(\tau)$")
    ax.text(1.08, 0.75, "BRKGA", fontsize=8, color=TINTA, va="top")
    ax.text(4.2, 0.42, "Exato (artigo-base)", fontsize=8, color=TINTA, va="bottom")
    ax.legend(frameon=False, loc="lower right")
    eixos(ax)
    fig.tight_layout()
    fig.savefig(FIG / "perf_profile.png", dpi=200)
    plt.close(fig)
    return (R["BRKGA"] == 1).sum(), (R["Exato"] == 1).sum()


def fig_caixas():
    inst = load(53)
    sol = read_solution(FIG / "2kdc53_brkga.sol")
    ok, nb, erros = verify(inst, sol)
    assert ok, erros
    plot_solution(inst, sol, FIG / "caixas_53_brkga.png", titulo=f"2kdc53 — BRKGA (semente 1): {nb} bins")


def tabelas(d, ex, t5):
    g = d.groupby("instancia")
    linhas = []
    for nome in sorted(d["instancia"].unique()):
        dd = g.get_group(nome)
        r5 = t5.loc[nome]
        ot, lb = ex.loc[nome, "caixas"], int(r5["LB"])
        marca = r"$^\ast$" if ot > lb else ""
        cel = [f"{int(r5['Inst.'])}{marca}", str(r5["W=H"]), r5["Tipo"], str(r5["D(%)"]), str(lb), str(ot),
               num(ex.loc[nome, "tempo_artigo"]), f"{int(dd['ok'].sum())}",
               num(dd["tempo_melhor"].mean(), 3), num(dd["tempo_melhor"].max(), 2), num(dd["tempo_total"].mean(), 2)]
        if not dd["ok"].all():
            cel = [r"\textbf{" + c + "}" for c in cel]
        linhas.append(" & ".join(cel) + r" \\")
    (DOC / "tab_instancias.tex").write_text("\n".join(linhas) + "\n")

    te = ex["tempo_artigo"]
    gm = g["tempo_total"].mean()
    res = [
        f"Exato (artigo-base) & 64 (1/inst.) & 64/64 & 100 & -- & {num(te.mean())} ({num(te.max())}) & {num(te.sum(), 1)} \\\\",
        f"BRKGA & {len(d)} (100/inst.) & {g['ok'].any().sum()}/64 & {num(100 * d['ok'].mean(), 2)} & "
        f"{num(d['tempo_melhor'].mean(), 3)} ({num(d['tempo_melhor'].max(), 2)}) & "
        f"{num(d['tempo_total'].mean(), 2)} ({num(d['tempo_total'].max(), 2)}) & {num(gm.sum(), 1)} \\\\",
    ]
    (DOC / "tab_resumo.tex").write_text("\n".join(res) + "\n")

    falhas = d[~d["ok"]]
    q = d.loc[d["ok"], "tempo_melhor"].quantile([0.5, 0.9, 0.99])
    ate = {t: 100 * (d["t_ot"] <= t).mean() for t in (0.1, 1.0)}
    nums = {
        "nExec": len(d), "nValidas": int(d["valida"].sum()), "pctOtimo": num(100 * d["ok"].mean(), 2),
        "nFalhas": len(falhas), "instFalhas": ", ".join(sorted(falhas["instancia"].str[4:].unique())),
        "tMedMelhor": num(d["tempo_melhor"].mean(), 3), "tMediana": num(q[0.5], 3), "tPnoventa": num(q[0.9], 2),
        "tPnoventanove": num(q[0.99], 2), "tMaxOk": num(d.loc[d["ok"], "tempo_melhor"].max(), 2),
        "pctUmDecimo": num(ate[0.1], 1), "pctUm": num(ate[1.0], 1),
        "nDepoisUm": int(((d["t_ot"] > 1.0) & d["ok"]).sum()),
        "instDepoisUm": ", ".join(sorted(d.loc[(d["t_ot"] > 1.0) & d["ok"], "instancia"].str[4:].unique())),
        "passada": num(gm.sum(), 1), "horasMaquina": num(d["tempo_total"].sum() / 3600, 1),
        "nAteLimite": int((gm > LIMITE - 0.1).sum()),
        "exTotal": num(te.sum(), 1), "exMax": num(te.max(), 1),
    }
    (DOC / "numeros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in nums.items()))
    return nums


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    DOC.mkdir(parents=True, exist_ok=True)
    d, ex, t5 = dados()
    fig_conv_instancias(d, ex)
    fig_conv_agregada(d)
    fig_boxplot(d, ex)
    pp = fig_perf_profile(d, ex)
    fig_caixas()
    n = tabelas(d, ex, t5)
    print("perf profile: BRKGA mais rápido em", pp[0], "| exato mais rápido em", pp[1])
    R = pd.DataFrame({"E": ex["tempo_artigo"].clip(lower=PISO), "B": d.groupby("instancia")["t_ot"].median()})
    print("razao max exato/min:", (R["E"] / R.min(axis=1)).max(), "| razao max brkga/min:", (R["B"] / R.min(axis=1)).max())
    for k, v in n.items():
        print(k, "=", v)
