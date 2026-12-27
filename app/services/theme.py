"""Tema do Gamecast: claro ou escuro.

Escolha do operador no painel, nos dois Control Modes. Fica gravado em disco: um reinício do
servidor no meio da live não pode trocar as cores da transmissão. O tema do próprio painel não
passa por aqui: é de cada navegador (static/js/control.js).
"""

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Literal, get_args

logger = logging.getLogger(__name__)

Theme = Literal["dark", "light"]
ThemeListener = Callable[[Theme], None]


class OverlayTheme:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self._theme: Theme = "dark"
        self._listeners: list[ThemeListener] = []
        if path is not None and path.is_file():
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                if saved not in get_args(Theme):
                    raise ValueError(f"tema desconhecido: {saved!r}")
                self._theme = saved
            except ValueError:
                logger.exception("Tema ilegível em %s; começando no escuro", path)

    @property
    def theme(self) -> Theme:
        return self._theme

    def set(self, theme: Theme) -> None:
        if theme == self._theme:
            return
        self._theme = theme
        self._save()
        for listener in list(self._listeners):
            listener(theme)

    def subscribe(self, listener: ThemeListener) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._theme), encoding="utf-8")
        temporary.replace(self._path)
