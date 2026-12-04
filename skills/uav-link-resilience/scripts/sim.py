#!/usr/bin/env python3
"""确定性协同仿真器。

用途：把“谁算、走哪条路、断链时缓存还是切换”变成可回放、可比较的决策。
- 不做随机仿真，同一输入与同一决策必得同一结果。
- 支持固定策略、全机载、规则自适应，以及由 LLM 写出的决策计划（agent）。

用法：
  python sim.py --scenario S.json --options
  python sim.py --scenario S.json --policy adaptive --out DIR
  python sim.py --scenario S.json --policy agent --plan PLAN.json --out DIR
  python sim.py --scenario S.json --compare --plan PLAN.json --out DIR
"""

import argparse
import json
import os
import sys


def _mb_to_ms(mb: float, mbps: float) -> float:
    return mb * 8.0 / mbps * 1000.0


def _fault_wait(link: str, start: float, duration: float, faults: list) -> float:
    """若传输窗口与故障窗口重叠，推迟到故障结束后。最多处理 5 次连续故障。"""
    current = start
    for _ in range(5):
        hits = [
            f for f in faults
            if f["link"] == link and current < float(f["end_ms"]) and current + duration > float(f["start_ms"])
        ]
        if not hits:
            return current
        current = max(float(f["end_ms"]) for f in hits)
    return current


def _candidate_geometry(task: dict, cand: dict, nodes: dict, links: dict) -> dict:
    node = cand["node"]
    if node not in nodes:
        raise ValueError(f"任务 {task['id']}：节点 {node} 未定义")
    node_spec = nodes[node]
    gflops = float(node_spec.get("gflops", 0)) * float(node_spec.get("efficiency", 1.0))
    if gflops <= 0:
        raise ValueError(f"任务 {task['id']}：候选节点 {node} 无算力")

    upload = []
    for link in cand.get("upload_links", []):
        if link not in links:
            raise ValueError(f"任务 {task['id']}：链路 {link} 未定义")
        upload.append((link, _mb_to_ms(float(task["data_mb"]), float(links[link]["uplink_mbps"]))))

    result_mb = float(task["result_kb"]) / 1024.0
    ret = []
    for link in cand.get("return_links", []):
        if link not in links:
            raise ValueError(f"任务 {task['id']}：链路 {link} 未定义")
        ret.append((link, _mb_to_ms(result_mb, float(links[link]["downlink_mbps"]))))

    return {
        "node": node,
        "gflops": gflops,
        "inference_ms": float(task["inference_gflop"]) / gflops * 1000.0,
        "upload": upload,
        "return": ret,
    }


def _schedule(task: dict, cand: dict, geo: dict, faults: list, link_free: dict, node_free: dict) -> dict:
    release = float(task["release_ms"])
    t = release
    link_wait = 0.0
    hop_ms = 0.0

    for link, duration in geo["upload"]:
        start = max(t, link_free.get(link, 0.0))
        start = _fault_wait(link, start, duration, faults)
        link_wait += start - max(t, link_free.get(link, 0.0))
        t = start + duration
        hop_ms += duration
        link_free[link] = t

    infer_start = max(t, node_free.get(geo["node"], 0.0))
    infer_end = infer_start + geo["inference_ms"]
    node_free[geo["node"]] = infer_end
    t = infer_end

    for link, duration in geo["return"]:
        start = max(t, link_free.get(link, 0.0))
        start = _fault_wait(link, start, duration, faults)
        link_wait += start - max(t, link_free.get(link, 0.0))
        t = start + duration
        hop_ms += duration
        link_free[link] = t

    total = t - release
    stages = {
        "upload_ms": sum(d for _, d in geo["upload"]),
        "inference_ms": geo["inference_ms"],
        "return_ms": sum(d for _, d in geo["return"]),
        "link_wait_ms": link_wait,
    }
    bottleneck = max(stages, key=stages.get)

    return {
        "id": task["id"],
        "node": geo["node"],
        "upload_ms": round(stages["upload_ms"], 1),
        "inference_ms": round(stages["inference_ms"], 1),
        "return_ms": round(stages["return_ms"], 1),
        "link_wait_ms": round(stages["link_wait_ms"], 1),
        "total_ms": round(total, 1),
        "completion_ms": round(t, 1),
        "deadline_ms": float(task["deadline_ms"]),
        "on_time": t <= release + float(task["deadline_ms"]),
        "bottleneck_stage": bottleneck,
        "comm_mb": round(float(task["data_mb"]) * len(geo["upload"]) + float(task["result_kb"]) / 1024.0 * len(geo["return"]), 2),
    }


def _estimate(task: dict, cand: dict, nodes: dict, links: dict, faults: list) -> dict:
    """独立估计：假设没有其他任务争用，用于决策比较。"""
    geo = _candidate_geometry(task, cand, nodes, links)
    row = _schedule(task, cand, geo, faults, {}, {})
    margin = row["deadline_ms"] - row["total_ms"]
    return {
        "node": cand["node"],
        "upload_links": cand.get("upload_links", []),
        "return_links": cand.get("return_links", []),
        "total_ms": row["total_ms"],
        "margin_ms": round(margin, 1),
        "on_time": row["on_time"],
        "bottleneck": row["bottleneck_stage"],
        "note": "独立估计，不含多任务争用",
    }


def _pick(candidates: list) -> int:
    ok = [i for i, c in enumerate(candidates) if c["on_time"]]
    if ok:
        return min(ok, key=lambda i: candidates[i]["total_ms"])
    return max(range(len(candidates)), key=lambda i: candidates[i]["margin_ms"])


def run(scenario: dict, policy: str, plan: dict = None) -> dict:
    nodes = scenario["nodes"]
    links = scenario["links"]
    faults = scenario.get("faults", [])
    tasks = sorted(scenario["tasks"], key=lambda t: float(t["release_ms"]))

    link_free, node_free = {}, {}
    rows, decisions = [], {}
    plan_map = {}
    if plan:
        plan_map = {d["task"]: d for d in plan.get("decisions", [])}

    for task in tasks:
        cands = task["candidates"]

        if policy in ("fixed", "local"):
            idx = 0 if policy == "fixed" else next(
                (i for i, c in enumerate(cands) if c["node"] == task["source"]), 0)
        elif policy == "agent":
            entry = plan_map.get(task["id"])
            if entry is None:
                raise ValueError(f"决策计划缺少任务 {task['id']}")
            idx = int(entry["candidate"])
            if not 0 <= idx < len(cands):
                raise ValueError(f"任务 {task['id']} 的候选序号越界")
            decisions[task["id"]] = entry.get("reason", "")
        else:  # adaptive：按当前占用情况逐个候选试算
            trials = []
            for cand in cands:
                geo = _candidate_geometry(task, cand, nodes, links)
                trials.append(_schedule(task, cand, geo, faults, dict(link_free), dict(node_free)))
            ok = [i for i, r in enumerate(trials) if r["on_time"]]
            idx = min(ok, key=lambda i: trials[i]["total_ms"]) if ok else max(
                range(len(trials)), key=lambda i: trials[i]["deadline_ms"] - trials[i]["total_ms"])
            decisions[task["id"]] = "规则选择：按时候选中最快" if ok else "规则选择：无按时候选，取超时最少"

        geo = _candidate_geometry(task, cands[idx], nodes, links)
        row = _schedule(task, cands[idx], geo, faults, link_free, node_free)
        row["candidate_index"] = idx
        rows.append(row)

    total = len(rows)
    on_time = sum(1 for r in rows if r["on_time"])
    return {
        "case_id": scenario.get("case_id", "unnamed"),
        "policy": policy,
        "tasks": rows,
        "decisions": decisions,
        "summary": {
            "tasks_total": total,
            "on_time": on_time,
            "late": total - on_time,
            "avg_total_ms": round(sum(r["total_ms"] for r in rows) / total, 1) if total else 0,
            "max_total_ms": round(max((r["total_ms"] for r in rows), default=0), 1),
            "total_comm_mb": round(sum(r["comm_mb"] for r in rows), 2),
        },
        "model_boundary": "确定性逐跳存储转发；无随机丢包与协议重传；故障窗口为输入条件。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="确定性协同仿真")
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--options", action="store_true", help="只输出各任务候选方案的估计，不调度")
    parser.add_argument("--policy", choices=["fixed", "local", "adaptive", "agent"], default=None)
    parser.add_argument("--plan", default=None, help="agent 决策计划 JSON 文件")
    parser.add_argument("--choices", default=None, help="简写决策，如 T1=0,T2=2")
    parser.add_argument("--compare", action="store_true", help="对比 fixed/local/adaptive（可含 agent）")
    parser.add_argument("--out", default=None, help="输出目录（必须不存在）")
    args = parser.parse_args()

    with open(args.scenario, "r", encoding="utf-8") as fh:
        scenario = json.load(fh)

    if args.options:
        out = {}
        for task in scenario["tasks"]:
            out[task["id"]] = [
                _estimate(task, cand, scenario["nodes"], scenario["links"], scenario.get("faults", []))
                for cand in task["candidates"]
            ]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if not args.out:
        print("错误：运行时必须提供 --out", file=sys.stderr)
        return 2
    if os.path.exists(args.out):
        print(f"错误：输出目录已存在，请换一个新目录：{args.out}", file=sys.stderr)
        return 2

    plan = None
    if args.plan:
        with open(args.plan, "r", encoding="utf-8") as fh:
            plan = json.load(fh)
    elif args.choices:
        decisions = []
        for part in args.choices.split(","):
            if not part.strip():
                continue
            task_id, index = part.split("=")
            decisions.append({"task": task_id.strip(), "candidate": int(index)})
        plan = {"decisions": decisions}

    if args.compare:
        policies = ["fixed", "local", "adaptive"] + (["agent"] if plan else [])
        results = {p: run(scenario, p, plan) for p in policies}
        payload = {
            "case_id": scenario.get("case_id"),
            "comparison": {
                p: r["summary"] for p, r in results.items()
            },
            "tasks": {p: r["tasks"] for p, r in results.items()},
            "decisions": {p: r["decisions"] for p, r in results.items()},
            "model_boundary": results[policies[0]]["model_boundary"],
        }
        os.makedirs(args.out)
        path = os.path.join(args.out, "comparison.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        print(json.dumps(payload["comparison"], ensure_ascii=False))
        print(f"完整结果：{os.path.abspath(path)}")
        return 0

    if not args.policy:
        print("错误：需要 --policy 或 --compare 或 --options", file=sys.stderr)
        return 2

    result = run(scenario, args.policy, plan)
    os.makedirs(args.out)
    path = os.path.join(args.out, "sim.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"case_id": result["case_id"], "policy": result["policy"],
                      "summary": result["summary"]}, ensure_ascii=False))
    print(f"完整结果：{os.path.abspath(path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
