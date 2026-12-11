from pydantic import BaseModel

    
class JobCreate(BaseModel):
    name : str
    job_type : str
    priority : str


