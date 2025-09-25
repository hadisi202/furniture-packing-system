#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库架构更新脚本
用于添加custom_type_name字段到packages表
"""

import sqlite3
import os
from datetime import datetime

def update_database_schema():
    """更新数据库架构，添加custom_type_name字段"""
    db_path = 'furniture_packing.db'
    
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查是否已经有custom_type_name字段
        cursor.execute("PRAGMA table_info(packages)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'custom_type_name' in columns:
            print("custom_type_name字段已存在，无需更新")
            conn.close()
            return True
        
        print("开始更新数据库架构...")
        
        # 创建新的packages表
        cursor.execute('''
            CREATE TABLE packages_new (
                package_code TEXT PRIMARY KEY,
                package_type TEXT NOT NULL CHECK(package_type IN ('existing', 'custom')),
                custom_type_name TEXT,
                tray_id TEXT,
                status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'packed', 'shipped', 'sealed')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (tray_id) REFERENCES trays(tray_code)
            )
        ''')
        
        # 复制数据到新表
        cursor.execute('''
            INSERT INTO packages_new (package_code, package_type, custom_type_name, tray_id, status, created_at, updated_at)
            SELECT package_code, package_type, NULL, tray_id, status, created_at, updated_at
            FROM packages
        ''')
        
        # 删除旧表
        cursor.execute('DROP TABLE packages')
        
        # 重命名新表
        cursor.execute('ALTER TABLE packages_new RENAME TO packages')
        
        # 重新创建索引
        cursor.execute('CREATE INDEX idx_packages_tray_id ON packages(tray_id)')
        cursor.execute('CREATE INDEX idx_packages_status ON packages(status)')
        cursor.execute('CREATE INDEX idx_packages_type ON packages(package_type)')
        
        conn.commit()
        print("数据库架构更新成功！")
        
        # 验证更新
        cursor.execute("PRAGMA table_info(packages)")
        columns = [column[1] for column in cursor.fetchall()]
        print(f"更新后的packages表字段: {columns}")
        
        conn.close()
        return True
        
    except sqlite3.Error as e:
        print(f"数据库更新错误: {e}")
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return False
    except Exception as e:
        print(f"更新过程中发生错误: {e}")
        if 'conn' in locals():
            conn.close()
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("数据库架构更新脚本")
    print("=" * 50)
    
    if update_database_schema():
        print("\n✓ 数据库架构更新完成！")
    else:
        print("\n✗ 数据库架构更新失败！")
    
    print("=" * 50)