// =====================================================================
//  main do RKO adaptado para o 2BPPC.
//  Baseado em RKO_Cpp_v2.0/Program/src/Main/main.cpp (Chaves et al., 2025).
//  Os arquivos genéricos do RKO (Data.h, Method.h, QLearning.h, MH/*.h)
//  são incluídos SEM modificação; só trocamos o Problem.h.
//
//  Diferenças em relação ao main original:
//   1. semente pela linha de comando, e cada thread é semeada (no original,
//      `private(rng)` cria cópias com a semente padrão do mt19937);
//   2. parada ao atingir o LB (ótimo provado), além do tempo;
//   3. arquivo de configuração e variante do decodificador por argumento;
//   4. saída numa linha "RESULTADO ..." + arquivo de solução (item caixa x y).
//
//  Uso: rko_bppc <instancia> --tempo T --semente S --conf arq.conf
//                [--escolha ff|bf|chave] [--posic bssf|bl]
//                [--aval caixas|desempate] [--sol arquivo.sol]
//  (rodar de dentro de meta/, pois o RKO lê config/Parameters*.txt)
// =====================================================================
#include <sys/time.h>
#include <math.h>
#include <cstring>
#include <ctime>
#include <iostream>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <vector>
#include <string.h>
#include <algorithm>
#include <utility>
#include <numeric>
#include <map>
#include <limits>
#include <random>
#include <chrono>
#include <iomanip>
#include <sstream>
#include <fstream>
#include <omp.h>
#include <atomic>
#include <string>

#include "Data.h"

thread_local std::mt19937 rng;      // um gerador por thread (semeado em main)
std::atomic<bool> stop_execution(false);
std::vector<TSol> pool;

#include "Problem_2BPPC.h"
#include "Output.h"
#include "Method.h"
#include "QLearning.h"
#include "MH/BRKGA.h"
#include "MH/SA.h"
#include "MH/GRASP.h"
#include "MH/ILS.h"
#include "MH/VNS.h"
#include "MH/PSO.h"
#include "MH/GA.h"
#include "MH/BRKGA_CS.h"
#include "MH/LNS.h"
#include "MH/IPR.h"
#include "MH/MultiStart.h"

static const char *arg(int argc, char **argv, const char *nome, const char *padrao)
{
    for (int i = 2; i + 1 < argc; i++)
        if (strcmp(argv[i], nome) == 0) return argv[i + 1];
    return padrao;
}

int main(int argc, char *argv[])
{
    if (argc < 2) {
        printf("uso: %s <instancia> --tempo T --semente S --conf arq.conf "
               "[--escolha ff|bf|chave|caixa] [--posic chave4|bl|br|bssf|baf|chave] [--aval caixas|desempate] "
               "[--planob bf|seguinte|nova] [--lamarck 1|0] [--sol saida.sol] [--teste-lamarck N] "
               "[--teste-espelho N]\n",
               argv[0]);
        return 1;
    }
    char nameInstance[256];
    strncpy(nameInstance, argv[1], 255);
    TRunData runData;
    runData.MAXTIME = atoi(arg(argc, argv, "--tempo", "10"));
    unsigned semente = (unsigned)atol(arg(argc, argv, "--semente", "1"));
    const char *conf = arg(argc, argv, "--conf", "config/brkga.conf");
    std::string esc = arg(argc, argv, "--escolha", "ff");      // padrão: caixa por FF
    std::string pos = arg(argc, argv, "--posic", "chave4");    // padrão: a chave escolhe BL/BR/BSSF/BAF
    std::string ava = arg(argc, argv, "--aval", "desempate");
    const char *arqSol = arg(argc, argv, "--sol", "");
    std::string pb = arg(argc, argv, "--planob", "bf");
    int lam = atoi(arg(argc, argv, "--lamarck", "1"));
    int nTeste = atoi(arg(argc, argv, "--teste-lamarck", "0"));
    int nEspelho = atoi(arg(argc, argv, "--teste-espelho", "0"));

    g_cfg.escolha = (esc == "bf") ? BF : (esc == "chave") ? CHAVE : (esc == "caixa") ? CAIXA : FF;
    g_cfg.posic = (pos == "bl") ? BL : (pos == "br") ? BR : (pos == "baf") ? BAF
                : (pos == "chave") ? PCHAVE : (pos == "chave4") ? PCHAVE4 : BSSF;
    g_cfg.aval = (ava == "caixas") ? SO_CAIXAS : DESEMPATE;
    g_cfg.planob = (pb == "seguinte") ? PB_SEGUINTE : (pb == "nova") ? PB_NOVA : PB_BF;
    g_cfg.lamarck = (lam != 0);
    if (g_cfg.posic == PCHAVE && g_cfg.escolha != CAIXA) {
        printf("ERRO: --posic chave só existe com --escolha caixa\n"); return 1;
    }
    if (g_cfg.posic == PCHAVE4 && (g_cfg.escolha == CAIXA || g_cfg.escolha == CHAVE)) {
        printf("ERRO: --posic chave4 só existe com --escolha ff ou bf\n"); return 1;
    }

    // ----- metaheurísticas e parâmetros do arquivo de configuração -----
    #define TOTAL_MH 11
    const char *all_algorithms[TOTAL_MH] = {
        "BRKGA", "SA", "GRASP", "ILS", "VNS", "PSO", "GA", "LNS", "BRKGA-CS", "MultiStart", "IPR"};
    void (*all_functions[TOTAL_MH])(const TRunData &, const TProblemData &) = {
        BRKGA, SA, GRASP, ILS, VNS, PSO, GA, LNS, BRKGA_CS, MultiStart, IPR};
    #define MAX_MH 100
    void (*functions_MH[MAX_MH])(const TRunData &, const TProblemData &);
    const char *algorithms[MAX_MH];
    int NUM_MH = 0;

    FILE *fileConf = fopen(conf, "r");
    if (!fileConf) { printf("\nERRO: %s não encontrado\n", conf); exit(1); }
    char line[250];
    runData.MAXRUNS = 1; runData.debug = 0; runData.control = 0;
    runData.strategy = 1; runData.restart = 1; runData.sizePool = 10;
    while (fgets(line, sizeof(line), fileConf)) {
        line[strcspn(line, "\r\n")] = '\0';
        for (int i = 0; i < TOTAL_MH; ++i)
            if (strcmp(line, all_algorithms[i]) == 0) {
                functions_MH[NUM_MH] = all_functions[i];
                algorithms[NUM_MH] = all_algorithms[i];
                NUM_MH++;
            }
        if (strncmp(line, "control", 7) == 0) sscanf(line, "control %d", &runData.control);
        else if (strncmp(line, "strategy", 8) == 0) sscanf(line, "strategy %d", &runData.strategy);
        else if (strncmp(line, "restart", 7) == 0) sscanf(line, "restart %f", &runData.restart);
        else if (strncmp(line, "sizePool", 8) == 0) sscanf(line, "sizePool %d", &runData.sizePool);
    }
    fclose(fileConf);
    if (NUM_MH == 0) { printf("\nERRO: nenhuma metaheurística em %s\n", conf); exit(1); }

    TProblemData data;
    ReadData(nameInstance, data);
    const int tempoMax = runData.MAXTIME;     // MAXTIME vira 0 se o alvo for atingido
    g_runData = &runData;

    // ---------------- teste do espelho: todos em BR == espelho de todos em BL ----------------
    // Para N ordens aleatórias, decodifica com todos os itens em BL e depois em BR. Confere se a
    // nota é igual e se cada item ficou na mesma caixa, na mesma altura e na posição espelhada
    // (x_BR = W - x_BL - w). Confirma que o BR está implementado como o espelho exato do BL.
    if (nEspelho > 0) {
        if (g_cfg.escolha != FF && g_cfg.escolha != BF) { printf("ERRO: --teste-espelho exige ff ou bf\n"); return 1; }
        rng.seed(semente);
        int iguais = 0;
        const int posOrig = g_cfg.posic;
        for (int t = 0; t < nEspelho; t++) {
            std::vector<double> rk(2 * data.nItems);
            for (double &v : rk) v = randomico(0, 1);
            std::vector<Posicao> sl, sr;
            g_cfg.posic = BL; double ol = Decodifica(rk, data, &sl);
            g_cfg.posic = BR; double orr = Decodifica(rk, data, &sr);
            bool igual = (ol == orr) && sl.size() == sr.size();
            for (size_t q = 0; igual && q < sl.size(); q++)
                igual = sl[q].item == sr[q].item && sl[q].caixa == sr[q].caixa && sl[q].y == sr[q].y &&
                        sr[q].x == data.W - sl[q].x - data.w[sl[q].item];
            iguais += igual;
        }
        g_cfg.posic = posOrig;
        printf("TESTE_ESPELHO %s escolha=%s N=%d espelhos_exatos=%d\n", nameInstance, esc.c_str(),
               nEspelho, iguais);
        return (iguais == nEspelho) ? 0 : 2;
    }

    // ------------- modo de teste da reescrita lamarckiana (modo CAIXA) -------------
    // Decodifica N vetores aleatórios COM reescrita; decodifica de novo o vetor reescrito
    // SEM reescrita e confere se a solução é idêntica (caixas e posições) e se, na 2a vez,
    // nenhum item precisou do plano B para ir a outra caixa aberta.
    if (nTeste > 0) {
        if (g_cfg.escolha != CAIXA) { printf("ERRO: --teste-lamarck exige --escolha caixa\n"); return 1; }
        rng.seed(semente);
        int iguais = 0, semOutra = 0;
        EstatPlanoB tot1, tot2;
        for (int t = 0; t < nTeste; t++) {
            std::vector<double> rk(data.n);
            for (double &v : rk) v = randomico(0, 1);
            std::vector<Posicao> s1, s2;
            EstatPlanoB e1, e2;
            double o1 = DecodificaCaixa(rk, data, &s1, true, &e1);
            std::vector<double> rk2 = rk;
            double o2 = DecodificaCaixa(rk2, data, &s2, false, &e2);
            bool igual = (o1 == o2) && s1.size() == s2.size();
            for (size_t q = 0; igual && q < s1.size(); q++)
                igual = s1[q].item == s2[q].item && s1[q].caixa == s2[q].caixa &&
                        s1[q].x == s2[q].x && s1[q].y == s2[q].y;
            iguais += igual;
            semOutra += (e2.outra == 0);
            tot1.itens += e1.itens; tot1.outra += e1.outra; tot1.nova += e1.nova;
            tot2.itens += e2.itens; tot2.outra += e2.outra; tot2.nova += e2.nova;
        }
        printf("TESTE_LAMARCK %s planob=%s N=%d iguais=%d sem_planob_outra_na_2a=%d "
               "1a: outra=%.1f%% nova=%.1f%% | 2a: outra=%.1f%% nova=%.1f%%\n",
               nameInstance, pb.c_str(), nTeste, iguais, semOutra,
               100.0 * tot1.outra / tot1.itens, 100.0 * tot1.nova / tot1.itens,
               100.0 * tot2.outra / tot2.itens, 100.0 * tot2.nova / tot2.itens);
        return (iguais == nTeste) ? 0 : 2;
    }

    // ------------------------------ execução ------------------------------
    rng.seed(semente);
    double start_time = get_time_in_seconds(), end_time = start_time;
    g_start_time = start_time;
    stop_execution.store(false);

    pool.clear();
    pool.resize(runData.sizePool);
    CreatePoolSolutions(data, runData.sizePool);

    omp_set_num_threads(NUM_MH);
    #pragma omp parallel shared(pool, stop_execution)
    {
        // cada thread com sua própria semente (reprodutível dada a semente)
        rng.seed(semente * 1000003u + 7919u * (omp_get_thread_num() + 1));
        while (end_time - start_time < tempoMax && !g_alvo.load()) {
            stop_execution.store(false);
            #pragma omp for
            for (int i = 0; i < NUM_MH; ++i) {
                #pragma omp cancellation point for
                functions_MH[i](runData, data);
                stop_execution.store(true);
                #pragma omp cancel for
            }
            #pragma omp single
            {
                end_time = get_time_in_seconds();
                if (end_time - start_time < tempoMax && !g_alvo.load())
                    CreatePoolSolutions(data, runData.sizePool);
            }
        }
    }
    end_time = get_time_in_seconds();

    // ------------------------------ saída ---------------------------------
    std::vector<Posicao> sol;
    double ofv = (g_cfg.escolha == CAIXA) ? DecodificaCaixa(g_best_rk, data, &sol, false, nullptr)
                                          : Decodifica(g_best_rk, data, &sol);
    const long pbItens = std::max(1L, g_pb_itens.load());
    int caixas = 0;
    for (auto &p : sol) caixas = std::max(caixas, p.caixa + 1);
    std::string mhs;
    for (int i = 0; i < NUM_MH; i++) { if (i) mhs += "+"; mhs += algorithms[i]; }
    printf("RESULTADO %s semente=%u caixas=%d ofv=%.6f LB=%d tempo_melhor=%.3f "
           "tempo_total=%.3f alvo=%d mh=%s escolha=%s posic=%s aval=%s planob=%s lamarck=%s "
           "pb_outra=%s pb_nova=%s\n",
           nameInstance, semente, caixas, ofv, data.LB, g_best_time, end_time - start_time,
           (int)g_alvo.load(), mhs.c_str(), esc.c_str(), pos.c_str(), ava.c_str(),
           (g_cfg.escolha == CAIXA) ? pb.c_str() : "-",
           (g_cfg.escolha == CAIXA) ? (g_cfg.lamarck ? "1" : "0") : "-",
           (g_cfg.escolha == CAIXA) ? std::to_string((double)g_pb_outra.load() / pbItens).c_str() : "-",
           (g_cfg.escolha == CAIXA) ? std::to_string((double)g_pb_nova.load() / pbItens).c_str() : "-");
    printf("CONVERGENCIA");                  // cada melhora: tempo(s):valor
    for (auto &tv : g_conv) printf(" %.3f:%.6f", tv.first, tv.second);
    printf("\n");
    if (arqSol[0]) {
        FILE *f = fopen(arqSol, "w");
        fprintf(f, "# %s caixas=%d mh=%s semente=%u\n", nameInstance, caixas, mhs.c_str(), semente);
        for (auto &p : sol) fprintf(f, "%d %d %d %d\n", p.item + 1, p.caixa + 1, p.x, p.y);
        fclose(f);
    }
    FreeMemoryProblem(data);
    return 0;
}
