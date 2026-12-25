from pydantic import BaseModel

from .competency import Competencies
from .feedback import EvaluativeFeedbackSchema
from .fulfillment import EvaluativeFulfillmentSchema


class EvaluativeRuleSchema(BaseModel):
    rule_id: int
    name: str
    description: str
    feedback: EvaluativeFeedbackSchema
    fulfillment: EvaluativeFulfillmentSchema


class RuleCreate(BaseModel):
    name: str
    user_description: str
    include_in_prompt: bool = True
    competencies: Competencies = []


class RuleUpdate(BaseModel):
    id: int | None = None
    name: str
    user_description: str
    include_in_prompt: bool = True
    competencies: Competencies = []


class RuleResponse(BaseModel):
    id: int
    name: str
    user_description: str
    generated_description: str | None = None
    include_in_prompt: bool
    competencies: Competencies = []

    class Config:
        from_attributes = True
