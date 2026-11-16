"""Measure, per analysis, the three things this project claims.

The paper argues that confining the model to narration (a) bounds prompt cost,
(b) makes fabricated citations decidable, and (c) keeps the numbers
reproducible because they never pass through a model. Those are measurements,
not opinions, so the product can show them for the run you just did instead of
quoting a figure from a paper.

Two rules keep this honest:

  * The token estimator is the SAME one the published evaluation used --
    ``len(text) // 4`` over the rendered witness, against ``repr()`` of every
    task for the naive baseline (see eval/run_eval.py:run_token_eval). A live
    ratio is therefore directly comparable to the 487x reported at 2,003 tasks,
    and is not a second, friendlier method invented for the demo.
  * Nothing here is a constant pretending to be a measurement. Every field is
    computed from the run in progress; if something cannot be measured it is
    absent, not filled in.
"""
from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import Any

from app.graph.subgraph import (
    DEFAULT_HOPS,
    MAX_NEIGHBORS_PER_SEED,
    MAX_WITNESS_NODES,
)


def approx_tokens(text: str) -> int:
    """Four characters per token, the estimator used throughout the evaluation."""
    return len(text) // 4


@dataclass
class GroundingTally:
    """How many citations each agent proposed, and how many survived."""

    proposed: int = 0
    dropped: int = 0
    by_agent: dict[str, dict[str, int]] = field(default_factory=dict)
    paths: dict[str, str] = field(default_factory=dict)

    def record(self, agent: str, proposed: int, dropped: int) -> None:
        self.proposed += proposed
        self.dropped += dropped
        slot = self.by_agent.setdefault(agent, {"proposed": 0, "dropped": 0})
        slot["proposed"] += proposed
        slot["dropped"] += dropped

    def record_path(self, agent: str, path: str) -> None:
        self.paths[agent] = path

    @property
    def kept(self) -> int:
        return self.proposed - self.dropped


# Set for the duration of one coordinator run. A ContextVar rather than a
# parameter because the tally has to cross three agents running concurrently
# under asyncio.gather without threading a collector through every signature.
_tally: contextvars.ContextVar[GroundingTally | None] = contextvars.ContextVar(
    "grounding_tally", default=None
)


def start_tally() -> GroundingTally:
    tally = GroundingTally()
    _tally.set(tally)
    return tally


def record_grounding(agent: str, proposed: int, dropped: int) -> None:
    """Called from the agent run-loop. A no-op outside a coordinator run."""
    tally = _tally.get()
    if tally is not None:
        tally.record(agent, proposed, dropped)


def record_path(agent: str, path: str) -> None:
    """Record whether an agent was answered by a model or by the rule path.

    Taken here rather than from each output's metadata, because only one of the
    fallbacks actually sets a `fallback` flag - reading it would silently
    mislabel the others.
    """
    tally = _tally.get()
    if tally is not None:
        tally.record_path(agent, path)


def build(
    *,
    snapshot: Any,
    witness_text: str | None,
    witness_nodes: int | None,
    timings_ms: dict[str, float],
    tally: GroundingTally | None,
    specialist_outputs: dict[str, Any],
) -> dict:
    """Assemble the evidence block attached to one analysis."""
    tasks = list(getattr(snapshot, "tasks", []) or [])

    grounded = approx_tokens(witness_text) if witness_text is not None else None
    # What the other architecture would have cost on THIS project: every task,
    # serialised once into the prompt.
    naive_text = repr([t.model_dump() for t in tasks]) if tasks else ""
    naive = approx_tokens(naive_text) if naive_text else None

    prompt: dict[str, Any] = {"estimator": "len(text) // 4, as in the published evaluation"}
    if grounded is not None:
        prompt["graph_grounded_tokens"] = grounded
    if naive is not None:
        prompt["naive_full_dataset_tokens"] = naive
    if grounded and naive:
        prompt["reduction_factor"] = round(naive / grounded, 1)
        prompt["saved_tokens"] = naive - grounded

    paths = dict(tally.paths) if tally is not None else {}

    block: dict[str, Any] = {
        "task_count": len(tasks),
        "witness": {
            "nodes": witness_nodes,
            "hops": DEFAULT_HOPS,
            "max_neighbours_per_seed": MAX_NEIGHBORS_PER_SEED,
            "max_nodes": MAX_WITNESS_NODES,
        },
        "prompt": prompt,
        "deterministic_core_ms": {k: round(v, 2) for k, v in timings_ms.items()},
        "narration_path": paths,
    }
    if tally is not None:
        model_ran = any(p == "language model" for p in tally.paths.values())
        block["grounding"] = {
            "model_was_called": model_ran,
            "citations_proposed": tally.proposed,
            "citations_kept": tally.kept,
            "citations_dropped": tally.dropped,
            "by_agent": tally.by_agent,
            # Zero proposed because no model ran is a different fact from zero
            # proposed because a model ran and cited nothing. Say which.
            "note": (
                "every citation resolved to a node in the witness"
                if model_ran and tally.dropped == 0 and tally.proposed
                else f"{tally.dropped} fabricated citation(s) stripped"
                if tally.dropped
                else "no model was called, so there were no citations to check"
                if not model_ran
                else "the model cited nothing"
            ),
        }
    return block
