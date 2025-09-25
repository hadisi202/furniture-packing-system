#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统主程序
启动程序

注意：运行前请确保已安装所有依赖库：
pip install -r requirements.txt
"""

import sys
import os
import traceback
from pathlib import Path

# 添加当前目录到Python路径
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

def setup_directories():
    """创建必要的目录"""
    directories = ['reports', 'qr_codes', 'backups', 'logs']
    
    for dir_name in directories:
        dir_path = current_dir / dir_name
        dir_path.mkdir(exist_ok=True)
        print(f"目录已创建: {dir_path}")

def main():
    """主函数"""
    print("=" * 60)
    print("哈迪斯打包管理系统 v1.0")
    print("=" * 60)
    
    try:
        print("初始化系统...")
        
        # 创建目录
        setup_directories()
        
        # 导入并启动主界面
        print("启动用户界面...")
        from main_gui import PackingManagementGUI
        
        app = PackingManagementGUI()
        print("系统启动成功！")
        app.run()
        
    except ImportError as e:
        print(f"\n导入错误: {e}")
        print("请确保已安装所有依赖库：")
        print("pip install -r requirements.txt")
        print("\n详细错误信息：")
        traceback.print_exc()
        input("\n按回车键退出...")
    
    except Exception as e:
        print(f"\n系统错误: {e}")
        traceback.print_exc()
        input("\n按回车键退出...")

if __name__ == "__main__":
    main()