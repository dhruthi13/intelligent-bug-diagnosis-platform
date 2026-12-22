import asyncio
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List

from app.services.llm_provider_service import LlmProviderAdapter
from app.services.council_checks import examples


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


SYSTEM = (
    "Fix code. Meet EVERY requirement. Check normal, invalid and boundary inputs silently. "
    "Guard missing inputs first. Preserve valid behavior, signatures and unrelated lines. "
    "JSON: patch = complete runnable source with original indentation, no fences (empty if no source); "
    "cause and fix <=12 words each; tests = brief case names; confidence = estimate 0..1."
)


def response_schema(debate=False):
    fields = {key: {"type": "string"} for key in ("patch", "cause", "fix", "category")}
    fields.update({
        "severity": {"enum": ["low", "medium", "high", "critical", "unknown"]},
        "priority": {"enum": ["low", "medium", "high", "urgent", "unknown"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "tests": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
    })
    if debate:
        fields.update({k: {"type": "string"} for k in ("review_comments", "security_implications")})
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def build_prompt(context):
    # Preserve source and requirements verbatim. Omit empty form fields and verbose JSON escaping.
    fields = dict(context)
    description = fields.pop("description", "") or ""
    source = fields.pop("original_code", "") or ""
    parts = [f"{key}: {value}" for key, value in fields.items() if value not in (None, "", [], {})]
    if source:
        parts.append("Source:\n" + source)
    if description:
        parts.append("Requirements:\n" + description)
    return "\n".join(parts)


async def validate_patch(context, patch):
    source = context.get("original_code") or ""
    unchecked = {"syntax": "not_checked", "tests": "not_run"}
    if not patch:
        return dict(unchecked, syntax="no_patch")
    if not source.strip() or source.strip() == patch.strip():
        return dict(unchecked, preservation="failed")
    language = (context.get("language") or "").strip().lower()
    if language not in ("python", "py", "javascript", "js"):
        return unchecked
    if len(source) + len(patch) > 100_000:
        return dict(unchecked, syntax="unknown")
    python = language in ("python", "py")
    if python:
        worker = Path(__file__).with_name("council_checks.py")
        cmd = [sys.executable, "-I", "-S", str(worker)]
        payload = json.dumps(dict(source=source, patch=patch, description=context.get("description") or ""))
    else:
        node = shutil.which("node")
        if not node:
            return unchecked
        cmd, payload = [node, "--check", "-"], patch
    try:
        with tempfile.TemporaryDirectory() as cwd:
            result = await asyncio.to_thread(
                subprocess.run, cmd, cwd=cwd, input=payload.encode(), timeout=3,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env={k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ},
            )
        if python:
            return json.loads(result.stdout)
        return dict(unchecked, syntax="passed" if result.returncode == 0 else "failed")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return dict(unchecked, syntax="unknown")


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _patch(value):
    if not isinstance(value, str):
        return ""
    if value.strip().startswith("~~~") or value.strip().startswith("```"):
        lines = value.strip().splitlines()
        if lines[-1].strip() == lines[0][:3]:
            return "\n".join(lines[1:-1])
    return value if value.strip() else ""


def _issue(check):
    if check["syntax"] in ("failed", "unknown"):
        return "The proposed correction did not pass syntax validation."
    if check.get("preservation") == "failed":
        return "The proposal was unchanged or did not preserve the supplied code."
    if check["tests"] == "failed":
        return "The correction failed one or more examples in the report."
    return None


def _lookup_context(context):
    """Make explicit empty-list requirements testable for a simple two-argument lookup."""
    description = context.get("description") or ""
    rule = re.search(
        r"\b[Rr]eturn (None|True|False|-?\d{1,10}) for (?:[\w -]{1,100}, (?:or )?)?(?:an? )?empty list(?=[,.]| or |$)",
        description,
    )
    if not rule:
        return context
    try:
        module = ast.parse((context.get("original_code") or "")[:16000])
    except (SyntaxError, ValueError, RecursionError):
        return context
    if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
        return context
    fn = module.body[0]
    if len(fn.args.args) != 2 or len(fn.body) != 1 or not isinstance(fn.body[0], ast.Return):
        return context
    lookup = fn.body[0].value
    if not (isinstance(lookup, ast.Subscript) and isinstance(lookup.value, ast.Name)
            and isinstance(lookup.slice, ast.Name)
            and [lookup.value.id, lookup.slice.id] == [arg.arg for arg in fn.args.args]):
        return context
    if any(name == fn.name and args and args[0] == [] for name, args, _ in examples(description)):
        return context
    return dict(context, description=f"{description}\n{fn.name}([], 0) == {rule[1]}")


def _index_hint(source):
    """Ground the bounds check in the actual names used by a simple Python lookup."""
    try:
        tree = ast.parse(source[:16000])
    except (SyntaxError, ValueError, RecursionError):
        return ""
    lookups = {(n.value.id, n.slice.id) for n in ast.walk(tree)
               if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name)
               and isinstance(n.slice, ast.Name)}
    if len(lookups) != 1:
        return ""
    seq, index = lookups.pop()
    return (f" For this sequence the out-of-bounds condition is exactly "
            f"`{index} < -len({seq}) or {index} >= len({seq})`. Guard missing inputs first. "
            "This bounds check already covers empty sequences. Use the required fallback for each case.")


class EvaluationService:
    def __init__(self, adapter: LlmProviderAdapter) -> None:
        self.adapter = adapter

    async def _review(self, provider, context, timeout, debate):
        started = time.monotonic()
        system = SYSTEM
        if debate:
            system += " Challenge unsupported assumptions and prior findings. Give concise review comments and security implications."
        python = (context.get("language") or "").lower() in ("python", "py")
        report = (context.get("description") or "").lower()
        negative_indices = python and "negative" in report and ("indices" in report or "index" in report)
        nullable_mapping = python and "key" in report and "none" in report
        if python:
            context = _lookup_context(context)
            if "none" in report:
                system += " Check is None before all operations. Zero is not None."
            if negative_indices:
                system += " For valid negative indices use -len(seq) <= index < len(seq), not index >= 0."
            if nullable_mapping:
                system += " Guard a None mapping before key lookup. Keep zero values."
        schema = response_schema(debate)
        prompt = build_prompt(context)
        if negative_indices:
            prompt += _index_hint(context.get("original_code") or "")
        options = {}
        if provider == "ollama" and isinstance(self.adapter, LlmProviderAdapter):
            options = {"system": system, "schema": schema, "temperature": 0}
        else:
            prompt = system + "\nKeys: " + ", ".join(schema["required"]) + "\n" + prompt

        raw = await self.adapter.complete(provider, prompt, timeout=timeout, **options)
        parsed = _parse_model_json(_text(raw.get("text"))) if raw["status"] == "success" else {}
        cause = _text(parsed.get("cause") or parsed.get("root_cause_hypothesis") or parsed.get("diagnosis"))
        fix = _text(parsed.get("fix") or parsed.get("recommended_fix") or parsed.get("proposed_fix"))
        patch = _patch(parsed.get("patch") or parsed.get("proposed_code_patch"))
        check = await validate_patch(context, patch)
        patch = check.pop("merged_patch", patch)
        # One distinct, patch-only repair on concrete failures, within the original deadline.
        # Debate already has a review round. Never duplicate a failed network call.
        remaining = timeout - (time.monotonic() - started)
        if (options and not debate and patch and cause and fix and remaining > 2 and
                (check["syntax"] == "failed" or check["tests"] == "failed" or check.get("preservation") == "failed")):
            feedback = _issue(check)
            if check["tests"] == "failed":
                cases = list(examples(context.get("description") or ""))
                for number in check["failed"]:
                    name, args, expected = cases[number - 1]
                    feedback += f" Must pass: {name}({', '.join(map(repr, args))}) == {expected!r}."
            if nullable_mapping:
                feedback += " First guard the dictionary itself against None. Then check for a missing or None value."
            repair = await self.adapter.complete(
                provider, f"{prompt}\n{feedback}",
                timeout=remaining, temperature=0,
                system="Fix the rejected patch. Return only a complete corrected source string in JSON field patch. Preserve all requirements.",
                schema={"type": "object", "properties": {"patch": {"type": "string"}}, "required": ["patch"]},
            )
            for key in ("response_time_ms", "output_tokens", "prompt_tokens"):
                raw[key] = (raw.get(key) or 0) + (repair.get(key) or 0)
            candidate = _patch(_parse_model_json(_text(repair.get("text"))).get("patch"))
            if repair.get("status") == "success" and candidate:
                check = await validate_patch(context, candidate)
                patch = check.pop("merged_patch", candidate)
                parsed.pop("confidence", None)
                parsed.pop("confidence_score", None)
            check["repair_attempted"] = True
        confidence = parsed.get("confidence", parsed.get("confidence_score"))
        if type(confidence) not in (float, int) or not 0 <= confidence <= 1:
            confidence = None
        steps = parsed.get("tests", parsed.get("validation_steps"))
        error = raw.get("error")
        if raw["status"] == "success":
            if not cause or not fix:
                error = "The provider returned an incomplete diagnosis or recommendation."
            elif not patch and (context.get("original_code") or "").strip():
                error = "The provider returned no correction for the supplied source."
            else:
                error = _issue(check)
        status = raw["status"] if not error or raw["status"] != "success" else "failed"
        return {
            "provider": provider, "model": raw.get("model"), "execution_status": status,
            "severity": _text(parsed.get("severity")), "priority": _text(parsed.get("priority")),
            "confidence_score": confidence, "confidence_source": "model", "validation": check,
            "bug_category": _text(parsed.get("category") or parsed.get("bug_category")),
            "root_cause_diagnosis": cause, "affected_file": context.get("affected_file") or parsed.get("affected_file"),
            "affected_line": context.get("line_number") or parsed.get("affected_line"),
            "recommended_fix": error or fix, "proposed_code_patch": patch if status == "success" else "",
            "explanation": error or _text(parsed.get("explanation")) or cause,
            "validation_steps": [s for s in steps if isinstance(s, str)] if isinstance(steps, list) else [],
            "response_time_ms": raw.get("response_time_ms", 0), "error": error,
            "prompt_tokens": raw.get("prompt_tokens"), "output_tokens": raw.get("output_tokens"),
            **({k: _text(parsed.get(k)) for k in ("review_comments", "security_implications")} if debate else {}),
        }

    async def _round(self, providers, context, timeout, debate=False):
        unique = dict.fromkeys(p.strip().lower() for p in providers)
        return await asyncio.gather(*(self._review(p, context, timeout, debate) for p in unique))

    @staticmethod
    def _result(context, cards):
        return {
            "evaluation_id": f"EVAL-{uuid.uuid4().hex[:10].upper()}",
            "context": context, "scorecards": cards, "consensus": CouncilModerator().moderate(cards),
        }

    async def evaluate(self, providers: Iterable[str], context: Dict[str, Any], timeout: float = 60.0) -> Dict[str, Any]:
        return self._result(context, await self._round(providers, context, timeout))

    async def debate(self, providers: Iterable[str], context: Dict[str, Any], rounds: int = 1, timeout: float = 60.0) -> Dict[str, Any]:
        bounded_rounds = max(1, min(int(rounds), 3))
        providers = list(providers)
        rounds_output = []
        round_context = dict(context)
        for number in range(1, bounded_rounds + 1):
            cards = await self._round(providers, round_context, timeout, debate=True)
            findings = []
            for card in cards:
                findings.append({
                    **{key: card[key] for key in ("provider", "model", "execution_status", "response_time_ms", "error")},
                    "finding": {
                        "diagnosis": card["root_cause_diagnosis"], "code_analysis": card["explanation"],
                        "proposed_fix": card["recommended_fix"], "patch": card["proposed_code_patch"],
                        **{key: card[key] for key in ("security_implications", "review_comments", "confidence_score", "validation_steps")},
                    },
                })
            rounds_output.append({"round": number, "findings": findings})
            round_context["prior_round_findings"] = json.dumps([
                {key: item["finding"][key] for key in ("diagnosis", "proposed_fix", "review_comments")}
                for item in findings
            ], ensure_ascii=False, separators=(",", ":"))
        return {
            "debate_id": f"DEBATE-{uuid.uuid4().hex[:10].upper()}",
            "rounds": rounds_output, "bounded_round_limit": bounded_rounds,
            "final_evaluation": self._result(context, cards),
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
