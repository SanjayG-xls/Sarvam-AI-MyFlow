from typing import Literal
from graphlib import TopologicalSorter, CycleError

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Node(Strict):
    id: str = Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,39}$")
    kind: Literal["form", "manual", "approval", "decision", "score_check", "notify", "record", "delay", "end"]
    label: str = Field(min_length=1, max_length=100)
    detail: str = Field(default="", max_length=400)
    seconds: int = Field(default=0, ge=0, le=3600)
    threshold: float = Field(default=50, ge=0, le=100)
    x: float | None = Field(default=None, ge=-10000, le=10000)
    y: float | None = Field(default=None, ge=-10000, le=10000)


class Edge(Strict):
    source: str
    target: str
    branch: Literal["yes", "no"] | None = None


class Graph(Strict):
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    nodes: list[Node] = Field(min_length=1, max_length=30)
    edges: list[Edge] = Field(max_length=60)

    @model_validator(mode="after")
    def validate_graph(self):
        nodes = {node.id: node for node in self.nodes}
        triggers = [node.id for node in self.nodes if node.kind in ("form", "manual")]
        if len(nodes) != len(self.nodes) or len(triggers) != 1:
            raise ValueError("Use unique IDs and exactly one trigger")
        outgoing = {key: [] for key in nodes}
        dependencies = {key: set() for key in nodes}
        for edge in self.edges:
            if edge.source not in nodes or edge.target not in nodes:
                raise ValueError("An edge references a missing node")
            outgoing[edge.source].append(edge.branch)
            dependencies[edge.target].add(edge.source)
        if [key for key, parents in dependencies.items() if not parents] != triggers:
            raise ValueError("Every step must be reachable from the trigger")
        try:
            order = list(TopologicalSorter(dependencies).static_order())
        except CycleError as exc:
            raise ValueError("Cycles are unsupported") from exc
        approved_path = {}
        for key in order:
            kind, branches = nodes[key].kind, outgoing[key]
            approved_path[key] = kind == "approval" or (
                bool(dependencies[key]) and all(approved_path[p] for p in dependencies[key])
            )
            if kind in ("decision", "score_check"):
                if set(branches) != {"yes", "no"} or len(branches) != 2:
                    raise ValueError("Decision steps require exactly one Yes and No path")
                if kind == "decision" and not approved_path[key]:
                    raise ValueError("Approval decisions require prior approval")
            elif len(branches) > 1 or any(branch is not None for branch in branches):
                raise ValueError("Only decisions may branch")
            elif kind == "end" and branches:
                raise ValueError("End steps cannot have successors")
        return self


class Compilation(Strict):
    status: Literal["ready", "needs_clarification", "unsupported"]
    graph: Graph | None = None
    questions: list[str] = Field(default_factory=list, max_length=5)
    summary: str = Field(default="", max_length=1200)

    @model_validator(mode="after")
    def check_result(self):
        if (self.status == "ready") != (self.graph is not None):
            raise ValueError("Only ready results contain a graph")
        if self.status == "needs_clarification" and not self.questions:
            raise ValueError("Clarification requires a question")
        return self
