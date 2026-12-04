"""Convergência agregada do BRKGA com as duas medidas de tempo.

  - instante em que a execução atinge pela primeira vez o número ótimo de contêineres
    (calculado a partir da coluna conv = "t:v t:v ...", com bins = ceil(v) - 1);
  - instante da última melhora da função de avaliação (coluna tempo_melhor), que inclui
    as melhoras só do desempate.

Entradas: resultados/meta/final_5s_100.csv, resultados/ampl/resultados.csv
Saída:    resultados/figuras/final/conv_agregada_otimo.png e as estatísticas no terminal
Uso:      python scripts/conv_agregada_otimo.py
"""
import csv
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
FIG = RAIZ / "resultados" / "figuras" / "final"
LIMITE, PISO = 5.0, 1e-3
AZUL, LARANJA = "#257de0", "#f47230"
TINTA, TINTA2, GRADE = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "text.color": TINTA, "axes.labelcolor": TINTA})


def primeiro_otimo(conv, otimo):
    for par in conv.split():
        t, v = map(float, par.split(":"))
        if math.ceil(v - 1e-12) - 1 <= otimo:
            return t
    return math.inf


def dados():
    ot = {r["instancia"]: int(r["caixas"])
          for r in csv.DictReader(open(RAIZ / "resultados/ampl/resultados.csv"), delimiter=";")}
    rows = list(csv.DictReader(open(RAIZ / "resultados/meta/final_5s_100.csv"), delimiter=";"))
    t_first, t_last, inst = [], [], []
    for r in rows:
        ok = int(r["caixas"]) == ot[r["instancia"]]
        t_first.append(primeiro_otimo(r["conv"], ot[r["instancia"]]) if ok else math.inf)
        t_last.append(float(r["tempo_melhor"]) if ok else math.inf)
        inst.append(r["instancia"])
    return np.array(t_first), np.array(t_last), inst


def resumo(nome, t, inst):
    okt = t[np.isfinite(t)]
    print(f"[{nome}] mediana {np.median(okt):.3f} s | p90 {np.quantile(okt, .9):.3f} | p99 {np.quantile(okt, .99):.3f}"
          f" | máx {okt.max():.3f} | <=0,001 s {100 * (t <= PISO).mean():.1f}% | <=0,1 s {100 * (t <= .1).mean():.1f}%"
          f" | <=1 s {100 * (t <= 1).mean():.1f}%")
    dep = defaultdict(int)
    for x, i in zip(t, inst):
        if 1 < x < math.inf:
            dep[i] += 1
    print(f"   depois de 1 s: {sum(dep.values())} execuções em {dict(sorted(dep.items()))}")


def eixos(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TINTA2)
    ax.tick_params(colors=TINTA2, labelcolor=TINTA2)
    ax.grid(True, color=GRADE, lw=0.6)
    ax.set_axisbelow(True)


def figura(t_first, t_last):
    ts = np.logspace(-3, np.log10(LIMITE), 400)
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.plot(ts, [(t_first <= t).mean() * 100 for t in ts], color=AZUL, lw=2,
            label="atingiu o número ótimo de contêineres")
    ax.plot(ts, [(t_last <= t).mean() * 100 for t in ts], color=LARANJA, lw=1.6, ls="--",
            label="encontrou a solução final (última melhora)")
    linhas = []
    for t, rot in ((PISO, "na população inicial"), (0.1, "até 0,1 s"), (1.0, "até 1 s")):
        f = (t_first <= t).mean() * 100
        if t > PISO:
            ax.plot([t], [f], "o", color=AZUL, ms=5, mec="white", mew=1.2)
        linhas.append(f"{f:.1f}".replace(".", ",") + f" % {rot}")
    ax.text(0.02, 0.70, "número ótimo de contêineres:\n" + "\n".join(linhas), transform=ax.transAxes,
            fontsize=8, color=AZUL, va="top")
    ax.set_xscale("log")
    ax.set_xlim(PISO, LIMITE * 1.05)
    ax.set_ylim(0, 102)
    ax.set_xlabel("tempo (s, escala log)")
    ax.set_ylabel("% das 6 400 execuções")
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    eixos(ax)
    fig.tight_layout()
    saida = FIG / "conv_agregada_otimo.png"
    fig.savefig(saida, dpi=200)
    plt.close(fig)
    print("figura:", saida)


if __name__ == "__main__":
    tf, tl, inst = dados()
    resumo("1º instante com o nº ótimo de contêineres", tf, inst)
    resumo("última melhora", tl, inst)
    figura(tf, tl)
