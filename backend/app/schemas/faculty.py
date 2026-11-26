from pydantic import BaseModel, ConfigDict


class FacultyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    short_name: str
    name: str
