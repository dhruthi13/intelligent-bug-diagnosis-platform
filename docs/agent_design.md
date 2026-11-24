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

### Future milestone scope

Root cause, duplicate detection, and remediation remain future work. Their existing service interfaces remain in the orchestrator but Milestone 2 does not require LLM or paid API dependencies.
