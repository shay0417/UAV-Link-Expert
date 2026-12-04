# 低空链路韧性分析专家

面向城市低空无人机任务的分析型智能体：把一次链路异常变成**可核查的诊断、可比较的方案、可执行的验证计划**。

## 目录

```
expert-persona.md              # 智能体人设（WorkSwarm 角色定义）
skills/uav-link-resilience/
  SKILL.md                     # 定制技能：五类故障判别、追问策略、协同决策流程
  scripts/sim.py               # 确定性协同仿真（决策回放与四策略对比）
  scripts/linkbudget.py        # 链路预算（确定性）
  scripts/timeline.py          # 任务时间线（确定性）
  scripts/casecard.py          # 单页 HTML 证据卡
workswarm_template/manifest.json
evidence/notes/evidence-base.md # 已核实的公开证据与不可引用边界
cases/canyon_3uav/              # 演示案例输入
results/                        # 运行产物（不入库）
```

## 快速开始

在项目根目录执行：

```sh
# 协同决策：看候选 → 做选择 → 四策略对比
python skills/uav-link-resilience/scripts/sim.py --scenario cases/lansing_blockage/scenario.json --options
python skills/uav-link-resilience/scripts/sim.py --scenario cases/lansing_blockage/scenario.json --compare \
  --choices "T1=0,T2=2,T3=0,T4=0" --out results/lansing/compare

# 链路预算与证据卡
python skills/uav-link-resilience/scripts/linkbudget.py --input cases/canyon_3uav/link_input.json --out results/demo/link
python skills/uav-link-resilience/scripts/casecard.py --input cases/canyon_3uav/card_input.json --out results/demo/card
```

演示结果（`cases/lansing_blockage`）：

| 策略 | 按时 | 总通信量 |
|---|---:|---:|
| 固定直连 | 2/4 | 46.6 MB |
| 全部机载 | 0/4 | 0.6 MB |
| 规则自适应 | 4/4 | 84.6 MB |
| Agent 决策 | 4/4 | 66.6 MB |

Agent 只把断链的 T2 改走中继，其余保持直连：同样 4/4，通信量比规则自适应少约 21%。

输出目录必须是尚不存在的目录。`casecard.py` 读取 `card_input.json` 里的 `timeline_file`，因此先跑时间线，再生成证据卡。

## 安装到 WorkSwarm

```powershell
python install_workswarm.py --list          # 查看本机已有专家模板
python install_workswarm.py --new           # 新建一个 agent-<uuid> 模板并安装
python install_workswarm.py --target "<模板目录>"   # 安装到指定模板
```

脚本会同时安装专家模板与全局技能 `uav-link-resilience`，备份写到项目的 `backups/`，不会污染 WorkSwarm 模板目录。安装后完全退出并重启 WorkSwarm。

## 证据来源

- NASA/TM—2019—220302：https://ntrs.nasa.gov/citations/20200001110
- MDOT SPR-1753：https://rosap.ntl.bts.gov/view/dot/87071

原始 PDF 体积较大且属于第三方材料，未入库；页码级事实与引用边界见 `evidence/notes/evidence-base.md`。

## 设计原则

1. **确定性优先**：不做随机仿真；同一输入与同一决策必得同一结果，每个数字可手算复核。
2. **LLM 决策、确定性执行**：Agent 选择“谁算、走哪条路、是否补传”，仿真器按选择逐步调度；决策可回放、可比较。
3. **证据分级**：`[实测]`、`[文献]`、`[用户陈述]`、`[假设]` 四级，假设不得写成事实。
4. **归因有边界**：遮挡不等于断链；本机完成不等于已回传；送达不等于按时。
5. **先定阈值再跑**：验证计划先写判定规则，避免事后挑结果。
6. **拒绝编数**：没有工具输出就不给数字，只给条件结论。

## 边界

- 不接入真实遥测、射频测量或实时告警。
- 链路预算中的遮挡损耗是外部输入，脚本不生成该值。
- 仿真不含协议级重传、干扰与随机丢包；故障窗口是输入条件。
- 所有演示案例的任务量、算力、时限均为演示假设。
