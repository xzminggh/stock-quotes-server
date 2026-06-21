#!/usr/bin/env python3
"""
批量获取中证800/1000成份股30天K线数据并导出到多Sheet Excel
"""

import json
import time
import urllib.request
import urllib.parse
from datetime import datetime

# 尝试导入openpyxl用于Excel导出
try:
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False
    print("警告: openpyxl未安装，将只导出CSV格式")
    print("安装命令: pip install openpyxl")

def fetch_kline_sina(code, days=30):
    """从新浪获取K线数据"""
    if not code.startswith('sh') and not code.startswith('sz'):
        if code.startswith('6'):
            sina_code = 'sh' + code
        else:
            sina_code = 'sz' + code
    else:
        sina_code = code
    
    url = f'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={sina_code}&scale=240&ma=no&datalen={days}'
    
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://finance.sina.com.cn/'
        })
        resp = urllib.request.urlopen(req, timeout=15)
        text = resp.read().decode('gbk', errors='replace')
        
        if text and text.startswith('['):
            data = json.loads(text)
            result = []
            for item in data:
                open_p = float(item.get('open', 0))
                close_p = float(item.get('close', 0))
                change = close_p - open_p
                change_pct = (change / open_p * 100) if open_p > 0 else 0
                result.append({
                    'date': item['day'],
                    'open': open_p,
                    'close': close_p,
                    'high': float(item.get('high', 0)),
                    'low': float(item.get('low', 0)),
                    'change': round(change, 2),
                    'change_pct': round(change_pct, 2),
                    'volume': float(item.get('volume', 0)),
                    'amount': float(item.get('money', 0))
                })
            return result
    except Exception as e:
        print(f'  获取K线失败 {code}: {e}')
    return []

def fetch_quote_tencent(codes):
    """从腾讯获取实时行情"""
    tencent_codes = []
    for code in codes:
        if code.startswith('sh') or code.startswith('sz'):
            tencent_codes.append(code)
        elif code.startswith('6'):
            tencent_codes.append('sh' + code)
        else:
            tencent_codes.append('sz' + code)
    
    url = f'https://qt.gtimg.cn/q={",".join(tencent_codes)}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        resp = urllib.request.urlopen(req, timeout=15)
        text = resp.read().decode('gb18030', errors='replace')
        
        quotes = {}
        for line in text.split(';'):
            match = __import__('re').search(r'v_(\w+)="([^"]*)"', line)
            if match and match.group(2):
                data = match.group(2).split('~')
                if len(data) >= 45:
                    code = match.group(1)
                    # 去掉sh/sz前缀
                    if code.startswith('sh'):
                        code = code[2:]
                    elif code.startswith('sz'):
                        code = code[2:]
                    quotes[code] = data[1]  # 名称
        return quotes
    except Exception as e:
        print(f'获取行情失败: {e}')
        return {}

def export_to_excel(stock_klines, filename):
    """导出到多Sheet Excel"""
    if not EXCEL_AVAILABLE:
        print("openpyxl未安装，跳过Excel导出")
        return False
    
    wb = openpyxl.Workbook()
    # 删除默认sheet
    wb.remove(wb.active)
    
    # 创建汇总Sheet
    summary_ws = wb.create_sheet("汇总", 0)
    summary_ws.append(["股票代码", "股票名称", "K线条数", "起始日期", "结束日期", "最新收盘价", "区间涨跌"])
    
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    
    for cell in summary_ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    
    for code, info in stock_klines.items():
        klines = info['klines']
        name = info['name']
        
        if not klines:
            continue
        
        # 添加到汇总
        first_date = klines[0]['date']
        last_date = klines[-1]['date']
        latest_close = klines[-1]['close']
        total_change = klines[-1]['close'] - klines[0]['open']
        summary_ws.append([code, name, len(klines), first_date, last_date, latest_close, round(total_change, 2)])
        
        # 创建个股Sheet
        sheet_name = f"{name}_{code}"[:31]  # Excel sheet名最长31字符
        ws = wb.create_sheet(sheet_name)
        
        # 表头
        headers = ["日期", "开盘", "收盘", "最高", "最低", "涨跌", "涨跌幅%", "成交量", "成交额"]
        ws.append(headers)
        
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        
        # 数据
        for k in klines:
            ws.append([
                k['date'], k['open'], k['close'], k['high'], k['low'],
                k['change'], k['change_pct'], k['volume'], k['amount']
            ])
        
        # 设置列宽
        ws.column_dimensions['A'].width = 12
        for col in ['B', 'C', 'D', 'E', 'F', 'G']:
            ws.column_dimensions[col].width = 10
        ws.column_dimensions['H'].width = 12
        ws.column_dimensions['I'].width = 12
    
    # 设置汇总列宽
    for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G']:
        summary_ws.column_dimensions[col].width = 15
    
    wb.save(filename)
    print(f"Excel已保存: {filename}")
    return True

def main():
    # 读取成份股列表
    with open('csi800_1000_constituents.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    all_codes = data['all']
    print(f"总共 {len(all_codes)} 支股票")
    
    # 获取股票名称
    print("获取股票名称...")
    names = fetch_quote_tencent(all_codes[:300])  # 先获取前300支的名称
    
    # 批量获取K线
    print("开始批量获取30天K线数据...")
    start_time = time.time()
    
    stock_klines = {}
    success_count = 0
    fail_count = 0
    
    # 测试：只获取前20支来演示
    test_codes = all_codes[:20]
    print(f"测试模式：获取前 {len(test_codes)} 支股票")
    
    for i, code in enumerate(test_codes):
        name = names.get(code, code)
        print(f"[{i+1}/{len(test_codes)}] {code} {name}...", end=" ")
        
        klines = fetch_kline_sina(code, 30)
        if klines:
            stock_klines[code] = {'name': name, 'klines': klines}
            success_count += 1
            print(f"OK ({len(klines)}条)")
        else:
            fail_count += 1
            print("FAIL")
        
        # 小延迟避免请求过快
        time.sleep(0.3)
    
    elapsed = time.time() - start_time
    avg_time = elapsed / len(test_codes)
    
    print(f"\n=== 结果统计 ===")
    print(f"成功: {success_count}")
    print(f"失败: {fail_count}")
    print(f"总耗时: {elapsed:.1f} 秒")
    print(f"平均每支: {avg_time:.2f} 秒")
    print(f"估算{len(all_codes)}支总时间: {avg_time * len(all_codes) / 60:.1f} 分钟")
    
    # 导出Excel
    if stock_klines:
        date_str = datetime.now().strftime('%Y%m%d')
        filename = f"csi800_1000_kline_30d_{date_str}.xlsx"
        export_to_excel(stock_klines, filename)
        
        # 同时导出CSV作为备份
        csv_filename = f"csi800_1000_kline_30d_{date_str}.csv"
        with open(csv_filename, 'w', encoding='utf-8-sig') as f:
            f.write("股票代码,股票名称,日期,开盘,收盘,最高,最低,涨跌,涨跌幅%,成交量,成交额\n")
            for code, info in stock_klines.items():
                for k in info['klines']:
                    f.write(f"{code},{info['name']},{k['date']},{k['open']},{k['close']},{k['high']},{k['low']},{k['change']},{k['change_pct']},{k['volume']},{k['amount']}\n")
        print(f"CSV已保存: {csv_filename}")

if __name__ == '__main__':
    main()
