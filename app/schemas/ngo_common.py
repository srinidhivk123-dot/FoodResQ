from datetime import datetime

from pydantic import BaseModel, ConfigDict, model_validator


class NgoInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class NgoPatch(NgoInput):
    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Fields cannot be set to null")
        return self


class NgoRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ngo_id: int
    created_at: datetime
    updated_at: datetime
