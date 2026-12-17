from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Categorias dos destaques, na ordem da tela.
LeaderCategory = Literal["passing", "rushing", "receiving", "sacks", "tackles"]
LEADER_CATEGORIES: tuple[LeaderCategory, ...] = (
    "passing",
    "rushing",
    "receiving",
    "sacks",
    "tackles",
)


class Leader(BaseModel):
    """O líder do time numa categoria: no jogo ou, antes do kickoff, na temporada. Ver
    GLOSSARY.md (Destaques)."""

    model_config = ConfigDict(extra="forbid")

    category: LeaderCategory
    name: str = Field(min_length=1)
    position: str | None = None
    jersey: str | None = None
    headshot: str | None = None
    # O número principal, como a ESPN escreve ("217", "2,312"), e o que ele mede ("jardas").
    value: str
    label: str
    # O resto da linha, em português: "20/28, 2 TD", "16 corridas".
    detail: str | None = None
