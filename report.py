"""A standalone, escaped HTML incident report."""
from html import escape
from pathlib import Path

def render(r,path):
    trace=r["slowest_trace"]
    duration=max(trace["duration_ms"],1)
    bars=[]
    for s in trace["spans"]:
        left=100*s["start_ms"]/duration
        width=100*s["duration_ms"]/duration
        bars.append(f'<div class="lane"><span>{escape(s["service"])}</span><div class="track"><i style="left:{left:.3f}%;width:{width:.3f}%"></i></div><b>{s["duration_ms"]:.1f} ms</b></div>')
    rows=[]
    for s in r["services"]:
        delta=s["delta_ms"]
        val="new / absent" if delta is None else f"{delta:+.1f} ms"
        rows.append(f'<tr><td>{escape(s["service"])}</td><td>{val}</td><td>{s["current"]["trace_count"] if s["current"] else 0}</td></tr>')
    Path(path).write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Faultline incident report</title>
<style>*{{box-sizing:border-box}}body{{background:#101820;color:#e4edf1;font:15px system-ui;margin:0;padding:36px}}main{{max-width:1050px;margin:auto}}h1{{font:700 42px Georgia;margin:0 0 10px}}p{{color:#a6b7bf}}section{{margin:28px 0;padding:24px;border:1px solid #354752;border-radius:6px;background:#17242d}}.hero{{display:flex;gap:32px;flex-wrap:wrap}}strong{{font-size:44px;color:#8dd1ba}}.lane{{display:grid;grid-template-columns:110px 1fr 80px;align-items:center;gap:10px;margin:16px 0}}.track{{height:16px;background:#243942;position:relative;border-radius:4px}}i{{background:#8dd1ba;position:absolute;height:100%;border-radius:3px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:12px;border-bottom:1px solid #354752;text-align:left}}small{{color:#a6b7bf}}</style>
<main><h1>Faultline</h1><p>Incident comparison · {r["baseline_traces"]} baseline / {r["current_traces"]} incident traces</p><section class="hero"><div><small>Baseline p95</small><br><strong>{r["baseline_p95_ms"]} ms</strong></div><div><small>Incident p95</small><br><strong>{r["current_p95_ms"]} ms</strong></div></section>
<section><h2>Exclusive-time regression</h2><table><thead><tr><th>Service</th><th>Median change</th><th>Current traces</th></tr></thead><tbody>{''.join(rows)}</tbody></table><p>Exclusive time subtracts the union of immediate child intervals. This is diagnostic evidence, not proof of causality.</p></section>
<section><h2>Slowest trace</h2><p>{escape(trace["trace"])} · {trace["duration_ms"]} ms</p>{''.join(bars)}</section></main></html>''',encoding="utf-8")
