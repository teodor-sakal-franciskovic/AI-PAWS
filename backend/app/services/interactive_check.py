"""Running one interactive check through the LLM."""

import re
import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from ..llm.prompt import call_llm_with_checks, generate_interactive_check_prompt
from ..llm.schema import LLMInteractiveEvidence, LLMInteractiveResponse
from ..models.interactive import CheckStatus, ContextVersion, InteractiveCheck
from ..models.submission import Submission
from ..repository.assignment import retrieve_assignment_rules
from ..repository.assignment import retrieve_by_id as retrieve_assignment_by_id
from ..repository.course import retrieve_feedback_language_name
from ..repository.prompt_template import retrieve_by_purpose
from ..repository.rule import retrieve_rules_for_assignment
from ..utils.feedback import RULE_FULFILLED_TEXT
from ..utils.logger import logger
from ..utils.words import without_references
from .feedback import DEFAULT_FEEDBACK_LANGUAGE, MAX_PARALLEL_GROUP_CALLS
from .rule_group import compile_rule_group

PURPOSE = "Interactive Check"
NOT_CHECKED_TEXTS = {
    "FRAGMENT": "Pravilo nije pregledano jer tekst još nije dovoljno dug.",
    "NO_PREVIOUS_TEXT": "Pravilo nije pregledano jer nema teksta prethodnih poglavlja.",
}
DEFERRED_TEXT = (
    "Pravilo još nije pregledano jer prvo treba ispraviti pravila iz prethodnog koraka."
)
STATES = {2: "FULFILLED", 1: "PARTIALLY_FULFILLED", 0: "NOT_FULFILLED"}
CONTEXT_CHARACTERS = 20


def rule_steps(rule_groups: list[dict], order: list[list[str]]) -> dict[int, int]:
    """In which step each rule is checked: that of its earliest competency, or the
    last one if the order has none of them. Steps without rules don't count."""
    positions = {
        rule["id"]: next(
            (
                position
                for position, step in enumerate(order)
                if not set(step).isdisjoint(rule.get("competencies") or [])
            ),
            len(order),
        )
        for group in rule_groups
        for rule in group["rules"]
    }
    used = sorted(set(positions.values()))
    return {rule_id: used.index(position) for rule_id, position in positions.items()}


def _utf16_length(text: str) -> int:
    """JavaScript counts string positions in UTF-16 units."""
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


def find_anchors(text: str, evidence: list[LLMInteractiveEvidence]) -> list[dict]:
    """Where the quoted passages are. A quote that isn't in the text is dropped.

    A repeated quote is told apart by the words before it; if those don't settle
    it, every occurrence is marked.
    """
    spans: set[tuple[int, int]] = set()
    for item in evidence[:3]:
        words = item.quote.split()
        if not words:
            continue
        matches = list(re.finditer(r"\s+".join(map(re.escape, words)), text))
        before = item.preceding_text.split()
        if len(matches) > 1 and before:
            narrowed = [
                match
                for match in matches
                if text[: match.start()].split()[-len(before) :] == before
            ]
            matches = narrowed or matches
        spans.update(match.span() for match in matches)

    return [
        {
            "start": _utf16_length(text[:start]),
            "end": _utf16_length(text[:end]),
            "quote": text[start:end],
            "prefix": text[max(0, start - CONTEXT_CHARACTERS) : start],
            "suffix": text[end : end + CONTEXT_CHARACTERS],
        }
        for start, end in sorted(spans)
    ]


def _response_problem(
    response: LLMInteractiveResponse,
    expected_rule_ids: list[int],
    partial: bool,
    has_previous: bool,
) -> str | None:
    returned = sorted(result.rule_id for result in response.results)
    if returned != expected_rule_ids:
        return f"Expected rule ids {expected_rule_ids}, got {returned}"
    for result in response.results:
        if result.not_assessable is None:
            if result.grade is None:
                return f"Rule {result.rule_id} has no grade"
            if result.grade < 2 and not result.explanation.strip():
                return f"Rule {result.rule_id} has no explanation"
        elif result.not_assessable == "FRAGMENT" and not partial:
            return f"Rule {result.rule_id} called a whole text a fragment"
        elif result.not_assessable == "NO_PREVIOUS_TEXT" and has_previous:
            return f"Rule {result.rule_id} ignored the previous text"
    return None


def _previous_text(db: Session, check: InteractiveCheck) -> str:
    source = None
    if check.context_version_id:
        source = db.get(ContextVersion, check.context_version_id)
    elif check.context_submission_id:
        source = db.get(Submission, check.context_submission_id)
    return without_references(source.text).strip() if source else ""


def _compile_missing(db: Session, assignment_id: int, llm) -> list:
    """The assignment's rules, compiling the rule groups that still need it."""
    rules = retrieve_rules_for_assignment(db, assignment_id)
    uncompiled = {rule.rule_group_id for rule in rules if rule.needs_compiling}
    for rule_group_id in uncompiled:
        try:
            compile_rule_group(db, rule_group_id, llm)
        except Exception as e:
            logger.warning(
                f"[BACKGROUND] Couldn't compile rule group {rule_group_id}, checking from the instructor's text: {e}"
            )
            db.rollback()
    return retrieve_rules_for_assignment(db, assignment_id) if uncompiled else rules


def _call_per_group(llm, system_prompt: str, calls: list, partial, has_previous) -> list:
    """One call per rule group, in parallel.

    The others start once the first one begins to answer: the shared part of the
    prompt is cached by then and they can read it.
    """
    cache_ready = threading.Event()

    def check_group(call, on_start=None):
        expected_rule_ids, user_prompt = call
        try:
            return call_llm_with_checks(
                llm,
                LLMInteractiveResponse,
                system_prompt,
                user_prompt,
                lambda r: _response_problem(r, expected_rule_ids, partial, has_previous),
                on_start=on_start,
            ).results
        finally:
            if on_start:
                on_start()

    with ThreadPoolExecutor(
        max_workers=max(2, min(len(calls), MAX_PARALLEL_GROUP_CALLS))
    ) as pool:
        futures = [pool.submit(check_group, calls[0], cache_ready.set)]
        cache_ready.wait()
        futures += [pool.submit(check_group, call) for call in calls[1:]]
        return [result for future in futures for result in future.result()]


def evaluate_check(db: Session, llm, check: InteractiveCheck) -> None:
    """Fills in the check's results and marks it completed (without committing)."""
    assignment = retrieve_assignment_by_id(db, check.assignment_id)
    checked_ids = {
        rule["id"] for group in check.rule_groups for rule in group["rules"]
    }
    all_rules = _compile_missing(db, assignment.id, llm)
    rules = [rule for rule in all_rules if rule.rule_id in checked_ids]

    # Rules the AI doesn't check aren't mentioned to it at all.
    ai_rules = [rule for rule in all_rules if rule.include_in_prompt]

    previous_text = _previous_text(db, check)
    partial = (
        assignment.min_words is not None and check.word_count < assignment.min_words
    )
    template = retrieve_by_purpose(db, PURPOSE)
    system_prompt = template.system_text.format(
        feedback_language=retrieve_feedback_language_name(db, assignment.course_id)
        or DEFAULT_FEEDBACK_LANGUAGE
    )

    def check_rules(step_rules: list) -> list:
        rules_by_group: dict[int, list] = {}
        for rule in step_rules:
            rules_by_group.setdefault(rule.rule_group_id, []).append(rule)
        calls = [
            (
                sorted(rule.rule_id for rule in group_rules),
                generate_interactive_check_prompt(
                    template,
                    assignment.name,
                    assignment.description,
                    ai_rules,
                    previous_text,
                    check.text,
                    partial,
                    group_rules,
                ),
            )
            for group_rules in rules_by_group.values()
        ]
        logger.info(f"Checking {len(step_rules)} rules in {len(calls)} LLM calls...")
        return _call_per_group(llm, system_prompt, calls, partial, bool(previous_text))

    steps = rule_steps(check.rule_groups, check.competency_order)
    results = {}
    deferred_ids = set()
    # A step waits until every rule of the steps before it is fulfilled.
    for step in sorted({steps[rule.rule_id] for rule in rules}):
        if any(result.grade in (0, 1) for result in results.values()):
            deferred_ids = {
                rule.rule_id for rule in rules if rule.rule_id not in results
            }
            break
        step_rules = [rule for rule in rules if steps[rule.rule_id] == step]
        results.update((result.rule_id, result) for result in check_rules(step_rules))

    # Compiling above may have generated descriptions the snapshot doesn't have yet.
    generated = {
        row.rule_id: row.generated_description
        for row in retrieve_assignment_rules(db, assignment.id)
    }
    check.rule_groups = [
        {
            **group,
            "rules": [
                _checked_rule(
                    {
                        **rule,
                        "generated_description": rule["generated_description"]
                        or generated.get(rule["id"]),
                    },
                    results.get(rule["id"]),
                    check.text,
                    rule["id"] in deferred_ids,
                )
                for rule in group["rules"]
            ],
        }
        for group in check.rule_groups
    ]
    check.status = CheckStatus.COMPLETED.value


def _checked_rule(rule: dict, result, text: str, deferred: bool) -> dict:
    if deferred:
        return {**rule, "explanation": DEFERRED_TEXT}
    if result is None:
        return rule
    if result.not_assessable:
        return {**rule, "explanation": NOT_CHECKED_TEXTS[result.not_assessable]}
    if result.grade == 2:
        # Always the same sentence, so it isn't left to the LLM.
        return {**rule, "state": STATES[2], "explanation": RULE_FULFILLED_TEXT}
    return {
        **rule,
        "state": STATES[result.grade],
        "explanation": result.explanation.strip(),
        "anchors": find_anchors(text, result.evidence),
    }
