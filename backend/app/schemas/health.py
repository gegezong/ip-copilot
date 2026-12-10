from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str


class ReadyResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]
