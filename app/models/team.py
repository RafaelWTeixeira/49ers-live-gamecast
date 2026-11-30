from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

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
