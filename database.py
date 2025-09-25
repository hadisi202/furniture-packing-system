#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统 - 数据库模块
创建和管理SQLite数据库结构
"""

import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple

class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self, db_path: str = "furniture_packing.db"):
        """初始化数据库连接"""
        self.db_path = db_path
        self.init_database()
    
    def _init_database(self):
        """重新初始化数据库（用于切换数据库文件）"""
        self.init_database()
    
    def switch_database(self, db_path):
        """切换到指定的数据库文件"""
        try:
            # 关闭当前连接
            if hasattr(self, 'conn') and self.conn:
                self.conn.close()
            
            # 设置新的数据库路径
            self.db_path = db_path
            
            # 重新初始化数据库
            self._init_database()
            
            return True
        except Exception as e:
            print(f"切换数据库失败: {e}")
            return False
    
    def get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # 使查询结果可以通过列名访问
        return conn
    
    def close_connection(self):
        """关闭数据库连接（兼容性方法）"""
        # 由于使用连接池模式，这里不需要实际操作
        pass
    
    def init_database(self):
        """初始化数据库表结构"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 创建包裹表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS packages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    package_code TEXT UNIQUE NOT NULL,
                    package_type TEXT NOT NULL CHECK (package_type IN ('existing', 'custom')),
                    custom_type_name TEXT,
                    tray_id TEXT,
                    order_id TEXT,
                    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'packed', 'shipped', 'sealed')),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 检查并添加订单号字段（用于现有数据库的升级）
            try:
                cursor.execute("ALTER TABLE packages ADD COLUMN order_id TEXT")
            except sqlite3.OperationalError:
                # 字段已存在，忽略错误
                pass
            
            # 创建托盘表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS trays (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tray_code TEXT UNIQUE NOT NULL,
                    tray_type TEXT NOT NULL CHECK (tray_type IN ('physical', 'virtual')),
                    max_capacity INTEGER DEFAULT 50,
                    current_count INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'full', 'shipped', 'sealed')),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建操作日志表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS operation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation_type TEXT NOT NULL,
                    package_code TEXT,
                    tray_code TEXT,
                    old_tray_code TEXT,
                    description TEXT,
                    operator TEXT DEFAULT 'system',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建自定义包裹序号表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS custom_sequence (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_str TEXT UNIQUE NOT NULL,
                    last_sequence INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建索引提高查询性能
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_packages_code ON packages(package_code)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_packages_tray ON packages(tray_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_trays_code ON trays(tray_code)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_package ON operation_logs(package_code)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_tray ON operation_logs(tray_code)')
            
            conn.commit()
            print("数据库初始化完成")
            
        except sqlite3.Error as e:
            print(f"数据库初始化错误: {e}")
            conn.rollback()
        finally:
            conn.close()
    
    def add_package(self, package_code: str, package_type: str, tray_code: str = None, custom_type_name: str = None, order_id: str = None) -> bool:
        """添加包裹"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO packages (package_code, package_type, custom_type_name, tray_id, order_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (package_code, package_type, custom_type_name, tray_code, order_id))
            
            # 如果指定了托盘，更新托盘包裹数量
            if tray_code:
                cursor.execute('''
                    UPDATE trays SET 
                        current_count = current_count + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tray_code = ?
                ''', (tray_code,))
            
            # 记录操作日志
            self._log_operation(cursor, 'add_package', package_code, tray_code, 
                              description=f"添加{package_type}包裹")
            
            conn.commit()
            return True
            
        except sqlite3.IntegrityError:
            print(f"包裹 {package_code} 已存在")
            return False
        except sqlite3.Error as e:
            print(f"添加包裹错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def add_tray(self, tray_code: str, tray_type: str, max_capacity: int = 50) -> bool:
        """添加托盘"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO trays (tray_code, tray_type, max_capacity)
                VALUES (?, ?, ?)
            ''', (tray_code, tray_type, max_capacity))
            
            # 记录操作日志
            self._log_operation(cursor, 'add_tray', tray_code=tray_code,
                              description=f"创建{tray_type}托盘")
            
            conn.commit()
            return True
            
        except sqlite3.IntegrityError:
            print(f"托盘 {tray_code} 已存在")
            return False
        except sqlite3.Error as e:
            print(f"添加托盘错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def move_package_to_tray(self, package_code: str, new_tray_code: str) -> bool:
        """移动包裹到新托盘"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 获取当前托盘信息
            cursor.execute('SELECT tray_id FROM packages WHERE package_code = ?', (package_code,))
            result = cursor.fetchone()
            if not result:
                print(f"包裹 {package_code} 不存在")
                return False
            
            old_tray_code = result['tray_id']
            
            # 检查新托盘容量
            if not self._check_tray_capacity(cursor, new_tray_code):
                print(f"托盘 {new_tray_code} 已满")
                return False
            
            # 更新包裹托盘
            cursor.execute('''
                UPDATE packages SET 
                    tray_id = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE package_code = ?
            ''', (new_tray_code, package_code))
            
            # 更新旧托盘数量
            if old_tray_code:
                cursor.execute('''
                    UPDATE trays SET 
                        current_count = current_count - 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tray_code = ?
                ''', (old_tray_code,))
            
            # 更新新托盘数量
            cursor.execute('''
                UPDATE trays SET 
                    current_count = current_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE tray_code = ?
            ''', (new_tray_code,))
            
            # 记录操作日志
            self._log_operation(cursor, 'move_package', package_code, new_tray_code, old_tray_code,
                              description=f"包裹从 {old_tray_code or '无'} 移动到 {new_tray_code}")
            
            conn.commit()
            return True
            
        except sqlite3.Error as e:
            print(f"移动包裹错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_tray_packages(self, tray_code: str) -> List[Dict]:
        """获取托盘中的所有包裹"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT package_code, package_type, custom_type_name, tray_id, status, created_at, updated_at, order_id 
                FROM packages 
                WHERE tray_id = ? 
                ORDER BY created_at
            ''', (tray_code,))
            
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"查询托盘包裹错误: {e}")
            return []
        finally:
            conn.close()
    
    def delete_package(self, package_code: str) -> bool:
        """删除包裹"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 获取包裹信息
            cursor.execute('SELECT tray_id FROM packages WHERE package_code = ?', (package_code,))
            result = cursor.fetchone()
            
            if not result:
                return False
            
            tray_id = result['tray_id']
            
            # 删除包裹
            cursor.execute('DELETE FROM packages WHERE package_code = ?', (package_code,))
            
            # 如果包裹在托盘中，更新托盘计数
            if tray_id:
                cursor.execute('''
                    UPDATE trays SET 
                        current_count = current_count - 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE tray_code = ?
                ''', (tray_id,))
            
            # 记录操作日志
            self._log_operation(cursor, 'delete_package', package_code, tray_id or '',
                              description=f"删除包裹: {package_code}")
            
            conn.commit()
            return True
            
        except sqlite3.Error as e:
            print(f"删除包裹错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_all_trays(self) -> List[Dict]:
        """获取所有托盘信息"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM trays ORDER BY created_at')
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"查询托盘错误: {e}")
            return []
        finally:
            conn.close()
    
    def get_all_packages(self) -> List[Dict]:
        """获取所有包裹信息"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM packages ORDER BY created_at')
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"查询包裹错误: {e}")
            return []
        finally:
            conn.close()
    
    def update_tray_status(self, tray_code: str, status: str) -> bool:
        """更新托盘状态"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE trays SET 
                    status = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE tray_code = ?
            ''', (status, tray_code))
            
            conn.commit()
            return cursor.rowcount > 0
            
        except sqlite3.Error as e:
            print(f"更新托盘状态错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def update_package_status(self, package_code: str, status: str) -> bool:
        """更新包裹状态"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE packages SET 
                    status = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE package_code = ?
            ''', (status, package_code))
            
            conn.commit()
            return cursor.rowcount > 0
            
        except sqlite3.Error as e:
            print(f"更新包裹状态错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_operation_logs(self, limit: int = 100) -> List[Dict]:
        """获取操作日志"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT * FROM operation_logs 
                ORDER BY created_at DESC 
                LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"查询操作日志错误: {e}")
            return []
        finally:
            conn.close()
    
    def add_operation_log(self, operation_type: str, package_code: str = None, 
                         tray_code: str = None, old_tray_code: str = None, 
                         description: str = None, operator: str = 'system') -> bool:
        """添加操作日志"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO operation_logs 
                (operation_type, package_code, tray_code, old_tray_code, description, operator)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (operation_type, package_code, tray_code, old_tray_code, description, operator))
            
            conn.commit()
            return True
            
        except sqlite3.Error as e:
            print(f"添加操作日志错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_tray_info(self, tray_code: str) -> Optional[Dict]:
        """获取单个托盘的详细信息"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM trays WHERE tray_code = ?', (tray_code,))
            result = cursor.fetchone()
            return dict(result) if result else None
            
        except sqlite3.Error as e:
            print(f"查询托盘信息错误: {e}")
            return None
        finally:
            conn.close()
    
    def search_packages(self, keyword: str) -> List[Dict]:
        """搜索包裹"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT p.package_code, p.package_type, p.custom_type_name, p.tray_id, p.status, p.created_at, p.updated_at,
                       t.tray_code, t.tray_type 
                FROM packages p
                LEFT JOIN trays t ON p.tray_id = t.tray_code
                WHERE p.package_code LIKE ? OR p.tray_id LIKE ?
                ORDER BY p.created_at DESC
            ''', (f'%{keyword}%', f'%{keyword}%'))
            
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"搜索包裹错误: {e}")
            return []
        finally:
            conn.close()
    
    def get_next_custom_sequence(self, date_str: str) -> int:
        """获取下一个自定义包裹序号"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 查询当天的序号
            cursor.execute('SELECT last_sequence FROM custom_sequence WHERE date_str = ?', (date_str,))
            result = cursor.fetchone()
            
            if result:
                next_seq = result['last_sequence'] + 1
                cursor.execute('''
                    UPDATE custom_sequence SET last_sequence = ? WHERE date_str = ?
                ''', (next_seq, date_str))
            else:
                next_seq = 1
                cursor.execute('''
                    INSERT INTO custom_sequence (date_str, last_sequence) VALUES (?, ?)
                ''', (date_str, next_seq))
            
            conn.commit()
            return next_seq
            
        except sqlite3.Error as e:
            print(f"获取序号错误: {e}")
            return 1
        finally:
            conn.close()
    
    def _check_tray_capacity(self, cursor, tray_code: str) -> bool:
        """检查托盘容量"""
        cursor.execute('''
            SELECT current_count, max_capacity FROM trays WHERE tray_code = ?
        ''', (tray_code,))
        result = cursor.fetchone()
        
        if not result:
            return False
        
        return result['current_count'] < result['max_capacity']
    
    def _log_operation(self, cursor, operation_type: str, package_code: str = None, 
                      tray_code: str = None, old_tray_code: str = None, 
                      description: str = "", operator: str = "system"):
        """记录操作日志"""
        cursor.execute('''
            INSERT INTO operation_logs 
            (operation_type, package_code, tray_code, old_tray_code, description, operator)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (operation_type, package_code, tray_code, old_tray_code, description, operator))
    
    def get_operation_logs(self, limit: int = 100) -> List[Dict]:
        """获取操作日志"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT * FROM operation_logs 
                ORDER BY created_at DESC 
                LIMIT ?
            ''', (limit,))
            
            return [dict(row) for row in cursor.fetchall()]
            
        except sqlite3.Error as e:
            print(f"查询日志错误: {e}")
            return []
        finally:
            conn.close()
    
    def package_exists(self, package_code: str) -> bool:
        """检查包裹是否存在"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT 1 FROM packages WHERE package_code = ?', (package_code,))
            return cursor.fetchone() is not None
        except sqlite3.Error:
            return False
        finally:
            conn.close()
    
    def tray_exists(self, tray_code: str) -> bool:
        """检查托盘是否存在"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT 1 FROM trays WHERE tray_code = ?', (tray_code,))
            return cursor.fetchone() is not None
        except sqlite3.Error:
            return False
        finally:
            conn.close()
    
    def update_package_custom_type_name(self, package_code: str, custom_type_name: str) -> bool:
        """更新包裹的自定义类型名称"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE packages 
                SET custom_type_name = ?, updated_at = CURRENT_TIMESTAMP
                WHERE package_code = ?
            ''', (custom_type_name, package_code))
            
            if cursor.rowcount > 0:
                # 记录操作日志
                self._log_operation(cursor, 'update_type_name', package_code, 
                                  description=f"更新包裹类型名称为: {custom_type_name}")
                conn.commit()
                return True
            else:
                return False
                
        except sqlite3.Error as e:
            print(f"更新包裹类型名称错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def update_package_order_id(self, package_code: str, order_id: str) -> bool:
        """更新包裹的订单号"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE packages 
                SET order_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE package_code = ?
            ''', (order_id, package_code))
            
            if cursor.rowcount > 0:
                # 记录操作日志
                self._log_operation(cursor, 'update_order_id', package_code, 
                                  description=f"更新包裹订单号为: {order_id}")
                conn.commit()
                return True
            else:
                return False
                
        except sqlite3.Error as e:
            print(f"更新包裹订单号错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def update_database_schema(self):
        """更新数据库架构以支持封托状态"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 检查当前托盘状态约束
            cursor.execute("PRAGMA table_info(trays)")
            columns = cursor.fetchall()
            
            # 检查是否需要更新托盘状态约束
            need_update_tray = True
            for column in columns:
                if column[1] == 'status':
                    # 检查约束是否已包含 'sealed'
                    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='trays'")
                    table_sql = cursor.fetchone()[0]
                    if 'sealed' in table_sql:
                        need_update_tray = False
                    break
            
            if need_update_tray:
                # 创建新的托盘表
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS trays_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        tray_code TEXT UNIQUE NOT NULL,
                        tray_type TEXT NOT NULL CHECK (tray_type IN ('physical', 'virtual')),
                        max_capacity INTEGER DEFAULT 50,
                        current_count INTEGER DEFAULT 0,
                        status TEXT DEFAULT 'active' CHECK (status IN ('active', 'full', 'shipped', 'sealed')),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # 复制数据
                cursor.execute('''
                    INSERT INTO trays_new (id, tray_code, tray_type, max_capacity, current_count, status, created_at, updated_at)
                    SELECT id, tray_code, tray_type, max_capacity, current_count, status, created_at, updated_at
                    FROM trays
                ''')
                
                # 删除旧表并重命名新表
                cursor.execute('DROP TABLE trays')
                cursor.execute('ALTER TABLE trays_new RENAME TO trays')
                
                # 重新创建索引
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_trays_code ON trays(tray_code)')
                
                print("托盘表架构已更新，添加了 'sealed' 状态")
            
            # 检查包裹状态约束
            cursor.execute("PRAGMA table_info(packages)")
            columns = cursor.fetchall()
            
            # 检查是否需要更新包裹状态约束
            need_update_package = True
            for column in columns:
                if column[1] == 'status':
                    # 检查约束是否已包含 'sealed'
                    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='packages'")
                    table_sql = cursor.fetchone()[0]
                    if 'sealed' in table_sql:
                        need_update_package = False
                    break
            
            if need_update_package:
                # 创建新的包裹表
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS packages_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        package_code TEXT UNIQUE NOT NULL,
                        package_type TEXT NOT NULL CHECK (package_type IN ('existing', 'custom')),
                        custom_type_name TEXT,
                        tray_id TEXT,
                        status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'packed', 'shipped', 'sealed')),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # 复制数据
                cursor.execute('''
                    INSERT INTO packages_new (id, package_code, package_type, custom_type_name, tray_id, status, created_at, updated_at)
                    SELECT id, package_code, package_type, NULL, tray_id, status, created_at, updated_at
                    FROM packages
                ''')
                
                # 删除旧表并重命名新表
                cursor.execute('DROP TABLE packages')
                cursor.execute('ALTER TABLE packages_new RENAME TO packages')
                
                # 重新创建索引
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_packages_code ON packages(package_code)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_packages_tray ON packages(tray_id)')
                
                print("包裹表架构已更新，添加了 'sealed' 状态")
            
            conn.commit()
            print("数据库架构更新完成")
            
        except sqlite3.Error as e:
            print(f"数据库架构更新错误: {e}")
            conn.rollback()
        finally:
            conn.close()
    
    def seal_tray(self, tray_code: str) -> bool:
        """封托：将托盘状态设为sealed，包裹状态设为sealed"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 检查托盘是否存在
            cursor.execute('SELECT status FROM trays WHERE tray_code = ?', (tray_code,))
            result = cursor.fetchone()
            if not result:
                print(f"托盘 {tray_code} 不存在")
                return False
            
            current_status = result[0]
            if current_status == 'sealed':
                print(f"托盘 {tray_code} 已经是封托状态")
                return False
            
            # 更新托盘状态为sealed
            cursor.execute('''
                UPDATE trays 
                SET status = 'sealed', updated_at = CURRENT_TIMESTAMP 
                WHERE tray_code = ?
            ''', (tray_code,))
            
            # 更新该托盘中所有包裹状态为sealed
            cursor.execute('''
                UPDATE packages 
                SET status = 'sealed', updated_at = CURRENT_TIMESTAMP 
                WHERE tray_id = ?
            ''', (tray_code,))
            
            # 记录操作日志
            cursor.execute('''
                INSERT INTO operation_logs (operation_type, tray_code, description)
                VALUES (?, ?, ?)
            ''', ('seal_tray', tray_code, f'托盘 {tray_code} 已封托'))
            
            conn.commit()
            print(f"托盘 {tray_code} 封托成功")
            return True
            
        except sqlite3.Error as e:
            print(f"封托操作错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def unseal_tray(self, tray_code: str) -> bool:
        """解托：将托盘状态设为active，包裹状态设为packed"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 检查托盘是否存在且为封托状态
            cursor.execute('SELECT status FROM trays WHERE tray_code = ?', (tray_code,))
            result = cursor.fetchone()
            if not result:
                print(f"托盘 {tray_code} 不存在")
                return False
            
            current_status = result[0]
            if current_status != 'sealed':
                print(f"托盘 {tray_code} 不是封托状态，无法解托")
                return False
            
            # 更新托盘状态为active
            cursor.execute('''
                UPDATE trays 
                SET status = 'active', updated_at = CURRENT_TIMESTAMP 
                WHERE tray_code = ?
            ''', (tray_code,))
            
            # 更新该托盘中所有包裹状态为packed
            cursor.execute('''
                UPDATE packages 
                SET status = 'packed', updated_at = CURRENT_TIMESTAMP 
                WHERE tray_id = ?
            ''', (tray_code,))
            
            # 记录操作日志
            cursor.execute('''
                INSERT INTO operation_logs (operation_type, tray_code, description)
                VALUES (?, ?, ?)
            ''', ('unseal_tray', tray_code, f'托盘 {tray_code} 已解托'))
            
            conn.commit()
            print(f"托盘 {tray_code} 解托成功")
            return True
            
        except sqlite3.Error as e:
            print(f"解托操作错误: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()


if __name__ == "__main__":
    # 测试数据库功能
    db = DatabaseManager()
    print("数据库测试完成")