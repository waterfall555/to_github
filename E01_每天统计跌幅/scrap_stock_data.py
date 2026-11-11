import os
import pandas as pd
from mootdx.reader import Reader
from mootdx.quotes import Quotes

TDX_DIR = r"D:\new_tdx64"
YEAR = 2026

def load_name_map():
    client = Quotes.factory(market='std')
    stocks = client.stocks()
    return dict(zip(stocks['code'].astype(str), stocks['name'].astype(str)))

def load_industry_map():
    incon_path = os.path.join(TDX_DIR, "incon.dat")
    hy_code_to_name = {}
    in_tdxnhy = False
    with open(incon_path, 'r', encoding='gbk') as f:
        for line in f:
            line = line.strip()
            if line == '#TDXNHY':
                in_tdxnhy = True
                continue
            if in_tdxnhy and line == '######':
                break
            if in_tdxnhy and '|' in line:
                code, name = line.split('|', 1)
                if len(code) == 3 and code.startswith('T'):
                    hy_code_to_name[code] = name

    hy_path = os.path.join(TDX_DIR, "T0002", "hq_cache", "tdxhy.cfg")
    stock_to_industry = {}
    with open(hy_path, 'r', encoding='gbk') as f:
        for line in f:
            parts = line.strip().split('|')
            if len(parts) < 3:
                continue
            code = parts[1].strip()
            tdx_hy = parts[2].strip()
            if tdx_hy.startswith('T'):
                level1 = tdx_hy[:3]
                if level1 in hy_code_to_name:
                    stock_to_industry[code] = hy_code_to_name[level1]
    return stock_to_industry

def is_excluded(name):
    if not name:
        return False
    n = name.upper().replace(' ', '')
    return ('ST' in n) or ('退' in n)

def main():
    print("加载股票名称...")
    name_map = load_name_map()
    print(f"名称数量: {len(name_map)}")

    print("加载行业映射...")
    industry_map = load_industry_map()
    print(f"行业映射数量: {len(industry_map)}")

    reader = Reader.factory(market='std', tdxdir=TDX_DIR)
    results = []
    count = 0

    for market in ['sh', 'sz']:
        lday_dir = os.path.join(TDX_DIR, 'vipdoc', market, 'lday')
        if not os.path.isdir(lday_dir):
            continue
        files = [f for f in os.listdir(lday_dir) if f.endswith('.day')]
        print(f"开始处理 {market}，共 {len(files)} 个文件")

        for fname in files:
            prefix = fname[:3]
            if prefix not in ('sh6', 'sh0', 'sz0', 'sz3'):
                continue
            code = fname[2:8]
            stock_name = name_map.get(code, '')
            if is_excluded(stock_name):
                continue
            try:
                df = reader.daily(symbol=code)
            except Exception:
                continue
            if df is None or df.empty:
                continue

            df = df.reset_index()
            date_col = df.columns[0]
            df['date_str'] = pd.to_datetime(df[date_col]).dt.strftime('%Y%m%d')
            df_year = df[df['date_str'].str.startswith(str(YEAR))]
            if df_year.empty:
                continue

            idx_max = df_year['high'].idxmax()
            max_high = df_year.loc[idx_max, 'high']
            max_date = df_year.loc[idx_max, 'date_str']
            latest_close = df.iloc[-1]['close']
            drop_pct = (latest_close - max_high) / max_high * 100 if max_high > 0 else 0

            results.append({
                '股票代码': code,
                '股票名称': stock_name,
                '一级行业': industry_map.get(code, '未知'),
                '2026最高价': round(max_high, 2),
                '最高价日期': max_date,
                '最新收盘价': round(latest_close, 2),
                '跌幅(%)': round(drop_pct, 2),
            })
            count += 1
            if count % 200 == 0:
                print(f"已处理 {count} 只...")

    out_df = pd.DataFrame(results)
    out_df = out_df.sort_values('跌幅(%)')
    out_df.to_csv('tdx_2026_high_drop_mootdx.csv', index=False, encoding='utf-8-sig')
    print(f"完成，共处理 {len(out_df)} 只股票")
    print(out_df.head(10))

if __name__ == '__main__':
    main()