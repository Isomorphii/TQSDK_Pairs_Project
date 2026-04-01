import json
import logging
import math
from datetime import date
import pandas as pd
from tqsdk import TqApi, TqAuth, TqBacktest, TqSim, TargetPosTask
from tqsdk.exceptions import BacktestFinished

def run_strategy():
    with open("best_pair.json", "r") as f:
        pair = json.load(f)
        
    sym1 = pair['sym1']
    sym2 = pair['sym2']
    alpha = pair['alpha']
    beta = pair['beta']
    
    # 使用 TqSim 记录账户资金变化
    sim = TqSim(init_balance=1000000)
    
    # 截取近一个月的行情进行测试
    api = TqApi(
        account=sim,
        backtest=TqBacktest(start_dt=date(2026, 3, 1), end_dt=date(2026, 4, 1)),
        auth=TqAuth("iso_dummy", "David-040820")
    )
    
    klines1 = api.get_kline_serial(sym1, 3600, data_length=100)
    klines2 = api.get_kline_serial(sym2, 3600, data_length=100)
    
    target_pos1 = TargetPosTask(api, sym1)
    target_pos2 = TargetPosTask(api, sym2)
    
    print(f"Starting Backtest on {sym1} and {sym2}...")
    
    spread_history = []
    
    # 用于记录以备后续画图
    history_records = []
    
    try:
        while True:
            api.wait_update()
            
            # 使用 K 线级别触发逻辑
            if api.is_changing(klines1.iloc[-1], "datetime") or api.is_changing(klines2.iloc[-1], "datetime"):
                c1 = klines1['close'].iloc[-1]
                c2 = klines2['close'].iloc[-1]
                
                # 若还未获得最新价格直接跳过
                if math.isnan(c1) or math.isnan(c2):
                    continue
                
                # 按照 EG 检验的协整公式建立价差
                spread = c1 - beta * c2 - alpha
                spread_history.append(spread)
                
                # 使用滑动窗口(例如 60 个小时)的标准差将其 Z-Score 化
                if len(spread_history) < 60:
                    continue
                if len(spread_history) > 60:
                    spread_history.pop(0)
                    
                mean = sum(spread_history) / 60
                std = pd.Series(spread_history).std()
                if std == 0:
                    continue
                    
                z_score = (spread - mean) / std
                
                pos1 = api.get_position(sym1)
                pos1_net = pos1.pos_long - pos1.pos_short
                
                # 核心入场逻辑
                # 当 Z-Score > 2.0，意味着 sym1 对 sym2 被高估，我们卖空 sym1，买入相应比例的 sym2。
                # 简单起见，按四舍五入的 beta 数量套利（例如 beta=4.5 -> 5手）
                trade_multiplier_2 = round(beta) if round(beta) != 0 else 1
                
                if z_score > 2.0 and pos1_net == 0:
                    target_pos1.set_target_volume(-1)
                    target_pos2.set_target_volume(trade_multiplier_2)
                elif z_score < -2.0 and pos1_net == 0:
                    target_pos1.set_target_volume(1)
                    target_pos2.set_target_volume(-trade_multiplier_2)
                
                # 核心出场与止损逻辑
                elif abs(z_score) < 0.5 and pos1_net != 0:
                    # 回归均值附近，平仓出场
                    target_pos1.set_target_volume(0)
                    target_pos2.set_target_volume(0)
                    
                elif abs(z_score) > 3.5 and pos1_net != 0:
                    # 偏离过大可能协整关系破裂，止损
                    target_pos1.set_target_volume(0)
                    target_pos2.set_target_volume(0)
                
                # 记录每一个 K 线末尾的状态
                account = api.get_account()
                dt = klines1['datetime'].iloc[-1]
                history_records.append({
                    "datetime": dt,
                    "z_score": float(z_score),
                    "pos1": pos1_net,
                    "balance": account.balance,
                })
                    
    except BacktestFinished:
        print("Backtest Finished normally.")
    
    # 回测结束时输出结果并持久化
    api.close()
    
    print("\n--- Backtest Strategy Complete ---")
    
    # 保存 K 线历史级别的资金及状态
    df_history = pd.DataFrame(history_records)
    df_history.to_csv("strategy_history.csv", index=False)
    
    # 抓取交易与记录
    trade_df = pd.DataFrame(sim.trade_log)
    if not trade_df.empty:
        trade_df.to_csv("trade_log.csv", index=False)
        print(f"Total Trades: {len(trade_df)}")
    else:
        print("No trades occurred.")
        
    print("Exported strategy_history.csv and trade_log.csv")

if __name__ == "__main__":
    run_strategy()
