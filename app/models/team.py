from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models.leader import Leader
from app.models.quarterback import QuarterbackStats

HEX_COLOR = r"^#[0-9A-Fa-f]{6}$"


class Team(BaseModel):
    model_config = ConfigDict(extra="forbid")

    abbr: str = Field(min_length=2, max_length=3)
    name: str = Field(min_length=1)
    score: int = Field(default=0, ge=0)
    # Primária: fundo das áreas do time; secundária: destaque (mesmo padrão da ESPN).
    primary_color: str = Field(pattern=HEX_COLOR)
    secondary_color: str = Field(pattern=HEX_COLOR)
    quarterback: QuarterbackStats | None = None
    # Só o Provider mantém (como os QBs): no MANUAL, congelados, enganariam.
    timeouts: int | None = Field(default=None, ge=0, le=3)
    # Pontos por período (Q1, Q2, Q3, Q4 e prorrogações), só dos que já começaram.
    linescores: list[Annotated[int, Field(ge=0)]] = Field(default_factory=list)
    # Destaques do time (passe, corrida, recepção, sacks, tackles); só o Provider mantém.
    leaders: list[Leader] = Field(default_factory=list)


# Siglas da ESPN dos 32 times: o overlay procura o logo por elas (field.js, logoUrl).
NFL_TEAMS = (
    "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC "
    "LV LAC LAR MIA MIN NE NO NYG NYJ PHI PIT SF SEA TB TEN WSH"
).split()

# Divisões da NFL: os rivais de divisão do Featured Team entram sempre no quadro da rodada.
NFL_DIVISIONS = (
    ("BUF", "MIA", "NE", "NYJ"),
    ("BAL", "CIN", "CLE", "PIT"),
    ("HOU", "IND", "JAX", "TEN"),
    ("DEN", "KC", "LV", "LAC"),
    ("DAL", "NYG", "PHI", "WSH"),
    ("CHI", "DET", "GB", "MIN"),
    ("ATL", "CAR", "NO", "TB"),
    ("ARI", "LAR", "SF", "SEA"),
)


def division_rivals(abbr: str) -> set[str]:
    """Os outros três times da divisão; vazio para uma sigla fora da NFL."""
    for division in NFL_DIVISIONS:
        if abbr in division:
            return set(division) - {abbr}
    return set()


# Nome de cada divisão, na ordem de NFL_DIVISIONS.
NFL_DIVISION_NAMES = (
    "AFC East",
    "AFC North",
    "AFC South",
    "AFC West",
    "NFC East",
    "NFC North",
    "NFC South",
    "NFC West",
)


def division_of(abbr: str) -> str | None:
    """Nome da divisão do time ("NFC West"); None para uma sigla fora da NFL."""
    for name, division in zip(NFL_DIVISION_NAMES, NFL_DIVISIONS, strict=True):
        if abbr in division:
            return name
    return None
