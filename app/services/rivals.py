"""Rivais do Featured Team: quem disputa com ele divisão, seed ou wild card.

Os rivais de divisão entram sempre; os demais o operador marca no painel (/control), e ficam
gravados em disco até ele mudar. Pintam o quadro da rodada (league_scores.outlook).
"""

import json
import logging
from collections.abc import Iterable
from pathlib import Path

from app.models.team import NFL_TEAMS, division_rivals

logger = logging.getLogger(__name__)


class Rivals:
    def __init__(self, featured: str, path: Path | None = None) -> None:
        self._featured = featured
        self._path = path
        self._marked: set[str] = set()
        if path is not None and path.is_file():
            try:
                self._marked = self._clean(json.loads(path.read_text(encoding="utf-8")))
            except (ValueError, TypeError):
                logger.exception("Lista de rivais ilegível em %s; começando sem extras", path)

    @property
    def division(self) -> set[str]:
        return division_rivals(self._featured)

    @property
    def marked(self) -> set[str]:
        """Os marcados pelo operador, além da divisão."""
        return set(self._marked)

    @property
    def teams(self) -> set[str]:
        return self.division | self._marked

    def set_marked(self, teams: Iterable[str]) -> None:
        teams = list(teams)
        unknown = sorted({str(t).upper() for t in teams} - set(NFL_TEAMS))
        if unknown:
            raise ValueError(f"siglas desconhecidas: {', '.join(unknown)}")
        self._marked = self._clean(teams)
        self._save()

    def _clean(self, teams: Iterable[str]) -> set[str]:
        cleaned = {t.upper() for t in teams if isinstance(t, str) and t.upper() in NFL_TEAMS}
        return cleaned - self.division - {self._featured}

    def _save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(sorted(self._marked)), encoding="utf-8")
        temporary.replace(self._path)
