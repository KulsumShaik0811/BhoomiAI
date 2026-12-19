from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- auth ----------
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt ignores bytes past 72


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- soil ----------
class SoilTestIn(BaseModel):
    field_name: str | None = Field(default=None, max_length=100)
    nitrogen: float = Field(ge=0, le=2000, description="Available N, kg/ha")
    phosphorus: float = Field(ge=0, le=2000, description="Available P, kg/ha")
    potassium: float = Field(ge=0, le=5000, description="Available K, kg/ha")
    ph: float = Field(ge=0, le=14)
    organic_matter: float = Field(ge=0, le=30, description="Percent")
    moisture: float = Field(ge=0, le=100, description="Percent")


class FertilizerPlanIn(SoilTestIn):
    crop: str = Field(min_length=2, max_length=50)
    area_acres: float = Field(default=1.0, gt=0, le=1000)
    urea_price: float | None = Field(default=None, ge=0, le=1000, description="Rupees per kg")
    dap_price: float | None = Field(default=None, ge=0, le=1000, description="Rupees per kg")
    mop_price: float | None = Field(default=None, ge=0, le=1000, description="Rupees per kg")


class SoilTestOut(SoilTestIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class SoilImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    soil_test_id: int | None
    field_name: str | None
    width: int
    height: int
    created_at: datetime


class RatingOut(BaseModel):
    key: str  # nitrogen | phosphorus | potassium | organic_matter | ph
    label: str
    value: float
    unit: str
    level: str  # low | medium | high, or the pH band
    level_label: str
    advice: str


class AnalysisOut(BaseModel):
    test_id: int
    field_name: str | None
    health_score: int
    health_label: str
    ratings: list[RatingOut]
    actions: list[str]
    moisture: float
    organic_carbon: float
    method: str
