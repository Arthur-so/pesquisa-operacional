"""Convergência agregada usada no artigo: a mesma figura da apresentação (conv_agregada.png de
graficos_final.py), com o eixo y descrevendo o que a curva mede: o instante da última melhora da
função de avaliação (coluna tempo_melhor), nas execuções que terminaram no número ótimo de contêineres.

Entradas: resultados/meta/final_5s_100.csv, resultados/ampl/resultados.csv
Saída:    artigo/figuras/conv_agregada_artigo.png
Uso:      python scripts/conv_agregada_artigo.py
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
LIMITE, PISO = 5.0, 1e-3
AZUL = "#257de0"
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


def tempos():
    ot = {r["instancia"]: int(r["caixas"])
          for r in csv.DictReader(open(RAIZ / "resultados/ampl/resultados.csv"), delimiter=";")}
    t = []
    for r in csv.DictReader(open(RAIZ / "resultados/meta/final_5s_100.csv"), delimiter=";"):
        ok = int(r["caixas"]) == ot[r["instancia"]]
        t.append(max(float(r["tempo_melhor"]), PISO) if ok else np.inf)
    return np.array(t)


def figura(t_ot):
    ts = np.logspace(-3, np.log10(LIMITE), 300)
    frac = [(t_ot <= t).mean() * 100 for t in ts]
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.plot(ts, frac, color=AZUL, lw=2)
    for t in (0.1, 1.0, 5.0):
        f = (t_ot <= t).mean() * 100
        ax.plot([t], [f], "o", color=AZUL, ms=6, mec="white", mew=1.5)
        ax.annotate(f"{f:.1f}".replace(".", ",") + f" % até {str(t).replace('.', ',')} s", (t, f),
                    textcoords="offset points", xytext={0.1: (6, -14), 1.0: (-8, 6), 5.0: (-6, -16)}[t],
                    ha={0.1: "left", 1.0: "right", 5.0: "right"}[t], fontsize=8, color=TINTA)
    ax.set_xscale("log")
    ax.set_xlim(PISO, LIMITE * 1.05)
    ax.set_ylim(0, 102)
    ax.set_xlabel("tempo (s, escala log)")
    ax.set_ylabel("% das execuções que já\nencontraram a solução final")
    eixos(ax)
    fig.tight_layout()
    saida = RAIZ / "artigo" / "figuras" / "conv_agregada_artigo.png"
    fig.savefig(saida, dpi=200)
    plt.close(fig)
    print("figura:", saida)


if __name__ == "__main__":
    figura(tempos())
