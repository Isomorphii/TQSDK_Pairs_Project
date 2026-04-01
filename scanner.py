import json
import itertools
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from tqsdk import TqApi, TqAuth

SECTORS = {
    "black": ["SHFE.rb", "SHFE.hc", "DCE.i", "DCE.j", "DCE.jm"],
    "oil": ["DCE.m", "DCE.y", "DCE.p", "CZCE.OI", "CZCE.RM"]
}

def get_main_contract(api, product_symbol):
    """通过连续合约获取当前主力合约代码"""
    main_symbol = f"KQ.m@{product_symbol}"
    quote = api.get_quote(main_symbol)
    api.wait_update()
    
    # CZCE 有些是纯大写或去掉前缀的问题，这里用 TqSdk 的自动映射
    underlying = quote.underlying_symbol
    return underlying

def scan():
    print("Connecting to TqSdk...")
    # 这里用您的测试号登录
    api = TqApi(auth=TqAuth("iso_dummy", "David-040820"))
    
    all_symbols = {}
    data = {}
    
    print("Fetching main contracts...")
    for sector, products in SECTORS.items():
        all_symbols[sector] = []
        for p in products:
            try:
                main_con = get_main_contract(api, p)
                if main_con and not main_con.startswith("KQ.m"):
                    all_symbols[sector].append(main_con)
                    print(f"[{sector}] {p} Main Contract: {main_con}")
            except Exception as e:
                print(f"Failed to query {p}: {e}")

    print("\nDownloading historical data (1 hour klines)...")
    klines_dict = {}
    for sector, symbols in all_symbols.items():
        for sym in symbols:
            # 60*60秒为1小时线，取1500根（大约3-4个月的交易日时长）
            klines = api.get_kline_serial(sym, 3600, data_length=1500)
            klines_dict[sym] = klines
    
    # 统一 wait_update 让所有 K 线完成填充
    for _ in range(50):
        api.wait_update()
        # 判断最后一条数据是否填充
        all_filled = all(not np.isnan(k['close'].iloc[-1]) for k in klines_dict.values())
        if all_filled:
            break

    for sym, klines in klines_dict.items():
        data[sym] = klines['close'].values.astype(float)

    print("\nRunning Cointegration Tests (Engle-Granger 2-step)...")
    best_pair = None
    min_pval = 1.0

    for sector, symbols in all_symbols.items():
        for pair in itertools.combinations(symbols, 2):
            sym1, sym2 = pair
            y = data[sym1]
            x = data[sym2]
            
            valid = ~np.isnan(y) & ~np.isnan(x)
            y = y[valid]
            x = x[valid]
            
            if len(y) < 500:
                print(f"Not enough data for {sym1} vs {sym2}: {len(y)} bars")
                continue

            # Step 1: OLS Regression
            X = sm.add_constant(x)
            model = sm.OLS(y, X).fit()
            alpha, beta = model.params
            resid = model.resid
            
            # Step 2: ADF Test on residuals
            adf_result = adfuller(resid)
            pval = adf_result[1]
            
            print(f"[{sector}] {sym1} ~ {sym2} | beta: {beta:.3f} | p-value: {pval:.4e}")
            
            if pval < 0.05 and pval < min_pval:
                min_pval = pval
                best_pair = {
                    "sector": sector,
                    "sym1": sym1,
                    "sym2": sym2,
                    "alpha": float(alpha),
                    "beta": float(beta),
                    "pval": float(pval)
                }
                
    if best_pair:
        print("\n=== Best Robust Pair Found ===")
        print(json.dumps(best_pair, indent=4))
        with open("best_pair.json", "w") as f:
            json.dump(best_pair, f, indent=4)
        print("Data saved to best_pair.json")
    else:
        print("\nNo cointegrated pair found with p-value < 0.05.")
        
    api.close()

if __name__ == "__main__":
    scan()
