#!/usr/bin/env python3
"""确定性任务时间线计算器。

给定任务、链路速率、算力与断链窗口，逐步计算上传、推理、回传和等待时间。
不做随机仿真，不含丢包随机性；所有时间由输入参数唯一决定。
"""

import argparse
import json
import os
import sys


def _overlap(start_ms: float, duration_ms: float, windows: list) -> list:
    end_ms = start_ms + duration_ms
    return [w for w in windows if start_ms < float(w["end_ms"]) and end_ms > float(w["start_ms"])]


def _schedule(link: str, start_ms: float, duration_ms: float, windows: list,
              max_retries: int, backoff_ms: float) -> tuple:
    """返回 (实际开始, 等待毫秒, 重试次数, 是否补传)。"""
    retries = 0
    current = start_ms
    while True:
        hits = _overlap(current, duration_ms, [w for w in windows if w["link"] == link])
        if not hits:
            return current, current - start_ms, retries, False
        if retries >= max_retries:
            latest_end = max(float(w["end_ms"]) for w in hits)
            return latest_end + backoff_ms, latest_end + backoff_ms - start_ms, retries, True
        current = max(float(w["end_ms"]) for w in hits) + backoff_ms
        retries += 1


def compute(cfg: dict, policy_override: str = None) -> dict:
    compute_nodes = cfg.get("compute", {})
    links = cfg.get("links", {})
    windows = cfg.get("link_down_windows", [])
    retry = cfg.get("retry", {})
    max_retries = int(retry.get("max_retries", 1))
    backoff_ms = float(retry.get("backoff_ms", 500))

    rows = []
    for task in cfg.get("tasks", []):
        policy = policy_override or task.get("policy", "edge")
        released = float(task.get("released_ms", 0))
        deadline = float(task.get("deadline_ms", 0))
        data_mb = float(task.get("data_mb", 0))
        result_kb = float(task.get("result_kb", 0))
        gflop = float(task.get("inference_gflop", 0))

        upload_link = task.get("upload_link")
        return_link = task.get("return_link")
        if policy == "local":
            node = task.get("source")
            return_link = task.get("local_return_link") or return_link
        else:
            node = task.get("compute_node") or task.get("source")
        if node not in compute_nodes:
            raise ValueError(f"任务 {task.get('id')}：算力节点 {node} 未定义")
        if return_link not in links:
            raise ValueError(f"任务 {task.get('id')}：回传链路 {return_link} 未定义")
        if policy != "local" and upload_link not in links:
            raise ValueError(f"任务 {task.get('id')}：上传链路 {upload_link} 未定义")

        up_rate = float(links[upload_link]["uplink_mbps"]) if policy != "local" else 1.0
        down_rate = float(links[return_link]["downlink_mbps"])
        node_spec = compute_nodes[node]
        gflops = float(node_spec["gflops"]) * float(node_spec.get("efficiency", 1.0))
        if gflops <= 0 or up_rate <= 0 or down_rate <= 0:
            raise ValueError(f"任务 {task.get('id')}：速率或算力必须为正")

        upload_ms = 0.0 if policy == "local" else data_mb * 8.0 / up_rate * 1000.0
        inference_ms = gflop / gflops * 1000.0
        return_ms = (result_kb / 1024.0) * 8.0 / down_rate * 1000.0

        if policy == "local":
            up_start, up_wait, up_retry, up_backfill = released, 0.0, 0, False
        else:
            up_start, up_wait, up_retry, up_backfill = _schedule(
                upload_link, released, upload_ms, windows, max_retries, backoff_ms)
        infer_start = up_start + upload_ms
        infer_end = infer_start + inference_ms
        return_start, return_wait, return_retry, return_backfill = _schedule(
            return_link, infer_end, return_ms, windows, max_retries, backoff_ms)
        completion = return_start + return_ms
        total = completion - released

        stages = {
            "upload_ms": upload_ms,
            "inference_ms": inference_ms,
            "return_ms": return_ms,
            "link_wait_ms": up_wait + return_wait,
        }
        bottleneck = max(stages, key=stages.get)
        rows.append({
            "id": task.get("id"),
            "policy": policy,
            "compute_node": node,
            "upload_ms": round(upload_ms, 1),
            "inference_ms": round(inference_ms, 1),
            "return_ms": round(return_ms, 1),
            "link_wait_ms": round(up_wait + return_wait, 1),
            "total_ms": round(total, 1),
            "completion_ms": round(completion, 1),
            "deadline_ms": deadline,
            "on_time": completion <= released + deadline,
            "bottleneck_stage": bottleneck,
            "retries_used": up_retry + return_retry,
            "backfill_used": bool(up_backfill or return_backfill),
        })

    total = len(rows)
    on_time = sum(1 for r in rows if r["on_time"])
    summary = {
        "tasks_total": total,
        "on_time": on_time,
        "late": total - on_time,
        "avg_total_ms": round(sum(r["total_ms"] for r in rows) / total, 1) if total else 0,
        "max_total_ms": round(max((r["total_ms"] for r in rows), default=0), 1),
        "backfill_tasks": sum(1 for r in rows if r["backfill_used"]),
    }
    return {
        "case_id": cfg.get("case_id", "unnamed"),
        "policy": policy_override or "per-task",
        "tasks": rows,
        "summary": summary,
        "model_boundary": "确定性模型：无随机丢包；断链期间结果缓存，链路恢复后补传；不含协议重传随机性与干扰。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="确定性任务时间线")
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True, help="输出目录（必须不存在）")
    parser.add_argument("--policy", choices=["edge", "local"], default=None)
    args = parser.parse_args()

    if os.path.exists(args.out):
        print(f"错误：输出目录已存在，请换一个新目录：{args.out}", file=sys.stderr)
        return 2

    with open(args.input, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    result = compute(cfg, args.policy)
    os.makedirs(args.out)
    out_path = os.path.join(args.out, "timeline.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(json.dumps({
        "case_id": result["case_id"],
        "policy": result["policy"],
        "summary": result["summary"],
        "bottlenecks": [r["bottleneck_stage"] for r in result["tasks"]],
    }, ensure_ascii=False))
    print(f"完整结果：{os.path.abspath(out_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
