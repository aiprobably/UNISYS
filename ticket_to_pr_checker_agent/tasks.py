# tasks import agents and dummy data
from crewai import Task
from agents import (
    create_ticket_analyst,
    create_test_strategist,
    create_code_forecaster,
    create_pr_writer
)

from dummy_data import DUMMY_JIRA_TICKET, DUMMY_REPO_CONTEXT
from utils import format_repo_context

def build_tasks():
    #initiate agents
    ticket_analyst = create_ticket_analyst()
    test_strategist = create_test_strategist()
    code_forecaster = create_code_forecaster()
    pr_writer = create_pr_writer()

    repo_str = format_repo_context(DUMMY_REPO_CONTEXT)

    #ticket analyst - task 1
    task_analyze_ticket = Task(
        description=f"""
        Analyze the following Jira bug ticket in full detail.

JIRA TICKET : {DUMMY_JIRA_TICKET}

REPOSITORY : {repo_str}

Your deliverables:
1. **Ticket Summary** - one paragraph plain-english summary of what broke and why.
2. **Ambiguities Found** - numbered list of every unclear, missing or conflicting
piece of information in the ticket (be ruthless)
3. **Refined Acceptance Criteria** - rewrite all acceptance criteria as atomic,
testable statements (Given/When/Then format preferred)
4. **Edge Cases Identified** - List at least 4 edge cases the reporter did NOT
mention but that MUST be handled.
5. **Questions for Reporter** - what must be answered before development starts?

Be extremely thorough. This output feeds directly into test generation and code impact analysis.
Incomplete analysis here cascades into a bad PR.
""",
        expected_output=(
            "A structured markdown document with five sections:"
            "Ticket summary, Ambiguities found, Refined acceptance criteria,"
            "Edge cases identified, and questions for reporter"
        ),
        agent=ticket_analyst,
    )

    #test case generation - task 2
    task_generate_tests = Task(
        description=f"""
        Using the refined ticket analysis from the previous task and repository
        context below, generate a comprehensive test suite for BUG-987.

REPOSITORY CONTEXT : {repo_str}

Requirements:
- Produce exactly 8-12 test cases
- Cover ALL of: positive flows, negative flows, edge cases, race conditions,
regression (existing feature), and at least ONE security/auth check
- Format each test case as:
|ID| Test Name | Type | Preconditions | Steps | Expected Results|
- After the table, write a short paragraph on test automation strategy:
which tests belong in unit/integration/e2e layers, and which files
in the repo map to each test.
- Reference specific file names from the repo context (e.g. test_checkout.py).

Self-reflection check: before finalizing, re-read each test case and ask:
"Would a developer be able to implement this in pytest/Jest right now?"
If not, make it more specific.
        """,
        expected_output=(
            "A markdown table of 8-12 test cases with columns:"
            "ID, Test Name, Type, Preconditions, Steps, Expected Results."
            "Followed by a short paragraph on test automation strategy."
        ),
        agent=test_strategist,
        context=[task_analyze_ticket], # receives task 1 output here
    )

    #code change forecast - task 3
    task_forecast_changes = Task(
        description=f"""
Based on the ticket analysis (TASK 1) and test cases (TASK 2), predict every
file in the repository that needs to change to fix BUG-987.

REPOSITORY CONTEXT : {repo_str}

For each file produce:
- **File path** (exact, from repo context)
- **Change type** : Modify/Create/Delete
- **Why it needs to change**: 2-3 sentences referencing the bug root cause
- **What the change likely involves**: concrete description (e.g. "subscribe to ITEM_REMOVED event in button_state_manager.py and re-run stock validation")
- **Complexity**: Low/Medium/High + Justification
- **Risk of regression**: Low/Medium/High + what could break

Also produce:
- A **Dependency Map**: which file calls which (relevant to this bug)
- A **Root Cause Hypothesis**: your best single-sentence diagnosis of what went wrong architecturally

Self-reflection check: review your list against the known_issues in the repo
context. Did you account for the stock polling interval problem? Ask yourself tough questions.
        """,
        expected_output=(
            "A structured markdown section listing every file to change with "
            "Change Type, Why, What, Complexity, and Regression Risk. "
            "Plus a Dependency Map and Root Cause Hypothesis."
        ),
        agent=code_forecaster,
        context=[task_analyze_ticket, task_generate_tests],  #task 1 + task 2
    )

    #pr readme generator - task 4
    task_write_report = Task(
        description=f"""
        You have the full analysis from previous agents:
- Task 1: Refined ticket analysis & acceptance criteria
- Task 2: 8-12 test cases with automation strategy
- Task 3: File-level code change forecast with root cause

Now produce the FINAL PR Readiness Report for BUG-987. The report must be
a single, beautifully formatted markdown document with the exact sections:

---
# PR Readiness Report : BUG-987

## 1. Executive Summary
(3-4 sentence overview of the bug, its impact, and the proposed fix)

## 2. Readiness Score
**Score: xx/100** <emoji>
(table breaking down the score across 5 rubric dimensions, each 0-20 points)

## 3. Refined Acceptance Criteria
(copy from Task 1, formatted as a checklist)

## 4. Suggested PR Title
'fix: re-enable checkout button after removing out-of-stock item [BUG-987]'
(or your improved version)

## 5. Full PR Description
(ready to copy GitHub PR body with: Why, What changed, How to test,
screenshots/notes placeholder, checklist)

## 6. Recommended Test Cases
(the table from TASK 2 condensed if needed)

## 7. Predicted Files to Change
(table from Task 3)

## 8. Missing Items / Risks
(numbered list of anything NOT yet addressed that could block the merge)

## 9. Final Recommendation
(3-5 actionable bullet points for the developer picking this up)

## 10. Definition of Done
(checkbox list: code written, tests written, PR description complete, etc.)

Scoring Rubric:
- +20 pts: All acceptance criteria are covered by test cases
- +20 pts: All impacted files are identified
- +20 pts: Regression risks are documented
- +20 pts: PR description is complete and immediately usable
- +20 pts: No open questions or blockers remain

Be honest with the score - if something is missing, reflect it.
This report must be professional enough to show a VP of Engineering.
""",
        expected_output=(
            "A complete, polished markdown PR Readiness report with all 10 sections: "
            "Executive summary, Readiness score (0-100 with emoji), Refined acceptance "
            "criteria, Suggested PR Title, Full PR Description, Recommended Test Cases "
            "table, Predicted files to change table, Missing items/risks, Final "
            "recommendations, and Definition of Done checklist."
        ),
        agent=pr_writer,
        context=[task_analyze_ticket, task_generate_tests, task_forecast_changes],
    )

    tasks = [task_analyze_ticket, task_generate_tests, task_forecast_changes, task_write_report]
    agents = [ticket_analyst, test_strategist, code_forecaster, pr_writer]
    return tasks, agents
