import os
import sys


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "TLCrafter", "src")
sys.path.insert(0, SRC)

from grammar_checker import check_ctl_grammar, check_ltl_grammar, check_stl_grammar
from onion2ctl import convert_onion_string_to_ctl
from onion2ltl import convert_onion_string_to_ltl
from onion2stl import parse_onion_to_stl


def assert_ok(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    ltl_tree = '(Globally (Implies (Atomic: "request") (Eventually (Atomic: "grant"))))'
    assert_ok("correct" in check_ltl_grammar(ltl_tree).lower(), "LTL grammar check failed")
    ltl_formula, _ = convert_onion_string_to_ltl(ltl_tree)
    assert_ok(ltl_formula == "G((request -> F(grant)))", f"Unexpected LTL formula: {ltl_formula}")
    print(f"LTL formula: {ltl_formula}")

    ctl_tree = '(E (F (Atomic: "system reset")))'
    assert_ok("correct" in check_ctl_grammar(ctl_tree).lower(), "CTL grammar check failed")
    ctl_formula, _ = convert_onion_string_to_ctl(ctl_tree)
    assert_ok(ctl_formula == "EF((system reset))", f"Unexpected CTL formula: {ctl_formula}")
    print(f"CTL formula: {ctl_formula}")

    stl_tree = (
        'MetricScope(Operator="Globally", Interval=[0, "inf"], '
        'Child=Relation(Operator="Implies", Interval=None, '
        'Left=ASP(Com="System", Var="speed", Rel=">", Formula="100"), '
        'Right=MetricScope(Operator="Future", Interval=[0, 1], '
        'Child=ASP(Com="System", Var="brake_pressure", Rel=">", Formula="50"))))'
    )
    assert_ok("correct" in check_stl_grammar(stl_tree).lower(), "STL grammar check failed")
    stl_formula = parse_onion_to_stl([stl_tree])[0]
    assert_ok("F[0,1]" in stl_formula, f"Unexpected STL formula: {stl_formula}")
    print(f"STL formula: {stl_formula}")

    print("All deterministic smoke tests passed.")


if __name__ == "__main__":
    main()
