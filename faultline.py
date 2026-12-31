"""Offline analysis of nested, synchronous distributed-trace spans."""
from __future__ import annotations
import argparse
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

@dataclass(frozen=True)
class Span:
    trace: str
    id: str
    parent: str | None
    service: str
    start_ms: float
    end_ms: float
    error: bool = False

    def __post_init__(self):
        if not all(isinstance(x, str) and x for x in (self.trace, self.id, self.service)):
            raise ValueError("trace, id and service must be nonempty")
        if self.parent is not None and not isinstance(self.parent, str):
            raise ValueError("parent must be a string or null")
        if not all(type(x) in (int, float) and math.isfinite(x) for x in (self.start_ms, self.end_ms)) or self.start_ms > self.end_ms:
            raise ValueError("invalid span interval")
        if not isinstance(self.error, bool):
            raise ValueError("error must be boolean")

def percentile(values, q):
    values = sorted(values)
    return values[max(0, math.ceil(len(values)*q)-1)] if values else None

def covered(intervals):
    total = 0.0
    right = None
    for lo, hi in sorted(intervals):
        if right is None or lo >= right:
            total += hi-lo
        else:
            total += max(0, hi-right)
        right = hi if right is None else max(right,hi)
    return total

def inspect(spans):
    spans = list(spans)
    if not spans or len({s.trace for s in spans}) != 1:
        raise ValueError("expected spans from exactly one trace")
    by_id = {}
    children = defaultdict(list)
    for s in spans:
        if s.id in by_id:
            raise ValueError("duplicate span: "+s.id)
        by_id[s.id] = s
    roots = [s for s in spans if s.parent is None]
    if len(roots) != 1:
        raise ValueError("expected one root")
    root = roots[0]
    for s in spans:
        if s.parent is not None:
            p = by_id.get(s.parent)
            if p is None or s.start_ms < p.start_ms or s.end_ms > p.end_ms:
                raise ValueError("missing parent or out-of-window child")
            children[p.id].append(s)
    seen = set()
    stack = [root]
    rows = []
    while stack:
        s = stack.pop()
        if s.id in seen:
            raise ValueError("cycle")
        seen.add(s.id)
        kids = children[s.id]
        duration = s.end_ms-s.start_ms
        exclusive = max(0, duration-covered((c.start_ms,c.end_ms) for c in kids))
        rows.append(dict(id=s.id, parent=s.parent, service=s.service,
                         start_ms=s.start_ms-root.start_ms, duration_ms=duration,
                         exclusive_ms=exclusive, error=s.error))
        stack.extend(reversed(sorted(kids,key=lambda x:(x.start_ms,x.id))))
    if len(seen) != len(spans):
        raise ValueError("disconnected or cyclic spans")
    return dict(trace=root.trace, duration_ms=root.end_ms-root.start_ms, spans=rows)

def load(path):
    groups = defaultdict(list)
    with Path(path).open(encoding="utf-8") as source:
        for line_no,line in enumerate(source,1):
            if line.strip():
                try:
                    s = Span(**json.loads(line))
                    groups[s.trace].append(s)
                except (ValueError, TypeError) as e:
                    raise ValueError(f"{path}:{line_no}: {e}") from e
    if not groups:
        raise ValueError("no traces")
    return [inspect(group) for _,group in sorted(groups.items())]

def profile(traces):
    per_service = defaultdict(list)
    for trace in traces:
        work = defaultdict(float)
        for s in trace["spans"]:
            work[s["service"]] += s["exclusive_ms"]
        for service,value in work.items():
            per_service[service].append(value)
    return {k:dict(median_exclusive_ms=median(v), p95_exclusive_ms=percentile(v,.95), trace_count=len(v)) for k,v in per_service.items()}

def compare(baseline,current):
    b, c = profile(baseline),profile(current)
    ranked = []
    for service in sorted(b.keys() | c.keys()):
        before,after = b.get(service),c.get(service)
        delta = None if before is None or after is None else after["median_exclusive_ms"]-before["median_exclusive_ms"]
        tail_delta = None if before is None or after is None else after["p95_exclusive_ms"]-before["p95_exclusive_ms"]
        ranked.append(dict(service=service, baseline=before,current=after,delta_ms=delta,p95_delta_ms=tail_delta))
    ranked.sort(key=lambda r: (r["delta_ms"] is not None, r["delta_ms"] or 0),reverse=True)
    return dict(baseline_traces=len(baseline),current_traces=len(current),
                baseline_p95_ms=percentile([t["duration_ms"] for t in baseline],.95),
                current_p95_ms=percentile([t["duration_ms"] for t in current],.95),
                services=ranked,slowest_trace=max(current,key=lambda t:t["duration_ms"]))

def demo(directory):
    import random
    rng = random.Random(42)
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    for kind,delay in (("baseline",0),("incident",140)):
        with (directory/(kind+".jsonl")).open("w",encoding="utf-8") as f:
            for i in range(120):
                db=30+rng.randint(0,12)+delay
                end=25+max(db,40)+12
                spans=[("root",None,"checkout",0,end),
                       ("cart","root","cart",5,17),
                       ("inventory","root","inventory",25,65),
                       ("payment","root","payment",25,25+db),
                       ("db","payment","postgres",28,25+db)]
                for sid,parent,service,start,stop in spans:
                    f.write(json.dumps(dict(trace=f"{kind}-{i:03}",id=sid,parent=parent,service=service,start_ms=start,end_ms=stop))+"\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline",nargs="?"); p.add_argument("current",nargs="?")
    p.add_argument("--demo",action="store_true");p.add_argument("--output",default="report.json")
    args=p.parse_args()
    if args.demo:
        demo("examples"); args.baseline="examples/baseline.jsonl";args.current="examples/incident.jsonl"
    if not args.baseline or not args.current:p.error("provide both trace files or --demo")
    report=compare(load(args.baseline),load(args.current))
    Path(args.output).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"p95: {report['baseline_p95_ms']} -> {report['current_p95_ms']} ms")
    for row in report["services"]:print(row["service"],row["delta_ms"])
    from report import render
    render(report,Path(args.output).with_suffix(".html"))

if __name__=="__main__":main()
