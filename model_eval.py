"""Optional black-box intent benchmark. Loopback only, no credentials."""
import argparse
from collections import Counter
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path

from scenarios import PROBES

PROMPT = ("为电商售后语句分类。查物流返回 track，申请退款返回 refund，"
          "咨询退货规则返回 policy，其他或意图不明确返回 clarify。"
          "只输出一个小写英文标签，不要解释。")
INVALID = "<invalid>"
ERROR = "<error>"


def classify(port, model, text):
    conn = HTTPConnection("127.0.0.1", port, timeout=30)
    body = dict(model=model, temperature=0.3, stream=False,
                messages=[{"role":"system","content":PROMPT},
                          {"role":"user","content":text}])
    try:
        conn.request("POST","/v1/chat/completions",json.dumps(body).encode(),
                     {"Content-Type":"application/json"})
        r = conn.getresponse()
        if r.status != 200:
            return ERROR
        label = json.loads(r.read(65536))["choices"][0]["message"]["content"]
        if not isinstance(label,str) or label.strip() not in PROBES:
            return INVALID
        return label.strip()
    except (KeyError, TypeError, ValueError, IndexError, OSError, HTTPException):
        return ERROR
    finally:
        conn.close()


def benchmark(port, model, repeats, samples=PROBES):
    rows = []
    for label, group in samples.items():
        for text in group:
            answers = [classify(port,model,text) for _ in range(repeats)]
            rows.append(dict(text=text, expected=label, answers=answers,
                             stable=len(set(answers))==1 and answers[0] in PROBES))
            if len(rows)==1 and all(a==ERROR for a in answers):
                raise RuntimeError("No usable response. Check port, service and model name.")
    counts = Counter(a for row in rows for a in row["answers"])
    hits = sum(r["answers"].count(r["expected"]) for r in rows)
    return dict(model=model, repeats=repeats, temperature=0.3, samples=len(rows),
                accuracy=hits/(len(rows)*repeats), stable_rate=sum(r["stable"] for r in rows)/len(rows),
                invalid=counts[INVALID], errors=counts[ERROR], rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--model",required=True)
    cli.add_argument("--port",type=int,default=11434)
    cli.add_argument("--repeats",type=int,choices=range(2,11),default=3)
    args=cli.parse_args()
    if not 1 <= args.port <= 65535:
        cli.error("Invalid port")
    try:
        result=benchmark(args.port,args.model,args.repeats)
    except RuntimeError as exc:
        cli.error(str(exc))
    out=Path("report/model-results.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print({k:v for k,v in result.items() if k!="rows"},out)
    raise SystemExit(int(bool(result["invalid"] or result["errors"])))
