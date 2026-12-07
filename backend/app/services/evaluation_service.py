import json
import uuid
from typing import Any, Dict, Iterable, List

from app.services.llm_provider_service import LlmProviderAdapter


def _parse_model_json(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start:end + 1])
                return parsed if isinstance(parsed, dict) else {}
            except json.JSONDecodeError:
                return {}
    return {}


def _normalized(value: Any) -> str:
    return str(value or "").strip().lower()


def build_prompt(context: Dict[str, Any]) -> str:
    return (
        "Analyze the software defect below. Do not claim patches were tested. "
        "Return only valid JSON with keys: bug_category, severity, priority, confidence_score, "
        "root_cause_hypothesis, affected_file, affected_line, recommended_fix, proposed_code_patch, "
        "explanation, validation_steps. confidence_score must be a number between 0 and 1. "
        "If source code is unavailable, proposed_code_patch must be an empty string and the uncertainty must be explained.\n\n"
        f"BUG_CONTEXT={json.dumps(context, ensure_ascii=False)}"
    )


class EvaluationService:
    def __init__(self, adapter: LlmProviderAdapter) -> None:
        self.adapter = adapter

    async def evaluate(self, providers: Iterable[str], context: Dict[str, Any], timeout: float = 60.0) -> Dict[str, Any]:
        scorecards = []
        from asyncio import gather
        tasks = [self.adapter.complete(provider, build_prompt(context), timeout=timeout) for provider in providers]
        results = await gather(*tasks)
        for raw in results:
            provider = raw["provider"]
            if raw["status"] != "success":
                scorecards.append({
                    "provider": provider,
                    "model": None,
                    "severity": None,
                    "priority": None,
                    "confidence_score": None,
                    "bug_category": None,
                    "root_cause_diagnosis": None,
                    "affected_file": None,
                    "affected_line": None,
                    "recommended_fix": None,
                    "proposed_code_patch": None,
                    "explanation": raw.get("error") or "Provider did not return a response.",
                    "validation_steps": [],
                    "execution_status": raw["status"],
                    "response_time_ms": raw.get("response_time_ms", 0),
                    "error": raw.get("error"),
                })
                continue
            parsed = _parse_model_json(raw.get("text", ""))
            if not parsed:
                parsed = {
                    "severity": "unknown",
                    "priority": "unknown",
                    "bug_category": "incomplete_response",
                    "root_cause_hypothesis": "The provider response was not valid structured JSON.",
                    "explanation": "The provider response could not be parsed into the required schema.",
                }
            scorecards.append({
                "provider": provider,
                "model": raw.get("model"),
                "severity": parsed.get("severity"),
                "priority": parsed.get("priority"),
                "confidence_score": parsed.get("confidence_score"),
                "bug_category": parsed.get("bug_category"),
                "root_cause_diagnosis": parsed.get("root_cause_hypothesis"),
                "affected_file": parsed.get("affected_file"),
                "affected_line": parsed.get("affected_line"),
                "recommended_fix": parsed.get("recommended_fix"),
                "proposed_code_patch": parsed.get("proposed_code_patch"),
                "explanation": parsed.get("explanation"),
                "validation_steps": parsed.get("validation_steps") if isinstance(parsed.get("validation_steps"), list) else [],
                "execution_status": "success",
                "response_time_ms": raw.get("response_time_ms", 0),
            })
        consensus = CouncilModerator().moderate(scorecards)
        return {
            "evaluation_id": f"EVAL-{uuid.uuid4().hex[:10].upper()}",
            "context": context,
            "scorecards": scorecards,
            "consensus": consensus,
        }

    async def debate(self, providers: Iterable[str], context: Dict[str, Any], rounds: int = 1, timeout: float = 60.0) -> Dict[str, Any]:
        bounded_rounds = max(1, min(int(rounds), 3))
        providers = list(dict.fromkeys(providers))
        rounds_output = []
        prior = ""
        for round_number in range(1, bounded_rounds + 1):
            round_context = dict(context)
            if prior:
                round_context["prior_round_findings"] = prior
            prompt = (
                "You are an independent reviewer in a bounded defect debate. "
                "Identify contradictions and challenge unsupported assumptions. "
                "Return only valid JSON with keys: diagnosis, code_analysis, security_implications, "
                "proposed_fix, patch, review_comments, confidence_score, validation_steps.\n\n"
                f"CONTEXT={build_prompt(round_context)}"
            )
            from asyncio import gather
            responses = await gather(*[
                self.adapter.complete(provider, prompt, timeout=timeout)
                for provider in providers
            ])
            findings = []
            for raw in responses:
                parsed = _parse_model_json(raw.get("text", "")) if raw["status"] == "success" else {}
                findings.append({
                    "provider": raw["provider"],
                    "model": raw.get("model"),
                    "execution_status": raw["status"],
                    "response_time_ms": raw.get("response_time_ms", 0),
                    "finding": parsed,
                    "error": raw.get("error"),
                })
            rounds_output.append({"round": round_number, "findings": findings})
            prior = json.dumps(findings, ensure_ascii=False)
        evaluation = await self.evaluate(providers, context, timeout=timeout)
        return {
            "debate_id": f"DEBATE-{uuid.uuid4().hex[:10].upper()}",
            "rounds": rounds_output,
            "bounded_round_limit": bounded_rounds,
            "final_evaluation": evaluation,
        }


class CouncilModerator:
    FIELDS = ("severity", "priority", "root_cause_diagnosis", "affected_file")

    def moderate(self, scorecards: List[Dict[str, Any]]) -> Dict[str, Any]:
        successful = [item for item in scorecards if item.get("execution_status") == "success"]
        if not successful:
            return {
                "status": "no_successful_responses",
                "single_model_assessment": False,
                "agreement_percentage": None,
                "final_severity": "unknown",
                "final_priority": "unknown",
                "root_cause_hypothesis": "No participating model returned a usable response.",
                "preferred_remediation": None,
                "consensus_explanation": "A consensus could not be calculated.",
                "disagreement_summary": "All participating providers failed or returned incomplete responses.",
                "validation_plan": [],
            }
        if len(successful) == 1:
            item = successful[0]
            return {
                "status": "single_model_assessment",
                "single_model_assessment": True,
                "agreement_percentage": None,
                "final_severity": item.get("severity") or "unknown",
                "final_priority": item.get("priority") or "unknown",
                "root_cause_hypothesis": item.get("root_cause_diagnosis"),
                "preferred_remediation": item.get("recommended_fix"),
                "consensus_explanation": "This is a single-model assessment, not a multi-model consensus.",
                "disagreement_summary": "No cross-model disagreement can be calculated from one successful response.",
                "validation_plan": item.get("validation_steps") or [],
            }

        severities = [_normalized(item.get("severity")) for item in successful]
        priorities = [_normalized(item.get("priority")) for item in successful]
        roots = [_normalized(item.get("root_cause_diagnosis")) for item in successful]

        def majority(values: List[str], fallback: str) -> str:
            counts = {}
            for value in values:
                if value:
                    counts[value] = counts.get(value, 0) + 1
            return max(counts, key=counts.get) if counts else fallback

        agreement_values = []
        disagreement_fields = []
        for field in self.FIELDS:
            values = [_normalized(item.get(field)) for item in successful]
            unique = {value for value in values if value}
            if len(unique) <= 1:
                agreement_values.append(1.0)
            else:
                agreement_values.append(
                    sum(1 if values[i] == values[j] else 0 for i in range(len(values)) for j in range(i + 1, len(values)))
                    / max(1, len(values) * (len(values) - 1) / 2)
                )
                disagreement_fields.append(field)

        agreement = round(sum(agreement_values) / len(agreement_values) * 100, 1)
        preferred = majority([_normalized(item.get("recommended_fix")) for item in successful], "")
        remediation = next((item.get("recommended_fix") for item in successful if _normalized(item.get("recommended_fix")) == preferred), None)
        validation = []
        for item in successful:
            for step in item.get("validation_steps") or []:
                if step not in validation:
                    validation.append(step)
        return {
            "status": "completed",
            "single_model_assessment": False,
            "agreement_percentage": agreement,
            "agreement_method": "Mean pairwise exact agreement across severity, priority, root-cause diagnosis, and affected file among successful model responses.",
            "final_severity": majority(severities, "unknown"),
            "final_priority": majority(priorities, "unknown"),
            "root_cause_hypothesis": majority(roots, "insufficient evidence"),
            "preferred_remediation": remediation,
            "consensus_explanation": "The consensus is based only on successful participating model responses.",
            "disagreement_summary": "Disagreements remain in: " + ", ".join(disagreement_fields) + "." if disagreement_fields else "No disagreement was found in the four compared fields.",
            "validation_plan": validation,
        }
