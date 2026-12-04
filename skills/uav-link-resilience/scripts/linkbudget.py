#!/usr/bin/env python3
"""确定性链路预算计算器。

只做标准公式计算，不做随机仿真。每一项输入都标注来源：
输入里显式给出的字段记为“输入”，未给出而使用默认值的记为“默认假设”。
"""

import argparse
import json
import math
import os
import sys

DEFAULTS = {
    "frequency_mhz": 3600.0,
    "distance_m": 300.0,
    "tx_power_dbm": 20.0,
    "tx_gain_dbi": 2.0,
    "rx_gain_dbi": 2.0,
    "cable_loss_db": 1.0,
    "bandwidth_mhz": 20.0,
    "noise_figure_db": 6.0,
    "required_snr_db": 10.0,
    "obstruction_loss_db": 0.0,
}


def fspl_db(freq_mhz: float, distance_m: float) -> float:
    d_km = max(distance_m, 1e-3) / 1000.0
    return 32.44 + 20.0 * math.log10(freq_mhz) + 20.0 * math.log10(d_km)


def max_range_m(freq_mhz: float, allowed_path_loss_db: float) -> float:
    exponent = (allowed_path_loss_db - 32.44 - 20.0 * math.log10(freq_mhz)) / 20.0
    if exponent > 6:  # 约 1000 km，超出本模型的适用意义
        return 1_000_000.0
    return (10.0 ** exponent) * 1000.0


def compute(cfg: dict) -> dict:
    values = {}
    inputs = {}
    for key, default in DEFAULTS.items():
        if key in cfg:
            values[key] = float(cfg[key])
            inputs[key] = {"value": values[key], "tag": "输入"}
        else:
            values[key] = default
            inputs[key] = {"value": default, "tag": "默认假设"}

    f = values["frequency_mhz"]
    d = values["distance_m"]
    ptx = values["tx_power_dbm"]
    gtx = values["tx_gain_dbi"]
    grx = values["rx_gain_dbi"]
    lc = values["cable_loss_db"]
    bw = values["bandwidth_mhz"]
    nf = values["noise_figure_db"]
    snr_req = values["required_snr_db"]
    l_obs = values["obstruction_loss_db"]

    fspl = fspl_db(f, d)
    rx_power = ptx + gtx + grx - lc - fspl - l_obs
    noise = -174.0 + 10.0 * math.log10(bw * 1e6) + nf
    snr = rx_power - noise
    margin = snr - snr_req

    budget = ptx + gtx + grx - lc - noise - snr_req
    d_max_obs = max_range_m(f, budget - l_obs)
    d_max_los = max_range_m(f, budget)

    steps = [
        f"自由空间损耗 FSPL = 32.44 + 20log10({f:g} MHz) + 20log10({d / 1000:g} km) = {fspl:.2f} dB",
        f"接收功率 Prx = {ptx:g} + {gtx:g} + {grx:g} - {lc:g} - {fspl:.2f} - {l_obs:g} = {rx_power:.2f} dBm",
        f"噪声底 = -174 + 10log10({bw * 1e6:.3g} Hz) + {nf:g} = {noise:.2f} dBm",
        f"信噪比 SNR = {rx_power:.2f} - ({noise:.2f}) = {snr:.2f} dB",
        f"余量 = SNR - 需求 {snr_req:g} = {margin:.2f} dB",
        f"可承受路径损耗 = {budget:.2f} dB；含遮挡 {l_obs:g} dB 时最大距离约 {d_max_obs / 1000:.3f} km，无遮挡约 {d_max_los / 1000:.3f} km",
    ]

    if margin >= 6:
        verdict = "余量充足，链路可用"
    elif margin >= 0:
        verdict = "余量偏紧，链路勉强可用"
    else:
        verdict = "余量为负，给定条件下链路不可用"

    return {
        "case_id": cfg.get("case_id", "unnamed"),
        "inputs": inputs,
        "steps": steps,
        "results": {
            "fspl_db": round(fspl, 2),
            "rx_power_dbm": round(rx_power, 2),
            "noise_dbm": round(noise, 2),
            "snr_db": round(snr, 2),
            "margin_db": round(margin, 2),
            "max_range_m_with_obstruction": round(d_max_obs, 1),
            "max_range_m_los": round(d_max_los, 1),
        },
        "verdict": verdict,
        "notes": cfg.get("notes", []),
        "model_boundary": "仅标准链路预算；遮挡损耗为外部输入，本脚本不生成该值。",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="确定性链路预算")
    parser.add_argument("--input", required=True, help="输入 JSON 路径")
    parser.add_argument("--out", required=True, help="输出目录（必须不存在）")
    args = parser.parse_args()

    if os.path.exists(args.out):
        print(f"错误：输出目录已存在，请换一个新目录：{args.out}", file=sys.stderr)
        return 2

    with open(args.input, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    result = compute(cfg)
    os.makedirs(args.out)
    out_path = os.path.join(args.out, "linkbudget.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(json.dumps({k: result[k] for k in ("case_id", "results", "verdict")}, ensure_ascii=False))
    print(f"完整结果：{os.path.abspath(out_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
