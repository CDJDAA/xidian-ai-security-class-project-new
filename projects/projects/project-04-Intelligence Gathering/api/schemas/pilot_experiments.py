from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class PilotConfig(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    stage: Literal['smoke', 'development'] = 'smoke'
    model: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_./:-]+$')
    detector_model: str = Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_./:-]+$')
    input_price: float = Field(ge=0, le=10000)
    output_price: float = Field(ge=0, le=10000)
    price_source: str = Field(min_length=5, max_length=400)
    budget_cny: float = Field(gt=0, le=30, default=1)


class StartPilot(BaseModel):
    model_config = ConfigDict(extra='forbid')
    prepared_id: str = Field(pattern=r'^[a-f0-9]{32}$')
