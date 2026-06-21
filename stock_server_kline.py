#!/usr/bin/env python3
"""
股票行情本地服务器
功能：
1. 静态文件服务（stock_sqlite.html等）
2. K线数据代理（绕过浏览器CORS限制）
"""

import http.server
import json
import re
import urllib.request
import urllib.parse
import os
import sys

PORT = int(os.environ.get('PORT', 8082))
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class StockHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)
    
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        
        if parsed.path == '/kline':
            self.handle_kline(parsed)
        elif parsed.path == '/quotes':
            self.handle_quotes(parsed)
        else:
            super().do_GET()
    
    def handle_kline(self, parsed):
        """K线数据代理"""
        params = urllib.parse.parse_qs(parsed.query)
        code = params.get('code', [''])[0]
        days = params.get('days', ['30'])[0]
        
        if not code:
            self.send_json_response([])
            return
        
        # 转换代码格式：600519 -> sh600519, 000001 -> sz000001
        if not code.startswith('sh') and not code.startswith('sz'):
            if code.startswith('6'):
                sina_code = 'sh' + code
            else:
                sina_code = 'sz' + code
        else:
            sina_code = code
        
        # 使用新浪K线API
        url = f'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={sina_code}&scale=240&ma=no&datalen={days}'
        
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://finance.sina.com.cn/'
            })
            resp = urllib.request.urlopen(req, timeout=15)
            raw = resp.read()
            text = raw.decode('gbk', errors='replace')
            
            if text and text.startswith('['):
                data = json.loads(text)
                result = [{
                    'date': item['day'],
                    'open': float(item.get('open', 0)),
                    'close': float(item.get('close', 0)),
                    'high': float(item.get('high', 0)),
                    'low': float(item.get('low', 0)),
                    'volume': float(item.get('volume', 0)),
                    'amount': float(item.get('money', 0))
                } for item in data]
                self.send_json_response(result)
            else:
                self.send_json_response([])
        except Exception as e:
            print(f'K线代理错误: {e}', file=sys.stderr)
            self.send_json_response([])

    def handle_quotes(self, parsed):
        """实时行情代理（绕过浏览器CORS限制）"""
        params = urllib.parse.parse_qs(parsed.query)
        codes = params.get('codes', [''])[0]
        
        if not codes:
            self.send_json_response({})
            return
        
        # 腾讯行情API
        url = f'https://qt.gtimg.cn/q={codes}'
        
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Referer': 'https://gu.qq.com/'
            })
            resp = urllib.request.urlopen(req, timeout=10)
            raw = resp.read()
            text = raw.decode('gb18030', errors='replace')
            
            # 解析返回数据
            quotes = {}
            for line in text.split(';'):
                line = line.strip()
                m = re.match(r'v_([\w]+)="([^"]*)"', line)
                if m and m.group(2):
                    d = m.group(2).split('~')
                    code = m.group(1)
                    if code.startswith('sh'):
                        code = code[2:]
                    elif code.startswith('sz'):
                        code = code[2:]
                    quotes[code] = {
                        'name': d[1] if len(d) > 1 else code,
                        'price': float(d[3]) if len(d) > 3 and d[3] else 0,
                        'change': float(d[32]) if len(d) > 32 and d[32] else 0,
                    }
            self.send_json_response(quotes)
        except Exception as e:
            print(f'行情代理错误: {e}', file=sys.stderr)
            self.send_json_response({})
    
    def send_json_response(self, data):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)
    
    def log_message(self, format, *args):
        # 简化日志
        s = str(args[0])
        if '/kline?' in s:
            print(f'[K线代理] {args[0]}')
        elif '/quotes?' in s:
            print(f'[行情代理] {args[0]}')
        else:
            pass  # 静默静态文件请求

if __name__ == '__main__':
    print(f'股票行情服务器启动: http://0.0.0.0:{PORT}')
    print(f'静态文件目录: {DIRECTORY}')
    print(f'K线代理: http://0.0.0.0:{PORT}/kline?code=600519&days=30')
    print('按 Ctrl+C 停止')
    
    with http.server.HTTPServer(('0.0.0.0', PORT), StockHandler) as server:
        server.serve_forever()
