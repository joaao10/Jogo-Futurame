"""Relógio da partida: avança só quando a lógica roda, então pausa e animações ficam em sincronia."""

from .config import FPS


class Relogio:
    """Tempo da partida em ms (1 atualização de lógica = 1000/60 ms). As animações
    usam este relógio em vez do sistema, então param na pausa e não perdem a
    sincronia num computador que não segura 60 FPS."""
    ms = 0.0

    @classmethod
    def avancar(cls):
        cls.ms += 1000.0 / FPS

    @classmethod
    def agora(cls):
        return int(cls.ms)


def agora_ms():
    return Relogio.agora()
