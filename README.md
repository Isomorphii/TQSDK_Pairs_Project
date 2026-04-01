# TQSDK 统计套利（协整配对交易）系统

基于天勤量化（TQSDK）构建的端到端统计套利（Pair Trading）分析与模拟交易项目。

该项目通过对期货市场中的核心板块（如黑色系、油脂油料系）进行全自动扫描与 Engle-Granger 两步法协整检验，筛选出最稳定的交易配对，并利用 Z-Score 在 TQSDK 的回测引擎（TqBacktest）中实现全自动化的双向自动调仓与套利对冲。

## 功能特性

1. **自动市场扫描 (`scanner.py`)：**
   - 从 TQSDK 获取选定品种的当前全部主力合约。
   - 抓取长周期（1 小时级别）的 K 线历史数据。
   - 通过 OLS 线性回归和 ADF（Augmented Dickey-Fuller）残差检验，自动计算每对合约间的 $\beta$ 和 $p-value$，找出并保存协整性强、具有真正平稳关系的最优 Pair。

2. **核心交易策略 (`strategy.py`)：**
   - 载入 `scanner.py` 所计算的对冲系数 $\beta$ 与拦截系数 $\alpha$。
   - 利用 `TqSim` + `TqBacktest` 实现在最近一个月的行情中沙盒级精准回测。
   - 通过实时滑动均值转化价差的 Z-Score，设定进场、出场及止损阈值（诸如 $>2.0$ 进场、$<0.5$ 离场）。
   - 采用 TQSDK 高阶公共辅助类 `TargetPosTask` 对两个合约的净头寸执行精准管控，摒弃繁杂的手动下单管理逻辑。

3. **数据分析与报告出图 (`analysis.py`)：**
   - 基于回测记录解析组合的 Z-Score 走势与账户动态平衡曲线（Equity Curve）。
   - 计算总开平仓次数、累计手续费率、回撤及整体收益表现。
   - 利用 `matplotlib` 挂载图形，并整合一套专业的 $\LaTeX$ 排版引擎，一键生成交付级 PDF 定量研究报告 (`Pair_Trading_Report.pdf`)。

## 运行环境

- **Python:** 3.8+
- **所需依赖包:**
  ```bash
  pip install tqsdk pandas statsmodels matplotlib
  ```
  *(注：若需在本地渲染更新 PDF，必须拥有合规的 LaTeX / XeLaTeX 编译环境，例如 TeXLive)*

## 项目使用步骤

1. **执行扫描与检测:**
   ```bash
   python scanner.py
   ```
   将会查询 TQSDK 接口，测试多个品种组合间的平稳性，并将最优对冲组合参数保存至 `best_pair.json`。

2. **执行回测与仿真:**
   ```bash
   python strategy.py
   ```
   读取最优配对参数，进入 `TqBacktest` 开始时间模拟。程序结束时，资金流水以及所有 Trade 记录将落盘为 CSV 文件以供回顾。

3. **生成分析结果:**
   ```bash
   python analysis.py
   ```
   输出包含买卖记号的 `zscore_plot.png` 与资金曲线 `equity_plot.png`，并自动构建编译一份严谨的专业 LaTeX 报告。

## 许可证 (License)

本项目仅用作量化研究、教学与 TQSDK API 接入演示，模拟交易盈利能力不代表实盘表现（高频反向操作伴随有较重的手续费摩擦）。请勿直接用于实盘资金托管交易。
