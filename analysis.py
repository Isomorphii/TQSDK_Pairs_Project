import os
import json
import pandas as pd
import matplotlib.pyplot as plt
import datetime

def run_analysis():
    # 1. 载入历史记录和交易日志
    try:
        history_df = pd.read_csv("strategy_history.csv")
        history_df['datetime'] = pd.to_datetime(history_df['datetime'])
    except Exception as e:
        print("未找到 strategy_history.csv")
        return
        
    try:
        trade_df = pd.read_csv("trade_log.csv")
    except Exception as e:
        trade_df = pd.DataFrame()
        
    with open("best_pair.json", "r") as f:
        pair_info = json.load(f)

    sym1 = pair_info['sym1']
    sym2 = pair_info['sym2']
    
    # 2. 计算收益、手续费和交易次数
    initial_balance = history_df['balance'].iloc[0]
    final_balance = history_df['balance'].iloc[-1]
    
    total_profit = final_balance - initial_balance
    
    if not trade_df.empty and 'commission' in trade_df.columns:
        total_commission = trade_df['commission'].sum()
        total_trades = len(trade_df)
    else:
        total_commission = 0.0
        total_trades = 0
        
    gross_profit = total_profit + total_commission
    comm_ratio = (total_commission / gross_profit * 100) if gross_profit > 0 else 0.0
    
    # 3. 统计绘图
    # 3.1 资金净值曲线
    plt.figure(figsize=(10, 5))
    plt.plot(history_df['datetime'], history_df['balance'], color='blue', label='Balance')
    plt.title("Equity Curve")
    plt.xlabel("Datetime")
    plt.ylabel("Account Balance")
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    plt.savefig("equity_plot.png")
    
    # 3.2 Z-Score 及开平仓信号
    plt.figure(figsize=(10, 5))
    plt.plot(history_df['datetime'], history_df['z_score'], color='black', label='Z-Score', linewidth=1)
    plt.axhline(0, color='gray', linestyle='--')
    plt.axhline(2, color='red', linestyle='--')
    plt.axhline(-2, color='red', linestyle='--')
    plt.axhline(3.5, color='purple', linestyle=':')
    plt.axhline(-3.5, color='purple', linestyle=':')
    plt.title("Z-Score bounds and Position Changes")
    plt.xlabel("Datetime")
    plt.ylabel("Z-Score")
    
    # 将 pos 改变的地方点出来
    history_df['pos_diff'] = history_df['pos1'].diff().fillna(0)
    buys = history_df[history_df['pos_diff'] > 0]
    sells = history_df[history_df['pos_diff'] < 0]
    plt.scatter(buys['datetime'], buys['z_score'], marker='^', color='green', s=100, label='+Pos of Asset 1', zorder=5)
    plt.scatter(sells['datetime'], sells['z_score'], marker='v', color='red', s=100, label='-Pos of Asset 1', zorder=5)
    
    plt.legend()
    plt.tight_layout()
    plt.savefig("zscore_plot.png")

    # 4. 生成 LaTeX 文件
    tex_content = fr"""\documentclass[11pt]{{scrartcl}}
\usepackage[sexy]{{evan}}
\usepackage{{amssymb}}
\usepackage{{minted}}
\usepackage{{ctex}}
\usepackage{{pythonhighlight}}
\usepackage{{graphicx}}

\setCJKsansfont{{Noto Sans SC.ttf}}[
    BoldFont = {{NotoSansSC-Medium.otf}}
]

\title{{基于 TQSDK 的全市场扫描与协整套利量化研究}}
\author{{TQSDK 模拟与量化研究项目}}
\date{{\today}}

\begin{{document}}

\maketitle

\section{{方法论探讨}}
本项目通过扫描特定板块内的所有品种进行协整检验, 采用的检验方法是经典的 Engle-Granger 两步法。首先寻找具有较强线性关系的品种建立 OLS 线性回归模型并估计系数 $\beta$ 与截距 $\alpha$。随后针对模型残差项进行 ADF（Augmented Dickey-Fuller）检验以判定数据的平稳性。当残差呈现极优的平稳性 (p-value $< 0.05$) 时, 我们锁定该配对进行统计套利。
入出场逻辑依赖残差转化而来的 Z-Score。当 $|Z-Score| > 2.0$ 时双开入场, 偏离回归到 $|Z-Score| < 0.5$ 时双平出场；而极端偏离 $|Z-Score| > 3.5$ 时予以统一平仓止损以防大单边风险。

\section{{Case 展示}}
根据历史数据的协整扫描 (扫描期使用 1 小时 1500 根 K 线的移动窗口), 脱颖而出的最平稳组合为 {sym1} 与 {sym2}。
由回归方程计算获得的各项系数如下:
\begin{{itemize}}
    \item 标的 1 (Asset A): {sym1}
    \item 标的 2 (Asset B): {sym2}
    \item $\beta$ (对冲系数比): {pair_info['beta']:.4f}
    \item $\alpha$ (对冲固定偏差): {pair_info['alpha']:.4f}
    \item ADF 检验 P-value: {pair_info['pval']:.6f}
\end{{itemize}}

\subsection{{Z-Score 波动图与残差偏离点}}
下图展示了在随后的一个月模拟回测期 (2026 年 3 月 1 日至 2026 年 4 月 1 日) 中的 Z-Score 演化过程以及交易策略打出的开平仓明细。
\begin{{figure}}[H]
    \centering
    \includegraphics[width=0.8\textwidth]{{zscore_plot.png}}
    \caption{{套利组合 Z-Score 与开平仓信号图}}
\end{{figure}}

\section{{回测结果与收益分析}}
\subsection{{收益曲线}}
\begin{{figure}}[H]
    \centering
    \includegraphics[width=0.8\textwidth]{{equity_plot.png}}
    \caption{{组合套利月度模拟资金曲线}}
\end{{figure}}

\subsection{{核心损耗指标}}
回测期内最终总结的绩效指标如下:
\begin{{itemize}}
    \item \textbf{{毛利润:}} {gross_profit:.2f} 元
    \item \textbf{{总手续费:}} {total_commission:.2f} 元
    \item \textbf{{手续费占比:}} {comm_ratio:.2f} \%
    \item \textbf{{总净利润:}} {total_profit:.2f} 元
    \item \textbf{{总交易笔数:}} {total_trades} 笔
\end{{itemize}}

由此可见, 高频套利策略需要承担较强的手续费摩擦。尽管协整能够捕捉阶段性均值回复, 但频繁建拆双边头寸在期货市场中累计的 Commission 是非常不可忽视的损耗 (这在本次百分比中清晰体现)。

\section{{结论探讨}}
该协整套利策略在 TQSDK 本地化模拟环境中完成了完美的闭环（选品 $\to$ 入场 $\to$ 出场）。
统计套利在实盘中能够过滤单边暴跌大涨的部分趋势性风险, 实现更平滑的收益表现；不过, 由于滑点、强制平仓手续费等现实摩擦偏大, 策略对 $\beta$ 倍数与执行精度的要求极高, 在后期实盘前可能需要进一步引入止盈保护或者结合行情动量来辅助进出场优化。

\end{{document}}
"""
    with open("Pair_Trading_Report.tex", "w", encoding='utf-8') as f:
        f.write(tex_content)
        
    print("生成了统计图表及 Pair_Trading_Report.tex 文件。准备执行 xelatex 命令进行编译。")

if __name__ == "__main__":
    run_analysis()
