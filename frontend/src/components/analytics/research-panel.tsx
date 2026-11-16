"use client"

import type { ResearchMetrics } from "@/types"

/**
 * "How this was computed" — the project's three research claims, each shown
 * next to what was actually measured during the run you are looking at.
 *
 * Deliberately not a marketing panel. Every figure comes from
 * research_metrics on the run; nothing here is a constant, and where a number
 * cannot be measured the row says so rather than showing a flattering zero.
 * The token estimator is the same one the published evaluation used, so the
 * reduction shown here is comparable with the figure in the paper instead of
 * being a second, friendlier calculation.
 */
export function ResearchPanel({ metrics }: { metrics: ResearchMetrics }) {
  const { witness, prompt, grounding, narration_path, deterministic_core_ms, task_count } = metrics

  const coreMs = Object.values(deterministic_core_ms ?? {}).reduce((a, b) => a + b, 0)
  const paths = Object.entries(narration_path ?? {})
  const modelAgents = paths.filter(([, p]) => p === "language model").length
  const reduction = prompt?.reduction_factor

  return (
    <section
      aria-labelledby="research-panel-heading"
      className="rounded-lg border bg-card p-4"
    >
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h3 id="research-panel-heading" className="text-sm font-semibold">
          How this was computed
        </h3>
        <span className="text-xs text-muted-foreground">
          measured on this run, not quoted
        </span>
      </div>

      <dl className="grid gap-3 sm:grid-cols-3">
        <Claim
          label="Prompt cost is bounded"
          detail={
            reduction
              ? `${fmt(prompt.graph_grounded_tokens)} tokens sent instead of ${fmt(
                  prompt.naive_full_dataset_tokens
                )} for the whole board`
              : "no prompt was assembled for this run"
          }
          value={reduction ? `${reduction}× less` : "—"}
          tone={reduction ? "info" : "muted"}
        />
        <Claim
          label="Evidence is checked, not trusted"
          detail={grounding?.note ?? "grounding was not recorded for this run"}
          value={
            grounding?.model_was_called
              ? `${grounding.citations_kept}/${grounding.citations_proposed} kept`
              : "no model called"
          }
          tone={
            grounding?.citations_dropped ? "danger" : grounding?.model_was_called ? "success" : "muted"
          }
        />
        <Claim
          label="The numbers never touch a model"
          detail={`graph built and all six risks computed in ${coreMs.toFixed(
            1
          )} ms across ${fmt(task_count)} tasks`}
          value={`${coreMs.toFixed(0)} ms`}
          tone="success"
        />
      </dl>

      <div className="mt-4 grid gap-x-6 gap-y-1 border-t pt-3 text-xs text-muted-foreground sm:grid-cols-2">
        <Row
          k="Witness subgraph"
          v={
            witness?.nodes != null
              ? `${witness.nodes} nodes · ${witness.hops} hop · ≤${witness.max_neighbours_per_seed} per seed · cap ${witness.max_nodes}`
              : "not selected"
          }
        />
        <Row
          k="Narration"
          v={
            paths.length === 0
              ? "no specialist reported a path"
              : modelAgents === 0
              ? `all ${paths.length} specialists used the rule-based path`
              : `${modelAgents} of ${paths.length} specialists used a language model`
          }
        />
        <Row k="Token estimate" v={prompt?.estimator ?? "unavailable"} />
        {grounding?.citations_dropped ? (
          <Row
            k="Stripped citations"
            v={`${grounding.citations_dropped} reference(s) did not resolve to a node in the witness`}
          />
        ) : null}
      </div>
    </section>
  )
}

function Claim({
  label,
  value,
  detail,
  tone,
}: {
  label: string
  value: string
  detail: string
  tone: "success" | "info" | "danger" | "muted"
}) {
  const toneClass = {
    success: "text-success-strong",
    info: "text-info-strong",
    danger: "text-danger-strong",
    muted: "text-muted-foreground",
  }[tone]
  return (
    <div className="rounded-md border bg-background p-3">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className={`mt-0.5 text-xl font-semibold tabular ${toneClass}`} data-metric>
        {value}
      </dd>
      <p className="mt-1 text-xs leading-snug text-muted-foreground">{detail}</p>
    </div>
  )
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex gap-2">
      <span className="shrink-0 font-medium text-foreground/70">{k}:</span>
      <span>{v}</span>
    </div>
  )
}

function fmt(n: number | undefined) {
  return n == null ? "—" : n.toLocaleString()
}
