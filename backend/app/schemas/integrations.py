from pydantic import BaseModel


class EmployeeDataReceipt(BaseModel):
    personId: str
    created: bool
    fields: list[str]  # names of all fields stored for this person
