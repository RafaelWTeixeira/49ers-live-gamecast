"""Qual tela o Gamecast mostra no lugar dos QBs e do campo: o campo, o pré-jogo, a
probabilidade de vitória, os destaques, os lesionados ou a classificação.

Escolha do operador no painel, nos dois Control Modes. Não é gravada: ao reiniciar o servidor,
volta para o campo.
"""

from collections.abc import Callable
from typing import Literal

Screen = Literal["field", "pregame", "probability", "leaders", "injuries", "standings"]
ScreenListener = Callable[[Screen], None]


class OverlayScreen:
    def __init__(self) -> None:
        self._screen: Screen = "field"
        self._listeners: list[ScreenListener] = []

    @property
    def screen(self) -> Screen:
        return self._screen

    def set(self, screen: Screen) -> None:
        if screen == self._screen:
            return
        self._screen = screen
        for listener in list(self._listeners):
            listener(screen)

    def subscribe(self, listener: ScreenListener) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)
