#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股实时行情获取工具
支持获取指定股票的实时数据
作者: AI Assistant
日期: 2026-05-15
"""

import akshare as ak
import pandas as pd
from datetime import datetime
import sys


def get_stock_realtime(codes=None, names_map=None):
    """
    获取A股实时行情数据
    
    参数:
        codes: 股票代码列表，如 ['300059', '600900']
        names_map: 代码到名称的映射字典，如 {'300059': '东方财富'}
    
    返回:
        DataFrame: 包含实时行情数据
    """
    print("=" * 80)
    print("正在获取A股实时行情数据...")
    print("=" * 80)
    print()
    
    try:
        # 获取A股实时行情
        df = ak.stock_zh_a_spot_em()
        
        # 如果指定了代码，则筛选
        if codes:
            df = df[df['代码'].isin(codes)]
        
        # 添加自定义名称映射
        if names_map:
            df['名称'] = df['代码'].map(lambda x: names_map.get(x, df[df['代码'] == x]['名称'].values[0] if not df[df['代码'] == x].empty else x))
        
        # 选择关键列
        columns = ['代码', '名称', '最新价', '涨跌幅', '涨跌额', '成交量', '成交额',
                   '最高', '最低', '今开', '昨收', '换手率', '市盈率-动态', '总市值', '流通市值']
        
        result = df[columns].copy()
        
        # 格式化数值
        result['最新价'] = result['最新价'].astype(float).round(2)
        result['涨跌幅'] = result['涨跌幅'].astype(float).round(2)
        result['涨跌额'] = result['涨跌额'].astype(float).round(2)
        result['换手率'] = result['换手率'].astype(float).round(2)
        
        return result
        
    except Exception as e:
        print(f"❌ 获取数据失败: {e}")
        print("请检查网络连接或稍后重试")
        return None


def display_stock_data(df):
    """格式化显示股票数据"""
    if df is None or df.empty:
        print("没有数据可显示")
        return
    
    print(f"📅 数据获取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 数据来源: 东方财富")
    print()
    
    for _, row in df.iterrows():
        symbol = "🟢 ▲" if row['涨跌幅'] >= 0 else "🔴 ▼"
        
        print(f"【{row['名称']}】 {row['代码']}")
        print(f"  最新价: {row['最新价']:.2f} 元  {symbol} {row['涨跌额']:+.2f} ({row['涨跌幅']:+.2f}%)")
        print(f"  今开: {row['今开']:.2f}  昨收: {row['昨收']:.2f}  最高: {row['最高']:.2f}  最低: {row['最低']:.2f}")
        print(f"  成交量: {int(row['成交量']):,} 手  成交额: {float(row['成交额']):.2f} 万元")
        print(f"  换手率: {row['换手率']:.2f}%  市盈率: {row['市盈率-动态']}")
        print(f"  总市值: {float(row['总市值']):.2f} 亿元  流通市值: {float(row['流通市值']):.2f} 亿元")
        print("-" * 80)
    
    print()


def save_to_excel(df, filename=None):
    """保存数据到Excel文件"""
    if df is None or df.empty:
        print("没有数据可保存")
        return
    
    if filename is None:
        filename = f"stock_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    try:
        df.to_excel(filename, index=False, engine='openpyxl')
        print(f"✅ 数据已保存到: {filename}")
    except Exception as e:
        print(f"❌ 保存失败: {e}")
        # 尝试保存为CSV
        csv_filename = filename.replace('.xlsx', '.csv')
        df.to_csv(csv_filename, index=False, encoding='utf-8-sig')
        print(f"✅ 已转为CSV格式保存: {csv_filename}")


def main():
    """主函数"""
    # 默认股票列表
    default_codes = ['300059', '600900', '601288', '601088']
    default_names = {
        '300059': '东方财富',
        '600900': '长江电力',
        '601288': '农业银行',
        '601088': '中国神华'
    }
    
    # 检查命令行参数
    if len(sys.argv) > 1:
        # 从命令行获取股票代码
        codes = sys.argv[1].split(',')
        codes = [c.strip() for c in codes]
    else:
        codes = default_codes
    
    # 获取数据
    df = get_stock_realtime(codes, default_names)
    
    if df is not None and not df.empty:
        # 显示数据
        display_stock_data(df)
        
        # 询问是否保存
        print("是否保存到Excel文件? (y/n): ", end="")
        try:
            choice = input().strip().lower()
            if choice == 'y':
                save_to_excel(df)
        except:
            # 非交互式环境，自动保存
            save_to_excel(df)
    else:
        print("未能获取到数据，请检查网络连接")


if __name__ == "__main__":
    main()
