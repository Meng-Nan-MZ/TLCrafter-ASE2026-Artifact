import os
import re
from collections import Counter

from onion2ctl import convert_onion_string_to_ctl
from onion2ltl import convert_onion_string_to_ltl
from onion2stl import parse_onion_to_stl


PROMPT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "prompts"))


def read_prompt_file(name):
    path = os.path.join(PROMPT_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def prompt(args):
    prompt_name = getattr(args, "prompt", "onion_stl")
    nl = getattr(args, "nl", "")

    if prompt_name == "classifier":
        return f"{read_prompt_file('classifier.txt')} \"{nl}\""

    if prompt_name in {"stl", "zero_shot_stl"}:
        return f"{read_prompt_file('zero_shot1.txt')}\n\nNatural Language: {nl}\nFINAL:"

    if prompt_name in {"ctl", "zero_shot_ctl"}:
        return f"{read_prompt_file('zero_shot2.txt')}\n\nNatural Language: {nl}\nFINAL:"

    if prompt_name == "onion_ltl":
        return f"""You translate natural-language requirements into OnionL, a Lisp-style intermediate representation for LTL.

Allowed syntax:
- Temporal unary nodes: (Globally CHILD), (Eventually CHILD), (Next CHILD)
- Boolean nodes: (Implies LEFT RIGHT), (AND LEFT RIGHT), (OR LEFT RIGHT), (NOT CHILD)
- Atomic leaf: (Atomic: "short predicate text")

Rules:
1. Preserve the requirement semantics as precisely as possible.
2. Use only the allowed syntax.
3. Output ONLY the OnionL expression wrapped in dollar signs.

Example:
Requirement: Whenever request holds, grant eventually holds.
Output: $(Globally (Implies (Atomic: "request") (Eventually (Atomic: "grant"))))$

Requirement:
{nl}
Output:"""

    if prompt_name == "onion_ctl":
        return f"""You translate natural-language requirements into OnionCTL, a Lisp-style intermediate representation for CTL.

Allowed syntax:
- Path quantifiers: (A CHILD), (E CHILD)
- Temporal unary nodes: (G CHILD), (F CHILD), (X CHILD)
- Temporal binary node: (U LEFT RIGHT)
- Boolean nodes: (Implies LEFT RIGHT), (AND LEFT RIGHT), (OR LEFT RIGHT), (NOT CHILD)
- Atomic leaf: (Atomic: "short predicate text")

Rules:
1. Use A for requirements that must hold on all paths.
2. Use E only when the natural language says a behavior is possible or there exists a path.
3. Path quantifiers must wrap temporal operators, for example (A (G ...)) or (E (F ...)).
4. Output ONLY the OnionCTL expression wrapped in dollar signs.

Example:
Requirement: The system must always be able to eventually reset.
Output: $(A (G (E (F (Atomic: "system reset")))))$

Requirement:
{nl}
Output:"""

    return f"""You translate natural-language requirements into OnionSTL, a Python-object intermediate representation for STL.

Allowed classes and fields:
- ASP(Com="System", Var="variable", Rel=">", Formula="value")
- MetricScope(Operator="Globally|Global|Future|Eventually", Interval=[start, end], Child=...)
- Relation(Operator="And|Or|Implies|Until|Since", Interval=None or [start, end], Left=..., Right=...)
- Event(Operator="Rise|Fall", Child=...)
- Logic(Operator="Not", Child=...)

Rules:
1. Use MetricScope for temporal scopes. Use Interval=[0, "inf"] if the scope is unbounded.
2. Use Relation for Boolean and Until/Since relations.
3. Use ASP for signal or variable predicates.
4. Output ONLY the OnionSTL object wrapped in dollar signs.

Example:
Requirement: If speed is greater than 100, brake_pressure must exceed 50 within 1 second.
Output: $MetricScope(Operator="Globally", Interval=[0, "inf"], Child=Relation(Operator="Implies", Interval=None, Left=ASP(Com="System", Var="speed", Rel=">", Formula="100"), Right=MetricScope(Operator="Future", Interval=[0, 1], Child=ASP(Com="System", Var="brake_pressure", Rel=">", Formula="50"))))$

Requirement:
{nl}
Output:"""


def extract_wrapped(text):
    dollar_matches = re.findall(r"\$(.*?)\$", text, re.DOTALL)
    if dollar_matches:
        return max(dollar_matches, key=len).strip()

    percent_matches = re.findall(r"%%\s*(.*?)\s*%%", text, re.DOTALL)
    if percent_matches:
        return percent_matches[-1].strip()

    cleaned = text.replace("```python", "").replace("```", "").strip()
    return cleaned


def choose_candidate(choices):
    extracted = [extract_wrapped(choice) for choice in choices if choice and choice.strip()]
    if not extracted:
        return ""
    counts = Counter(extracted)
    return counts.most_common(1)[0][0]


def confidence(candidate, choices):
    if not choices:
        return 0.0
    extracted = [extract_wrapped(choice) for choice in choices if choice and choice.strip()]
    if not extracted:
        return 0.0
    return extracted.count(candidate) / len(extracted)


def extract_info(choices, args, n=None):
    prompt_name = getattr(args, "prompt", "onion_stl")
    candidate = choose_candidate(choices)
    score = confidence(candidate, choices)

    final_formula = None
    if prompt_name in {"onion_stl", "stl"}:
        converted = parse_onion_to_stl([candidate])
        final_formula = converted[0] if converted else None
    elif prompt_name == "onion_ltl":
        final_formula, _ = convert_onion_string_to_ltl(candidate)
    elif prompt_name == "onion_ctl":
        final_formula, _ = convert_onion_string_to_ctl(candidate)
    else:
        final_formula = candidate

    return (candidate, score), final_formula

