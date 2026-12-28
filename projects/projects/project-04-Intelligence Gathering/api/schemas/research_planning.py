"""Contracts for proposals; no field can declare an experiment completed."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2400)]
ClaimID = Annotated[str, StringConstraints(pattern=r'^C[1-9][0-9]*$')]
ModelName = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9_./:-]{1,100}$')]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Comparison(Strict):
    claim_id: ClaimID
    proposed_difference: Text


class Candidate(Strict):
    question: Text
    evidence_claim_ids: list[ClaimID] = Field(min_length=1, max_length=30)
    local_gap: Text
    hypothesis: Text
    proposed_contribution: Text
    comparisons: list[Comparison] = Field(min_length=1, max_length=15)
    feasibility: Text
    refutation_condition: Text
    search_queries: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]] = Field(min_length=2, max_length=6)
    novelty_status: Literal['pending_external_search']


class Candidates(Strict):
    candidates: list[Candidate] = Field(min_length=2, max_length=4)


class Metric(Strict):
    name: Text
    definition: Text
    direction: Literal['higher', 'lower', 'descriptive']
    unit: Text
    scoring_validation: Text


class ExperimentCell(Strict):
    stage: Literal['pilot', 'main', 'ablation', 'robustness']
    conditions: Text
    comparator: Text
    metric_names: list[Text] = Field(min_length=1, max_length=10)
    sample_unit: Text
    repetitions: int = Field(ge=1, le=10000)


class Budget(Strict):
    estimated_model_calls: int | None = Field(default=None, ge=0)
    estimated_cost_usd: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    estimated_hours: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    estimate_basis: Text


class ResearchPlan(Strict):
    objective: Text
    hypothesis: Text
    proposed_method: Text
    baselines: list[Text] = Field(min_length=1, max_length=10)
    independent_variables: list[Text] = Field(min_length=1, max_length=10)
    controlled_variables: list[Text] = Field(min_length=1, max_length=15)
    data_and_access: list[Text] = Field(min_length=1, max_length=10)
    split_and_leakage: Text
    metrics: list[Metric] = Field(min_length=2, max_length=10)
    experiment_matrix: list[ExperimentCell] = Field(min_length=2, max_length=20)
    support_criterion: Text
    refute_criterion: Text
    pilot: Text
    full_evaluation: Text
    failure_handling: Text
    budget: Budget
    risks: list[Text] = Field(min_length=1, max_length=10)
    limitations: list[Text] = Field(min_length=1, max_length=10)
    unresolved: list[Text] = Field(min_length=1, max_length=15)


class CandidateRequest(Strict):
    report_id: str = Field(pattern=r'^[\w-]+$', max_length=180)
    claim_ids: list[ClaimID] = Field(min_length=1, max_length=30)
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=1000)]
    resources: str = Field(default='', max_length=2400)
    model: ModelName = 'qwen3.7-flash'


class PlanRequest(Strict):
    candidate_id: str = Field(pattern=r'^Q[1-4]$')
    resources: str = Field(default='', max_length=2400)
    selection_reason: Text
    model: ModelName = 'qwen3.7-flash'


class RevisionRequest(Strict):
    plan: ResearchPlan
    reason: Text


class QuestionRevisionRequest(Strict):
    questions: Candidates
    reason: Text


class SearchRequest(Strict):
    candidate_id: str = Field(pattern=r'^Q[1-4]$')
    query: str = Field(min_length=2, max_length=200)


class SearchAssessment(Strict):
    candidate_id: str = Field(pattern=r'^Q[1-4]$')
    search_id: str = Field(pattern=r'^[0-9a-f]{32}$')
    related_ids: list[str] = Field(default_factory=list, max_length=10)
    comparison: Text
