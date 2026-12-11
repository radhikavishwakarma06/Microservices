from pydantic import BaseModel,Field
from datetime import datetime


class JobCreate(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    job_type: str = Field(min_length=2, max_length=100)
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")


class JobResponse(BaseModel):
    id: int
    name: str
    job_type: str
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
