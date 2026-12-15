"""Executable business oracle, mutation experiment and static report builder."""
import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

from agent.intent import predict
from agent.service import MUTANTS, Shop
from scenarios import CASES, PROBES

ROOT = Path(__file__).resolve().parent
TOOLS = {"cancel": [], "clarify": [], "policy": [], "need_order": [],
         "refunded": ["lookup","refund"]}


def run(case, fault=None):
    shop = Shop(fault)
    rows, expected_ledger = [], []
    try:
        for step in case.steps:
            result = shop.turn(step.session, step.text, step.order)
            if step.action == "refunded":
                expected_ledger.append([step.order, step.cents])
            expected = dict(action=step.action, calls=TOOLS.get(step.action, ["lookup"]),
                            cents=step.cents, ledger=expected_ledger.copy())
            result["ledger"] = shop.ledger()
            diff = [k for k, v in expected.items() if result[k] != v]
            if not result["message"] or step.contains not in result["message"]:
                diff.append("message")
            rows.append(dict(input=asdict(step), expected=expected, actual=result, diff=diff))
    finally:
        shop.close()
    return dict(id=case.id, title=case.title, group=case.group, priority=case.priority,
                ok=all(not r["diff"] for r in rows), rows=rows)


def experiment():
    base = [run(c) for c in CASES]
    changes = {}
    for key, title in MUTANTS.items():
        failed = [r for c, ref in zip(CASES,base) if ref["ok"] and not (r:=run(c,key))["ok"]]
        changes[key] = dict(title=title, failed=failed)
    probes = []
    for label, samples in PROBES.items():
        for text in samples:
            got, score = predict(text)
            probes.append(dict(text=text, expected=label, actual=got, score=score, ok=label==got))
    return dict(base=base, changes=changes, probes=probes)


def export(data, dest):
    dest.mkdir(parents=True, exist_ok=True)
    template = (ROOT/"view.html").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c")
    (dest/"index.html").write_text(template.replace("__DATA__",payload),encoding="utf8")
    (dest/"results.json").write_text(payload,encoding="utf8")
    with (dest/"cases.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["编号","模块","优先级","标题","轮次","会话","订单","用户输入","预期动作","实际动作",
                         "预期工具","实际工具","预期账本（分）","实际账本（分）","结果"])
        for c in data["base"]:
            for i,row in enumerate(c["rows"],1):
                q,e,a=row["input"],row["expected"],row["actual"]
                writer.writerow([c["id"],c["group"],c["priority"],c["title"],i,q["session"],q["order"],
                                 q["text"],e["action"],a["action"],e["calls"],a["calls"],e["ledger"],
                                 a["ledger"],",".join(row["diff"]) or "PASS"])


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT/"report")
    args=parser.parse_args()
    data=experiment()
    export(data,args.out)
    bad=[c["id"] for c in data["base"] if not c["ok"]]
    alive=[k for k,v in data["changes"].items() if not v["failed"]]
    print("Scenarios:",len(CASES),"failed:",bad,"surviving mutations:",alive)
    print("Intent probes:",sum(x["ok"] for x in data["probes"]),"/",len(data["probes"]))
    print(args.out/"index.html")
    raise SystemExit(int(bool(bad or alive)))
