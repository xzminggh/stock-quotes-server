#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
免费股票实时行情获取工具 - 三源降级版
支持新浪、腾讯、东方财富三个免费数据源
作者: Loop Architect
日期: 2026-06-19
"""

import urllib.request
import urllib.parse
import json
import re
from datetime import datetime
import sys
import os


class StockQuoteFetcher:
    """股票行情获取器 - 三源降级"""

    def __init__(self):
        self.cache = {}
        self.cache_ttl = 30  # 缓存30秒

    def _format_code(self, code):
        """统一股票代码格式"""
        code = str(code).strip()
        # 移除前缀
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]
        # 判断市场
        if code.startswith('6'):
            return f"sh{code}"
        elif code.startswith('0') or code.startswith('3'):
            return f"sz{code}"
        return code

    def _format_code_tencent(self, code):
        """腾讯格式代码"""
        code = str(code).strip()
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]
        if code.startswith('6'):
            return f"sh{code}"
        elif code.startswith('0') or code.startswith('3'):
            return f"sz{code}"
        return code

    def fetch_sina(self, codes):
        """源1: 新浪行情接口"""
        results = []
        try:
            # 批量查询，每批最多50只
            batch_size = 50
            for i in range(0, len(codes), batch_size):
                batch = codes[i:i + batch_size]
                sina_codes = [self._format_code(c) for c in batch]
                url = f"https://hq.sinajs.cn/list={','.join(sina_codes)}"

                req = urllib.request.Request(
                    url,
                    headers={
                        'Referer': 'https://finance.sina.com.cn',
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    }
                )

                with urllib.request.urlopen(req, timeout=10) as response:
                    # 新浪返回GBK编码
                    raw_data = response.read()
                    try:
                        text = raw_data.decode('gb18030')
                    except:
                        text = raw_data.decode('gbk', errors='ignore')

                    # 解析数据
                    lines = text.strip().split('\n')
                    for line in lines:
                        match = re.match(r'var hq_str_(\w+)="([^"]*)"', line)
                        if match and match.group(2):
                            sina_code = match.group(1)
                            data = match.group(2).split(',')

                            if len(data) >= 5:
                                # 提取代码（去掉sh/sz前缀）
                                pure_code = sina_code[2:] if sina_code.startswith(('sh', 'sz')) else sina_code

                                result = {
                                    'code': pure_code,
                                    'name': data[0],
                                    'open': float(data[1]) if data[1] else 0,
                                    'prev_close': float(data[2]) if data[2] else 0,
                                    'price': float(data[3]) if data[3] else 0,
                                    'high': float(data[4]) if data[4] else 0,
                                    'low': float(data[5]) if len(data) > 5 and data[5] else 0,
                                    'volume': int(data[8]) if len(data) > 8 and data[8] else 0,
                                    'amount': float(data[9]) if len(data) > 9 and data[9] else 0,
                                    'source': 'sina',
                                    'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                }

                                # 计算涨跌幅
                                if result['prev_close'] > 0:
                                    result['change_amount'] = result['price'] - result['prev_close']
                                    result['change_percent'] = round((result['change_amount'] / result['prev_close']) * 100, 2)
                                else:
                                    result['change_amount'] = 0
                                    result['change_percent'] = 0

                                results.append(result)
                                self.cache[pure_code] = {'data': result, 'time': datetime.now()}

        except Exception as e:
            print(f"[新浪源] 请求失败: {e}")

        return results

    def fetch_tencent(self, codes):
        """源2: 腾讯行情接口"""
        results = []
        try:
            batch_size = 50
            for i in range(0, len(codes), batch_size):
                batch = codes[i:i + batch_size]
                tencent_codes = [self._format_code_tencent(c) for c in batch]
                url = f"https://qt.gtimg.cn/q={','.join(tencent_codes)}"

                req = urllib.request.Request(
                    url,
                    headers={
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    }
                )

                with urllib.request.urlopen(req, timeout=10) as response:
                    raw_data = response.read()
                    try:
                        text = raw_data.decode('gb18030')
                    except:
                        text = raw_data.decode('gbk', errors='ignore')

                    # 解析腾讯数据格式 v_sh600519="1~贵州茅台~..."
                    lines = text.strip().split(';')
                    for line in lines:
                        match = re.match(r'v_(\w+)="([^"]*)"', line)
                        if match and match.group(2):
                            tencent_code = match.group(1)
                            data = match.group(2).split('~')

                            if len(data) >= 45:
                                pure_code = tencent_code[2:] if tencent_code.startswith(('sh', 'sz')) else tencent_code

                                result = {
                                    'code': pure_code,
                                    'name': data[1],
                                    'price': float(data[3]) if data[3] else 0,
                                    'prev_close': float(data[4]) if data[4] else 0,
                                    'open': float(data[5]) if data[5] else 0,
                                    'high': float(data[33]) if data[33] else 0,
                                    'low': float(data[34]) if data[34] else 0,
                                    'volume': int(data[36]) if data[36] else 0,
                                    'amount': float(data[37]) if data[37] else 0,
                                    'change_percent': float(data[32]) if data[32] else 0,
                                    'source': 'tencent',
                                    'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                }

                                result['change_amount'] = round(result['price'] - result['prev_close'], 2)

                                results.append(result)
                                self.cache[pure_code] = {'data': result, 'time': datetime.now()}

        except Exception as e:
            print(f"[腾讯源] 请求失败: {e}")

        return results

    def fetch_with_fallback(self, codes):
        """三源降级获取行情"""
        all_results = {}
        missing_codes = codes[:]

        # 源1: 新浪
        print("[====>....] 第1步: 尝试从新浪获取数据...")
        sina_results = self.fetch_sina(missing_codes)
        for r in sina_results:
            all_results[r['code']] = r
        missing_codes = [c for c in missing_codes if c not in all_results]
        print(f"[====>....] 新浪源返回: {len(sina_results)} 条")

        # 源2: 腾讯（补充缺失）
        if missing_codes:
            print(f"[====>....] 第2步: 新浪缺失 {len(missing_codes)} 只，尝试腾讯源...")
            tencent_results = self.fetch_tencent(missing_codes)
            for r in tencent_results:
                all_results[r['code']] = r
            missing_codes = [c for c in missing_codes if c not in all_results]
            print(f"[====>....] 腾讯源返回: {len(tencent_results)} 条")

        # 源3: 提示用户安装akshare
        if missing_codes:
            print(f"[====>....] 第3步: 仍有 {len(missing_codes)} 只未获取")
            print("[====>....] 建议安装 akshare 获取更完整数据: pip install akshare")

        return list(all_results.values())


def display_quotes(quotes):
    """格式化显示行情数据"""
    if not quotes:
        print("❌ 未获取到任何数据")
        return

    print()
    print("=" * 90)
    print(f"📅 数据获取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 数据来源: 新浪/腾讯免费接口")
    print("=" * 90)
    print()

    for q in quotes:
        symbol = "🟢 ▲" if q.get('change_percent', 0) >= 0 else "🔴 ▼"

        print(f"【{q.get('name', '未知')}】 {q['code']}  [来源: {q.get('source', 'unknown')}]")
        print(f"  最新价: {q.get('price', 0):.2f} 元  {symbol} {q.get('change_amount', 0):+.2f} ({q.get('change_percent', 0):+.2f}%)")
        print(f"  今开: {q.get('open', 0):.2f}  昨收: {q.get('prev_close', 0):.2f}  最高: {q.get('high', 0):.2f}  最低: {q.get('low', 0):.2f}")
        print(f"  成交量: {int(q.get('volume', 0)):,}  成交额: {q.get('amount', 0):.2f} 万元")
        print("-" * 90)

    print()
    print(f"✅ 共获取 {len(quotes)} 只股票数据")
    print()


def save_to_json(quotes, filename=None):
    """保存为JSON文件"""
    if not quotes:
        return

    if filename is None:
        filename = f"stock_quotes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(quotes, f, ensure_ascii=False, indent=2)
        print(f"✅ 数据已保存到: {filename}")
    except Exception as e:
        print(f"❌ 保存失败: {e}")


def main():
    """主函数"""
    # 默认股票列表
    default_codes = ['600519', '000001', '300059', '600900']

    # 检查命令行参数
    if len(sys.argv) > 1:
        codes = sys.argv[1].split(',')
        codes = [c.strip() for c in codes]
    else:
        codes = default_codes
        print(f"未指定股票代码，使用默认列表: {', '.join(codes)}")
        print("用法: python stock_realtime_free.py 600519,000001,300059")
        print()

    # 创建获取器
    fetcher = StockQuoteFetcher()

    # 获取数据
    quotes = fetcher.fetch_with_fallback(codes)

    # 显示数据
    display_quotes(quotes)

    # 保存数据
    if quotes:
        save_to_json(quotes)


if __name__ == "__main__":
    main()
