from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ai.prediction.model import Model, Service, load_model
from app.dependencies.auth import require_roles

router = APIRouter(prefix="/predictions", tags=["Surplus prediction"])


class Forecast(BaseModel):
    surplus_meals: int
    model_version: str
    data_source: Literal["synthetic"]
    notice: str = "Simulation only. No donation is created."


@router.post("/surplus", dependencies=[Depends(require_roles("donor", "admin"))])
def predict(service: Service) -> Forecast:
    """Estimate leftover meals using a model trained only on synthetic services."""
    model = load_model()
    return Forecast(surplus_meals=model.estimate(service), model_version=model.version,
                    data_source=model.data_source)


@router.get("/evaluation", dependencies=[Depends(require_roles("admin"))])
def evaluation() -> Model:
    """Synthetic holdout metrics in meals, model weights and split details."""
    return load_model()
