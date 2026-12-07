# Agent Design

## Goal

The project organizes defect diagnosis into five modular agent responsibilities. These agents form the conceptual base for future autonomous workflows.

## 1. TRIAGE AGENT

Responsibilities:

- classify bug reports by type
- identify likely defect category
- determine severity and priority
- extract important information from the description and logs

## 2. LOG ANALYSIS AGENT

Responsibilities:

- parse logs and stack traces
- identify the exception type and failing component
- highlight the most relevant error lines
- extract contextual evidence from uploaded artifacts

## 3. ROOT CAUSE AGENT

Responsibilities:

- compare the new bug with similar historical cases
- examine the relationships between logs, stack traces, and component data
- suggest probable root cause patterns

## 4. DUPLICATE DETECTION AGENT

Responsibilities:

- retrieve matching historical issues using semantic similarity
- compare titles, descriptions, logs, and metadata
- flag likely duplicates before new work begins

## 5. REMEDIATION AGENT

Responsibilities:

- inspect similar historical resolutions
- propose likely fixes
- explain why a previous fix may be relevant
- provide a recommendation with rationale

## Current milestone scope

Milestone 2 implements the Triage Agent and Log Analysis Agent. Their deterministic, local-first logic is orchestrated whenever a bug is submitted or uploaded. The orchestrator executes agents independently and reports `completed`, `partial`, or `failed` status.

### Triage Agent

The triage agent combines keyword evidence, report completeness, and optional submitted component metadata. It returns severity, priority, affected component, confidence, and reasoning. Confidence is derived from matched evidence and available report fields rather than invented values.

### Log Analysis Agent

The log agent parses Python, Java, JavaScript/Node, and generic text formats. It extracts exception types, messages, file and method locations, line numbers, class names where supported, and probable code-path methods. Missing values remain `null` or empty lists.

## Milestone 3 implementation

Milestone 3 adds three evidence-aware local agents:

### Root Cause Agent
- Searches the existing historical ChromaDB collection through `HistoricalBugRAG`.
- Combines deterministic symptom rules with retrieved historical evidence.
- Returns hypotheses, per-hypothesis confidence, supporting evidence, historical bug IDs, and an explicit insufficient-evidence status.
- Keeps retrieved evidence, agent reasoning, and inferred hypotheses separate in its structured output.

### Duplicate Detection Agent
- Searches both historical records and the submitted-bug collection.
- Ranks matches from the existing Sentence Transformers embeddings and ChromaDB.
- Uses configurable likely-duplicate and related-issue thresholds.
- Classifies results as `Likely Duplicate`, `Related Issue`, or `New / No Significant Match`.
- The new submitted-bug collection prevents a previously submitted report from being classified by its own ID.

### Remediation Agent
- Uses triage, log, root-cause, duplicate, and historical-resolution inputs.
- Generates historical-evidence, agent-generated, or general-best-practice recommendations.
- Includes implementation guidance, supporting bug IDs, confidence, and validation steps.
- Never claims that a fix was applied or verified.

The agents are orchestrated independently. Retrieval and individual agent failures are recorded in `agent_failures`, while successful upstream outputs remain available. No external or paid LLM is used; the implementation is deterministic and local-first.
