# 证据库

访问日期：2026-12-03。以下引文均来自官方页面原文；PDF 全文直链在当前网络下返回 403，页码级引用待补。补齐页码前，只能引用本文件的摘要级事实。

## 证据分级规则

| 标签 | 含义 | 允许的用法 |
|---|---|---|
| `[实测]` | 公开测量数据或官方外场报告原文 | 可作为事实陈述，须给出出处 |
| `[文献]` | 论文、标准、技术报告的方法或结论 | 可支撑方法与参数范围 |
| `[用户陈述]` | 用户在对话中给出的现场信息 | 作为输入条件，不当作已核实事实 |
| `[假设]` | 为完成分析而补齐的参数 | 必须显式标注，不得写成实测 |

## E1 NASA 小无人机异常事件上报分析

- 出处：NASA/TM—2019–220302，ARC-E-DAA-TN69916，2020-02-20，Ames Research Center。
- 页面：https://ntrs.nasa.gov/citations/20200001110
- 原文：*“This Technical Memorandum (TM) describes the reporting system and analysis of 116 off-nominal situation reports from 352 small UAS operations, which were conducted at two flight test ranges in Summer 2019.”*
- 可支撑：真实运行中异常事件并非个例，且有结构化的上报与分析机制；可作为“问题真实存在”的需求证据。
- 不可支撑：不能由此推出“链路类故障占 116 起的多少比例”——需完整统计表格；也不能推出任何任务按时率。

### E1a 具体事件：建筑后方低遥测告警（ACN 088）

- 位置：PDF 第 55 页，UMT TCL-4 Off-Nominal Data Set，Data Set No. 38，ACN 088。
- 原文：*“Test Site Texas; Date August 2019; Vehicle Make DJI; Vehicle Model Matrice 200; Reporter GSCO; Scripted Event? No; Simulated? No; Line Of Sight? BVLOS; Event C2 loss or interruption. Narrative: After UAV flew behind building, low telemetry level warning came up for about a second, then came back up. Cause: LOS communication interuption. Resolution: UAV communication was reaquired. Remarks: Unable to determine if pilot had sufficient notice of UVR.”*
- 可支撑：真实 BVLOS 运行中，建筑遮挡会造成 C2 链路短时低遥测告警；这是**告警**，不是已证实的完全断链。
- 不可支撑：不能据此说该次事件造成任务失败或数据丢失；告警仅约 1 秒且随后恢复。

### E1b 具体事件：低遥测导致任务中止并返航（ACN 108）

- 位置：PDF 第 60 页，Data Set No. 43，ACN 108。
- 原文：*“Test Site Texas; Date August 2019; Vehicle Make DJI; Vehicle Model Matrice 200; Reporter GSCO; Scripted Event? Yes; Simulated? No; Line Of Sight? BVLOS; Event C2 loss or interruption. Narrative: In this event manned AC incursion earlier, was able to hold (loiter) UAV, after manned AC cleared, we were unable to continue mission due to low telemetry levels. After several attempts to resume mission and/or upload mission again, we were not able to resume mission. We decided to RTB immediately. Cause: Low telemetry levels led to inability to continue mission as planned. Resolution: Precautionary landing. Return to launch site.”*
- 可支撑：低遥测水平可以直接导致**任务无法继续、被迫返航**，这是链路问题造成工程后果的具体证据。
- 不可支撑：原文未给出具体信号强度、中断时长或数据量；不能据此计算时延。
- 注意：该条目标注 `Scripted Event? Yes`，属于演练/脚本化事件，不是完全自然发生的故障；引用时必须写明这一点。

## E2 MDOT 无人机通信 mesh 外场试验

- 出处：Michigan Department of Transportation，*Unmanned Aircraft Systems Communication Mesh Test Deployment*，项目号 SPR-1753，合同 2023-0679，执行期 2025-01-09 至 2025-06-30，最终报告 2025-07。
- 页面：https://www.michigan.gov/mdot/programs/research/research-projects/recently-completed-projects/spr-1753
- 报告页：https://rosap.ntl.bts.gov/view/dot/87071
- 原文（方法）：*“Methods included deploying and testing mesh network infrastructure at various locations in Michigan, including real-world BVLOS flight demonstrations conducted at a designated test site in Lansing. UAS, helicopters, and connected ground vehicles were used to evaluate communication availability, latency, network resilience, and multimodal coordination in urban and rural environments.”*
- 原文（结论）：*“However, communication performance was sensitive to terrain, vegetation, and building obstructions, emphasizing the need for careful placement of ground-based radio equipment.”*
- 原文（后续工作）：*“...recommends further research into three-dimensional UAS swarm testing, cooperative behavior modeling, and financial transaction capabilities.”*

关键页码事实（PDF 页码）：

- **p32（Lansing 站点）**：试验覆盖 2 英里半径，场地包含公路走廊、办公与工业建筑、开阔农田；评价指标包括远距离网络可用率、低流量下 C-V2X 效果、地形与植被对可靠性的影响。
- **p34（遮挡对比）**：*“Certain physical obstructions, such as the ATC tower, nearly completely blocked DSRC OBU transmissions from reaching RSUs, while the same obstruction did not affect the C-V2X OBUs as much.”* 这是 DSRC 与 C-V2X 在遮挡下差异的直接证据，可用于两条技术路线比较。
- **p49（可用率定义）**：`Availability % = 1 - (gap count / (flight hours × (3600 / interval seconds)))`；按 0.5 s、1 s、2 s 三种接收间隔统计。飞行时长：C-V2X BVLOS 2.2 h，DSRC BVLOS 0.9 h，DSRC BVLOS+VLOS 4.4 h。
- **p59（双机同时运行）**：两架 C-V2X 无人机同时飞行，Sentaero 5 约 370 ft AGL 做测绘，Astro 约 250 ft AGL 做模拟道路巡检；观察到多次超过 500 ms 的通信间隔，*“the overall communication availability with gaps shorter than 500 milliseconds was approximately 99.66 percent of the time.”* 另一组 DSRC 的 Astro 在约 170 ft AGL 做模拟铁路巡检。

- 可支撑：真实 BVLOS 外场中，地形、植被、建筑遮挡是被明确记录的通信约束；DSRC 与 C-V2X 在遮挡下表现不同；多机同时运行已有真实试验。
- 不可支撑：**99.66% 是“消息间隔小于 500 ms 的可用率”，不是 AI 任务按时送达率**；该试验没有机上推理任务，也不是三维集群。
- 价值：为我们把“三机协同 + 机上推理”作为明确标注的工程外推提供了正当理由。

## E3 南京城市街谷空地信道实测数据集

- 出处：Zhu Q., Li H., Mao K., et al. *Measured and RT-based A2G Channel Dataset (CIR) under Urban Scenarios*, Mendeley Data, V2, 2025-07-01, DOI 10.17632/mgdjk8n9k8.2，CC BY 4.0。
- 页面：https://data.mendeley.com/datasets/mgdjk8n9k8/2
- 原文：*“We have conducted channel measurements in urban scenario at the 3.6 GHz band with a bandwidth of 61.44 MHz... The street canyon is approximately 130 m in length and 15 m in width, surrounded by buildings ranging from 20 m to 44 m height. The ground Rx antenna is placed at a height of 2 m.”*
- 数据规模：实测 CIR 矩阵 1051×155；提供 measured 与 ray-tracing 两套 xlsx。
- 可支撑：真实城市街谷中存在可复现的 A2G 信道测量；可作为遮挡/多径损耗的物理背景与参数标定来源。
- 不可支撑：该数据集不含无人机编队、断链事件或任务层数据；不能声称“在该街谷做过三机断链试验”。
- 用法：链路预算中的额外遮挡损耗应以该数据集或引用它的论文为依据，并注明取值区间。

## 明确不能写的结论

1. 不能写“某次具体断链导致某任务失败”——除非有现场日志。
2. 不能把 MDOT 的链路可用率或 NASA 的异常报告数，换算成我们方案的任务按时率。
3. 不能把演示补齐的机队规模、任务量、算力、时限写成实测参数。
4. 不能把南京数据集的单链路 CIR 测量，说成三机协同试验。
5. 不能在没有运行工具的情况下给出任何时延、距离、损耗数字。

## 待核验清单

- [x] NASA 全文：已定位 ACN 088（p55，短时低遥测告警）与 ACN 108（p60，低遥测导致任务中止并返航）；116 起的完整分类统计仍待逐页统计。
- [x] MDOT 全文：已定位 Lansing 场地（p32）、DSRC/C-V2X 遮挡差异（p34）、可用率公式（p49）、双机同时运行与 99.66% 可用率（p59）。
- [ ] 南京数据集：街谷场景下 NLOS 相对 LOS 的额外损耗统计区间。
- [ ] 公开资料中可用于参数标定的具体数值（如路径损耗、时延分布）仍需逐表提取。
