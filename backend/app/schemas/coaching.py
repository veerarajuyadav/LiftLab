from pydantic import BaseModel, Field


class UserConfirmedObservationCreate(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    rep_number: int | None = Field(default=None, ge=1)
    note: str = Field(min_length=1, max_length=500)
