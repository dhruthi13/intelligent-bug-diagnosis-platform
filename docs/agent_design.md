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

Milestone 1 implements the architectural foundation and retrieval layer. The modules are exposed as interfaces and service boundaries so future milestones can connect actual agent logic without reworking the platform structure.
