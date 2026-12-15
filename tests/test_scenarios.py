import json
from itertools import chain
from pathlib import Path

import pytest

from agent.intent import TRAIN, clean
from evaluate import CASES, MUTANTS, PROBES, experiment, run

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("case", CASES, ids=lambda c:c.id)
def test_contract(case):
    result = run(case)
    assert result["ok"], [x for x in result["rows"] if x["diff"]]


@pytest.mark.parametrize("fault,witness", [
    ("early","TX01"), ("day7","TX03"), ("round","TX03"),
    ("stale","ST02"), ("replay","ST05")])
def test_mutation(fault, witness):
    case = next(c for c in CASES if c.id == witness)
    assert run(case)["ok"]
    assert not run(case,fault)["ok"]


def test_probe_partition():
    train = {clean(s) for s in chain.from_iterable(TRAIN.values())}
    test = [clean(s) for s in chain.from_iterable(PROBES.values())]
    assert len(test) == len(set(test)) and not train.intersection(test)
    assert len({c.id for c in CASES}) == len(CASES)


def test_diagnostic_floor():
    # Separate from release-critical transactions. Report every miss.
    probes = experiment()["probes"]
    assert sum(x["ok"] for x in probes) / len(probes) >= 0.70


def test_snapshot():
    assert json.loads((ROOT/"report/results.json").read_text(encoding="utf8")) == experiment()


def test_fix_evidence():
    before = json.loads((ROOT/"docs/before.json").read_text(encoding="utf8"))
    assert {r["id"] for r in before} == {"NL01","NL02"}
    for item in before:
        assert not item["ok"]
        case = next(c for c in CASES if c.id == item["id"])
        assert run(case)["ok"]
