#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票实时行情 + K线数据服务
支持新浪、腾讯免费数据源，提供 HTTP API
作者: Loop Architect
日期: 2026-06-19
"""

import urllib.request
import json
import re
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
import sys
import os
import time


class StockQuoteFetcher:
    """股票行情获取器 - 三源降级"""

    def __init__(self):
        self.cache = {}
        self.cache_ttl = 30

    def _format_code(self, code):
        code = str(code).strip()
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]
        if code.startswith('6'):
            return f"sh{code}"
        elif code.startswith('0') or code.startswith('3'):
            return f"sz{code}"
        return code

    def _format_code_tencent(self, code):
        code = str(code).strip()
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]
        if code.startswith('6'):
            return f"sh{code}"
        elif code.startswith('0') or code.startswith('3'):
            return f"sz{code}"
        return code

    def fetch_sina(self, codes):
        results = []
        try:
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
                    raw_data = response.read()
                    try:
                        text = raw_data.decode('gb18030')
                    except:
                        text = raw_data.decode('gbk', errors='ignore')

                    lines = text.strip().split('\n')
                    for line in lines:
                        match = re.match(r'var hq_str_(\w+)="([^"]*)"', line)
                        if match and match.group(2):
                            sina_code = match.group(1)
                            data = match.group(2).split(',')

                            if len(data) >= 5:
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
        all_results = {}
        missing_codes = codes[:]

        sina_results = self.fetch_sina(missing_codes)
        for r in sina_results:
            all_results[r['code']] = r
        missing_codes = [c for c in missing_codes if c not in all_results]

        if missing_codes:
            tencent_results = self.fetch_tencent(missing_codes)
            for r in tencent_results:
                all_results[r['code']] = r
            missing_codes = [c for c in missing_codes if c not in all_results]

        return list(all_results.values())


class KLineFetcher:
    """K线数据获取器"""

    def __init__(self):
        self.cache = {}

    def fetch_sina_kline(self, code, days=120):
        """从新浪获取日K线数据"""
        code = str(code).strip()
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]

        if code.startswith('6'):
            market = 'sh'
        else:
            market = 'sz'

        symbol = f"{market}{code}"

        # 新浪日K线接口 scale=240 表示日K
        url = f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={symbol}&scale=240&ma=no&datalen={days}"

        try:
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Referer': 'https://finance.sina.com.cn'
                }
            )

            with urllib.request.urlopen(req, timeout=15) as response:
                raw_data = response.read()
                try:
                    text = raw_data.decode('gbk')
                except:
                    text = raw_data.decode('utf-8', errors='ignore')

                data = json.loads(text)

                klines = []
                for item in data:
                    klines.append({
                        'date': item.get('day', ''),
                        'open': float(item.get('open', 0)),
                        'close': float(item.get('close', 0)),
                        'high': float(item.get('high', 0)),
                        'low': float(item.get('low', 0)),
                        'volume': float(item.get('volume', 0)),
                        'amount': 0
                    })

                self.cache[code] = klines
                return klines

        except Exception as e:
            print(f"[新浪K线] 请求失败: {e}")

        # 降级：尝试东方财富
        return self.fetch_eastmoney_kline(code, days)

    def fetch_eastmoney_kline(self, code, days=120):
        """从东方财富获取日K线数据"""
        code = str(code).strip()
        if code.startswith('sh') or code.startswith('sz'):
            code = code[2:]

        if code.startswith('6'):
            secid = f"1.{code}"
        else:
            secid = f"0.{code}"

        url = f"https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61&klt=101&fqt=1&end=20500101&lmt={days}"

        try:
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Referer': 'https://quote.eastmoney.com/'
                }
            )

            with urllib.request.urlopen(req, timeout=15) as response:
                raw_data = response.read()
                text = raw_data.decode('utf-8')
                data = json.loads(text)

                if data.get('data') and data['data'].get('klines'):
                    klines = []
                    for item in data['data']['klines']:
                        parts = item.split(',')
                        if len(parts) >= 7:
                            klines.append({
                                'date': parts[0],
                                'open': float(parts[1]),
                                'close': float(parts[2]),
                                'high': float(parts[3]),
                                'low': float(parts[4]),
                                'volume': float(parts[5]),
                                'amount': float(parts[6])
                            })

                    self.cache[code] = klines
                    return klines

        except Exception as e:
            print(f"[东方财富K线] 请求失败: {e}")

        return []


# 全局实例
quote_fetcher = StockQuoteFetcher()
kline_fetcher = KLineFetcher()


class StockHandler(SimpleHTTPRequestHandler):
    """HTTP 请求处理器"""

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == '/api/quotes':
            self._handle_quotes(parsed)
        elif parsed.path == '/api/kline':
            self._handle_kline(parsed)
        else:
            # 静态文件
            super().do_GET()

    def end_headers(self):
        # 对 HTML 文件禁用缓存
        if self.path.endswith('.html') or self.path.endswith('/'):
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        super().end_headers()

    def _send_json(self, data):
        response = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', len(response))
        self.end_headers()
        self.wfile.write(response)

    def _handle_quotes(self, parsed):
        params = urllib.parse.parse_qs(parsed.query)
        codes = params.get('codes', ['600519,000001,300059,600900'])[0].split(',')
        codes = [c.strip() for c in codes if c.strip()]

        quotes = quote_fetcher.fetch_with_fallback(codes)
        self._send_json({
            'success': True,
            'count': len(quotes),
            'data': quotes,
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

    def _handle_kline(self, parsed):
        params = urllib.parse.parse_qs(parsed.query)
        code = params.get('code', ['600519'])[0].strip()
        days = int(params.get('days', ['120'])[0])

        klines = kline_fetcher.fetch_sina_kline(code, days)
        self._send_json({
            'success': True,
            'code': code,
            'count': len(klines),
            'data': klines
        })

    def log_message(self, format, *args):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {args[0]}")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    server = HTTPServer(('0.0.0.0', port), StockHandler)
    print(f"股票行情服务已启动: http://localhost:{port}")
    print(f"API 接口:")
    print(f"  实时行情: http://localhost:{port}/api/quotes?codes=600519,000001")
    print(f"  K线数据: http://localhost:{port}/api/kline?code=600519&days=120")
    print(f"  前端页面: http://localhost:{port}/index.html")
    print()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        server.server_close()


if __name__ == "__main__":
    main()
