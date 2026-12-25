from sqlalchemy.orm import Session

from ..exceptions import ApiError
from ..llm.prompt import call_llm_with_checks, generate_rule_compilation_user_prompt
from ..llm.schema import LLMRuleGroupCompilation
from ..models.course import Course
from ..models.rule_group import RuleGroup
from ..repository.prompt_template import retrieve_by_purpose
from ..repository.rule_group import (
    create_rule_group as create_rule_group_repo,
)
from ..repository.rule_group import (
    name_exists,
    retrieve_all,
    retrieve_all_for_instructor,
    retrieve_by_id,
    retrieve_courses_for_rule_group,
    retrieve_name,
    retrieve_rules_for_rule_group,
    retrieve_user_by_id,
    soft_delete,
)
from ..repository.rule_group import (
    update_rule_group as update_rule_group_repo,
)
from ..schemas.rule_group import RuleGroupCreate, RuleGroupUpdate
from .competency import sort_competencies


def _audit(db: Session, entity) -> dict:
    return {
        "created_at": entity.created_at,
        "created_by": retrieve_user_by_id(db, entity.created_by),
        "updated_at": entity.updated_at,
        "updated_by": retrieve_user_by_id(db, entity.updated_by),
    }


def _course_summary(db: Session, course: Course) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "start_date": course.start_date,
        "end_date": course.end_date,
        "audit": _audit(db, course),
    }


def _rule_group_fields(db: Session, rule_group: RuleGroup) -> dict:
    courses = [
        _course_summary(db, course)
        for course in retrieve_courses_for_rule_group(db, rule_group.id)
    ]
    return {
        "id": rule_group.id,
        "name": rule_group.name,
        "number_of_courses": len(courses),
        "courses": courses,
        "rules": retrieve_rules_for_rule_group(db, rule_group.id),
        "audit": _audit(db, rule_group),
    }


def get_all_rule_groups(db: Session) -> list[dict]:
    return [_rule_group_fields(db, rule_group) for rule_group in retrieve_all(db)]


def get_rule_groups_for_instructor(db: Session, user_id: int) -> list[dict]:
    return [
        _rule_group_fields(db, rule_group)
        for rule_group in retrieve_all_for_instructor(db, user_id)
    ]


def get_rule_group_detail(db: Session, rule_group_id: int) -> dict | None:
    rule_group = retrieve_by_id(db, rule_group_id)
    if not rule_group:
        return None
    return _rule_group_fields(db, rule_group)


def is_name_available(db: Session, name: str, exclude_id: int | None = None) -> bool:
    return not name_exists(db, name, exclude_id)


def _sort_rule_competencies(db: Session, rules: list) -> None:
    competencies = sort_competencies(db, [rule.competencies for rule in rules])
    for rule, codes in zip(rules, competencies):
        rule.competencies = codes


def create_rule_group(db: Session, data: RuleGroupCreate, user_id: int) -> int:
    if name_exists(db, data.name):
        raise ApiError(
            409,
            "RULE_GROUP_NAME_ALREADY_EXISTS",
            "A rule group with this name already exists.",
        )
    _sort_rule_competencies(db, data.rules)
    rule_group = create_rule_group_repo(db, data.name, data.rules, user_id)
    return rule_group.id


def update_rule_group(
    db: Session, rule_group_id: int, data: RuleGroupUpdate, user_id: int
) -> list[int]:
    """Returns rule IDs needing prompt generation."""
    rule_group = retrieve_by_id(db, rule_group_id)
    if not rule_group:
        raise ApiError(404, "RULE_GROUP_NOT_FOUND", "Rule group not found.")
    if name_exists(db, data.name, exclude_id=rule_group_id):
        raise ApiError(
            409,
            "RULE_GROUP_NAME_ALREADY_EXISTS",
            "A rule group with this name already exists.",
        )
    _sort_rule_competencies(db, data.rules)
    return update_rule_group_repo(db, rule_group, data.name, data.rules, user_id)


def _compiled_ids_problem(response, expected_rule_ids: list[int]) -> str | None:
    returned = sorted(rule.rule_id for rule in response.rules)
    if returned != expected_rule_ids:
        return f"Expected rule ids {expected_rule_ids}, got {returned}"
    return None


def _render_criteria(compiled_rule) -> str:
    checks = "\n".join(f"- {check}" for check in compiled_rule.checks)
    return (
        f"Checks:\n{checks}\n"
        f"Grade 2: {compiled_rule.grade_2}\n"
        f"Grade 1: {compiled_rule.grade_1}\n"
        f"Grade 0: {compiled_rule.grade_0}"
    )


def compile_rule_group(db: Session, rule_group_id: int, llm) -> None:
    rules = retrieve_rules_for_rule_group(db, rule_group_id)
    to_process = [
        rule for rule in rules if not rule.prompt_description or not rule.generated_description
    ]
    if not to_process:
        return
    other_rules = [rule for rule in rules if rule not in to_process]
    expected_rule_ids = sorted(rule.id for rule in to_process)

    template = retrieve_by_purpose(db, "Rule Compilation")
    response = call_llm_with_checks(
        llm,
        LLMRuleGroupCompilation,
        template.system_text,
        generate_rule_compilation_user_prompt(
            template, retrieve_name(db, rule_group_id), to_process, other_rules
        ),
        lambda r: _compiled_ids_problem(r, expected_rule_ids),
    )

    rules_by_id = {rule.id: rule for rule in to_process}
    for compiled_rule in response.rules:
        rule = rules_by_id[compiled_rule.rule_id]
        rule.prompt_description = _render_criteria(compiled_rule)
        rule.generated_description = compiled_rule.generated_description
    db.commit()


def delete_rule_group(db: Session, rule_group_id: int) -> None:
    # Locked, so a course can't start using the rule group between the check and
    # the delete (saving a course share-locks the rule groups it links).
    rule_group = retrieve_by_id(db, rule_group_id, lock=True)
    if not rule_group:
        raise ApiError(404, "RULE_GROUP_NOT_FOUND", "Rule group not found.")
    courses = retrieve_courses_for_rule_group(db, rule_group_id)
    if courses:
        raise ApiError(
            409,
            "RULE_GROUP_IN_USE",
            "The rule group is used by assignments and can't be deleted.",
            data={
                "courses": [
                    {"id": course.id, "name": course.name}
                    for course in sorted(courses, key=lambda c: (c.name, c.id))
                ]
            },
        )
    soft_delete(db, rule_group)
