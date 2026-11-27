"""
Gera TODOS os efeitos sonoros e as músicas do FUTURAME (assets/sons/).

Direção sonora (versão 2): máquinas de guerra. Em vez de ondas simples de
fliperama, cada som é montado em camadas, como no sound design de jogos:
  ataque (estalo/clique metálico) + corpo (grave com peso) + textura
  (ruído filtrado, ressonâncias metálicas, servos, eletricidade) + cauda
  (reverberação curta de ambiente urbano destruído).
Tudo é sintetizado aqui (nenhum áudio de terceiros): original e livre de
direitos autorais.

    python ferramentas/gerar_sons.py              # gera tudo
    python ferramentas/gerar_sons.py tiro explosao  # só os sons citados

Requisitos: numpy e scipy. Para as músicas em .ogg (bem menores) é preciso o
ffmpeg instalado; sem ele as músicas saem em .wav (o jogo aceita os dois).
"""
import os
import shutil
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
DESTINO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "..", "assets", "sons"))
RNG = np.random.default_rng(2026)


# ===================================================================== DSP
def n_amostras(d):
    return max(1, int(SR * d))


def tempo(d):
    return np.arange(n_amostras(d)) / SR


def ruido(d):
    return RNG.uniform(-1.0, 1.0, n_amostras(d))


def _sos(tipo, fc, ordem=2):
    fc = np.atleast_1d(np.asarray(fc, dtype=float))
    fc = np.clip(fc, 20, SR / 2 - 200)
    wn = fc / (SR / 2)
    return butter(ordem, wn if len(wn) > 1 else wn[0], btype=tipo, output="sos")


def pb(x, fc, ordem=2):          # passa-baixa
    return sosfilt(_sos("lowpass", fc, ordem), x)


def pa(x, fc, ordem=2):          # passa-alta
    return sosfilt(_sos("highpass", fc, ordem), x)


def pf(x, f1, f2, ordem=2):      # passa-faixa
    return sosfilt(_sos("bandpass", (f1, f2), ordem), x)


def env_exp(n, tau):
    """1 -> 0 exponencial (tau em segundos)."""
    return np.exp(-np.arange(n) / SR / max(tau, 1e-4))


def env_adsr(n, a=0.005, d=0.05, s=0.6, r=0.1):
    e = np.full(n, s)
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    na = min(na, n)
    e[:na] = np.linspace(0, 1, na, endpoint=False)
    nd = min(nd, n - na)
    e[na:na + nd] = np.linspace(1, s, nd, endpoint=False)
    nr = min(nr, n)
    if nr:
        e[n - nr:] *= np.linspace(1, 0, nr)
    return e


def fase_de(freq, n):
    """Fase acumulada (0..1) para frequência constante ou curva por amostra."""
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    return np.cumsum(f) / SR


def seno(freq, d):
    n = n_amostras(d)
    return np.sin(2 * np.pi * fase_de(freq, n))


def curva(f0, f1, d, forma=3.0):
    """Frequência que vai de f0 a f1 (forma>1: cai rápido no começo)."""
    n = n_amostras(d)
    p = np.linspace(0, 1, n)
    return f1 + (f0 - f1) * (1 - p) ** forma


def serra(freq, d):
    n = n_amostras(d)
    ph = fase_de(freq, n) % 1.0
    return 2 * ph - 1


def pulso(freq, d, largura=0.5):
    n = n_amostras(d)
    ph = fase_de(freq, n) % 1.0
    return np.where(ph < largura, 1.0, -1.0)


def saturar(x, drive=2.0):
    return np.tanh(x * drive) / np.tanh(drive)


def esmagar(x, bits=8):
    """Leve redução de bits: textura "digital" que casa com pixel art."""
    q = 2 ** (bits - 1)
    return np.round(x * q) / q


def metal(f0, d, tau=0.25, razoes=(1.0, 2.76, 5.40, 8.93, 13.34), ganhos=None):
    """Ressonância metálica (parciais inarmônicas, como placa/viga de aço)."""
    n = n_amostras(d)
    t = np.arange(n) / SR
    ganhos = ganhos or [1.0, 0.7, 0.45, 0.3, 0.2]
    out = np.zeros(n)
    for k, (r, g) in enumerate(zip(razoes, ganhos)):
        fase0 = RNG.uniform(0, 2 * np.pi)
        out += g * np.sin(2 * np.pi * f0 * r * t + fase0) * np.exp(-t / (tau / (1 + 0.6 * k)))
    return out


def clique(d=0.006, fc=3500):
    n = n_amostras(d)
    return pa(ruido(d), fc) * env_exp(n, d / 4)


def baque(f0=140, f1=42, d=0.35, tau=0.12, drive=2.5):
    """Corpo grave com queda de altura (o "peso" de tiros e explosões)."""
    n = n_amostras(d)
    x = np.sin(2 * np.pi * fase_de(curva(f0, f1, d, 4.0), n)) * env_exp(n, tau)
    return saturar(x, drive)


def estalo(d=0.08, f1=900, f2=6000, tau=0.02):
    n = n_amostras(d)
    return pf(ruido(d), f1, f2) * env_exp(n, tau)


_IR = {}


def reverb(x, tam=1.0, mistura=0.25, brilho=5000):
    """Reverberação por convolução com resposta sintética (sala/rua destruída)."""
    chave = (round(tam, 2), brilho)
    ir = _IR.get(chave)
    if ir is None:
        d = 0.25 + 1.4 * tam
        n = n_amostras(d)
        ir = ruido(d) * env_exp(n, 0.12 + 0.45 * tam)
        ir = pb(ir, brilho)
        # primeiras reflexões
        for atraso, g in ((0.011, 0.6), (0.023, 0.45), (0.037, 0.35), (0.053, 0.25)):
            i = int(atraso * SR * (0.6 + tam))
            if i < n:
                ir[i] += g
        ir /= np.sqrt(np.sum(ir ** 2))
        _IR[chave] = ir
    molhado = fftconvolve(x, ir)[: len(x) + len(ir)]
    seco = np.concatenate([x, np.zeros(len(molhado) - len(x))])
    return seco * (1 - mistura) + molhado * mistura * 0.9


def eco(x, atraso=0.18, realim=0.35, vezes=4, brilho=3500):
    n = len(x) + int(atraso * SR * vezes)
    out = np.zeros(n)
    out[: len(x)] += x
    s = x
    for k in range(1, vezes + 1):
        s = pb(s, brilho) * realim
        i = int(atraso * SR * k)
        out[i:i + len(s)] += s
    return out


def mix(*camadas):
    """Soma camadas (sinal, ganho, início em s) com tamanhos diferentes."""
    fim = max(int(ini * SR) + len(sig) for sig, g, ini in camadas)
    out = np.zeros(fim)
    for sig, g, ini in camadas:
        i = int(ini * SR)
        out[i:i + len(sig)] += sig * g
    return out


def pontas(x, entrada_ms=1.5, saida_ms=12):
    x = x.copy()
    a, b = int(SR * entrada_ms / 1000), int(SR * saida_ms / 1000)
    if len(x) > a + b:
        if a:
            x[:a] *= np.linspace(0, 1, a)
        if b:
            x[-b:] *= np.linspace(1, 0, b)
    return x


def aparar(x, limiar=0.0008):
    """Corta o silêncio do fim (economiza memória e evita cortes de canal)."""
    idx = np.where(np.abs(x) > limiar * np.max(np.abs(x)))[0]
    return x[: idx[-1] + 1] if len(idx) else x


def norm(x, pico=0.9):
    m = np.max(np.abs(x))
    return x if m == 0 else x / m * pico


def volume_percebido(x):
    """Maior volume (dB) numa janela de 50 ms: compara sons curtos e longos
    de forma justa (o pico sozinho engana)."""
    w = int(0.05 * SR)
    if len(x) < w:
        return 10 * np.log10(np.mean(x ** 2) + 1e-12)
    c = np.convolve(x ** 2, np.ones(w) / w, "valid")
    return 10 * np.log10(c.max() + 1e-12)


def ajustar_volume(x, alvo_db, teto=0.97):
    """Leva o som ao volume-alvo; se o pico passar do teto, um limitador suave
    segura só os picos (sem distorcer o resto)."""
    x = x - np.mean(x)
    x = x * 10 ** ((alvo_db - volume_percebido(x)) / 20)
    pico = np.max(np.abs(x))
    if pico > teto:
        joelho = teto * 0.8
        acima = np.abs(x) > joelho
        excesso = (np.abs(x[acima]) - joelho) / (pico - joelho)
        x[acima] = np.sign(x[acima]) * (joelho + (teto - joelho) * np.tanh(excesso * 1.5) / np.tanh(1.5))
    return x


def salvar_wav(caminho, x):
    wavfile.write(caminho, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def salvar(nome, x):
    x = ajustar_volume(pontas(aparar(x)), VOLUMES.get(nome, -9.0))
    salvar_wav(os.path.join(DESTINO, nome + ".wav"), x)
    print(f"  {nome}.wav  {len(x) / SR:.2f}s  ({volume_percebido(x):.1f} dB)")


# ===================================================================== EFEITOS
# --- jogador
def sfx_tiro():
    """Fuzil de energia: estalo seco + soco grave + anel metálico do ferrolho."""
    return mix((estalo(0.05, 1500, 9000, 0.008), 1.0, 0),
               (pa(baque(260, 95, 0.14, 0.04, 3.0), 90), 0.55, 0),
               (pf(ruido(0.12), 300, 1800) * env_exp(n_amostras(0.12), 0.03), 0.8, 0.002),
               (metal(1650, 0.09, 0.05), 0.12, 0.004),
               (clique(0.004, 5000), 0.5, 0.045))


def sfx_recarga():
    """Pente sai (clique + deslizar), servo, pente entra."""
    servo = saturar(serra(curva(220, 340, 0.22, 1.0), 0.22) * 0.4, 1.5)
    servo = pf(servo, 300, 2500) * env_adsr(n_amostras(0.22), 0.02, 0.05, 0.6, 0.06)
    return mix((clique(0.01, 2500), 1.0, 0),
               (metal(900, 0.08, 0.04), 0.35, 0),
               (pf(ruido(0.12), 1500, 5000) * env_adsr(n_amostras(0.12), 0.01, 0.03, 0.5, 0.05), 0.35, 0.05),
               (servo, 0.25, 0.12),
               (clique(0.012, 1800), 0.9, 0.36),
               (metal(700, 0.1, 0.05), 0.4, 0.36))


def sfx_recarga_fim():
    """Ferrolho fechando: dois cliques pesados."""
    return mix((clique(0.012, 1200), 1.0, 0), (metal(520, 0.12, 0.06), 0.6, 0),
               (baque(160, 90, 0.07, 0.02, 1.5), 0.6, 0),
               (clique(0.008, 2500), 0.8, 0.07), (metal(1250, 0.08, 0.04), 0.35, 0.07))


def sfx_sem_municao():
    return mix((clique(0.006, 2500), 1.0, 0), (metal(2100, 0.05, 0.02), 0.25, 0))


def sfx_especial():
    """Canhão de energia: carga curtíssima subindo + disparo com estrondo."""
    d = 0.16
    carga = saturar(seno(curva(300, 1800, d, 0.6), d) + 0.4 * serra(curva(150, 900, d, 0.6), d), 1.8)
    carga *= np.linspace(0.2, 1, n_amostras(d))
    tiro = mix((estalo(0.12, 400, 7000, 0.03), 1.0, 0),
               (baque(120, 35, 0.6, 0.22, 4.0), 1.0, 0),
               (pb(ruido(0.7), 1200) * env_exp(n_amostras(0.7), 0.18), 0.6, 0.01),
               (seno(curva(1800, 200, 0.35, 2.0), 0.35) * env_exp(n_amostras(0.35), 0.1), 0.35, 0))
    return reverb(mix((carga, 0.45, 0), (tiro, 1.0, d)), 0.6, 0.25)


def sfx_dash():
    """Propulsor: sopro de ar comprimido com varredura + chiado hidráulico."""
    d = 0.28
    n = n_amostras(d)
    x = ruido(d)
    corpo = pb(x, 2200) * env_adsr(n, 0.01, 0.06, 0.5, 0.16)
    agudo = pa(x, 4500) * env_exp(n, 0.07)
    jato = seno(curva(180, 90, d, 1.5), d) * env_exp(n, 0.1)
    return mix((corpo, 0.8, 0), (agudo, 0.35, 0), (jato, 0.45, 0))


def sfx_pulo():
    """Servo das pernas + sopro curto."""
    d = 0.14
    n = n_amostras(d)
    return mix((baque(110, 70, 0.1, 0.04, 1.5), 0.6, 0),
               (pf(ruido(d), 600, 3000) * env_exp(n, 0.04), 0.4, 0),
               (pf(serra(curva(260, 420, d, 1.0), d), 400, 2000) * env_exp(n, 0.05), 0.15, 0))


def sfx_passo():
    """Bota no concreto com cascalho (bem discreto)."""
    d = 0.09
    n = n_amostras(d)
    return mix((baque(95, 55, 0.07, 0.02, 1.2), 0.8, 0),
               (pf(ruido(d), 1500, 6000) * env_exp(n, 0.015), 0.35, 0.003))


def sfx_dano_jogador():
    """Impacto na armadura: pancada surda + rangido metálico + zumbido elétrico."""
    d = 0.35
    zumbido = saturar(pulso(110, d, 0.3), 3) * env_exp(n_amostras(d), 0.08)
    return reverb(mix((baque(150, 50, 0.3, 0.08, 3.0), 1.0, 0),
                      (metal(430, 0.3, 0.12), 0.45, 0),
                      (estalo(0.06, 800, 5000, 0.015), 0.6, 0),
                      (pb(zumbido, 2500), 0.25, 0.01)), 0.4, 0.2)


def sfx_coracao():
    """Kit de reparo: arpejo de vidro tecnológico subindo."""
    partes = []
    for k, f in enumerate((660, 880, 1320, 1760)):
        nota = (seno(f, 0.25) + 0.3 * seno(f * 2.01, 0.25)) * env_exp(n_amostras(0.25), 0.08)
        partes.append((nota, 0.6, k * 0.05))
    return reverb(mix(*partes), 0.5, 0.3, 7000)


def sfx_sobrecarga():
    """Reator entrando em sobrecarga: subida elétrica + surto."""
    d = 0.65
    n = n_amostras(d)
    sobe = saturar(serra(curva(80, 420, d, 0.7), d) + serra(curva(81.5, 427, d, 0.7), d), 2.0)
    sobe = pb(sobe, 3500) * np.linspace(0.1, 1.0, n)
    surto = mix((baque(220, 60, 0.4, 0.15, 3), 1.0, 0),
                (pa(ruido(0.4), 2000) * env_exp(n_amostras(0.4), 0.1), 0.4, 0),
                (seno(curva(2400, 1200, 0.3), 0.3) * env_exp(n_amostras(0.3), 0.12), 0.25, 0))
    return reverb(mix((sobe, 0.6, 0), (surto, 1.0, d - 0.05)), 0.7, 0.3)


def sfx_escudo():
    """Escudo segurou o golpe: deflexão de energia ("zing") + baque abafado."""
    d = 0.4
    zing = seno(curva(2600, 900, d, 2.0), d) + 0.5 * seno(curva(3900, 1350, d, 2.0), d)
    zing *= env_exp(n_amostras(d), 0.12)
    return reverb(mix((zing, 0.6, 0), (baque(200, 90, 0.2, 0.06, 2), 0.7, 0),
                      (estalo(0.05, 2000, 9000, 0.01), 0.4, 0)), 0.6, 0.3, 8000)


# --- inimigos
def sfx_tiro_robo():
    """Canhão de plasma do ATIRADOR: zap elétrico descendo + baque."""
    d = 0.3
    n = n_amostras(d)
    zap = saturar(serra(curva(1400, 160, d, 2.5), d) * env_exp(n, 0.09), 2.5)
    zap = esmagar(pb(zap, 5000), 7)
    return reverb(mix((zap, 0.7, 0), (baque(180, 60, 0.18, 0.05, 2.5), 0.8, 0),
                      (estalo(0.04, 1200, 6000, 0.008), 0.6, 0)), 0.4, 0.15)


def sfx_tiro_chefe():
    """Canhão do COLOSSO: estrondo grave distorcido + crepitar elétrico + cauda."""
    d = 0.9
    n = n_amostras(d)
    crepita = pf(ruido(d), 2000, 8000) * (RNG.random(n) > 0.92) * env_exp(n, 0.25)
    plasma = saturar(serra(curva(420, 70, 0.5, 2.0), 0.5) * env_exp(n_amostras(0.5), 0.15), 3)
    return reverb(mix((baque(95, 30, 0.8, 0.3, 4.5), 1.0, 0),
                      (estalo(0.1, 300, 4000, 0.03), 0.8, 0),
                      (pb(plasma, 2500), 0.45, 0),
                      (crepita, 0.25, 0.02)), 1.0, 0.3, 3500)


def sfx_tiro_acerto():
    """Bala atingindo armadura de robô: tinido metálico curto."""
    return mix((metal(1180 * RNG.uniform(0.95, 1.05), 0.12, 0.05), 0.55, 0),
               (estalo(0.03, 2000, 9000, 0.005), 0.8, 0),
               (baque(300, 150, 0.04, 0.012, 1.5), 0.4, 0))


def sfx_chefe_acerto():
    """Acerto no COLOSSO: placa grossa (mais grave, mais longa)."""
    return mix((metal(520, 0.25, 0.12), 0.6, 0),
               (estalo(0.04, 1200, 7000, 0.008), 0.7, 0),
               (baque(180, 90, 0.08, 0.025, 2), 0.6, 0))


def _curto_circuito(d, tau=0.2):
    n = n_amostras(d)
    faisca = pf(ruido(d), 2500, 9000) * (RNG.random(n) > 0.85)
    zumb = saturar(pulso(curva(140, 60, d, 1.0), d, 0.25), 2)
    return (faisca * 0.6 + pb(zumb, 2000) * 0.4) * env_exp(n, tau)


def sfx_robo_morre():
    """ROBÔ COMUM destruído: curto-circuito + servo morrendo + estrondo médio."""
    d = 0.5
    servo = pf(serra(curva(500, 60, d, 1.2), d), 200, 2500) * env_exp(n_amostras(d), 0.18)
    return reverb(mix((baque(160, 45, 0.45, 0.14, 3.5), 1.0, 0),
                      (_curto_circuito(0.4, 0.12), 0.6, 0),
                      (servo, 0.35, 0.02),
                      (metal(330, 0.4, 0.18), 0.35, 0.05),
                      (pb(ruido(0.5), 1500) * env_exp(n_amostras(0.5), 0.12), 0.5, 0)), 0.6, 0.22)


def sfx_atirador_morre():
    """ATIRADOR destruído: o reator do canhão estoura (mais agudo e elétrico)."""
    d = 0.55
    descarga = saturar(serra(curva(1600, 120, d, 2.0), d) * env_exp(n_amostras(d), 0.15), 3)
    return reverb(mix((baque(190, 50, 0.4, 0.12, 3), 0.9, 0),
                      (pb(descarga, 4500), 0.55, 0),
                      (_curto_circuito(0.45, 0.16), 0.6, 0.02),
                      (estalo(0.1, 600, 7000, 0.03), 0.7, 0)), 0.6, 0.22)


def sfx_mini_morre():
    """MINI destruído: estouro pequeno, metálico e rápido."""
    return reverb(mix((baque(260, 90, 0.22, 0.06, 2.5), 0.8, 0),
                      (metal(760, 0.2, 0.08), 0.4, 0),
                      (estalo(0.08, 1200, 8000, 0.02), 0.8, 0),
                      (_curto_circuito(0.2, 0.06), 0.4, 0)), 0.4, 0.2)


def sfx_divisor_divide():
    """DIVISOR se partindo: metal rasgando + servo + estalo de separação."""
    d = 0.7
    n = n_amostras(d)
    rasgo = pf(ruido(d), 500, 3500) * (0.6 + 0.4 * np.sin(2 * np.pi * 37 * tempo(d))) \
        * env_adsr(n, 0.02, 0.1, 0.7, 0.3)
    servo = pf(serra(curva(180, 700, 0.45, 0.8), 0.45), 300, 3000) * env_adsr(n_amostras(0.45), 0.02, 0.1, 0.6, 0.1)
    return reverb(mix((rasgo, 0.5, 0), (servo, 0.3, 0.05), (metal(260, 0.5, 0.25), 0.45, 0),
                      (baque(140, 50, 0.4, 0.12, 3), 0.9, 0.38),
                      (estalo(0.08, 900, 7000, 0.02), 0.8, 0.38)), 0.7, 0.25)


def sfx_soco():
    """Investida do robô comum: pistão hidráulico + deslocamento de ar."""
    d = 0.22
    n = n_amostras(d)
    return mix((pb(ruido(d), 1600) * env_adsr(n, 0.02, 0.05, 0.4, 0.1), 0.7, 0),
               (pf(serra(curva(90, 160, d, 1.0), d), 80, 900) * env_exp(n, 0.08), 0.5, 0),
               (pa(ruido(0.06), 3000) * env_exp(n_amostras(0.06), 0.02), 0.4, 0.02))


def sfx_explosao():
    """Explosão em camadas: sub-grave + bola de fogo (ruído que escurece) +
    detritos metálicos + reverberação longa."""
    d = 1.4
    n = n_amostras(d)
    x = ruido(d)
    claro = pb(x, 6000) * env_exp(n, 0.06)
    medio = pb(x, 1800) * env_exp(n, 0.25)
    escuro = pb(x, 500) * env_exp(n, 0.6)
    detritos = np.zeros(n)
    for _ in range(7):
        i = int(RNG.uniform(0.05, 0.7) * SR)
        m = metal(RNG.uniform(900, 2400), 0.15, 0.04)
        detritos[i:i + len(m)] += m[: n - i] * RNG.uniform(0.2, 0.5)
    corpo = mix((baque(85, 28, 1.2, 0.45, 5.0), 1.0, 0), (claro, 0.5, 0),
                (medio, 0.7, 0), (escuro, 0.8, 0), (detritos, 0.25, 0.05))
    return reverb(saturar(corpo, 1.3), 1.2, 0.3, 3000)


# --- COLOSSO
def sfx_chefe_pisada():
    """Pisada colossal: sub-grave + chapa de aço + detritos caindo."""
    d = 1.2
    n = n_amostras(d)
    detritos = pf(ruido(d), 800, 5000) * (RNG.random(n) > 0.94) * env_exp(n, 0.3)
    return reverb(mix((baque(70, 26, 1.0, 0.4, 5.0), 1.0, 0),
                      (metal(140, 0.8, 0.35, ganhos=[1.0, 0.6, 0.35, 0.2, 0.1]), 0.5, 0),
                      (estalo(0.1, 200, 3000, 0.03), 0.8, 0),
                      (detritos, 0.3, 0.08)), 1.2, 0.3, 2500)


def sfx_chefe_passo():
    """Passo do COLOSSO andando: baque + chiado hidráulico + rangido."""
    hidra = pa(ruido(0.3), 2500) * env_adsr(n_amostras(0.3), 0.02, 0.05, 0.4, 0.2)
    return mix((baque(80, 34, 0.45, 0.16, 4.0), 1.0, 0),
               (metal(190, 0.4, 0.15), 0.3, 0),
               (hidra, 0.18, 0.06))


def sfx_chefe_carga():
    """Canhão do COLOSSO carregando: zumbido que sobe e engrossa (~0,9 s)."""
    d = 0.9
    n = n_amostras(d)
    f = curva(70, 260, d, 0.6)
    z = saturar(serra(f, d) + serra(f * 1.012, d) + 0.6 * seno(f * 0.5, d), 2.5)
    z = pb(z, 2800) * np.linspace(0.15, 1.0, n) ** 1.5
    estatica = pa(ruido(d), 5000) * (RNG.random(n) > 0.9) * np.linspace(0, 1, n)
    return reverb(mix((z, 0.8, 0), (estatica, 0.12, 0)), 0.6, 0.2)


def sfx_chefe_rugido():
    """Rugido mecânico: motor grave distorcido com "garganta" (formantes)."""
    d = 1.6
    n = n_amostras(d)
    vib = 1 + 0.03 * np.sin(2 * np.pi * 6 * tempo(d))
    f = curva(60, 48, d, 1.0) * vib
    base = saturar(serra(f, d) + serra(f * 1.5, d) * 0.6 + serra(f * 0.5, d) * 0.8, 4.0)
    voz = pf(base, 250, 700) + 0.7 * pf(base, 900, 1300) + 0.35 * pf(base, 2200, 2800)
    e = env_adsr(n, 0.15, 0.2, 0.85, 0.5)
    servo = pf(serra(curva(300, 900, d, 1.0), d), 400, 3000) * 0.15
    return reverb(mix(((voz + servo) * e, 1.0, 0), (baque(60, 30, 0.8, 0.3, 4), 0.7, 0)),
                  1.4, 0.35, 2500)


def sfx_chefe_bombas():
    """Lançamento da chuva de bombas: tubos disparando + assobio subindo."""
    partes = []
    for k in range(5):
        partes.append((mix((baque(130, 60, 0.2, 0.06, 2.5), 1.0, 0),
                           (estalo(0.05, 500, 5000, 0.012), 0.6, 0)), 0.7, k * 0.07))
    assobio = seno(curva(600, 2400, 0.8, 0.7), 0.8) * env_adsr(n_amostras(0.8), 0.05, 0.1, 0.6, 0.4)
    partes.append((assobio, 0.18, 0.2))
    return reverb(mix(*partes), 0.9, 0.3)


def sfx_alarme_chefe():
    """Sirene de ataque: dois tons alternados, saturados, ecoando na cidade."""
    partes = []
    for k in range(4):
        f = 520 if k % 2 == 0 else 390
        d = 0.32
        tom = saturar(pulso(f, d, 0.4) * 0.6 + serra(f * 1.005, d) * 0.4, 1.8)
        partes.append((pf(tom, 300, 3000) * env_adsr(n_amostras(d), 0.02, 0.05, 0.85, 0.05), 0.7, k * 0.34))
    return reverb(mix(*partes), 1.4, 0.4, 3000)


def sfx_chefe_morte():
    """Derrota do COLOSSO: estrondos em cadeia + gemido de metal + desligamento."""
    d = 3.2
    n = n_amostras(d)
    partes = []
    for k, (ini, esc) in enumerate(((0, 1.0), (0.35, 0.7), (0.8, 0.85), (1.3, 0.6), (1.9, 1.0))):
        partes.append((baque(90 - k * 6, 28, 1.0, 0.35, 5.0), esc, ini))
        partes.append((pb(ruido(0.6), 1200) * env_exp(n_amostras(0.6), 0.2), esc * 0.6, ini))
    gemido = pf(saturar(serra(curva(180, 35, 2.4, 1.0), 2.4), 2), 120, 900) \
        * env_adsr(n_amostras(2.4), 0.2, 0.3, 0.7, 0.8)
    desliga = seno(curva(900, 40, 1.4, 1.5), 1.4) * env_exp(n_amostras(1.4), 0.6)
    partes += [(gemido, 0.5, 0.2), (desliga, 0.3, 1.6)]
    return reverb(mix(*partes)[:n], 1.6, 0.35, 2500)


# --- interface e jingles
def sfx_menu_mover():
    """Navegar: clique tecnológico curto e discreto."""
    return mix((seno(1320, 0.04) * env_exp(n_amostras(0.04), 0.012), 0.5, 0),
               (clique(0.004, 4000), 0.4, 0))


def sfx_menu_ok():
    """Confirmar: dois tons subindo + estalo de relé."""
    a = (seno(660, 0.08) + 0.3 * pulso(660, 0.08, 0.25)) * env_exp(n_amostras(0.08), 0.03)
    b = (seno(990, 0.14) + 0.3 * pulso(990, 0.14, 0.25)) * env_exp(n_amostras(0.14), 0.05)
    return reverb(mix((clique(0.005, 3000), 0.5, 0), (pb(a, 5000), 0.5, 0), (pb(b, 5000), 0.55, 0.06)), 0.3, 0.2)


def sfx_menu_voltar():
    a = (seno(740, 0.07) + 0.3 * pulso(740, 0.07, 0.25)) * env_exp(n_amostras(0.07), 0.03)
    b = (seno(494, 0.12) + 0.3 * pulso(494, 0.12, 0.25)) * env_exp(n_amostras(0.12), 0.05)
    return reverb(mix((pb(a, 4000), 0.5, 0), (pb(b, 4000), 0.5, 0.06)), 0.3, 0.2)


def _acorde_stab(notas, d, brilho=3000, drive=1.6):
    n = n_amostras(d)
    x = np.zeros(n)
    for m in notas:
        f = midi(m)
        x += serra(f, d) + serra(f * 1.006, d) * 0.7
    return pb(saturar(x / len(notas), drive), brilho) * env_adsr(n, 0.01, 0.15, 0.6, d * 0.5)


def sfx_fase_nova():
    """Fase concluída: acorde que sobe (menor -> maior), firme e tecnológico."""
    return reverb(mix((_acorde_stab([57, 60, 64], 0.35), 0.6, 0),
                      (_acorde_stab([62, 66, 69], 0.35), 0.6, 0.22),
                      (_acorde_stab([64, 68, 71, 76], 1.0, 4500), 0.8, 0.44),
                      (baque(120, 50, 0.4, 0.12, 2), 0.6, 0.44)), 1.0, 0.35)


def sfx_game_over():
    """Derrota: acorde grave descendo + máquinas desligando."""
    d = 2.4
    partes = [(_acorde_stab([45, 48, 52], 0.8, 1800), 0.6, 0),
              (_acorde_stab([43, 46, 50], 0.8, 1500), 0.6, 0.6),
              (_acorde_stab([38, 41, 45], 1.4, 1200), 0.7, 1.2),
              (seno(curva(600, 40, d, 1.4), d) * env_exp(n_amostras(d), 0.9), 0.25, 0)]
    return reverb(mix(*partes), 1.4, 0.35, 3000)


def sfx_vitoria():
    """Vitória: fanfarra de sintetizador (maior), com tambores."""
    seq = [(0.0, [60, 64, 67]), (0.18, [62, 65, 69]), (0.36, [64, 67, 71]),
           (0.6, [65, 69, 72, 77])]
    partes = []
    for ini, ac in seq:
        dur = 1.6 if ini == 0.6 else 0.2
        partes.append((_acorde_stab(ac, dur, 5000, 1.4), 0.7, ini))
        partes.append((baque(130, 50, 0.3, 0.1, 2), 0.5, ini))
    return reverb(mix(*partes), 1.2, 0.35, 6000)


# ===================================================================== MÚSICA
def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


class Faixa:
    """Buffer de música com cauda; ao final a cauda volta para o início
    (as reverberações e os ecos "dão a volta": o loop não tem emenda)."""

    def __init__(self, duracao):
        self.n = n_amostras(duracao)
        self.buf = np.zeros(self.n + SR * 4)

    def por(self, t, sinal, vol=1.0):
        i = int(t * SR)
        fim = min(len(self.buf), i + len(sinal))
        self.buf[i:fim] += sinal[: fim - i] * vol

    def fechar(self):
        out = self.buf[: self.n].copy()
        cauda = self.buf[self.n:]
        out[: len(cauda)] += cauda[: self.n]
        return out


def bumbo(d=0.45, f0=150, f1=42, tau=0.16, drive=3.0):
    return mix((baque(f0, f1, d, tau, drive), 1.0, 0), (clique(0.003, 2500), 0.35, 0))


def caixa_ind(d=0.3):
    """Caixa industrial: ruído + tom + chapa metálica."""
    n = n_amostras(d)
    return mix((pf(ruido(d), 1500, 8000) * env_exp(n, 0.07), 0.8, 0),
               (seno(curva(240, 170, 0.1, 1.0), 0.1) * env_exp(n_amostras(0.1), 0.03), 0.6, 0),
               (metal(820, 0.2, 0.06), 0.18, 0))


def chimbal(aberto=False):
    d = 0.18 if aberto else 0.04
    return pa(ruido(d), 7000) * env_exp(n_amostras(d), 0.06 if aberto else 0.012)


def bigorna(f=420, d=0.5):
    return metal(f, d, 0.18) * 0.8


def baixo(m, d, brilho=900, drive=2.2, sub=0.6):
    f = midi(m)
    n = n_amostras(d)
    x = serra(f, d) + serra(f * 1.008, d) * 0.6
    x = saturar(x, drive)
    claro, escuro = pb(x, brilho * 2.2), pb(x, brilho * 0.6)
    e_filtro = env_exp(n, 0.06)
    x = claro * e_filtro + escuro * (1 - e_filtro)         # "filtro abrindo e fechando"
    x += sub * seno(f / 2 if f > 70 else f, d)
    return x * env_adsr(n, 0.004, 0.08, 0.75, min(0.06, d * 0.4))


def pad(notas, d, brilho=1400, ataque=0.8):
    n = n_amostras(d)
    x = np.zeros(n)
    for m in notas:
        f = midi(m)
        for desaf in (0.997, 1.0, 1.004):
            x += serra(f * desaf, d)
    x = pb(x / (3 * len(notas)), brilho, 2)
    return x * env_adsr(n, ataque, 0.3, 0.85, min(1.2, d * 0.4))


def coro(notas, d, ataque=0.6):
    """'Vozes' sintéticas (serra por filtros de formantes) para o chefe."""
    n = n_amostras(d)
    x = np.zeros(n)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * tempo(d))
    for m in notas:
        f = midi(m) * vib
        for desaf in (0.995, 1.0, 1.006):
            x += serra(f * desaf, d)
    v = pf(x, 500, 900) + 0.6 * pf(x, 1000, 1500) + 0.25 * pf(x, 2400, 3000)
    return v / (3 * len(notas)) * env_adsr(n, ataque, 0.3, 0.9, min(1.5, d * 0.45))


def pluck(m, d, brilho=2600, largura=0.3):
    f = midi(m)
    n = n_amostras(d)
    x = pulso(f, d, largura) * 0.6 + serra(f * 2.003, d) * 0.25
    return pb(x, brilho) * env_exp(n, d * 0.35)


def metais(notas, d, brilho=2200):
    """Naipe de 'metais' sintéticos (stab ameaçador do chefe)."""
    return _acorde_stab(notas, d, brilho, 2.4)


def musica_menu():
    """Menu: atmosfera sombria de cidade em ruínas. Pad lento, drone grave,
    batidas metálicas distantes e um arpejo com eco. 72 BPM, 16 compassos."""
    bpm = 72
    b = 60 / bpm
    comp = 4 * b
    progressao = [[45, 52, 57, 60], [41, 48, 53, 57], [48, 55, 60, 64], [43, 50, 55, 59]]  # Am F C G
    total = 16 * comp
    f = Faixa(total)
    # sons contínuos precisam fechar um número INTEIRO de ciclos no loop,
    # senão a forma de onda "pula" na emenda (clique a cada volta da música)
    f1 = round(midi(33) * total) / total
    f2 = round(midi(33) * 1.003 * total) / total
    pre = 2.0                                   # filtro já "em regime" no início
    drone = pb(saturar(serra(f1, total + pre) + serra(f2, total + pre), 1.5), 260)
    drone = drone[-n_amostras(total):]
    f.por(0, drone * 0.18)
    for c in range(16):
        ac = progressao[(c // 2) % 4]
        t0 = c * comp
        if c % 2 == 0:
            f.por(t0, pad(ac, comp * 2 + 0.5, 1100, 1.2), 0.42)
            f.por(t0, bumbo(0.9, 90, 35, 0.4, 2.0), 0.35)
        if c % 4 == 3:
            f.por(t0 + 3 * b, bigorna(300, 1.0), 0.13)
        # arpejo com eco (a partir do compasso 5)
        if c >= 4:
            notas = [ac[1] + 12, ac[2] + 12, ac[3] + 12, ac[2] + 12]
            for k in range(8):
                f.por(t0 + k * b / 2, eco(pluck(notas[k % 4], b * 0.9, 2000), b * 0.75, 0.35, 3), 0.12)
    return _loop_com_reverb(f.fechar(), 1.6, 0.35, 3500)


def _loop_com_reverb(x, tam, mistura, brilho):
    """Reverb + devolve a cauda para o início (loop sem emenda)."""
    y = reverb(x, tam, mistura, brilho)
    out = y[: len(x)].copy()
    cauda = y[len(x):]
    out[: len(cauda)] += cauda[: len(x)]
    return out


def bateria_combate(f, t0, b, intensidade=1.0, compasso=0):
    """Um compasso de bateria industrial (4/4)."""
    for k in range(4):
        f.por(t0 + k * b, bumbo(0.4, 150, 42, 0.13, 3.0), 0.75 * intensidade)
        if k in (1, 3):
            f.por(t0 + k * b, caixa_ind(), 0.55 * intensidade)
    if intensidade > 0.7:
        f.por(t0 + 2.5 * b, bumbo(0.35, 140, 42, 0.12, 3.0), 0.5)
    for k in range(8):
        f.por(t0 + k * b / 2, chimbal(aberto=(k == 7)), 0.16 if k % 2 else 0.1)
    if compasso % 2 == 1:
        f.por(t0 + 3.5 * b, bigorna(560, 0.35), 0.12)


def musica_jogo():
    """Fases 1 e 2: combate tenso. Baixo pulsante em semicolcheias, bateria
    industrial, pad sombrio e um tema de arpejo. 118 BPM, 32 compassos."""
    bpm = 118
    b = 60 / bpm
    comp = 4 * b
    raizes = [40, 36, 38, 35]                 # E  C  D  B   (Mi menor)
    acordes = [[52, 55, 59], [48, 52, 55], [50, 54, 57], [47, 51, 54]]
    tema = [[64, 67, 71, 67], [64, 67, 72, 67], [66, 69, 74, 69], [63, 66, 71, 66]]
    total = 32 * comp
    f = Faixa(total)
    for c in range(32):
        t0 = c * comp
        i = (c // 2) % 4
        secao = c // 8                         # 0 intro, 1 ação, 2 tema, 3 ação+tema
        raiz = raizes[i]
        # baixo
        for k in range(16):
            if secao == 0 and k % 4 != 0:
                continue
            nota = raiz + (12 if k in (6, 14) else 0)
            f.por(t0 + k * b / 4, baixo(nota, b / 4 * 0.9, 700 if secao == 0 else 950), 0.32)
        # bateria
        if secao == 0:
            f.por(t0, bumbo(), 0.6)
            f.por(t0 + 2 * b, bumbo(), 0.5)
            for k in range(8):
                f.por(t0 + k * b / 2, chimbal(), 0.08)
        else:
            bateria_combate(f, t0, b, 1.0 if secao != 2 else 0.8, c)
        # pad
        if c % 2 == 0:
            f.por(t0, pad(acordes[i], comp * 2 + 0.3, 1300 if secao else 900, 0.4), 0.22)
        # tema / arpejo
        if secao >= 2:
            notas = tema[i]
            for k in range(8):
                f.por(t0 + k * b / 2, pluck(notas[k % 4], b * 0.45, 3000, 0.25), 0.14)
        # virada a cada 8 compassos
        if c % 8 == 7:
            for k in range(4):
                f.por(t0 + 3 * b + k * b / 4, caixa_ind(0.2), 0.3 + 0.1 * k)
    return _loop_com_reverb(f.fechar(), 0.8, 0.18, 4000)


def musica_chefe():
    """COLOSSO: peso e ameaça. Bumbo duplo, baixo distorcido, coro sintético,
    'metais' em stabs e o motivo da sirene. 138 BPM, 32 compassos em Ré menor
    com trítono (o intervalo mais tenso)."""
    bpm = 138
    b = 60 / bpm
    comp = 4 * b
    raizes = [38, 38, 44, 37]                 # D  D  G#(trítono)  C#
    coros = [[62, 65, 69], [62, 65, 70], [62, 68, 71], [61, 64, 68]]
    stabs = [[50, 53, 57], [50, 53, 58], [50, 56, 59], [49, 52, 56]]
    total = 32 * comp
    f = Faixa(total)
    for c in range(32):
        t0 = c * comp
        i = (c // 2) % 4
        secao = c // 8                         # 0 ameaça, 1 ataque, 2 meio-tempo, 3 clímax
        raiz = raizes[i]
        # baixo distorcido em colcheias (galope no clímax)
        passos = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5] if secao != 2 else [0, 1.5, 2, 3.5]
        for k in passos:
            f.por(t0 + k * b, baixo(raiz, b * 0.45, 800, 4.0, 0.8), 0.34)
        # bateria
        if secao == 2:                         # meio-tempo pesado
            f.por(t0, bumbo(0.6, 120, 35, 0.25, 4), 0.9)
            f.por(t0 + 2 * b, caixa_ind(0.4), 0.7)
            f.por(t0 + 2 * b, bigorna(300, 0.8), 0.15)
        else:
            for k in range(8):                 # bumbo duplo
                if secao == 0 and k % 2:
                    continue
                f.por(t0 + k * b / 2, bumbo(0.3, 140, 40, 0.1, 3.5), 0.55)
            for k in (1, 3):
                f.por(t0 + k * b, caixa_ind(), 0.6)
            for k in range(8):
                f.por(t0 + k * b / 2, chimbal(), 0.12)
        # coro
        if c % 2 == 0:
            f.por(t0, coro(coros[i], comp * 2 + 0.4, 0.5), 0.5)
        # metais: stabs no 1 e no "e" do 2
        if secao in (1, 3):
            f.por(t0, metais(stabs[i], b * 0.6), 0.3)
            f.por(t0 + 1.5 * b, metais(stabs[i], b * 0.4), 0.22)
        # motivo da sirene (agudo) no clímax
        if secao == 3:
            for k, m in enumerate((74, 73, 74, 70)):
                f.por(t0 + k * b, pluck(m, b * 0.9, 3500, 0.4), 0.13)
        if c % 8 == 7:                          # rufo antes de cada seção
            for k in range(8):
                f.por(t0 + 2 * b + k * b / 4, caixa_ind(0.15), 0.25 + 0.05 * k)
    return _loop_com_reverb(f.fechar(), 1.0, 0.2, 3500)


def salvar_musica(nome, x):
    """Salva .ogg (se houver ffmpeg) ou .wav; apaga o formato antigo."""
    wav = os.path.join(DESTINO, nome + ".wav")
    ogg = os.path.join(DESTINO, nome + ".ogg")
    x = ajustar_volume(x, VOLUME_MUSICA)
    # emenda do loop: a última amostra precisa "encostar" na primeira; a
    # diferença que sobrar é espalhada em ~23 ms (inaudível, sem clique)
    n = 1024
    x[-n:] += (x[0] - x[-1]) * np.linspace(0, 1, n) ** 2
    salvar_wav(wav, x)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis",
                            "-q:a", "5", ogg])
        if r.returncode == 0 and os.path.exists(ogg):
            os.remove(wav)
            print(f"  {nome}.ogg  {len(x) / SR:.1f}s")
            return
    if os.path.exists(ogg):
        os.remove(ogg)
    print(f"  {nome}.wav  {len(x) / SR:.1f}s (sem ffmpeg: ficou em WAV)")


# ===================================================================== tabela
EFEITOS = dict(
    tiro=sfx_tiro, recarga=sfx_recarga, recarga_fim=sfx_recarga_fim, sem_municao=sfx_sem_municao,
    especial=sfx_especial, dash=sfx_dash, pulo=sfx_pulo, passo=sfx_passo,
    dano_jogador=sfx_dano_jogador, coracao=sfx_coracao, sobrecarga=sfx_sobrecarga,
    escudo=sfx_escudo,
    tiro_robo=sfx_tiro_robo, tiro_chefe=sfx_tiro_chefe, tiro_acerto=sfx_tiro_acerto,
    chefe_acerto=sfx_chefe_acerto, robo_morre=sfx_robo_morre, atirador_morre=sfx_atirador_morre,
    mini_morre=sfx_mini_morre, divisor_divide=sfx_divisor_divide, soco=sfx_soco,
    explosao=sfx_explosao,
    chefe_pisada=sfx_chefe_pisada, chefe_passo=sfx_chefe_passo, chefe_carga=sfx_chefe_carga,
    chefe_rugido=sfx_chefe_rugido, chefe_bombas=sfx_chefe_bombas, alarme_chefe=sfx_alarme_chefe,
    chefe_morte=sfx_chefe_morte,
    menu_mover=sfx_menu_mover, menu_ok=sfx_menu_ok, menu_voltar=sfx_menu_voltar,
    fase_nova=sfx_fase_nova, game_over=sfx_game_over, vitoria=sfx_vitoria,
)
MUSICAS = dict(musica_menu=musica_menu, musica_jogo=musica_jogo, musica_chefe=musica_chefe)
# Volume percebido de cada efeito (dB, maior janela de 50 ms). Mesma
# hierarquia da mixagem original: o que se repete muito (tiro, passos, acertos)
# fica mais baixo; chefe, explosões e mortes ficam na frente.
VOLUMES = dict(
    tiro=-11.5, tiro_acerto=-13.5, sem_municao=-17.0, recarga=-18.0, recarga_fim=-14.5,
    passo=-19.0, pulo=-9.0, dash=-10.5, dano_jogador=-7.5, coracao=-9.0, escudo=-9.0,
    sobrecarga=-8.0, especial=-6.5,
    tiro_robo=-7.0, soco=-9.5, robo_morre=-8.5, atirador_morre=-8.5, mini_morre=-10.5,
    divisor_divide=-7.5, explosao=-6.5,
    tiro_chefe=-6.0, chefe_acerto=-11.0, chefe_carga=-6.0, chefe_pisada=-5.5,
    chefe_passo=-9.5, chefe_rugido=-6.0, chefe_bombas=-7.5, alarme_chefe=-7.0, chefe_morte=-6.5,
    menu_mover=-14.0, menu_ok=-7.0, menu_voltar=-8.0,
    fase_nova=-8.5, game_over=-8.5, vitoria=-8.5,
)
VOLUME_MUSICA = -13.0            # as antigas ficavam em -12.8 dB


def main(nomes=None):
    os.makedirs(DESTINO, exist_ok=True)
    print("Efeitos:")
    for nome, fn in EFEITOS.items():
        if nomes and nome not in nomes:
            continue
        salvar(nome, fn())
    print("Músicas:")
    for nome, fn in MUSICAS.items():
        if nomes and nome not in nomes:
            continue
        salvar_musica(nome, fn())
    print("Sons em", DESTINO)


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
