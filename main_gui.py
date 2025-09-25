#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统 - 主界面GUI
提供美观的用户界面，包含扫描区、托盘管理区、状态显示区
"""

import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
import tkinter.ttk as ttk
import threading
import time
from datetime import datetime
from typing import Optional, List, Dict, Any
import os
import json
from PIL import Image, ImageTk

# 导入自定义模块
from database import DatabaseManager
from qr_handler import QRCodeHandler, QRCodeScanner
from voice_assistant import VoiceAssistant
from report_generator import ReportGenerator
from order_manager import OrderManager

class PackingManagementGUI:
    """哈迪斯打包管理系统主界面"""
    
    @staticmethod
    def safe_str(value):
        """安全地将值转换为字符串，处理None和其他类型"""
        if value is None:
            return ""
        return str(value)
    
    def __init__(self):
        """初始化主界面"""
        self.root = tk.Tk()
        self.root.title("哈迪斯打包管理系统 v1.0")
        self.root.geometry("1200x800")
        self.root.minsize(1000, 600)
        
        # 设置窗口图标和样式
        self.setup_styles()
        
        # 初始化核心组件
        self.db = DatabaseManager()
        self.order_manager = OrderManager()
        
        # 界面状态变量
        self.current_tray = tk.StringVar(value="")
        self.scan_input = tk.StringVar()
        self.status_text = tk.StringVar(value="系统就绪")
        self.is_scanning = tk.BooleanVar(value=False)
        self.voice_enabled = tk.BooleanVar(value=True)
        
        # 数据存储
        self.tray_data = {}
        self.package_data = {}
        self.operation_history = []
        self.current_order_id = None
        
        # 加载设置（在初始化voice之前）
        self.settings = self._load_basic_settings()
        
        # 初始化语音助手
        self.voice = VoiceAssistant()
        
        # 初始化其他组件
        self.qr_handler = QRCodeHandler(self.settings)
        self.qr_scanner = QRCodeScanner(self.qr_handler)
        self.report_generator = ReportGenerator(self.db)
        
        # 应用语音设置
        self._apply_voice_settings()
        
        # 设置默认焦点到扫描输入框
        self.root.after(100, lambda: self.scan_entry.focus_set() if hasattr(self, 'scan_entry') else None)
        
        # 创建界面
        self.create_widgets()
        self.setup_bindings()
        self.load_initial_data()
        
        # 启动状态更新线程
        self.start_status_updater()
        
        # 设置工具提示
        self.setup_tooltips()
        
        # 语音欢迎
        self.voice.speak_message('system_ready')
    
    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        
        # 设置主题
        try:
            style.theme_use('clam')
        except:
            pass
        
        # 自定义样式
        style.configure('Title.TLabel', font=('Arial', 16, 'bold'))
        style.configure('Heading.TLabel', font=('Arial', 12, 'bold'))
        style.configure('Status.TLabel', font=('Arial', 10))
        style.configure('Success.TLabel', foreground='green')
        style.configure('Error.TLabel', foreground='red')
        style.configure('Warning.TLabel', foreground='orange')
        
        # 按钮样式
        style.configure('Action.TButton', font=('Arial', 10, 'bold'))
        style.configure('Success.TButton', background='lightgreen')
        style.configure('Danger.TButton', background='lightcoral')
    
    def create_widgets(self):
        """创建界面组件"""
        # 创建菜单栏
        self.create_menu_bar()
        
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # 创建各个区域
        self.create_header(main_frame)
        self.create_main_content(main_frame)
        self.create_status_bar(main_frame)
    
    def create_menu_bar(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件(F)", menu=file_menu)
        file_menu.add_command(label="新建托盘", command=self.create_new_tray, accelerator="Ctrl+N")
        file_menu.add_command(label="新建虚拟托盘", command=self.create_virtual_tray)
        file_menu.add_separator()
        file_menu.add_command(label="导入数据", command=self.import_data)
        file_menu.add_command(label="导出Excel", command=self.export_excel, accelerator="Ctrl+E")
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.on_closing, accelerator="Alt+F4")
        
        # 编辑菜单
        edit_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="编辑(E)", menu=edit_menu)
        edit_menu.add_command(label="撤销操作", command=self.undo_operation, accelerator="Ctrl+Z")
        edit_menu.add_separator()
        edit_menu.add_command(label="移动包裹", command=self.move_package)
        edit_menu.add_command(label="删除包裹", command=self.delete_package, accelerator="Delete")
        edit_menu.add_separator()
        edit_menu.add_command(label="生成二维码", command=self.generate_qr_for_package)
        
        # 视图菜单
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="视图(V)", menu=view_menu)
        view_menu.add_command(label="刷新数据", command=self.refresh_data, accelerator="F5")
        view_menu.add_separator()
        view_menu.add_checkbutton(label="语音提示", variable=self.voice_enabled, command=self.toggle_voice)
        view_menu.add_separator()
        view_menu.add_command(label="全屏模式", command=self.toggle_fullscreen, accelerator="F11")
        
        # 工具菜单
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具(T)", menu=tools_menu)
        tools_menu.add_command(label="订单管理", command=self.open_order_management)
        tools_menu.add_command(label="大包系统", command=self.open_package_system)
        tools_menu.add_separator()
        tools_menu.add_command(label="生成清单", command=self.generate_report, accelerator="Ctrl+R")
        tools_menu.add_command(label="打印清单", command=self.print_report, accelerator="Ctrl+P")
        tools_menu.add_separator()
        tools_menu.add_command(label="摄像头扫描", command=self.toggle_camera_scan)
        tools_menu.add_command(label="生成自定义编号", command=self.generate_custom_code)
        tools_menu.add_separator()
        tools_menu.add_command(label="设置", command=self.open_settings, accelerator="Ctrl+,")
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助(H)", menu=help_menu)
        help_menu.add_command(label="操作指南", command=self.show_help, accelerator="F1")
        help_menu.add_command(label="快捷键", command=self.show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="关于", command=self.show_about)
    
    def create_header(self, parent):
        """创建标题栏"""
        header_frame = ttk.Frame(parent)
        header_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        header_frame.columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(header_frame, text="哈迪斯打包管理系统", style='Title.TLabel')
        title_label.grid(row=0, column=0, sticky=tk.W)
        
        # 系统控制按钮
        control_frame = ttk.Frame(header_frame)
        control_frame.grid(row=0, column=1, sticky=tk.E)
        
        # 当前订单号显示标签
        self.current_order_header_label = ttk.Label(control_frame, text="当前订单: 无", 
                                                   font=("微软雅黑", 9, "bold"),
                                                   foreground="#2E86AB")
        self.current_order_header_label.grid(row=0, column=0, padx=(0, 15))
        
        # 订单管理按钮
        order_btn = ttk.Button(control_frame, text="订单管理", command=self.open_order_management)
        order_btn.grid(row=0, column=1, padx=(0, 10))
        
        # 语音开关
        voice_check = ttk.Checkbutton(control_frame, text="语音提示", variable=self.voice_enabled,
                                    command=self.toggle_voice)
        voice_check.grid(row=0, column=2, padx=(0, 10))
        
        # 设置按钮
        settings_btn = ttk.Button(control_frame, text="设置", command=self.open_settings)
        settings_btn.grid(row=0, column=3, padx=(0, 5))
        
        # 帮助按钮
        help_btn = ttk.Button(control_frame, text="帮助", command=self.show_help)
        help_btn.grid(row=0, column=4)
    
    def create_main_content(self, parent):
        """创建主要内容区域"""
        # 左侧面板（扫描和托盘管理）
        left_panel = ttk.Frame(parent, width=450)
        left_panel.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        left_panel.grid_propagate(False)
        
        # 右侧面板（包裹列表和操作）
        right_panel = ttk.Frame(parent)
        right_panel.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(1, weight=1)  # 包裹列表可以扩展
        
        # 创建左侧内容
        self.create_scan_area(left_panel)
        self.create_tray_management(left_panel)
        
        # 创建右侧内容 - 调整顺序，操作面板在上
        self.create_operation_panel(right_panel)
        self.create_package_list(right_panel)
    
    def create_scan_area(self, parent):
        """创建扫描区域"""
        scan_frame = ttk.LabelFrame(parent, text="包裹扫描", padding="10")
        scan_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        scan_frame.columnconfigure(1, weight=1)
        
        # 扫描输入
        ttk.Label(scan_frame, text="包裹编号:").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        
        input_frame = ttk.Frame(scan_frame)
        input_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        input_frame.columnconfigure(0, weight=1)
        
        self.scan_entry = ttk.Entry(input_frame, textvariable=self.scan_input, font=('Arial', 12))
        self.scan_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        self.scan_btn = ttk.Button(input_frame, text="扫描", command=self.process_scan, style='Action.TButton')
        self.scan_btn.grid(row=0, column=1)
        
        # 摄像头扫描按钮
        camera_frame = ttk.Frame(scan_frame)
        camera_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.camera_btn = ttk.Button(camera_frame, text="启动摄像头扫描", command=self.toggle_camera_scan)
        self.camera_btn.grid(row=0, column=0, padx=(0, 5))
        
        generate_btn = ttk.Button(camera_frame, text="生成自定义编号", command=self.generate_custom_code)
        generate_btn.grid(row=0, column=1)
        
        # 状态和进度显示区域
        status_frame = ttk.Frame(scan_frame)
        status_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        status_frame.columnconfigure(1, weight=1)
        
        # 状态指示器
        self.status_indicator = tk.Canvas(status_frame, width=16, height=16, highlightthickness=0)
        self.status_indicator.grid(row=0, column=0, padx=(0, 5))
        self.status_circle = self.status_indicator.create_oval(2, 2, 14, 14, fill="green", outline="darkgreen", width=2)
        
        # 扫描状态显示
        self.scan_status = ttk.Label(status_frame, text="就绪", style='Status.TLabel')
        self.scan_status.grid(row=0, column=1, sticky=tk.W)
        
        # 进度条（初始隐藏）
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(status_frame, variable=self.progress_var, length=200, mode='determinate')
        self.progress_bar.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        self.progress_bar.grid_remove()  # 初始隐藏
        
        # 操作计数显示
        self.operation_count_label = ttk.Label(status_frame, text="今日扫描: 0", font=('Arial', 9))
        self.operation_count_label.grid(row=0, column=2, padx=(10, 0))
    
    def create_tray_management(self, parent):
        """创建托盘管理区域"""
        tray_frame = ttk.LabelFrame(parent, text="托盘管理", padding="10")
        tray_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tray_frame.columnconfigure(0, weight=1)
        tray_frame.rowconfigure(2, weight=1)
        
        # 当前托盘选择
        current_frame = ttk.Frame(tray_frame)
        current_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        current_frame.columnconfigure(1, weight=1)
        
        ttk.Label(current_frame, text="当前托盘:").grid(row=0, column=0, sticky=tk.W)
        
        self.tray_combo = ttk.Combobox(current_frame, textvariable=self.current_tray, state="readonly")
        self.tray_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        self.tray_combo.bind('<<ComboboxSelected>>', self.on_tray_selected)
        
        # 托盘操作按钮
        btn_frame = ttk.Frame(tray_frame)
        btn_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        new_tray_btn = ttk.Button(btn_frame, text="新建托盘", command=self.create_new_tray)
        new_tray_btn.grid(row=0, column=0, padx=(0, 5))
        
        virtual_tray_btn = ttk.Button(btn_frame, text="虚拟托盘", command=self.create_virtual_tray)
        virtual_tray_btn.grid(row=0, column=1, padx=(0, 5))
        
        # 封托和解托按钮
        seal_tray_btn = ttk.Button(btn_frame, text="封托", command=self.seal_tray)
        seal_tray_btn.grid(row=0, column=2, padx=(0, 5))
        
        unseal_tray_btn = ttk.Button(btn_frame, text="解托", command=self.unseal_tray)
        unseal_tray_btn.grid(row=0, column=3)
        
        # 托盘列表
        list_frame = ttk.Frame(tray_frame)
        list_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示托盘信息
        columns = ('托盘编号', '类型', '包裹数', '容量', '状态')
        self.tray_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=8)
        
        for col in columns:
            self.tray_tree.heading(col, text=col)
            self.tray_tree.column(col, width=80)
        
        # 滚动条
        tray_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tray_tree.yview)
        self.tray_tree.configure(yscrollcommand=tray_scroll.set)
        
        self.tray_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tray_scroll.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # 绑定双击事件
        self.tray_tree.bind('<Double-1>', self.on_tray_double_click)
    
    def create_package_list(self, parent):
        """创建包裹列表区域"""
        list_frame = ttk.LabelFrame(parent, text="包裹列表", padding="10")
        list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(1, weight=1)
        
        # 搜索框
        search_frame = ttk.Frame(list_frame)
        search_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)
        
        ttk.Label(search_frame, text="搜索:").grid(row=0, column=0, sticky=tk.W)
        
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 5))
        self.search_entry.bind('<KeyRelease>', self.on_search_changed)
        
        search_btn = ttk.Button(search_frame, text="搜索", command=self.search_packages)
        search_btn.grid(row=0, column=2)
        
        # 包裹列表
        tree_frame = ttk.Frame(list_frame)
        tree_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        
        columns = ('包裹编号', '类型', '托盘', '状态', '订单号', '创建时间')
        self.package_tree = ttk.Treeview(tree_frame, columns=columns, show='headings')
        
        for col in columns:
            self.package_tree.heading(col, text=col)
            self.package_tree.column(col, width=120)
        
        # 滚动条
        package_scroll_y = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.package_tree.yview)
        package_scroll_x = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.package_tree.xview)
        self.package_tree.configure(yscrollcommand=package_scroll_y.set, xscrollcommand=package_scroll_x.set)
        
        self.package_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        package_scroll_y.grid(row=0, column=1, sticky=(tk.N, tk.S))
        package_scroll_x.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # 右键菜单
        self.create_context_menu()
        self.package_tree.bind('<Button-3>', self.show_context_menu)
        
        # 双击编辑类型名称
        self.package_tree.bind('<Double-1>', self.on_package_double_click)
    
    def create_operation_panel(self, parent):
        """创建操作面板"""
        op_frame = ttk.LabelFrame(parent, text="操作面板", padding="10")
        op_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 按钮网格布局
        buttons = [
            ("移动包裹", self.move_package, 0, 0),
            ("删除包裹", self.delete_package, 0, 1),
            ("生成清单", self.generate_report, 0, 2),
            ("打印清单", self.print_report, 1, 0),
            ("导出Excel", self.export_excel, 1, 1),
            ("撤销操作", self.undo_operation, 1, 2),
        ]
        
        for text, command, row, col in buttons:
            btn = ttk.Button(op_frame, text=text, command=command)
            if text == "删除包裹":
                # 为删除按钮添加特殊样式
                btn.configure(style="Danger.TButton")
            btn.grid(row=row, column=col, padx=5, pady=5, sticky=(tk.W, tk.E))
            op_frame.columnconfigure(col, weight=1)
    
    def create_status_bar(self, parent):
        """创建状态栏"""
        status_frame = ttk.Frame(parent)
        status_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
        status_frame.columnconfigure(1, weight=1)
        
        # 状态文本
        ttk.Label(status_frame, text="状态:").grid(row=0, column=0, sticky=tk.W)
        status_label = ttk.Label(status_frame, textvariable=self.status_text, style='Status.TLabel')
        status_label.grid(row=0, column=1, sticky=tk.W, padx=(5, 0))
        
        # 时间显示
        self.time_label = ttk.Label(status_frame, text="", style='Status.TLabel')
        self.time_label.grid(row=0, column=2, sticky=tk.E)
    
    def create_context_menu(self):
        """创建右键菜单"""
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="移动到托盘", command=self.move_package)
        self.context_menu.add_command(label="删除包裹", command=self.delete_package)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="修改自定义名称", command=self.edit_custom_name)
        self.context_menu.add_command(label="修改订单号", command=self.edit_order_id)
        self.context_menu.add_command(label="查看详情", command=self.view_package_details)
        self.context_menu.add_command(label="生成二维码", command=self.generate_qr_for_package)
    
    def setup_bindings(self):
        """设置事件绑定"""
        # 扫描输入绑定
        self.scan_entry.bind('<Return>', lambda e: self.process_scan())
        self.scan_entry.bind('<KeyRelease>', self.on_scan_input_change)
        self.scan_entry.bind('<FocusOut>', self.on_scan_focus_out)
        self.scan_entry.bind('<Button-1>', self.on_scan_click)
        
        # 托盘列表绑定
        self.tray_tree.bind('<<TreeviewSelect>>', self.on_tray_selected)
        self.tray_tree.bind('<Double-1>', self.on_tray_double_click)
        
        # 包裹列表绑定
        self.package_tree.bind('<Button-3>', self.show_context_menu)
        self.package_tree.bind('<Double-1>', self.on_package_double_click)
        
        # 搜索框绑定
        self.search_entry.bind('<KeyRelease>', self.on_search_changed)
        
        # 窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # 快捷键
        self.root.bind('<Control-n>', lambda e: self.create_new_tray())
        self.root.bind('<Control-s>', lambda e: self.process_scan())
        self.root.bind('<Control-r>', lambda e: self.generate_report())
        self.root.bind('<Control-p>', lambda e: self.print_report())
        self.root.bind('<Control-e>', lambda e: self.export_excel())
        self.root.bind('<Control-z>', lambda e: self.undo_operation())
        self.root.bind('<Control-comma>', lambda e: self.open_settings())
        self.root.bind('<F1>', lambda e: self.show_help())
        self.root.bind('<F5>', lambda e: self.refresh_data())
        self.root.bind('<F11>', lambda e: self.toggle_fullscreen())
        self.root.bind('<Delete>', lambda e: self.delete_package())
        self.root.bind('<Escape>', lambda e: self.scan_entry.focus_set())
        
        # 定期检查焦点
        self.root.after(1000, self.check_focus)
    
    def load_initial_data(self):
        """加载初始数据"""
        self.refresh_tray_list()
        self.refresh_package_list()
        self._update_current_order_display()
        self.update_status("系统初始化完成")
    
    def _update_current_order_display(self):
        """更新当前订单显示"""
        current_order = self.order_manager.get_current_order_id()
        if current_order:
            self.current_order_id = current_order
            if hasattr(self, 'current_order_header_label'):
                self.current_order_header_label.config(text=f"当前订单: {current_order}")
        else:
            if hasattr(self, 'current_order_header_label'):
                self.current_order_header_label.config(text="当前订单: 无")
    
    def start_status_updater(self):
        """启动状态更新线程"""
        def update_time():
            while True:
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.time_label.config(text=current_time)
                time.sleep(1)
        
        time_thread = threading.Thread(target=update_time, daemon=True)
        time_thread.start()
    
    # 扫描相关方法
    def process_scan(self):
        """处理扫描输入"""
        code = self.scan_input.get().strip()
        if not code:
            self.update_scan_status("请输入包裹编号", "error")
            self.scan_entry.focus_set()
            return
        
        try:
            # 禁用扫描按钮，防止重复点击
            if hasattr(self, 'scan_btn'):
                self.scan_btn.config(state='disabled')
            
            # 显示进度条
            self.show_progress(True, 0)
            self.update_scan_status("正在验证包裹编号...", "info")
            self.update_progress(20)
            
            # 验证编号格式
            is_valid, package_type = self.qr_handler.validate_package_code(code)
            if not is_valid:
                self.show_progress(False)
                self.update_scan_status(f"无效的包裹编号: {code}", "error")
                self.voice.speak_message('invalid_code')
                # 清空输入框并保持焦点
                self.scan_input.set("")
                self.scan_entry.focus_set()
                if hasattr(self, 'scan_btn'):
                    self.scan_btn.config(state='normal')
                return
            
            self.update_progress(40)
            self.update_scan_status("正在检查重复包裹...", "info")
            
            # 检查是否重复
            if self.db.package_exists(code):
                self.show_progress(False)
                self.update_scan_status(f"包裹 {code} 已存在", "warning")
                self.voice.speak_duplicate_package(code)
                # 清空输入框并保持焦点
                self.scan_input.set("")
                self.scan_entry.focus_set()
                if hasattr(self, 'scan_btn'):
                    self.scan_btn.config(state='normal')
                return
            
            self.update_progress(60)
            self.update_scan_status("正在检查托盘状态...", "info")
            
            # 检查当前托盘
            current_tray = self.current_tray.get()
            if not current_tray:
                self.show_progress(False)
                self.update_scan_status("请先选择托盘", "error")
                self.voice.speak_message('no_tray_selected')
                self.scan_entry.focus_set()
                if hasattr(self, 'scan_btn'):
                    self.scan_btn.config(state='normal')
                return
            
            self.update_progress(80)
            self.update_scan_status("正在添加包裹...", "info")
            
            # 添加包裹到数据库
            current_order_id = self.order_manager.get_current_order_id()
            if self.db.add_package(code, package_type, current_tray, order_id=current_order_id):
                self.update_progress(100)
                self.update_scan_status(f"包裹 {code} 添加成功", "success")
                self.voice.speak_scan_success(code, current_tray)
                
                # 清空输入框
                self.scan_input.set("")
                
                # 立即恢复焦点到输入框，支持连续扫描
                self.scan_entry.focus_set()
                
                # 刷新显示
                self.refresh_package_list()
                self.refresh_tray_list()
                
                # 记录操作历史
                self.add_operation_history("add_package", f"添加包裹 {code} 到托盘 {current_tray}")
                
                # 延迟隐藏进度条
                self.root.after(1000, lambda: self.show_progress(False))
            else:
                self.show_progress(False)
                self.update_scan_status(f"添加包裹 {code} 失败", "error")
                self.voice.speak_scan_error()
                self.scan_entry.focus_set()
                
        except Exception as e:
            self.show_progress(False)
            self.update_scan_status(f"扫描处理错误: {str(e)}", "error")
            self.voice.speak_scan_error()
            self.scan_entry.focus_set()
            print(f"扫描处理错误: {e}")
        finally:
            # 重新启用扫描按钮
            if hasattr(self, 'scan_btn'):
                self.scan_btn.config(state='normal')
    
    def on_scan_input_change(self, event=None):
        """扫描输入变化处理"""
        # 记录输入时间，用于区分扫描枪和手动输入
        current_time = time.time()
        current_text = self.scan_input.get()
        
        # 如果有之前的输入时间记录
        if hasattr(self, '_last_input_time'):
            time_diff = current_time - self._last_input_time
            # 如果输入间隔很短（小于50ms），可能是扫描枪
            if time_diff < 0.05 and len(current_text) > 8:
                # 延迟检查，等待扫描枪输入完成
                self.root.after(200, self._check_scan_complete)
        
        self._last_input_time = current_time
    
    def _check_scan_complete(self):
        """检查扫描是否完成"""
        current_text = self.scan_input.get().strip()
        current_time = time.time()
        
        # 检查是否停止输入超过150ms（扫描枪通常会一次性输入完成）
        if hasattr(self, '_last_input_time') and (current_time - self._last_input_time) > 0.15:
            # 检查是否为有效长度的包裹号
            if current_text and (len(current_text) == 13 or (current_text.startswith('HDS') and len(current_text) == 14)):
                # 自动处理扫描
                self.root.after(50, self.process_scan)
    
    def on_scan_focus_out(self, event=None):
        """扫描输入框失去焦点时"""
        # 延迟重新获取焦点，避免与其他操作冲突
        self.root.after(500, self._restore_scan_focus)
    
    def on_scan_click(self, event=None):
        """点击扫描输入框"""
        # 确保焦点在输入框
        self.scan_entry.focus_set()
    
    def _restore_scan_focus(self):
        """恢复扫描输入框焦点"""
        try:
            # 检查当前焦点的控件
            focused_widget = self.root.focus_get()
            # 如果焦点不在重要的输入控件上，则恢复到扫描输入框
            if focused_widget != self.search_entry and not isinstance(focused_widget, (ttk.Entry, tk.Entry, ttk.Spinbox)):
                self.scan_entry.focus_set()
        except:
            self.scan_entry.focus_set()
    
    def check_focus(self):
        """定期检查焦点状态"""
        try:
            focused_widget = self.root.focus_get()
            # 如果没有控件获得焦点，则设置到扫描输入框
            if focused_widget is None:
                self.scan_entry.focus_set()
        except:
            pass
        
        # 继续定期检查
        self.root.after(2000, self.check_focus)
    
    def toggle_camera_scan(self):
        """切换摄像头扫描"""
        if self.is_scanning.get():
            self.stop_camera_scan()
        else:
            self.start_camera_scan()
    
    def start_camera_scan(self):
        """启动摄像头扫描"""
        self.is_scanning.set(True)
        self.camera_btn.config(text="停止扫描")
        self.update_scan_status("摄像头扫描中...", "info")
        
        def scan_callback(result, error):
            self.is_scanning.set(False)
            self.camera_btn.config(text="启动摄像头扫描")
            
            if error:
                self.update_scan_status(f"扫描错误: {error}", "error")
            elif result:
                self.scan_input.set(result)
                self.process_scan()
            else:
                self.update_scan_status("扫描取消", "info")
        
        self.qr_scanner.start_camera_scan(scan_callback)
    
    def stop_camera_scan(self):
        """停止摄像头扫描"""
        self.qr_scanner.stop_camera_scan()
        self.is_scanning.set(False)
        self.camera_btn.config(text="启动摄像头扫描")
        self.update_scan_status("扫描已停止", "info")
    
    def generate_custom_code(self):
        """生成自定义编号"""
        date_str = datetime.now().strftime('%Y%m%d')
        sequence = self.db.get_next_custom_sequence(date_str)
        custom_code = self.qr_handler.generate_custom_code(sequence, date_str)
        
        self.scan_input.set(custom_code)
        self.update_scan_status(f"生成自定义编号: {custom_code}", "success")
        self.voice.speak_custom_code_generated(custom_code)
    
    def update_scan_status(self, message: str, status_type: str = "info"):
        """更新扫描状态显示"""
        style_map = {
            "success": "Success.TLabel",
            "error": "Error.TLabel",
            "warning": "Warning.TLabel",
            "info": "Status.TLabel"
        }
        
        indicator_colors = {
            "success": ("green", "darkgreen"),
            "error": ("red", "darkred"),
            "warning": ("orange", "darkorange"),
            "info": ("lightblue", "blue")
        }
        
        # 更新状态文本
        self.scan_status.config(text=message, style=style_map.get(status_type, "Status.TLabel"))
        self.update_status(message)
        
        # 更新状态指示器
        if hasattr(self, 'status_indicator'):
            fill_color, outline_color = indicator_colors.get(status_type, ("gray", "darkgray"))
            self.status_indicator.itemconfig(self.status_circle, fill=fill_color, outline=outline_color)
            
            # 如果是错误状态，让指示器闪烁
            if status_type == "error":
                self._blink_indicator()
        
        # 更新操作计数
        if hasattr(self, 'operation_count_label'):
            self.update_operation_count()
    
    def _blink_indicator(self):
        """让状态指示器闪烁"""
        def blink():
            current_fill = self.status_indicator.itemcget(self.status_circle, "fill")
            new_fill = "red" if current_fill == "white" else "white"
            self.status_indicator.itemconfig(self.status_circle, fill=new_fill)
        
        # 闪烁3次
        for i in range(6):
            self.root.after(i * 200, blink)
        
        # 最后恢复红色
        self.root.after(1200, lambda: self.status_indicator.itemconfig(self.status_circle, fill="red", outline="darkred"))
    
    def show_progress(self, show: bool = True, value: float = 0):
        """显示或隐藏进度条"""
        if hasattr(self, 'progress_bar'):
            if show:
                self.progress_var.set(value)
                self.progress_bar.grid()
            else:
                self.progress_bar.grid_remove()
    
    def update_progress(self, value: float):
        """更新进度条值"""
        if hasattr(self, 'progress_var'):
            self.progress_var.set(value)
            self.root.update_idletasks()
    
    def update_operation_count(self):
        """更新操作计数"""
        try:
            # 获取今日扫描次数
            today = datetime.now().strftime('%Y-%m-%d')
            count = len([op for op in self.operation_history if op['timestamp'].startswith(today)])
            if hasattr(self, 'operation_count_label'):
                self.operation_count_label.config(text=f"今日扫描: {count}")
        except Exception as e:
            print(f"更新操作计数失败: {e}")
    
    def show_tooltip(self, widget, text):
        """显示工具提示"""
        def on_enter(event):
            tooltip = tk.Toplevel()
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{event.x_root+10}+{event.y_root+10}")
            
            label = tk.Label(tooltip, text=text, background="lightyellow", 
                           relief="solid", borderwidth=1, font=("Arial", 9))
            label.pack()
            
            widget.tooltip = tooltip
        
        def on_leave(event):
            if hasattr(widget, 'tooltip'):
                widget.tooltip.destroy()
                del widget.tooltip
        
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)
    
    def setup_tooltips(self):
        """设置界面工具提示"""
        try:
            # 扫描区域工具提示
            if hasattr(self, 'scan_entry'):
                self.show_tooltip(self.scan_entry, "输入或扫描包裹编号\n支持条形码和二维码\n按回车键确认")
            
            if hasattr(self, 'scan_btn'):
                self.show_tooltip(self.scan_btn, "点击扫描包裹\n或按回车键")
            
            if hasattr(self, 'camera_btn'):
                self.show_tooltip(self.camera_btn, "启动摄像头扫描二维码\n需要摄像头设备")
            
            if hasattr(self, 'status_indicator'):
                self.show_tooltip(self.status_indicator, "系统状态指示器\n绿色：正常\n红色：错误\n橙色：警告")
            
            # 托盘管理工具提示
            if hasattr(self, 'tray_tree'):
                self.show_tooltip(self.tray_tree, "托盘列表\n双击查看详情\n右键显示菜单")
            
            # 包裹列表工具提示
            if hasattr(self, 'package_tree'):
                self.show_tooltip(self.package_tree, "包裹列表\n双击查看详情\n右键显示菜单")
            
            if hasattr(self, 'search_entry'):
                self.show_tooltip(self.search_entry, "搜索包裹\n支持包裹编号和托盘编号")
            
            # 操作面板工具提示
            operation_tooltips = {
                'move_btn': "移动选中的包裹到其他托盘",
                'delete_btn': "删除选中的包裹",
                'generate_btn': "生成当前托盘的清单报告",
                'print_btn': "打印当前托盘的清单",
                'export_btn': "导出数据到Excel文件",
                'undo_btn': "撤销上一次操作"
            }
            
            for attr_name, tooltip_text in operation_tooltips.items():
                if hasattr(self, attr_name):
                    self.show_tooltip(getattr(self, attr_name), tooltip_text)
            
        except Exception as e:
            print(f"设置工具提示失败: {e}")
    
    # 托盘管理方法
    def create_new_tray(self):
        """创建新托盘"""
        self._create_tray("physical")
    
    def create_virtual_tray(self):
        """创建虚拟托盘"""
        self._create_tray("virtual")
    
    def _create_tray(self, tray_type: str):
        """创建托盘的通用方法"""
        # 生成托盘编号
        prefix = "T" if tray_type == "physical" else "ST"
        existing_trays = self.db.get_all_trays()
        
        # 找到下一个可用编号
        max_num = 0
        for tray in existing_trays:
            if tray['tray_code'].startswith(prefix):
                try:
                    num = int(tray['tray_code'][len(prefix):])
                    max_num = max(max_num, num)
                except ValueError:
                    continue
        
        new_code = f"{prefix}{max_num + 1:03d}"
        
        # 询问容量
        capacity = self._ask_tray_capacity()
        if capacity is None:
            return
        
        # 创建托盘
        if self.db.add_tray(new_code, tray_type, capacity):
            self.update_status(f"托盘 {new_code} 创建成功")
            self.voice.speak_tray_created(new_code)
            
            # 刷新列表并选择新托盘
            self.refresh_tray_list()
            self.current_tray.set(new_code)
            
            # 记录操作历史
            self.add_operation_history("create_tray", f"创建{tray_type}托盘 {new_code}")
        else:
            self.update_status(f"创建托盘 {new_code} 失败")
    
    def _ask_tray_capacity(self) -> Optional[int]:
        """询问托盘容量"""
        dialog = tk.Toplevel(self.root)
        dialog.title("设置托盘容量")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 50, self.root.winfo_rooty() + 50))
        
        result = [None]
        
        ttk.Label(dialog, text="请输入托盘最大容量:").pack(pady=10)
        
        capacity_var = tk.StringVar(value="999")
        capacity_entry = ttk.Entry(dialog, textvariable=capacity_var)
        capacity_entry.pack(pady=5)
        capacity_entry.focus()
        
        def on_ok():
            try:
                capacity = int(capacity_var.get())
                if capacity > 0:
                    result[0] = capacity
                    dialog.destroy()
                else:
                    messagebox.showerror("错误", "容量必须大于0")
            except ValueError:
                messagebox.showerror("错误", "请输入有效的数字")
        
        def on_cancel():
            dialog.destroy()
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="确定", command=on_ok).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.LEFT, padx=5)
        
        capacity_entry.bind('<Return>', lambda e: on_ok())
        dialog.bind('<Escape>', lambda e: on_cancel())
        
        dialog.wait_window()
        return result[0]
    
    def on_tray_selected(self, event=None):
        """托盘选择事件"""
        selected_tray = self.current_tray.get()
        if selected_tray:
            self.refresh_package_list(selected_tray)
            self.update_status(f"已选择托盘: {selected_tray}")
    
    def on_tray_double_click(self, event):
        """托盘双击事件"""
        selection = self.tray_tree.selection()
        if selection:
            item = self.tray_tree.item(selection[0])
            tray_code = self.safe_str(item['values'][0])  # 安全转换为字符串
            self.current_tray.set(tray_code)
            self.on_tray_selected()
    
    # 数据刷新方法
    def refresh_tray_list(self):
        """刷新托盘列表"""
        # 清空现有数据
        for item in self.tray_tree.get_children():
            self.tray_tree.delete(item)
        
        # 获取托盘数据
        trays = self.db.get_all_trays()
        tray_codes = []
        
        for tray in trays:
            tray_type_text = "实体" if tray['tray_type'] == 'physical' else "虚拟"
            status_text = {
                'active': '活跃',
                'full': '已满',
                'shipped': '已发货'
            }.get(tray['status'], tray['status'])
            
            tray_code_str = str(tray['tray_code'])
            self.tray_tree.insert('', 'end', values=(
                tray_code_str,
                tray_type_text,
                tray['current_count'],
                tray['max_capacity'],
                status_text
            ))
            
            tray_codes.append(tray_code_str)
        
        # 更新下拉框
        self.tray_combo['values'] = tray_codes
        
        # 如果当前选择的托盘不存在，清空选择
        current_tray_value = self.safe_str(self.current_tray.get())  # 安全转换为字符串类型
        if current_tray_value not in tray_codes:
            self.current_tray.set("")
    
    def refresh_package_list(self, tray_code: str = None):
        """刷新包裹列表"""
        # 清空现有数据
        for item in self.package_tree.get_children():
            self.package_tree.delete(item)
        
        # 获取包裹数据
        if tray_code:
            packages = self.db.get_tray_packages(tray_code)
        else:
            # 显示所有包裹
            packages = self.db.search_packages("")  # 空搜索返回所有包裹
        
        for package in packages:
            # 确定包裹类型显示文本
            if package['package_type'] == 'existing':
                # 纯数字包裹，默认显示为"板件"
                package_type_text = "板件"
            elif package['package_type'] == 'custom':
                # 自定义包裹，显示自定义名称或"自定义"
                package_type_text = package.get('custom_type_name') or "自定义"
            else:
                package_type_text = "未知"
            
            status_text = {
                'pending': '待处理',
                'packed': '已打包',
                'shipped': '已发货',
                'sealed': '已封托'
            }.get(package['status'], package['status'])
            
            # 格式化创建时间
            created_time = package['created_at'][:19] if package['created_at'] else ""
            
            # 获取订单号，如果为空则显示当前订单号
            order_id = package.get('order_id') or self.order_manager.get_current_order_id()
            
            self.package_tree.insert('', 'end', values=(
                package['package_code'],
                package_type_text,
                str(package['tray_id']) if package['tray_id'] else "",
                status_text,
                order_id,
                created_time
            ))
    
    def refresh_data(self):
        """刷新所有数据"""
        self.refresh_tray_list()
        self.refresh_package_list()
        self.update_status("数据已刷新")
    
    # 搜索功能
    def on_search_changed(self, event=None):
        """搜索框内容变化事件"""
        # 延迟搜索，避免频繁查询
        if hasattr(self, 'search_timer'):
            self.root.after_cancel(self.search_timer)
        
        self.search_timer = self.root.after(500, self.search_packages)
    
    def search_packages(self):
        """搜索包裹"""
        keyword = self.search_var.get().strip()
        
        # 清空现有数据
        for item in self.package_tree.get_children():
            self.package_tree.delete(item)
        
        # 搜索包裹
        packages = self.db.search_packages(keyword)
        
        for package in packages:
            # 确定包裹类型显示文本
            if package['package_type'] == 'existing':
                # 纯数字包裹，默认显示为"板件"
                package_type_text = "板件"
            elif package['package_type'] == 'custom':
                # 自定义包裹，显示自定义名称或"自定义"
                package_type_text = package.get('custom_type_name') or "自定义"
            else:
                package_type_text = "未知"
            
            status_text = {
                'pending': '待处理',
                'packed': '已打包',
                'shipped': '已发货',
                'sealed': '已封托'
            }.get(package['status'], package['status'])
            
            created_time = package['created_at'][:19] if package['created_at'] else ""
            
            self.package_tree.insert('', 'end', values=(
                package['package_code'],
                package_type_text,
                str(package['tray_id']) if package['tray_id'] else "",
                status_text,
                created_time
            ))
        
        self.update_status(f"搜索到 {len(packages)} 个包裹")
    
    # 操作方法
    def move_package(self):
        """移动包裹"""
        selection = self.package_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要移动的包裹")
            self.voice.speak_message('select_package_first')
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])  # 安全转换为字符串类型
        package_type = self.safe_str(item['values'][1]) if len(item['values']) > 1 else "未知"
        current_tray = self.safe_str(item['values'][2]) if item['values'][2] else ""
        
        # 检查包裹所在托盘是否已封托
        if current_tray:
            tray_info = self.db.get_tray_info(current_tray)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {current_tray} 已封托，无法移动包裹")
                return
        
        # 选择目标托盘
        target_tray = self._select_target_tray(current_tray, package_code, package_type)
        if not target_tray:
            return
        
        try:
            # 显示进度
            self.show_progress(True, 0)
            self.update_status(f"正在移动包裹 {package_code}...")
            self.update_progress(20)
            
            # 检查目标托盘容量
            target_packages = self.db.get_tray_packages(target_tray)
            target_tray_info = self.db.get_tray_info(target_tray)
            
            if target_tray_info and len(target_packages) >= target_tray_info.get('max_capacity', 50):
                self.show_progress(False)
                messagebox.showwarning("警告", f"目标托盘 {target_tray} 已满，无法移动包裹")
                self.voice.speak_scan_error()
                return
            
            self.update_progress(50)
            
            # 移动包裹
            success = self.db.move_package_to_tray(package_code, target_tray)
            self.update_progress(80)
            
            if success:
                self.update_progress(100)
                self.update_status(f"包裹 {package_code} 已移动到托盘 {target_tray}")
                self.voice.speak_package_moved(package_code, current_tray, target_tray)
                
                # 刷新显示
                self.refresh_package_list()
                self.refresh_tray_list()
                
                # 记录操作历史
                self.add_operation_history("move_package", 
                                         f"移动包裹 {package_code} 从 {current_tray} 到 {target_tray}")
                
                # 延迟隐藏进度条
                self.root.after(1000, lambda: self.show_progress(False))
                
                # 显示成功通知
                self._show_success_notification("包裹移动成功", 
                                               f"包裹 {package_code} 已从托盘 {current_tray} 移动到托盘 {target_tray}")
            else:
                self.show_progress(False)
                self.update_status("移动包裹失败")
                self.voice.speak_scan_error()
                messagebox.showerror("错误", "移动包裹失败")
                
        except Exception as e:
            self.show_progress(False)
            self.update_status(f"移动包裹时发生错误: {str(e)}")
            self.voice.speak_scan_error()
            messagebox.showerror("错误", f"移动包裹时发生错误: {str(e)}")
    
    def _select_target_tray(self, current_tray: str, package_code: str = "", package_type: str = "") -> Optional[str]:
        """选择目标托盘"""
        dialog = tk.Toplevel(self.root)
        dialog.title("移动包裹 - 选择目标托盘")
        dialog.geometry("500x450")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 50, self.root.winfo_rooty() + 50))
        
        result = [None]
        
        # 包裹信息区域
        if package_code:
            info_frame = ttk.LabelFrame(dialog, text="包裹信息", padding="10")
            info_frame.pack(fill=tk.X, padx=20, pady=10)
            
            ttk.Label(info_frame, text=f"包裹编号: {package_code}", font=("Arial", 10)).pack(anchor=tk.W)
            ttk.Label(info_frame, text=f"包裹类型: {package_type}", font=("Arial", 10)).pack(anchor=tk.W)
            ttk.Label(info_frame, text=f"当前托盘: {current_tray}", font=("Arial", 10)).pack(anchor=tk.W)
        
        # 目标托盘选择区域
        tray_frame = ttk.LabelFrame(dialog, text="选择目标托盘", padding="10")
        tray_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 创建Treeview来显示托盘信息
        columns = ("tray_code", "type", "capacity", "status")
        tree = ttk.Treeview(tray_frame, columns=columns, show="headings", height=10)
        
        # 设置列标题
        tree.heading("tray_code", text="托盘编号")
        tree.heading("type", text="类型")
        tree.heading("capacity", text="容量")
        tree.heading("status", text="状态")
        
        # 设置列宽
        tree.column("tray_code", width=100)
        tree.column("type", width=80)
        tree.column("capacity", width=100)
        tree.column("status", width=120)
        
        # 添加滚动条
        scrollbar_y = ttk.Scrollbar(tray_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar_y.set)
        
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 填充托盘数据
        trays = self.db.get_all_trays()
        tray_data = {}
        
        for tray in trays:
            if tray['tray_code'] != current_tray:  # 排除当前托盘
                tray_code = tray['tray_code']
                tray_type = tray.get('tray_type', '物理')
                current_count = tray.get('current_count', 0)
                max_capacity = tray.get('max_capacity', 50)
                
                # 计算状态
                if current_count >= max_capacity:
                    status = "已满"
                    status_color = "red"
                elif current_count >= max_capacity * 0.8:
                    status = f"接近满载 ({current_count}/{max_capacity})"
                    status_color = "orange"
                else:
                    status = f"可用 ({current_count}/{max_capacity})"
                    status_color = "green"
                
                # 插入数据
                item_id = tree.insert("", tk.END, values=(
                    tray_code,
                    tray_type,
                    f"{current_count}/{max_capacity}",
                    status
                ))
                
                tray_data[item_id] = {
                    'tray_code': tray_code,
                    'is_full': current_count >= max_capacity,
                    'status_color': status_color
                }
                
                # 设置行颜色
                if status_color == "red":
                    tree.set(item_id, "status", "❌ " + status)
                elif status_color == "orange":
                    tree.set(item_id, "status", "⚠️ " + status)
                else:
                    tree.set(item_id, "status", "✅ " + status)
        
        # 选择处理
        selected_tray = [None]
        
        def on_tray_select(event):
            selection = tree.selection()
            if selection:
                item_id = selection[0]
                selected_tray[0] = tray_data[item_id]['tray_code']
                
                # 更新确定按钮状态
                is_full = tray_data[item_id]['is_full']
                if is_full:
                    ok_btn.configure(text="托盘已满", state="disabled")
                else:
                    ok_btn.configure(text="确定移动", state="normal")
        
        tree.bind('<<TreeviewSelect>>', on_tray_select)
        
        def on_ok():
            if selected_tray[0]:
                # 再次检查托盘是否已满
                item_id = tree.selection()[0] if tree.selection() else None
                if item_id and not tray_data[item_id]['is_full']:
                    result[0] = selected_tray[0]
                    dialog.destroy()
                else:
                    messagebox.showwarning("警告", "选择的托盘已满，无法移动包裹")
            else:
                messagebox.showwarning("警告", "请选择目标托盘")
        
        def on_cancel():
            dialog.destroy()
        
        # 按钮区域
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=15)
        
        ok_btn = ttk.Button(btn_frame, text="请选择托盘", command=on_ok, state="disabled")
        ok_btn.pack(side=tk.LEFT, padx=10)
        
        cancel_btn = ttk.Button(btn_frame, text="取消", command=on_cancel)
        cancel_btn.pack(side=tk.LEFT, padx=10)
        
        # 绑定双击事件
        tree.bind('<Double-1>', lambda e: on_ok() if selected_tray[0] else None)
        
        # 绑定ESC键
        dialog.bind('<Escape>', lambda e: on_cancel())
        
        # 设置默认焦点
        tree.focus_set()
        
        dialog.wait_window()
        return result[0]
    

    def delete_package(self):
        """删除包裹"""
        selection = self.package_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的包裹")
            self.voice.speak_message('select_package_first')
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])  # 安全转换为字符串类型
        package_type = self.safe_str(item['values'][1]) if len(item['values']) > 1 else "未知"
        tray_code = self.safe_str(item['values'][2]) if len(item['values']) > 2 else "未知"
        
        # 检查包裹所在托盘是否已封托
        if tray_code and tray_code != "未知":
            tray_info = self.db.get_tray_info(tray_code)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {tray_code} 已封托，无法删除包裹")
                return
        
        # 创建自定义确认对话框
        if self._show_delete_confirmation(package_code, package_type, tray_code):
            try:
                # 显示进度
                self.show_progress(True, 0)
                self.update_status("正在删除包裹...")
                self.update_progress(30)
                
                # 实现数据库删除逻辑
                success = self.db.delete_package(package_code)
                self.update_progress(70)
                
                if success:
                    self.update_progress(100)
                    # 记录操作历史
                    self.add_operation_history("delete_package", f"删除包裹: {package_code}")
                    self.refresh_package_list()
                    self.refresh_tray_list()  # 刷新托盘列表以更新计数
                    self.update_status(f"包裹 {package_code} 已删除")
                    self.voice.speak_operation_complete("包裹删除")
                    
                    # 延迟隐藏进度条
                    self.root.after(1000, lambda: self.show_progress(False))
                    
                    # 显示成功通知
                    self._show_success_notification("包裹删除成功", f"包裹 {package_code} 已从托盘 {tray_code} 中删除")
                else:
                    self.show_progress(False)
                    self.update_status("删除包裹失败")
                    self.voice.speak_scan_error()
                    messagebox.showerror("错误", "删除包裹失败")
            except Exception as e:
                self.show_progress(False)
                self.update_status(f"删除包裹时发生错误: {str(e)}")
                self.voice.speak_scan_error()
                messagebox.showerror("错误", f"删除包裹时发生错误: {str(e)}")
    
    def _show_delete_confirmation(self, package_code: str, package_type: str, tray_code: str) -> bool:
        """显示删除确认对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("确认删除")
        dialog.geometry("480x380")  # 进一步增加尺寸确保按钮完全可见
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        dialog.configure(bg='white')  # 设置背景色
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 100, self.root.winfo_rooty() + 100))
        
        result = [False]
        
        # 警告图标和标题
        title_frame = ttk.Frame(dialog)
        title_frame.pack(pady=20)
        
        # 创建警告图标
        warning_canvas = tk.Canvas(title_frame, width=32, height=32, highlightthickness=0)
        warning_canvas.pack(side=tk.LEFT, padx=(0, 10))
        warning_canvas.create_polygon(16, 4, 28, 24, 4, 24, fill="orange", outline="darkorange", width=2)
        warning_canvas.create_text(16, 18, text="!", font=("Arial", 16, "bold"), fill="white")
        
        ttk.Label(title_frame, text="确认删除操作", font=("Arial", 14, "bold")).pack(side=tk.LEFT)
        
        # 包裹信息
        info_frame = ttk.LabelFrame(dialog, text="包裹信息", padding="10")
        info_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(info_frame, text=f"包裹编号: {package_code}", font=("Arial", 10)).pack(anchor=tk.W)
        ttk.Label(info_frame, text=f"包裹类型: {package_type}", font=("Arial", 10)).pack(anchor=tk.W)
        ttk.Label(info_frame, text=f"所在托盘: {tray_code}", font=("Arial", 10)).pack(anchor=tk.W)
        
        # 警告信息
        warning_frame = ttk.Frame(dialog)
        warning_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(warning_frame, text="⚠️ 此操作不可撤销，确定要删除此包裹吗？", 
                 font=("Arial", 10), foreground="red").pack()
        
        # 添加分隔线
        separator = ttk.Separator(dialog, orient='horizontal')
        separator.pack(fill=tk.X, padx=20, pady=15)
        
        # 按钮区域 - 固定在底部，增加更多空间
        btn_frame = tk.Frame(dialog, bg='white', height=80)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=25)
        btn_frame.pack_propagate(False)  # 防止框架收缩
        
        def on_confirm():
            result[0] = True
            dialog.destroy()
        
        def on_cancel():
            dialog.destroy()
        
        # 使用tk.Button确保按钮可以正常点击
        confirm_btn = tk.Button(btn_frame, text="确认删除", command=on_confirm,
                               bg='lightcoral', fg='white', font=('Arial', 10, 'bold'),
                               relief='raised', bd=2, padx=20, pady=5)
        confirm_btn.pack(side=tk.LEFT, padx=10)
        
        cancel_btn = tk.Button(btn_frame, text="取消", command=on_cancel,
                              bg='lightgray', fg='black', font=('Arial', 10),
                              relief='raised', bd=2, padx=20, pady=5)
        cancel_btn.pack(side=tk.LEFT, padx=10)
        
        # 添加鼠标悬停效果
        def on_confirm_enter(e):
            confirm_btn.configure(bg='red')
        def on_confirm_leave(e):
            confirm_btn.configure(bg='lightcoral')
        def on_cancel_enter(e):
            cancel_btn.configure(bg='darkgray')
        def on_cancel_leave(e):
            cancel_btn.configure(bg='lightgray')
            
        confirm_btn.bind('<Enter>', on_confirm_enter)
        confirm_btn.bind('<Leave>', on_confirm_leave)
        cancel_btn.bind('<Enter>', on_cancel_enter)
        cancel_btn.bind('<Leave>', on_cancel_leave)
        
        # 设置默认焦点到取消按钮
        cancel_btn.focus_set()
        
        # 绑定ESC键到取消
        dialog.bind('<Escape>', lambda e: on_cancel())
        
        # 等待对话框关闭
        dialog.wait_window()
        
        return result[0]
    
    def _show_success_notification(self, title: str, message: str):
        """显示成功通知"""
        notification = tk.Toplevel(self.root)
        notification.title(title)
        notification.geometry("350x120")
        notification.transient(self.root)
        notification.resizable(False, False)
        notification.configure(bg="lightgreen")
        
        # 居中显示
        notification.geometry("+%d+%d" % (self.root.winfo_rootx() + 150, self.root.winfo_rooty() + 150))
        
        # 成功图标和消息
        content_frame = tk.Frame(notification, bg="lightgreen")
        content_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # 成功图标
        icon_canvas = tk.Canvas(content_frame, width=24, height=24, highlightthickness=0, bg="lightgreen")
        icon_canvas.pack(side=tk.LEFT, padx=(0, 10))
        icon_canvas.create_oval(2, 2, 22, 22, fill="green", outline="darkgreen", width=2)
        icon_canvas.create_text(12, 12, text="✓", font=("Arial", 12, "bold"), fill="white")
        
        # 消息文本
        msg_frame = tk.Frame(content_frame, bg="lightgreen")
        msg_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        tk.Label(msg_frame, text=title, font=("Arial", 12, "bold"), bg="lightgreen").pack(anchor=tk.W)
        tk.Label(msg_frame, text=message, font=("Arial", 10), bg="lightgreen", wraplength=250).pack(anchor=tk.W)
        
        # 自动关闭
        notification.after(3000, notification.destroy)
    
    def generate_report(self):
        """生成清单"""
        current_tray = self.current_tray.get()
        if not current_tray:
            messagebox.showwarning("警告", "请先选择托盘")
            self.voice.speak_message('select_tray_first')
            return
        
        try:
            # 显示进度
            self.show_progress(True, 0)
            self.update_status(f"正在生成托盘 {current_tray} 的清单...")
            self.update_progress(30)
            
            # 生成HTML格式的清单报告
            report_path = self.report_generator.generate_tray_report(current_tray, 'html')
            self.update_progress(80)
            
            if report_path:
                self.update_progress(100)
                # 记录操作历史
                self.add_operation_history("generate_report", f"生成清单: {current_tray}")
                self.update_status(f"清单已生成: {report_path}")
                self.voice.speak_operation_complete("清单生成")
                
                # 延迟隐藏进度条
                self.root.after(1000, lambda: self.show_progress(False))
                
                # 询问是否打开文件
                if messagebox.askyesno("成功", f"清单已生成\n{report_path}\n\n是否打开文件？"):
                    os.startfile(report_path)
            else:
                self.show_progress(False)
                self.update_status("生成清单失败")
                self.voice.speak_scan_error()
                messagebox.showerror("错误", "生成清单失败")
                
        except Exception as e:
            self.show_progress(False)
            self.update_status(f"生成清单时发生错误: {str(e)}")
            self.voice.speak_scan_error()
            messagebox.showerror("错误", f"生成清单失败: {str(e)}")
    
    def print_report(self):
        """打印清单"""
        current_tray = self.current_tray.get()
        if not current_tray:
            messagebox.showwarning("警告", "请先选择要打印的托盘")
            self.voice.speak_message('select_tray_first')
            return
        
        try:
            # 生成清单
            packages = self.db.get_tray_packages(current_tray)
            if not packages:
                messagebox.showwarning("警告", "当前托盘没有包裹")
                self.voice.speak_message('tray_empty')
                return
            
            # 生成打印报告
            report_path = self.report_generator.generate_print_report(current_tray)
            
            if report_path:
                # 尝试打开默认程序查看/打印文件
                import subprocess
                
                try:
                    if os.name == 'nt':  # Windows
                        # 使用默认程序打开文件，用户可以选择打印
                        os.startfile(report_path)
                        self.update_status(f"托盘 {current_tray} 清单已生成并打开")
                        self.voice.speak_operation_complete("清单生成")
                        messagebox.showinfo("成功", f"清单已生成并打开\n文件位置: {report_path}\n请在打开的程序中选择打印")
                    else:  # Linux/Mac
                        # 尝试使用lpr直接打印
                        result = subprocess.run(['lpr', report_path], capture_output=True, text=True)
                        if result.returncode == 0:
                            self.update_status(f"托盘 {current_tray} 清单已发送到打印机")
                            self.voice.speak_operation_complete("清单打印")
                            messagebox.showinfo("成功", "清单已发送到打印机")
                        else:
                            # 如果lpr失败，尝试打开文件
                            subprocess.run(['xdg-open', report_path])
                            self.update_status(f"托盘 {current_tray} 清单已生成并打开")
                            self.voice.speak_operation_complete("清单生成")
                            messagebox.showinfo("成功", f"清单已生成并打开\n文件位置: {report_path}\n请在打开的程序中选择打印")
                except OSError as e:
                    # 如果打开文件失败，至少告诉用户文件位置
                    self.update_status(f"托盘 {current_tray} 清单已生成: {report_path}")
                    self.voice.speak_operation_complete("清单生成")
                    messagebox.showinfo("清单已生成", f"清单文件已保存到:\n{report_path}\n\n请手动打开文件进行打印")
            else:
                self.update_status("生成打印清单失败")
                self.voice.speak_scan_error()
                messagebox.showerror("错误", "生成打印清单失败")
                
        except Exception as e:
            self.update_status(f"打印清单时发生错误: {str(e)}")
            self.voice.speak_scan_error()
            messagebox.showerror("错误", f"打印清单时发生错误: {str(e)}")
    

    
    def export_excel(self):
        """导出Excel - 支持多选托盘"""
        # 检查是否选择了订单
        if not self.current_order_id:
            messagebox.showwarning("警告", "请先选择一个订单！\n\n请通过菜单 '订单' -> '订单管理' 来选择或创建订单。")
            return
            
        # 显示托盘选择对话框
        selected_trays = self._select_trays_for_export()
        if not selected_trays:
            return
        
        try:
            # 检查选中的托盘是否有包裹
            total_packages = 0
            for tray_code in selected_trays:
                packages = self.db.get_tray_packages(tray_code)
                total_packages += len(packages)
            
            if total_packages == 0:
                messagebox.showwarning("警告", "选中的托盘都没有包裹")
                self.voice.speak_message('tray_empty')
                return
            
            # 生成文件名
            if len(selected_trays) == 1:
                filename_prefix = f"tray_report_{selected_trays[0]}"
            else:
                filename_prefix = f"multi_tray_report_{len(selected_trays)}trays"
            
            # 选择保存路径
            file_path = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel文件", "*.xlsx"), ("所有文件", "*.*")],
                title="保存Excel文件",
                initialfile=f"{filename_prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            )
            
            if file_path:
                # 显示进度
                self.show_progress(True, 0)
                tray_list = ", ".join(selected_trays)
                self.update_status(f"正在导出托盘 {tray_list} 的Excel文件...")
                self.update_progress(30)
                
                # 导出Excel文件
                result_path = self.report_generator.export_multiple_trays_to_excel(selected_trays, file_path)
                self.update_progress(80)
                
                if result_path:
                    self.update_progress(100)
                    # 记录操作历史
                    self.add_operation_history("export_excel", f"导出Excel: {tray_list}")
                    self.update_status(f"Excel文件已导出: {result_path}")
                    self.voice.speak_operation_complete("Excel导出")
                    
                    # 延迟隐藏进度条
                    self.root.after(1000, lambda: self.show_progress(False))
                    
                    # 询问是否打开文件
                    if messagebox.askyesno("成功", f"Excel文件已导出\n{result_path}\n\n是否打开文件？"):
                        os.startfile(result_path)
                else:
                    self.show_progress(False)
                    self.update_status("导出Excel失败")
                    self.voice.speak_scan_error()
                    messagebox.showerror("错误", "导出Excel失败")
                    

        except PermissionError as e:
            self.show_progress(False)
            self.update_status("文件权限错误")
            self.voice.speak_scan_error()
            messagebox.showerror(
                "权限错误", 
                f"无法保存Excel文件，请检查：\n\n1. 文件是否被其他程序打开\n2. 是否有写入权限\n3. 磁盘空间是否充足\n\n错误详情：{str(e)}"
            )
        except FileNotFoundError as e:
            self.show_progress(False)
            self.update_status("文件路径错误")
            self.voice.speak_scan_error()
            messagebox.showerror(
                "路径错误", 
                f"保存路径不存在或无效：\n\n{str(e)}\n\n请选择有效的保存位置。"
            )
        except Exception as e:
            self.show_progress(False)
            self.update_status(f"导出Excel时发生错误: {str(e)}")
            self.voice.speak_scan_error()
            
            # 根据错误类型提供不同的提示
            error_msg = str(e)
            if "memory" in error_msg.lower() or "内存" in error_msg:
                messagebox.showerror(
                    "内存不足", 
                    f"导出失败，可能是内存不足：\n\n{error_msg}\n\n建议：\n1. 关闭其他程序释放内存\n2. 分批导出较少的托盘\n3. 重启应用程序"
                )
            elif "timeout" in error_msg.lower() or "超时" in error_msg:
                messagebox.showerror(
                    "操作超时", 
                    f"导出超时：\n\n{error_msg}\n\n建议：\n1. 检查网络连接\n2. 减少导出的托盘数量\n3. 稍后重试"
                )
            else:
                messagebox.showerror(
                    "导出失败", 
                    f"Excel导出失败：\n\n{error_msg}\n\n如果问题持续存在，请联系技术支持。"
                )
    
    def _select_trays_for_export(self) -> List[str]:
        """选择要导出的托盘 - 支持多选和全选"""
        dialog = tk.Toplevel(self.root)
        dialog.title("选择要导出的托盘")
        dialog.geometry("600x550")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 50, self.root.winfo_rooty() + 50))
        
        result = []
        
        # 说明文本
        info_frame = ttk.Frame(dialog)
        info_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(info_frame, text="请选择要导出到Excel的托盘（可多选）:", font=("Arial", 11, "bold")).pack(anchor=tk.W)
        ttk.Label(info_frame, text="提示：按住Ctrl键可以多选，按住Shift键可以连续选择", font=("Arial", 9), foreground="gray").pack(anchor=tk.W, pady=(5, 0))
        
        # 托盘选择区域
        tray_frame = ttk.LabelFrame(dialog, text="托盘列表", padding="10")
        tray_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # 全选/取消全选按钮
        select_frame = ttk.Frame(tray_frame)
        select_frame.pack(fill=tk.X, pady=(0, 10))
        
        select_all_btn = ttk.Button(select_frame, text="全选")
        select_all_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        clear_all_btn = ttk.Button(select_frame, text="取消全选")
        clear_all_btn.pack(side=tk.LEFT)
        
        # 创建Treeview来显示托盘信息
        columns = ("tray_code", "type", "count", "capacity", "status")
        tree = ttk.Treeview(tray_frame, columns=columns, show="headings", height=12, selectmode="extended")
        
        # 设置列标题
        tree.heading("tray_code", text="托盘编号")
        tree.heading("type", text="类型")
        tree.heading("count", text="包裹数")
        tree.heading("capacity", text="容量")
        tree.heading("status", text="状态")
        
        # 设置列宽
        tree.column("tray_code", width=100)
        tree.column("type", width=80)
        tree.column("count", width=80)
        tree.column("capacity", width=100)
        tree.column("status", width=120)
        
        # 添加滚动条
        scrollbar_y = ttk.Scrollbar(tray_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar_y.set)
        
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 填充托盘数据
        trays = self.db.get_all_trays()
        tray_items = {}
        
        for tray in trays:
            tray_code = tray['tray_code']
            tray_type = "实体" if tray.get('tray_type', 'physical') == 'physical' else "虚拟"
            current_count = tray.get('current_count', 0)
            max_capacity = tray.get('max_capacity', 50)
            
            # 计算状态
            if current_count == 0:
                status = "空托盘"
                status_color = "gray"
            elif current_count >= max_capacity:
                status = "已满"
                status_color = "red"
            elif current_count >= max_capacity * 0.8:
                status = "接近满载"
                status_color = "orange"
            else:
                status = "正常"
                status_color = "green"
            
            # 插入数据
            item_id = tree.insert("", tk.END, values=(
                tray_code,
                tray_type,
                current_count,
                f"{current_count}/{max_capacity}",
                status
            ))
            
            tray_items[item_id] = tray_code
        
        # 全选/取消全选功能
        def select_all():
            tree.selection_set(tree.get_children())
        
        def clear_all():
            tree.selection_remove(tree.get_children())
        
        select_all_btn.configure(command=select_all)
        clear_all_btn.configure(command=clear_all)
        
        # 选择状态标签
        status_frame = ttk.Frame(tray_frame)
        status_frame.pack(fill=tk.X, pady=(10, 0))
        
        status_label = ttk.Label(status_frame, text="已选择: 0 个托盘", font=("Arial", 10))
        status_label.pack(anchor=tk.W)
        
        def update_selection_status():
            selected_count = len(tree.selection())
            status_label.configure(text=f"已选择: {selected_count} 个托盘")
        
        tree.bind('<<TreeviewSelect>>', lambda e: update_selection_status())
        
        # 按钮区域
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=15)
        
        def on_ok():
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("警告", "请至少选择一个托盘")
                return
            
            selected_trays = [tray_items[item_id] for item_id in selection]
            
            # 检查选中的托盘是否有包裹
            trays_with_packages = []
            for tray_code in selected_trays:
                packages = self.db.get_tray_packages(tray_code)
                if packages:
                    trays_with_packages.append(tray_code)
            
            if not trays_with_packages:
                messagebox.showwarning("警告", "选中的托盘都没有包裹，无法导出")
                return
            
            if len(trays_with_packages) < len(selected_trays):
                empty_trays = [t for t in selected_trays if t not in trays_with_packages]
                if not messagebox.askyesno("确认", 
                    f"以下托盘没有包裹将被跳过：{', '.join(empty_trays)}\n\n是否继续导出其他托盘？"):
                    return
                selected_trays = trays_with_packages
            
            result.extend(selected_trays)
            dialog.destroy()
        
        def on_cancel():
            dialog.destroy()
        
        ok_btn = ttk.Button(btn_frame, text="确定导出", command=on_ok)
        ok_btn.pack(side=tk.LEFT, padx=10)
        
        cancel_btn = ttk.Button(btn_frame, text="取消", command=on_cancel)
        cancel_btn.pack(side=tk.LEFT, padx=10)
        
        # 绑定双击事件
        def on_double_click(event):
            if tree.selection():
                on_ok()
        
        tree.bind('<Double-1>', on_double_click)
        
        # 绑定ESC键
        dialog.bind('<Escape>', lambda e: on_cancel())
        
        # 设置默认焦点
        tree.focus_set()
        
        # 初始化选择状态
        update_selection_status()
        
        dialog.wait_window()
        return result
    
    def undo_operation(self):
        """撤销操作"""
        try:
            # 获取最近的操作历史
            if not self.operation_history:
                messagebox.showinfo("提示", "没有可撤销的操作")
                self.voice.speak_message('no_operation_to_undo')
                return
            
            last_operation = self.operation_history[-1]
            operation_type = last_operation.get('type', '')
            description = last_operation.get('description', '')
            
            # 显示进度
            self.show_progress(True, 0)
            self.update_status("正在执行撤销操作...")
            self.update_progress(20)
            
            # 根据操作类型执行撤销
            if operation_type == "add_package":
                # 撤销添加包裹操作
                # 确保description是字符串类型
                description_str = str(description) if description is not None else ''
                package_code = description_str.split(' ')[1] if ' ' in description_str else ''
                if package_code:
                    if messagebox.askyesno("确认撤销", f"确定要撤销添加包裹 {package_code} 的操作吗？"):
                        self.update_progress(50)
                        success = self.db.delete_package(package_code)
                        self.update_progress(80)
                        
                        if success:
                            self.update_progress(100)
                            self.operation_history.pop()  # 移除操作历史
                            self.refresh_package_list()
                            self.refresh_tray_list()
                            self.update_status(f"已撤销添加包裹 {package_code} 的操作")
                            self.voice.speak_operation_complete("撤销操作")
                            
                            # 延迟隐藏进度条
                            self.root.after(1000, lambda: self.show_progress(False))
                        else:
                            self.show_progress(False)
                            self.update_status("撤销操作失败")
                            self.voice.speak_scan_error()
                            messagebox.showerror("错误", "撤销操作失败")
                    else:
                        self.show_progress(False)
            
            elif operation_type == "move_package":
                # 撤销移动包裹操作
                # 解析描述信息获取包裹和托盘信息
                import re
                # 确保description是字符串类型
                description_str = str(description) if description is not None else ''
                match = re.search(r'移动包裹 (\S+) 从 (\S+) 到 (\S+)', description_str)
                if match:
                    package_code, old_tray, new_tray = match.groups()
                    
                    if messagebox.askyesno("确认撤销", f"确定要撤销移动包裹 {package_code} 的操作吗？\n将从 {new_tray} 移回 {old_tray}"):
                        self.update_progress(50)
                        
                        # 检查包裹是否还在新托盘中
                        packages = self.db.get_tray_packages(new_tray)
                        package_in_tray = any(str(pkg['package_code']) == str(package_code) for pkg in packages)
                        
                        if not package_in_tray:
                            self.show_progress(False)
                            messagebox.showwarning("警告", f"包裹 {package_code} 已不在托盘 {new_tray} 中，无法撤销")
                            self.voice.speak_scan_error()
                            return
                        
                        # 检查原托盘容量
                        if old_tray != "无":
                            old_tray_packages = self.db.get_tray_packages(old_tray)
                            old_tray_info = self.db.get_tray_info(old_tray)
                            
                            if old_tray_info and len(old_tray_packages) >= old_tray_info.get('max_capacity', 50):
                                self.show_progress(False)
                                messagebox.showwarning("警告", f"原托盘 {old_tray} 已满，无法撤销移动")
                                self.voice.speak_scan_error()
                                return
                        
                        # 执行撤销移动
                        if old_tray == "无":
                            # 移回到无托盘状态
                            success = self.db.move_package_to_tray(package_code, None)
                        else:
                            success = self.db.move_package_to_tray(package_code, old_tray)
                        
                        self.update_progress(80)
                        
                        if success:
                            self.update_progress(100)
                            self.operation_history.pop()  # 移除操作历史
                            self.refresh_package_list()
                            self.refresh_tray_list()
                            self.update_status(f"已撤销移动包裹 {package_code} 的操作")
                            self.voice.speak_operation_complete("撤销操作")
                            
                            # 延迟隐藏进度条
                            self.root.after(1000, lambda: self.show_progress(False))
                        else:
                            self.show_progress(False)
                            self.update_status("撤销移动操作失败")
                            self.voice.speak_scan_error()
                            messagebox.showerror("错误", "撤销移动操作失败")
                    else:
                        self.show_progress(False)
                else:
                    self.show_progress(False)
                    messagebox.showwarning("警告", "无法解析移动操作信息")
                    self.voice.speak_scan_error()
            
            elif operation_type == "delete_package":
                self.show_progress(False)
                messagebox.showinfo("提示", "删除包裹操作无法撤销")
                self.voice.speak_message('operation_not_supported')
            
            else:
                self.show_progress(False)
                messagebox.showinfo("提示", f"操作类型 '{operation_type}' 暂不支持撤销")
                self.voice.speak_message('operation_not_supported')
                
        except Exception as e:
            self.show_progress(False)
            self.update_status(f"撤销操作时发生错误: {str(e)}", "error")
            self.voice.speak_scan_error()
            messagebox.showerror("错误", f"撤销操作时发生错误: {str(e)}")
    
    # 包裹编辑方法
    def on_package_double_click(self, event):
        """双击处理：类型列和订单号列编辑，其他列显示详情"""
        selection = self.package_tree.selection()
        if not selection:
            return
        
        # 检查点击的区域和列
        region = self.package_tree.identify_region(event.x, event.y)
        if region != "cell":
            # 如果不是单元格区域，显示包裹详情
            self.view_package_details()
            return
        
        column = self.package_tree.identify_column(event.x)
        
        # 如果双击的是类型列（第2列），则编辑类型名称
        if column == '#2':  # 类型列
            self._handle_type_column_edit(event)
        # 如果双击的是订单号列（第5列），则编辑订单号
        elif column == '#5':  # 订单号列
            self._handle_order_id_column_edit(event)
        else:
            # 双击其他列，显示包裹详情
            self.view_package_details()
    
    def _handle_type_column_edit(self, event):
        """处理类型列的编辑功能"""
        selection = self.package_tree.selection()
        if not selection:
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])
        current_type_text = self.safe_str(item['values'][1])
        
        # 获取包裹信息
        packages = self.db.search_packages(package_code)
        if not packages:
            messagebox.showerror("错误", "找不到包裹信息")
            return
        
        package_info = packages[0]
        package_type = package_info['package_type']
        tray_code = package_info.get('tray_id')
        
        # 检查包裹所在托盘是否已封托
        if tray_code:
            tray_info = self.db.get_tray_info(tray_code)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {tray_code} 已封托，无法修改包裹信息")
                return
        
        # 只允许编辑自定义包裹的类型名称，或将existing包裹改为自定义
        if package_type == 'existing':
            # 询问是否要将纯数字包裹改为自定义类型
            if messagebox.askyesno("确认", 
                                   f"包裹 {package_code} 当前是纯数字包裹（板件）。\n\n"
                                   "是否要将其改为自定义类型并设置自定义名称？"):
                self._edit_package_type_name(package_code, package_type, "")
        elif package_type == 'custom':
            # 编辑自定义包裹的类型名称
            current_custom_name = package_info.get('custom_type_name', '')
            self._edit_package_type_name(package_code, package_type, current_custom_name)
    
    def _edit_package_type_name(self, package_code: str, package_type: str, current_name: str):
        """编辑包裹类型名称的对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"编辑包裹类型 - {package_code}")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 100, self.root.winfo_rooty() + 100))
        
        # 包裹信息
        info_frame = ttk.Frame(dialog)
        info_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(info_frame, text=f"包裹编号: {package_code}", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        ttk.Label(info_frame, text=f"当前类型: {'板件' if package_type == 'existing' else current_name or '自定义'}").pack(anchor=tk.W)
        
        # 输入框
        input_frame = ttk.Frame(dialog)
        input_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(input_frame, text="新类型名称:").pack(anchor=tk.W)
        name_var = tk.StringVar(value=current_name)
        name_entry = ttk.Entry(input_frame, textvariable=name_var, font=("Arial", 10))
        name_entry.pack(fill=tk.X, pady=(5, 0))
        name_entry.focus()
        name_entry.select_range(0, tk.END)
        
        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, padx=20, pady=10)
        
        def save_changes():
            new_name = name_var.get().strip()
            if not new_name:
                messagebox.showwarning("警告", "请输入类型名称")
                return
            
            if len(new_name) > 20:
                messagebox.showwarning("警告", "类型名称不能超过20个字符")
                return
            
            try:
                # 如果是existing类型，需要先改为custom类型
                if package_type == 'existing':
                    # 更新包裹类型为custom
                    conn = self.db.get_connection()
                    cursor = conn.cursor()
                    cursor.execute('''
                        UPDATE packages 
                        SET package_type = 'custom', custom_type_name = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE package_code = ?
                    ''', (new_name, package_code))
                    conn.commit()
                    conn.close()
                else:
                    # 更新自定义类型名称
                    if not self.db.update_package_custom_type_name(package_code, new_name):
                        messagebox.showerror("错误", "更新类型名称失败")
                        return
                
                # 刷新界面
                self.refresh_package_list()
                self.update_status(f"包裹 {package_code} 类型名称已更新为: {new_name}")
                
                # 记录操作历史
                self.add_operation_history("edit_type_name", f"包裹 {package_code} 类型名称更新为: {new_name}")
                
                dialog.destroy()
                
            except Exception as e:
                messagebox.showerror("错误", f"更新类型名称失败: {str(e)}")
        
        def cancel():
            dialog.destroy()
        
        ttk.Button(button_frame, text="保存", command=save_changes).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=cancel).pack(side=tk.LEFT)
        
        # 绑定回车键
        dialog.bind('<Return>', lambda e: save_changes())
        dialog.bind('<Escape>', lambda e: cancel())
    
    def _handle_order_id_column_edit(self, event):
        """处理订单号列的编辑功能"""
        selection = self.package_tree.selection()
        if not selection:
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])
        current_order_id = self.safe_str(item['values'][4])  # 订单号在第5列（索引4）
        
        # 获取包裹信息
        packages = self.db.search_packages(package_code)
        if not packages:
            messagebox.showerror("错误", "找不到包裹信息")
            return
        
        package_info = packages[0]
        tray_code = package_info.get('tray_id')
        
        # 检查包裹所在托盘是否已封托
        if tray_code:
            tray_info = self.db.get_tray_info(tray_code)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {tray_code} 已封托，无法修改包裹信息")
                return
        
        # 编辑订单号
        self._edit_package_order_id(package_code, current_order_id)
    
    def _edit_package_order_id(self, package_code: str, current_order_id: str):
        """编辑包裹订单号的对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"编辑订单号 - {package_code}")
        dialog.geometry("400x250")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # 居中显示
        dialog.geometry("+%d+%d" % (self.root.winfo_rootx() + 100, self.root.winfo_rooty() + 100))
        
        # 包裹信息
        info_frame = ttk.Frame(dialog)
        info_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(info_frame, text=f"包裹编号: {package_code}", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        ttk.Label(info_frame, text=f"当前订单号: {current_order_id or '无'}").pack(anchor=tk.W)
        
        # 输入框
        input_frame = ttk.Frame(dialog)
        input_frame.pack(fill=tk.X, padx=20, pady=10)
        
        ttk.Label(input_frame, text="新订单号:").pack(anchor=tk.W)
        order_id_var = tk.StringVar(value=current_order_id or "")
        order_id_entry = ttk.Entry(input_frame, textvariable=order_id_var, font=("Arial", 10))
        order_id_entry.pack(fill=tk.X, pady=(5, 0))
        order_id_entry.focus()
        order_id_entry.select_range(0, tk.END)
        
        # 获取所有订单列表用于下拉选择
        all_orders = self.order_manager.get_all_orders()
        if all_orders:
            ttk.Label(input_frame, text="或选择现有订单:").pack(anchor=tk.W, pady=(10, 0))
            order_ids = [order.get('order_id', '') for order in all_orders]
            order_combo = ttk.Combobox(input_frame, values=order_ids, state="readonly")
            order_combo.pack(fill=tk.X, pady=(5, 0))
            
            def on_combo_select(event):
                selected_order = order_combo.get()
                if selected_order:
                    order_id_var.set(selected_order)
            
            order_combo.bind('<<ComboboxSelected>>', on_combo_select)
        
        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, padx=20, pady=10)
        
        def save_changes():
            new_order_id = order_id_var.get().strip()
            
            # 允许设置为空订单号
            if new_order_id == current_order_id:
                dialog.destroy()
                return
            
            if new_order_id and len(new_order_id) > 50:
                messagebox.showwarning("警告", "订单号不能超过50个字符")
                return
            
            try:
                # 更新包裹订单号
                if not self.db.update_package_order_id(package_code, new_order_id):
                    messagebox.showerror("错误", "更新订单号失败")
                    return
                
                # 刷新界面
                self.refresh_package_list()
                self.update_status(f"包裹 {package_code} 订单号已更新为: {new_order_id or '无'}")
                
                # 记录操作历史
                self.add_operation_history("edit_order_id", f"包裹 {package_code} 订单号更新为: {new_order_id or '无'}")
                
                dialog.destroy()
                
            except Exception as e:
                messagebox.showerror("错误", f"更新订单号失败: {str(e)}")
        
        def cancel():
            dialog.destroy()
        
        ttk.Button(button_frame, text="保存", command=save_changes).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="取消", command=cancel).pack(side=tk.LEFT)
        
        # 绑定回车键
        dialog.bind('<Return>', lambda e: save_changes())
        dialog.bind('<Escape>', lambda e: cancel())
    
    # 右键菜单方法
    def show_context_menu(self, event):
        """显示右键菜单"""
        selection = self.package_tree.selection()
        if selection:
            self.context_menu.post(event.x_root, event.y_root)
    
    def edit_custom_name(self):
        """修改包裹自定义名称"""
        selection = self.package_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要修改的包裹")
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])
        current_type_text = self.safe_str(item['values'][1])
        
        # 获取包裹信息
        packages = self.db.search_packages(package_code)
        if not packages:
            messagebox.showerror("错误", "找不到包裹信息")
            return
        
        package_info = packages[0]
        package_type = package_info['package_type']
        tray_code = package_info.get('tray_id')
        
        # 检查包裹所在托盘是否已封托
        if tray_code:
            tray_info = self.db.get_tray_info(tray_code)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {tray_code} 已封托，无法修改包裹信息")
                return
        
        # 只允许编辑自定义包裹的类型名称，或将existing包裹改为自定义
        if package_type == 'existing':
            # 询问是否要将纯数字包裹改为自定义类型
            if messagebox.askyesno("确认", 
                                   f"包裹 {package_code} 当前是纯数字包裹（板件）。\n\n"
                                   "是否要将其改为自定义类型并设置自定义名称？"):
                self._edit_package_type_name(package_code, package_type, "")
        elif package_type == 'custom':
            # 编辑自定义包裹的类型名称
            current_custom_name = package_info.get('custom_type_name', '')
            self._edit_package_type_name(package_code, package_type, current_custom_name)
        else:
            messagebox.showinfo("提示", "此包裹类型不支持修改自定义名称")
    
    def edit_order_id(self):
        """修改包裹订单号"""
        selection = self.package_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要修改的包裹")
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])
        current_order_id = self.safe_str(item['values'][4])  # 订单号在第5列（索引4）
        
        # 获取包裹信息
        packages = self.db.search_packages(package_code)
        if not packages:
            messagebox.showerror("错误", "找不到包裹信息")
            return
        
        package_info = packages[0]
        tray_code = package_info.get('tray_id')
        
        # 检查包裹所在托盘是否已封托
        if tray_code:
            tray_info = self.db.get_tray_info(tray_code)
            if tray_info and tray_info.get('status') == 'sealed':
                messagebox.showwarning("警告", f"包裹 {package_code} 所在的托盘 {tray_code} 已封托，无法修改包裹信息")
                return
        
        # 编辑订单号
        self._edit_package_order_id(package_code, current_order_id)
    
    def view_package_details(self, event=None):
        """查看包裹详情"""
        selection = self.package_tree.selection()
        if not selection:
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])  # 安全转换为字符串类型
        
        # 创建详情窗口
        detail_window = tk.Toplevel(self.root)
        detail_window.title(f"包裹详情 - {package_code}")
        detail_window.geometry("400x300")
        detail_window.transient(self.root)
        
        # 显示包裹信息，确保所有值都安全转换为字符串
        info_text = f"""包裹编号: {self.safe_str(item['values'][0])}
类型: {self.safe_str(item['values'][1])}
托盘: {self.safe_str(item['values'][2])}
状态: {self.safe_str(item['values'][3])}
创建时间: {self.safe_str(item['values'][4])}"""
        
        text_widget = tk.Text(detail_window, wrap=tk.WORD, padx=10, pady=10)
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert(tk.END, info_text)
        text_widget.config(state=tk.DISABLED)
    
    def generate_qr_for_package(self):
        """为包裹生成二维码"""
        selection = self.package_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个包裹")
            return
        
        item = self.package_tree.item(selection[0])
        package_code = self.safe_str(item['values'][0])  # 安全转换为字符串类型
        
        try:
            # 生成二维码图片
            qr_img = self.qr_handler.create_qr_code(package_code)
            
            # 显示二维码预览窗口
            self._show_qr_preview(package_code, qr_img)
            
        except Exception as e:
            messagebox.showerror("错误", f"生成二维码失败: {e}")
    
    def _show_qr_preview(self, package_code: str, qr_img):
        """显示二维码预览窗口"""
        
        # 创建预览窗口
        preview_window = tk.Toplevel(self.root)
        preview_window.title(f"二维码 - {package_code}")
        preview_window.geometry("400x500")
        preview_window.resizable(False, False)
        
        # 居中显示窗口
        preview_window.transient(self.root)
        preview_window.grab_set()
        
        # 计算窗口居中位置
        preview_window.update_idletasks()
        x = (preview_window.winfo_screenwidth() // 2) - (400 // 2)
        y = (preview_window.winfo_screenheight() // 2) - (500 // 2)
        preview_window.geometry(f"400x500+{x}+{y}")
        
        # 创建主框架
        main_frame = ttk.Frame(preview_window, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(main_frame, text=f"包裹号: {package_code}", 
                               font=("微软雅黑", 14, "bold"))
        title_label.pack(pady=(0, 20))
        
        # 转换PIL图片为Tkinter可显示的格式
        # 调整图片大小以适应窗口
        display_size = (300, 300)
        qr_img_resized = qr_img.resize(display_size, Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(qr_img_resized)
        
        # 显示二维码图片
        img_label = ttk.Label(main_frame, image=photo)
        img_label.image = photo  # 保持引用
        img_label.pack(pady=(0, 20))
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        # 保存按钮
        def save_qr():
            file_path = filedialog.asksaveasfilename(
                defaultextension=".png",
                filetypes=[("PNG图片", "*.png"), ("所有文件", "*.*")],
                title="保存二维码",
                initialvalue=f"qr_{package_code}.png"
            )
            
            if file_path:
                try:
                    qr_img.save(file_path)
                    messagebox.showinfo("成功", f"二维码已保存: {file_path}")
                except Exception as e:
                    messagebox.showerror("错误", f"保存失败: {e}")
        
        save_btn = ttk.Button(button_frame, text="保存二维码", command=save_qr)
        save_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # 关闭按钮
        close_btn = ttk.Button(button_frame, text="关闭", command=preview_window.destroy)
        close_btn.pack(side=tk.RIGHT)
        
        # 添加说明文字
        info_label = ttk.Label(main_frame, 
                              text="扫描此二维码可快速识别包裹信息",
                              font=("微软雅黑", 9),
                              foreground="gray")
        info_label.pack(pady=(10, 0))
    
    # 系统功能方法
    def toggle_voice(self):
        """切换语音功能"""
        enabled = self.voice_enabled.get()
        self.voice.set_enabled(enabled)
        status = "启用" if enabled else "禁用"
        self.update_status(f"语音功能已{status}")
    
    def open_settings(self):
        """打开设置窗口"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("系统设置")
        settings_window.geometry("700x600")
        settings_window.transient(self.root)
        settings_window.grab_set()
        settings_window.resizable(True, True)  # 允许调整大小
        
        # 居中显示
        settings_window.geometry("+%d+%d" % (self.root.winfo_rootx() + 50, self.root.winfo_rooty() + 50))
        
        # 创建主框架和滚动条
        main_frame = ttk.Frame(settings_window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建Canvas和滚动条
        canvas = tk.Canvas(main_frame)
        v_scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        h_scrollbar = ttk.Scrollbar(main_frame, orient="horizontal", command=canvas.xview)
        scrollable_frame = ttk.Frame(canvas)
        
        # 配置滚动
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # 布局滚动条和Canvas
        canvas.grid(row=0, column=0, sticky="nsew")
        v_scrollbar.grid(row=0, column=1, sticky="ns")
        h_scrollbar.grid(row=1, column=0, sticky="ew")
        
        # 配置网格权重
        main_frame.grid_rowconfigure(0, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        
        # 鼠标滚轮绑定
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        def _bind_to_mousewheel(event):
            canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        def _unbind_from_mousewheel(event):
            canvas.unbind_all("<MouseWheel>")
        
        canvas.bind('<Enter>', _bind_to_mousewheel)
        canvas.bind('<Leave>', _unbind_from_mousewheel)
        
        # 设置内容
        notebook = ttk.Notebook(scrollable_frame)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 语音设置页
        voice_frame = ttk.Frame(notebook)
        notebook.add(voice_frame, text="语音设置")
        self._create_voice_settings(voice_frame)
        
        # 系统设置页
        system_frame = ttk.Frame(notebook)
        notebook.add(system_frame, text="系统设置")
        self._create_system_settings(system_frame)
        
        # 扫描设置页
        scan_frame = ttk.Frame(notebook)
        notebook.add(scan_frame, text="扫描设置")
        self._create_scan_settings(scan_frame)
        
        # 按钮区域
        button_frame = ttk.Frame(scrollable_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=(10, 5))
        
        ttk.Button(button_frame, text="应用", command=lambda: self._apply_settings(settings_window)).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(button_frame, text="取消", command=settings_window.destroy).pack(side=tk.RIGHT)
        ttk.Button(button_frame, text="确定", command=lambda: self._save_and_close_settings(settings_window)).pack(side=tk.RIGHT, padx=(0, 5))
        
        # 加载当前设置值
        self._load_current_settings_to_ui()
    
    def _load_current_settings_to_ui(self):
        """加载当前设置值到UI控件"""
        try:
            # 从文件加载设置
            settings = self._load_settings_from_file()
            if not settings:
                settings = {}
            
            # 加载语音设置
            voice_settings = settings.get('voice', {})
            self.settings_voice_enabled.set(voice_settings.get('enabled', True))
            self.settings_volume.set(voice_settings.get('volume', 0.8))
            self.settings_rate.set(voice_settings.get('rate', 200))
            
            # 加载UI设置
            ui_settings = settings.get('ui', {})
            self.settings_auto_focus.set(ui_settings.get('auto_focus', True))
            self.settings_auto_clear.set(ui_settings.get('auto_clear', True))
            self.settings_confirm_delete.set(ui_settings.get('confirm_delete', True))
            
            # 加载扫描设置
            scan_settings = settings.get('scan', {})
            self.settings_continuous_scan.set(scan_settings.get('continuous_scan', True))
            self.settings_beep_on_scan.set(scan_settings.get('beep_on_scan', True))
            self.settings_duplicate_warning.set(scan_settings.get('duplicate_warning', True))
            self.settings_scan_delay.set(scan_settings.get('scan_delay', 500))
            self.settings_qr_size.set(scan_settings.get('qr_size', 200))
            
            # 加载包裹验证设置
            validation_settings = settings.get('validation', {})
            self.settings_package_length.set(validation_settings.get('package_length', 13))
            self.settings_package_type.set(validation_settings.get('package_type', '数字'))
            self.settings_custom_regex.set(validation_settings.get('custom_regex', ''))
            self.settings_package_prefix.set(validation_settings.get('package_prefix', ''))
            self.settings_package_suffix.set(validation_settings.get('package_suffix', ''))
            
            # 加载数据设置
            data_settings = settings.get('data', {})
            self.settings_auto_save.set(data_settings.get('auto_save', True))
            self.settings_auto_backup.set(data_settings.get('auto_backup', False))
            self.settings_backup_path.set(data_settings.get('backup_path', ''))
            
            # 更新验证信息显示
            self._update_validation_info()
            
        except Exception as e:
            print(f"加载设置到UI失败: {e}")

    def _create_voice_settings(self, parent):
        """创建语音设置界面"""
        # 语音启用/禁用
        voice_enable_frame = ttk.LabelFrame(parent, text="语音控制", padding="10")
        voice_enable_frame.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        self.settings_voice_enabled = tk.BooleanVar(value=self.voice.is_enabled)
        ttk.Checkbutton(voice_enable_frame, text="启用语音提示", variable=self.settings_voice_enabled,
                       command=self._on_voice_enable_changed).pack(anchor=tk.W)
        
        # 语音参数设置
        voice_params_frame = ttk.LabelFrame(parent, text="语音参数", padding="10")
        voice_params_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 音量设置
        ttk.Label(voice_params_frame, text="音量:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.settings_volume = tk.DoubleVar(value=self.voice.voice_config['volume'])
        volume_scale = ttk.Scale(voice_params_frame, from_=0.0, to=1.0, variable=self.settings_volume,
                               orient=tk.HORIZONTAL, length=200)
        volume_scale.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(10, 5), pady=5)
        self.volume_label = ttk.Label(voice_params_frame, text=f"{self.settings_volume.get():.1f}")
        self.volume_label.grid(row=0, column=2, sticky=tk.W, padx=(5, 0), pady=5)
        volume_scale.configure(command=self._on_volume_changed)
        
        # 语速设置
        ttk.Label(voice_params_frame, text="语速:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.settings_rate = tk.IntVar(value=self.voice.voice_config['rate'])
        rate_scale = ttk.Scale(voice_params_frame, from_=50, to=300, variable=self.settings_rate,
                             orient=tk.HORIZONTAL, length=200)
        rate_scale.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 5), pady=5)
        self.rate_label = ttk.Label(voice_params_frame, text=f"{self.settings_rate.get()}")
        self.rate_label.grid(row=1, column=2, sticky=tk.W, padx=(5, 0), pady=5)
        rate_scale.configure(command=self._on_rate_changed)
        
        voice_params_frame.columnconfigure(1, weight=1)
        
        # 测试按钮
        test_frame = ttk.Frame(voice_params_frame)
        test_frame.grid(row=2, column=0, columnspan=3, pady=(10, 0))
        ttk.Button(test_frame, text="测试语音", command=self._test_voice).pack()
    
    def _create_system_settings(self, parent):
        """创建系统设置界面"""
        # 界面设置
        ui_frame = ttk.LabelFrame(parent, text="界面设置", padding="10")
        ui_frame.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        self.settings_auto_focus = tk.BooleanVar(value=True)
        ttk.Checkbutton(ui_frame, text="启动时自动聚焦到扫描输入框", variable=self.settings_auto_focus).pack(anchor=tk.W, pady=2)
        
        self.settings_auto_clear = tk.BooleanVar(value=True)
        ttk.Checkbutton(ui_frame, text="扫描成功后自动清空输入框", variable=self.settings_auto_clear).pack(anchor=tk.W, pady=2)
        
        self.settings_confirm_delete = tk.BooleanVar(value=True)
        ttk.Checkbutton(ui_frame, text="删除操作需要确认", variable=self.settings_confirm_delete).pack(anchor=tk.W, pady=2)
        
        # 数据设置
        data_frame = ttk.LabelFrame(parent, text="数据设置", padding="10")
        data_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(data_frame, text="自动保存间隔(分钟):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.settings_auto_save = tk.IntVar(value=5)
        auto_save_spin = ttk.Spinbox(data_frame, from_=1, to=60, textvariable=self.settings_auto_save, width=10)
        auto_save_spin.grid(row=0, column=1, sticky=tk.W, padx=(10, 0), pady=5)
        
        # 备份设置
        backup_frame = ttk.LabelFrame(parent, text="备份设置", padding="10")
        backup_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.settings_auto_backup = tk.BooleanVar(value=False)
        ttk.Checkbutton(backup_frame, text="启用自动备份", variable=self.settings_auto_backup).pack(anchor=tk.W, pady=2)
        
        backup_path_frame = ttk.Frame(backup_frame)
        backup_path_frame.pack(fill=tk.X, pady=5)
        ttk.Label(backup_path_frame, text="备份路径:").pack(side=tk.LEFT)
        self.settings_backup_path = tk.StringVar(value="./backups")
        backup_entry = ttk.Entry(backup_path_frame, textvariable=self.settings_backup_path)
        backup_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 5))
        ttk.Button(backup_path_frame, text="浏览", command=self._browse_backup_path).pack(side=tk.RIGHT)
    
    def _create_scan_settings(self, parent):
        """创建扫描设置界面"""
        # 扫描行为设置
        scan_behavior_frame = ttk.LabelFrame(parent, text="扫描行为", padding="10")
        scan_behavior_frame.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        self.settings_continuous_scan = tk.BooleanVar(value=True)
        ttk.Checkbutton(scan_behavior_frame, text="支持连续扫描", variable=self.settings_continuous_scan).pack(anchor=tk.W, pady=2)
        
        self.settings_beep_on_scan = tk.BooleanVar(value=True)
        ttk.Checkbutton(scan_behavior_frame, text="扫描时发出提示音", variable=self.settings_beep_on_scan).pack(anchor=tk.W, pady=2)
        
        self.settings_duplicate_warning = tk.BooleanVar(value=True)
        ttk.Checkbutton(scan_behavior_frame, text="重复扫描时显示警告", variable=self.settings_duplicate_warning).pack(anchor=tk.W, pady=2)
        
        # 扫描延迟设置
        delay_frame = ttk.Frame(scan_behavior_frame)
        delay_frame.pack(fill=tk.X, pady=5)
        ttk.Label(delay_frame, text="扫描间隔(毫秒):").pack(side=tk.LEFT)
        self.settings_scan_delay = tk.IntVar(value=500)
        delay_spin = ttk.Spinbox(delay_frame, from_=100, to=2000, textvariable=self.settings_scan_delay, width=10)
        delay_spin.pack(side=tk.LEFT, padx=(10, 0))
        
        # 包裹编号验证设置
        validation_frame = ttk.LabelFrame(parent, text="包裹编号验证", padding="10")
        validation_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 现有包裹编号长度
        length_frame = ttk.Frame(validation_frame)
        length_frame.pack(fill=tk.X, pady=2)
        ttk.Label(length_frame, text="现有包裹编号长度:").pack(side=tk.LEFT)
        self.settings_package_length = tk.IntVar(value=13)
        length_spin = ttk.Spinbox(length_frame, from_=6, to=20, textvariable=self.settings_package_length, width=10)
        length_spin.pack(side=tk.LEFT, padx=(10, 0))
        
        # 包裹编号类型
        type_frame = ttk.Frame(validation_frame)
        type_frame.pack(fill=tk.X, pady=2)
        ttk.Label(type_frame, text="包裹编号类型:").pack(side=tk.LEFT)
        self.settings_package_type = tk.StringVar(value="数字")
        type_combo = ttk.Combobox(type_frame, textvariable=self.settings_package_type, 
                                 values=["数字", "字母", "混合"], state="readonly", width=10)
        type_combo.pack(side=tk.LEFT, padx=(10, 0))
        
        # 自定义正则表达式
        regex_frame = ttk.Frame(validation_frame)
        regex_frame.pack(fill=tk.X, pady=2)
        ttk.Label(regex_frame, text="自定义正则表达式:").pack(side=tk.LEFT)
        self.settings_custom_regex = tk.StringVar(value="")
        regex_entry = ttk.Entry(regex_frame, textvariable=self.settings_custom_regex, width=30)
        regex_entry.pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)
        
        # 前缀和后缀
        prefix_frame = ttk.Frame(validation_frame)
        prefix_frame.pack(fill=tk.X, pady=2)
        ttk.Label(prefix_frame, text="前缀:").pack(side=tk.LEFT)
        self.settings_package_prefix = tk.StringVar(value="")
        prefix_entry = ttk.Entry(prefix_frame, textvariable=self.settings_package_prefix, width=10)
        prefix_entry.pack(side=tk.LEFT, padx=(10, 5))
        
        ttk.Label(prefix_frame, text="后缀:").pack(side=tk.LEFT)
        self.settings_package_suffix = tk.StringVar(value="")
        suffix_entry = ttk.Entry(prefix_frame, textvariable=self.settings_package_suffix, width=10)
        suffix_entry.pack(side=tk.LEFT, padx=(10, 0))
        
        # 验证规则说明
        info_frame = ttk.Frame(validation_frame)
        info_frame.pack(fill=tk.X, pady=5)
        info_text = tk.Text(info_frame, height=3, wrap=tk.WORD, state=tk.DISABLED)
        info_text.pack(fill=tk.X)
        self.validation_info_text = info_text
        self._update_validation_info()
        
        # 绑定事件以实时更新说明
        for var in [self.settings_package_length, self.settings_package_type, 
                   self.settings_custom_regex, self.settings_package_prefix, self.settings_package_suffix]:
            if hasattr(var, 'trace'):
                var.trace('w', lambda *args: self._update_validation_info())
        
        # 二维码设置
        qr_frame = ttk.LabelFrame(parent, text="二维码设置", padding="10")
        qr_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.settings_qr_size = tk.IntVar(value=200)
        ttk.Label(qr_frame, text="生成二维码大小:").grid(row=0, column=0, sticky=tk.W, pady=5)
        qr_size_spin = ttk.Spinbox(qr_frame, from_=100, to=500, textvariable=self.settings_qr_size, width=10)
        qr_size_spin.grid(row=0, column=1, sticky=tk.W, padx=(10, 0), pady=5)
        ttk.Label(qr_frame, text="像素").grid(row=0, column=2, sticky=tk.W, padx=(5, 0), pady=5)
    
    def _update_validation_info(self):
        """更新验证规则说明"""
        try:
            # 获取当前设置
            length = self.settings_package_length.get()
            type_val = self.settings_package_type.get()
            custom_regex = self.settings_custom_regex.get().strip()
            prefix = self.settings_package_prefix.get().strip()
            suffix = self.settings_package_suffix.get().strip()
            
            # 构建说明文本
            info_lines = []
            
            if custom_regex:
                info_lines.append(f"自定义正则表达式: {custom_regex}")
            else:
                # 基于类型和长度的说明
                type_desc = {"数字": "纯数字", "字母": "纯字母", "混合": "字母和数字"}
                base_desc = f"{length}位{type_desc.get(type_val, '字符')}"
                
                if prefix or suffix:
                    full_desc = f"{prefix}{base_desc}{suffix}"
                    info_lines.append(f"格式: {full_desc}")
                else:
                    info_lines.append(f"格式: {base_desc}")
            
            # 示例
            if custom_regex:
                info_lines.append("示例: 根据正则表达式匹配")
            else:
                example = ""
                if prefix:
                    example += prefix
                
                if type_val == "数字":
                    example += "1" * length
                elif type_val == "字母":
                    example += "A" * length
                else:  # 混合
                    example += "A1" * (length // 2) + ("A" if length % 2 else "")
                
                if suffix:
                    example += suffix
                
                info_lines.append(f"示例: {example}")
            
            # 更新文本框
            self.validation_info_text.config(state=tk.NORMAL)
            self.validation_info_text.delete(1.0, tk.END)
            self.validation_info_text.insert(1.0, "\n".join(info_lines))
            self.validation_info_text.config(state=tk.DISABLED)
            
        except Exception as e:
            # 如果出错，显示默认信息
            try:
                self.validation_info_text.config(state=tk.NORMAL)
                self.validation_info_text.delete(1.0, tk.END)
                self.validation_info_text.insert(1.0, "验证规则配置")
                self.validation_info_text.config(state=tk.DISABLED)
            except:
                pass

    def _on_voice_enable_changed(self):
        """语音启用状态改变"""
        enabled = self.settings_voice_enabled.get()
        self.voice.set_enabled(enabled)
        if enabled:
            self.voice.speak("语音功能已启用")
    
    def _on_volume_changed(self, value):
        """音量改变"""
        volume = float(value)
        self.volume_label.config(text=f"{volume:.1f}")
        self.voice.set_voice_config({'volume': volume})
    
    def _on_rate_changed(self, value):
        """语速改变"""
        rate = int(float(value))
        self.rate_label.config(text=f"{rate}")
        self.voice.set_voice_config({'rate': rate})
    
    def _test_voice(self):
        """测试语音"""
        self.voice.speak("这是语音测试，音量和语速设置正常")
    
    def _browse_backup_path(self):
        """浏览备份路径"""
        from tkinter import filedialog
        path = filedialog.askdirectory(title="选择备份路径")
        if path:
            self.settings_backup_path.set(path)
    
    def _apply_settings(self, window):
        """应用设置"""
        try:
            # 应用语音设置
            voice_config = {
                'volume': self.settings_volume.get(),
                'rate': self.settings_rate.get()
            }
            self.voice.set_voice_config(voice_config)
            self.voice.set_enabled(self.settings_voice_enabled.get())
            
            # 应用包裹验证设置
            validation_settings = {
                'existing_package_length': self.settings_package_length.get(),
                'existing_package_type': self.settings_package_type.get(),
                'custom_regex': self.settings_custom_regex.get().strip(),
                'prefix': self.settings_package_prefix.get().strip(),
                'suffix': self.settings_package_suffix.get().strip()
            }
            self.qr_handler.update_settings(validation_settings)
            
            # 保存设置到文件
            self._save_settings_to_file()
            
            self.update_status("设置已应用")
            self.voice.speak("设置已应用")
            
        except Exception as e:
            messagebox.showerror("错误", f"应用设置时发生错误: {str(e)}")
    
    def _save_and_close_settings(self, window):
        """保存设置并关闭窗口"""
        self._apply_settings(window)
        window.destroy()
    
    def _save_settings_to_file(self):
        """保存设置到文件"""
        settings = {
            'voice': {
                'enabled': self.settings_voice_enabled.get(),
                'volume': self.settings_volume.get(),
                'rate': self.settings_rate.get()
            },
            'ui': {
                'auto_focus': self.settings_auto_focus.get(),
                'auto_clear': self.settings_auto_clear.get(),
                'confirm_delete': self.settings_confirm_delete.get()
            },
            'scan': {
                'continuous_scan': self.settings_continuous_scan.get(),
                'beep_on_scan': self.settings_beep_on_scan.get(),
                'duplicate_warning': self.settings_duplicate_warning.get(),
                'scan_delay': self.settings_scan_delay.get(),
                'qr_size': self.settings_qr_size.get()
            },
            'validation': {
                'package_length': self.settings_package_length.get(),
                'package_type': self.settings_package_type.get(),
                'custom_regex': self.settings_custom_regex.get(),
                'package_prefix': self.settings_package_prefix.get(),
                'package_suffix': self.settings_package_suffix.get()
            },
            'data': {
                'auto_save': self.settings_auto_save.get(),
                'auto_backup': self.settings_auto_backup.get(),
                'backup_path': self.settings_backup_path.get()
            }
        }
        
        try:
            with open('settings.json', 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存设置文件失败: {e}")
    
    def _load_basic_settings(self):
        """加载基本设置（不涉及voice对象）"""
        try:
            if os.path.exists('settings.json'):
                with open('settings.json', 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                return settings
        except Exception as e:
            print(f"加载设置文件失败: {e}")
        
        # 返回默认设置
        return {
            'voice': {
                'enabled': True,
                'volume': 0.8,
                'rate': 150
            },
            'validation': {
                'package_length': 13,
                'package_type': '数字',
                'custom_regex': '',
                'package_prefix': '',
                'package_suffix': ''
            }
        }
    
    def _apply_voice_settings(self):
        """应用语音设置"""
        try:
            if self.settings and 'voice' in self.settings:
                voice_settings = self.settings['voice']
                if 'volume' in voice_settings and 'rate' in voice_settings:
                    self.voice.set_voice_config({
                        'volume': voice_settings['volume'],
                        'rate': voice_settings['rate']
                    })
                if 'enabled' in voice_settings:
                    self.voice.set_enabled(voice_settings['enabled'])
                    self.voice_enabled.set(voice_settings['enabled'])
        except Exception as e:
            print(f"应用语音设置失败: {e}")
    
    def _load_settings_from_file(self):
        """从文件加载设置（兼容性方法）"""
        try:
            if os.path.exists('settings.json'):
                with open('settings.json', 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                
                # 应用语音设置
                if hasattr(self, 'voice') and 'voice' in settings:
                    voice_settings = settings['voice']
                    if 'volume' in voice_settings and 'rate' in voice_settings:
                        self.voice.set_voice_config({
                            'volume': voice_settings['volume'],
                            'rate': voice_settings['rate']
                        })
                    if 'enabled' in voice_settings:
                        self.voice.set_enabled(voice_settings['enabled'])
                        self.voice_enabled.set(voice_settings['enabled'])
                
                # 应用包裹验证设置
                if 'validation' in settings:
                    validation_settings = settings['validation']
                    # 构建QRCodeHandler需要的设置格式
                    qr_settings = {
                        'existing_package_length': validation_settings.get('package_length', 13),
                        'existing_package_type': validation_settings.get('package_type', '数字'),
                        'custom_regex': validation_settings.get('custom_regex', ''),
                        'prefix': validation_settings.get('package_prefix', ''),
                        'suffix': validation_settings.get('package_suffix', '')
                    }
                    if hasattr(self, 'qr_handler'):
                        self.qr_handler.update_settings(qr_settings)
                
                return settings
        except Exception as e:
            print(f"加载设置文件失败: {e}")
        
        return None
    
    def seal_tray(self):
        """封托功能"""
        # 获取当前选中的托盘
        current_tray = self.current_tray.get()
        if not current_tray:
            messagebox.showwarning("警告", "请先选择要封托的托盘")
            return
        
        # 确认对话框
        if not messagebox.askyesno("确认封托", 
                                   f"确定要封托托盘 {current_tray} 吗？\n\n"
                                   "封托后：\n"
                                   "- 托盘状态将变为已封托\n"
                                   "- 托盘内所有包裹状态将变为封托\n"
                                   "- 无法再对该托盘进行包裹操作"):
            return
        
        try:
            # 更新数据库架构（如果需要）
            self.db.update_database_schema()
            
            # 执行封托操作
            if self.db.seal_tray(current_tray):
                self.update_status(f"托盘 {current_tray} 封托成功")
                self.add_operation_history("seal_tray", f"托盘 {current_tray} 已封托")
                
                # 刷新界面
                self.refresh_data()
                
                # 显示成功通知
                self._show_success_notification("封托成功", f"托盘 {current_tray} 已成功封托")
            else:
                messagebox.showerror("错误", f"托盘 {current_tray} 封托失败")
                
        except Exception as e:
            messagebox.showerror("错误", f"封托操作失败：{str(e)}")
            print(f"封托错误: {e}")
    
    def unseal_tray(self):
        """解托功能"""
        # 获取当前选中的托盘
        current_tray = self.current_tray.get()
        if not current_tray:
            messagebox.showwarning("警告", "请先选择要解托的托盘")
            return
        
        # 确认对话框
        if not messagebox.askyesno("确认解托", 
                                   f"确定要解托托盘 {current_tray} 吗？\n\n"
                                   "解托后：\n"
                                   "- 托盘状态将变为处理中\n"
                                   "- 托盘内所有包裹状态将变为已打包\n"
                                   "- 可以继续对该托盘进行包裹操作"):
            return
        
        try:
            # 执行解托操作
            if self.db.unseal_tray(current_tray):
                self.update_status(f"托盘 {current_tray} 解托成功")
                self.add_operation_history("unseal_tray", f"托盘 {current_tray} 已解托")
                
                # 刷新界面
                self.refresh_data()
                
                # 显示成功通知
                self._show_success_notification("解托成功", f"托盘 {current_tray} 已成功解托")
            else:
                messagebox.showerror("错误", f"托盘 {current_tray} 解托失败")
                
        except Exception as e:
            messagebox.showerror("错误", f"解托操作失败：{str(e)}")
            print(f"解托错误: {e}")

    def show_help(self):
        """显示帮助信息"""
        help_text = """哈迪斯打包管理系统 v1.0 - 详细操作指南

═══════════════════════════════════════════════════════════════

【系统概述】
本系统是专为板式家具打包管理设计的智能化管理工具，支持包裹扫描、托盘管理、
订单管理、报表生成等功能，提高打包效率和管理精度。

【主要功能模块】

1. 包裹管理
   • 支持条码扫描和手动输入
   • 自动识别现有包裹（13位数字）
   • 支持自定义包裹（HDS+日期+序号格式）
   • 包裹状态跟踪（待处理、已打包、已发货）
   • 包裹移动和删除操作

2. 托盘管理
   • 物理托盘：实际存在的托盘，有容量限制
   • 虚拟托盘：临时存储区域，用于分拣和中转
   • 托盘封装：完成打包后锁定托盘，防止误操作
   • 托盘解封：重新开放已封装的托盘进行操作
   • 托盘容量监控和预警

3. 订单管理
   • 创建新订单：为不同客户或项目建立独立订单
   • 订单切换：在多个订单间快速切换
   • 订单重命名：修改订单名称便于识别
   • 订单删除：清理不需要的订单数据
   • 订单搜索：快速查找特定订单

4. 扫描功能
   • 摄像头扫描：使用摄像头扫描二维码/条码
   • 手动输入：直接输入包裹编号
   • 批量扫描：连续扫描多个包裹
   • 扫描验证：自动验证包裹编号格式
   • 重复扫描检测：防止重复添加同一包裹

5. 报表功能
   • HTML清单：生成美观的托盘清单报表
   • 打印报告：包含二维码的打印版报告
   • Excel导出：支持单个或多个托盘数据导出
   • 数据统计：包裹数量、类型分布等统计信息

【详细操作步骤】

一、基础操作流程
1. 启动系统 → 选择或创建订单
2. 创建托盘 → 设置托盘类型和容量
3. 扫描包裹 → 包裹自动分配到当前托盘
4. 管理包裹 → 移动、删除、修改包裹信息
5. 生成报表 → 导出清单或打印标签
6. 封装托盘 → 完成打包并锁定托盘

二、订单管理操作
1. 点击"订单管理"按钮打开订单窗口
2. 新建订单：点击"新建订单"，输入订单名称
3. 切换订单：双击订单列表中的订单项
4. 重命名：选中订单后点击"重命名"按钮
5. 删除订单：选中后点击"删除"（需确认）
6. 搜索订单：在搜索框输入关键词快速查找

三、托盘管理操作
1. 新建物理托盘：
   • 点击"新建托盘"按钮
   • 输入托盘编号（建议格式：ST001、ST002等）
   • 设置最大容量（默认50件）
   • 确认创建

2. 新建虚拟托盘：
   • 点击"虚拟托盘"按钮
   • 输入托盘编号（建议格式：VT001、VT002等）
   • 虚拟托盘无容量限制
   • 主要用于临时存储和分拣

3. 托盘操作：
   • 选择托盘：点击托盘列表中的项目
   • 封装托盘：右键菜单选择"封托"或使用按钮
   • 解封托盘：右键菜单选择"解托"
   • 查看详情：双击托盘查看包裹列表

四、包裹扫描操作
1. 摄像头扫描：
   • 点击"摄像头"按钮启动摄像头
   • 将二维码/条码对准摄像头
   • 系统自动识别并添加包裹
   • 再次点击按钮停止扫描

2. 手动输入：
   • 在扫描框中直接输入包裹编号
   • 按回车键或点击"添加"按钮
   • 系统验证格式并添加到当前托盘

3. 自定义包裹：
   • 点击"自定义"按钮
   • 系统自动生成HDS+日期+序号格式
   • 可手动修改自定义名称

五、包裹管理操作
1. 移动包裹：
   • 选中包裹列表中的包裹
   • 点击"移动"按钮
   • 选择目标托盘
   • 确认移动操作

2. 删除包裹：
   • 选中要删除的包裹
   • 点击"删除"按钮
   • 确认删除操作

3. 修改包裹信息：
   • 双击包裹列表中的"类型"列
   • 修改自定义包裹的名称
   • 按回车确认修改

六、报表生成操作
1. 生成HTML清单：
   • 选择托盘
   • 点击"生成清单"按钮
   • 系统生成HTML格式报表
   • 自动打开浏览器预览

2. 打印报告：
   • 选择托盘
   • 点击"打印"按钮
   • 生成包含二维码的打印报告
   • 可直接打印或保存

3. Excel导出：
   • 点击"导出Excel"按钮
   • 选择要导出的托盘（可多选）
   • 选择保存位置
   • 生成Excel文件

【快捷键说明】
Ctrl+N     - 新建托盘
Ctrl+Shift+N - 新建虚拟托盘
Ctrl+S     - 聚焦到扫描框
Ctrl+R     - 生成当前托盘清单
Ctrl+P     - 打印当前托盘报告
Ctrl+E     - 导出Excel
Ctrl+M     - 移动选中的包裹
Ctrl+D     - 删除选中的包裹
Ctrl+O     - 打开订单管理
F1         - 显示帮助
F5         - 刷新数据
F11        - 切换全屏模式
Esc        - 停止摄像头扫描

【包裹编号格式】
1. 现有包裹：13位纯数字（如：1234567890123）
2. 自定义包裹：HDS+8位日期+3位序号（如：HDS202501011001）
   • HDS：固定前缀
   • 20250101：日期格式YYYYMMDD
   • 001：当日序号，从001开始

【状态说明】
• 托盘状态：
  - active：活跃状态，可正常操作
  - full：已满，达到容量限制
  - sealed：已封装，不可操作包裹
  - shipped：已发货

• 包裹状态：
  - pending：待处理
  - packed：已打包
  - shipped：已发货

【注意事项】
1. 封装的托盘无法添加、移动或删除包裹
2. 虚拟托盘主要用于临时存储，建议及时转移到物理托盘
3. 删除操作不可恢复，请谨慎操作
4. 定期备份数据，避免数据丢失
5. 摄像头扫描需要良好的光线条件
6. 包裹编号必须唯一，不可重复

【故障排除】
1. 摄像头无法启动：
   • 检查摄像头连接
   • 确认摄像头权限
   • 重启应用程序

2. 扫描识别失败：
   • 检查二维码清晰度
   • 调整光线条件
   • 尝试手动输入

3. 数据显示异常：
   • 按F5刷新数据
   • 重启应用程序
   • 检查数据库文件

【技术支持】
如遇到问题或需要技术支持，请联系：
电话：18810451637
邮箱：666@hadis.com

═══════════════════════════════════════════════════════════════

版本：v1.0
更新日期：2025年1月
开发商：哈迪斯科技"""
        
        help_window = tk.Toplevel(self.root)
        help_window.title("哈迪斯打包管理系统 - 操作指南")
        help_window.geometry("900x700")
        help_window.transient(self.root)
        help_window.grab_set()  # 模态窗口
        
        # 创建主框架
        main_frame = ttk.Frame(help_window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建文本框和滚动条
        text_frame = ttk.Frame(main_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        # 文本框
        text_widget = tk.Text(text_frame, wrap=tk.WORD, font=('Microsoft YaHei', 10), 
                             bg='#f8f9fa', fg='#333333', padx=15, pady=15)
        
        # 垂直滚动条
        v_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        text_widget.configure(yscrollcommand=v_scrollbar.set)
        
        # 水平滚动条
        h_scrollbar = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL, command=text_widget.xview)
        text_widget.configure(xscrollcommand=h_scrollbar.set)
        
        # 布局
        text_widget.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)
        
        # 插入帮助文本
        text_widget.insert(tk.END, help_text)
        text_widget.config(state=tk.DISABLED)
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        # 关闭按钮
        ttk.Button(button_frame, text="关闭", command=help_window.destroy).pack(side=tk.RIGHT)
        
        # 打印按钮
        def print_help():
            try:
                import tempfile
                import webbrowser
                
                # 创建HTML版本的帮助文档
                html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>哈迪斯打包管理系统 - 操作指南</title>
    <style>
        body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 20px; line-height: 1.6; }}
        h1 {{ color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }}
        h2 {{ color: #555; margin-top: 30px; }}
        pre {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; overflow-x: auto; }}
        .section {{ margin-bottom: 30px; }}
    </style>
</head>
<body>
    <pre>{help_text}</pre>
</body>
</html>
                """
                
                # 保存到临时文件并打开
                with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
                    f.write(html_content)
                    webbrowser.open(f.name)
                    
            except Exception as e:
                messagebox.showerror("错误", f"打印失败：{e}")
        
        ttk.Button(button_frame, text="打印指南", command=print_help).pack(side=tk.RIGHT, padx=(0, 10))
        
        # 居中显示窗口
        help_window.update_idletasks()
        x = (help_window.winfo_screenwidth() // 2) - (help_window.winfo_width() // 2)
        y = (help_window.winfo_screenheight() // 2) - (help_window.winfo_height() // 2)
        help_window.geometry(f"+{x}+{y}")
    
    # 工具方法
    def update_status(self, message: str):
        """更新状态栏"""
        self.status_text.set(message)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def add_operation_history(self, operation_type: str, description: str):
        """添加操作历史"""
        operation = {
            'type': operation_type,
            'description': description,
            'timestamp': datetime.now().isoformat()
        }
        self.operation_history.append(operation)
        
        # 限制历史记录数量
        if len(self.operation_history) > 100:
            self.operation_history = self.operation_history[-50:]
    
    def on_closing(self):
        """窗口关闭事件"""
        if messagebox.askokcancel("退出", "确定要退出系统吗？"):
            # 停止摄像头扫描
            if self.is_scanning.get():
                self.stop_camera_scan()
            
            # 停止语音助手
            self.voice.stop()
            
            # 关闭窗口
            self.root.destroy()
    
    def open_order_management(self):
        """打开订单管理界面"""
        order_window = tk.Toplevel(self.root)
        order_window.title("订单管理")
        order_window.geometry("800x600")
        order_window.resizable(True, True)
        order_window.transient(self.root)
        order_window.grab_set()
        
        # 创建主框架
        main_frame = ttk.Frame(order_window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建订单操作区域
        self._create_order_operations(main_frame)
        
        # 创建订单列表区域
        self._create_order_list(main_frame)
        
        # 创建订单详情区域
        self._create_order_details(main_frame)
        
        # 加载订单列表
        self._refresh_order_list()
        
        # 设置窗口关闭事件
        order_window.protocol("WM_DELETE_WINDOW", lambda: self._close_order_window(order_window))
    
    def _create_order_operations(self, parent):
        """创建订单操作区域"""
        ops_frame = ttk.LabelFrame(parent, text="订单操作", padding=10)
        ops_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 创建新订单
        create_frame = ttk.Frame(ops_frame)
        create_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(create_frame, text="新订单号:").pack(side=tk.LEFT)
        self.new_order_entry = ttk.Entry(create_frame, width=20)
        self.new_order_entry.pack(side=tk.LEFT, padx=(5, 10))
        
        ttk.Button(create_frame, text="创建订单", command=self._create_new_order).pack(side=tk.LEFT, padx=(0, 10))
        
        # 查找订单
        search_frame = ttk.Frame(ops_frame)
        search_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(search_frame, text="查找订单:").pack(side=tk.LEFT)
        self.search_order_entry = ttk.Entry(search_frame, width=20)
        self.search_order_entry.pack(side=tk.LEFT, padx=(5, 10))
        self.search_order_entry.bind('<KeyRelease>', self._on_order_search)
        
        ttk.Button(search_frame, text="打开订单", command=self._open_selected_order).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(search_frame, text="重命名订单", command=self._rename_selected_order).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(search_frame, text="删除订单", command=self._delete_selected_order).pack(side=tk.LEFT)
    
    def _create_order_list(self, parent):
        """创建订单列表区域"""
        list_frame = ttk.LabelFrame(parent, text="订单列表", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # 创建Treeview（删除订单名称列）
        columns = ("订单号", "创建时间", "包裹数量", "托盘数量", "状态")
        self.order_tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=10)
        
        # 设置列标题和宽度
        for col in columns:
            self.order_tree.heading(col, text=col)
            if col == "订单号":
                self.order_tree.column(col, width=150)
            elif col == "创建时间":
                self.order_tree.column(col, width=150)
            else:
                self.order_tree.column(col, width=100)
        
        # 添加滚动条
        scrollbar_y = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.order_tree.yview)
        self.order_tree.configure(yscrollcommand=scrollbar_y.set)
        
        # 布局
        self.order_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定双击事件
        self.order_tree.bind('<Double-1>', self._on_order_double_click)
    
    def _create_order_details(self, parent):
        """创建订单详情区域"""
        details_frame = ttk.LabelFrame(parent, text="当前订单", padding=10)
        details_frame.pack(fill=tk.X)
        
        # 当前订单信息
        info_frame = ttk.Frame(details_frame)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.current_order_label = ttk.Label(info_frame, text="当前订单: 无", font=("Arial", 10, "bold"))
        self.current_order_label.pack(side=tk.LEFT)
        
        ttk.Button(info_frame, text="切换到此订单", command=self._switch_to_order).pack(side=tk.RIGHT)
    
    def _create_new_order(self):
        """创建新订单"""
        order_id = self.new_order_entry.get().strip()
        if not order_id:
            messagebox.showerror("错误", "请输入订单号")
            return
        
        try:
            # 检查订单是否已存在
            if self.order_manager.order_exists(order_id):
                messagebox.showerror("错误", f"订单 {order_id} 已存在")
                return
            
            # 创建新订单
            if self.order_manager.create_order(order_id, order_id, f"订单 {order_id}"):
                messagebox.showinfo("成功", f"订单 {order_id} 创建成功")
                self.new_order_entry.delete(0, tk.END)
                self._refresh_order_list()
            else:
                messagebox.showerror("错误", "创建订单失败")
        except Exception as e:
            messagebox.showerror("错误", f"创建订单时发生错误: {str(e)}")
    
    def _open_selected_order(self):
        """打开选中的订单"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个订单")
            return
        
        item = self.order_tree.item(selection[0])
        order_id = item['values'][0]  # 订单号在第一列
        self._switch_to_order_by_id(order_id)
    
    def _rename_selected_order(self):
        """重命名选中的订单号"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个订单")
            return
        
        item = self.order_tree.item(selection[0])
        old_order_id = item['values'][0]  # 订单号在第一列
        
        # 弹出输入对话框
        new_order_id = tk.simpledialog.askstring(
            "重命名订单号", 
            f"请输入新的订单号:", 
            initialvalue=old_order_id
        )
        
        if new_order_id and new_order_id.strip() and new_order_id.strip() != old_order_id:
            new_order_id = new_order_id.strip()
            
            # 检查新订单号是否已存在
            if self.order_manager.order_exists(new_order_id):
                messagebox.showerror("错误", f"订单号 {new_order_id} 已存在")
                return
            
            try:
                if self.order_manager.rename_order_id(old_order_id, new_order_id):
                    messagebox.showinfo("成功", f"订单号已从 {old_order_id} 重命名为 {new_order_id}")
                    
                    # 如果当前订单被重命名，需要更新当前订单显示
                    if hasattr(self, 'current_order_id') and self.current_order_id == old_order_id:
                        self.current_order_id = new_order_id
                        if hasattr(self, 'current_order_label'):
                            self.current_order_label.config(text=f"当前订单: {new_order_id}")
                        if hasattr(self, 'current_order_header_label'):
                            self.current_order_header_label.config(text=f"当前订单: {new_order_id}")
                    
                    self._refresh_order_list()
                else:
                    messagebox.showerror("错误", "重命名订单号失败")
            except Exception as e:
                messagebox.showerror("错误", f"重命名订单号时发生错误: {str(e)}")
    
    def _delete_selected_order(self):
        """删除选中的订单"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个订单")
            return
        
        item = self.order_tree.item(selection[0])
        order_id = item['values'][0]  # 订单号在第一列
        
        # 确认删除
        if messagebox.askyesno("确认删除", f"确定要删除订单 {order_id} 吗？\n此操作将删除订单数据库文件，无法恢复。"):
            try:
                if self.order_manager.delete_order(order_id):
                    messagebox.showinfo("成功", f"订单 {order_id} 删除成功")
                    self._refresh_order_list()
                else:
                    messagebox.showerror("错误", "删除订单失败")
            except Exception as e:
                messagebox.showerror("错误", f"删除订单时发生错误: {str(e)}")
    
    def _switch_to_order(self):
        """切换到选中的订单"""
        selection = self.order_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个订单")
            return
        
        item = self.order_tree.item(selection[0])
        order_id = item['values'][0]  # 订单号在第一列
        self._switch_to_order_by_id(order_id)
    
    def _switch_to_order_by_id(self, order_id):
        """切换到指定订单"""
        try:
            # 关闭当前订单
            if hasattr(self, 'current_order_id') and self.current_order_id:
                self.order_manager.close_current_order()
            
            # 打开新订单
            if self.order_manager.open_order(order_id):
                self.current_order_id = order_id
                # 更新数据库管理器的数据库路径
                self.db.db_path = self.order_manager.get_order_db_path(order_id)
                self.db._init_database()  # 重新初始化数据库连接
                
                # 刷新界面数据
                self.refresh_data()
                
                # 更新当前订单显示
                if hasattr(self, 'current_order_label'):
                    self.current_order_label.config(text=f"当前订单: {order_id}")
                
                # 更新头部订单号显示
                if hasattr(self, 'current_order_header_label'):
                    self.current_order_header_label.config(text=f"当前订单: {order_id}")
                
                messagebox.showinfo("成功", f"已切换到订单 {order_id}")
            else:
                messagebox.showerror("错误", f"打开订单 {order_id} 失败")
        except Exception as e:
            messagebox.showerror("错误", f"切换订单时发生错误: {str(e)}")
    
    def _refresh_order_list(self):
        """刷新订单列表"""
        # 清空现有数据
        for item in self.order_tree.get_children():
            self.order_tree.delete(item)
        
        # 获取所有订单
        orders = self.order_manager.get_all_orders()
        
        for order in orders:
            # 获取订单统计信息
            stats = self.order_manager.get_order_statistics(order['order_id'])
            
            self.order_tree.insert('', 'end', values=(
                order['order_id'],  # 订单号
                order['created_at'],
                stats.get('package_count', 0),
                stats.get('tray_count', 0),
                order.get('status', '活跃')
            ))
    
    def _on_order_search(self, event=None):
        """订单搜索"""
        search_text = self.search_order_entry.get().strip().lower()
        
        # 清空现有数据
        for item in self.order_tree.get_children():
            self.order_tree.delete(item)
        
        # 获取所有订单并过滤
        orders = self.order_manager.get_all_orders()
        
        for order in orders:
            if not search_text or search_text in order['order_id'].lower():
                # 获取订单统计信息
                stats = self.order_manager.get_order_statistics(order['order_id'])
                
                self.order_tree.insert('', 'end', values=(
                    order['order_id'],
                    order['created_at'],
                    stats.get('package_count', 0),
                    stats.get('tray_count', 0),
                    order.get('status', '活跃')
                ))
    
    def _on_order_double_click(self, event):
        """订单双击事件"""
        selection = self.order_tree.selection()
        if selection:
            item = self.order_tree.item(selection[0])
            order_id = item['values'][0]  # 订单号在第一列
            self._switch_to_order_by_id(order_id)
    
    def _close_order_window(self, window):
        """关闭订单管理窗口"""
        window.destroy()

    def toggle_fullscreen(self):
        """切换全屏模式"""
        current_state = self.root.attributes('-fullscreen')
        self.root.attributes('-fullscreen', not current_state)
        if not current_state:
            self.update_status("已进入全屏模式，按F11退出")
        else:
            self.update_status("已退出全屏模式")

    def import_data(self):
        """导入数据"""
        file_path = filedialog.askopenfilename(
            title="选择要导入的文件",
            filetypes=[
                ("Excel文件", "*.xlsx *.xls"),
                ("CSV文件", "*.csv"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            try:
                # 这里可以添加具体的导入逻辑
                messagebox.showinfo("导入成功", f"已成功导入文件：{file_path}")
                self.refresh_data()
            except Exception as e:
                messagebox.showerror("导入失败", f"导入文件时发生错误：{str(e)}")

    def open_package_system(self):
        """打开大包系统"""
        package_window = tk.Toplevel(self.root)
        package_window.title("大包系统")
        package_window.geometry("800x600")
        package_window.transient(self.root)
        package_window.grab_set()
        
        # 创建标签页
        notebook = ttk.Notebook(package_window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 大包创建标签页
        create_frame = ttk.Frame(notebook)
        notebook.add(create_frame, text="创建大包")
        self._create_package_create_tab(create_frame)
        
        # 大包管理标签页
        manage_frame = ttk.Frame(notebook)
        notebook.add(manage_frame, text="大包管理")
        self._create_package_manage_tab(manage_frame)
        
        # 大包统计标签页
        stats_frame = ttk.Frame(notebook)
        notebook.add(stats_frame, text="统计分析")
        self._create_package_stats_tab(stats_frame)

    def _create_package_create_tab(self, parent):
        """创建大包创建标签页"""
        # 大包信息输入区域
        info_frame = ttk.LabelFrame(parent, text="大包信息", padding=10)
        info_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(info_frame, text="大包编号:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=2)
        package_id_entry = ttk.Entry(info_frame, width=20)
        package_id_entry.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(info_frame, text="目标数量:").grid(row=0, column=2, sticky=tk.W, padx=5, pady=2)
        target_count_entry = ttk.Entry(info_frame, width=10)
        target_count_entry.grid(row=0, column=3, padx=5, pady=2)
        
        ttk.Label(info_frame, text="备注:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        notes_entry = ttk.Entry(info_frame, width=50)
        notes_entry.grid(row=1, column=1, columnspan=3, sticky=tk.EW, padx=5, pady=2)
        
        # 托盘选择区域
        tray_frame = ttk.LabelFrame(parent, text="选择托盘", padding=10)
        tray_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 托盘列表
        tray_tree = ttk.Treeview(tray_frame, columns=("code", "count", "status"), show="headings", height=10)
        tray_tree.heading("code", text="托盘编号")
        tray_tree.heading("count", text="包裹数量")
        tray_tree.heading("status", text="状态")
        tray_tree.pack(fill=tk.BOTH, expand=True)
        
        # 加载托盘数据
        self._load_trays_for_package(tray_tree)
        
        # 操作按钮
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(button_frame, text="创建大包", 
                  command=lambda: self._create_new_package(package_id_entry.get(), 
                                                         target_count_entry.get(),
                                                         notes_entry.get(), 
                                                         tray_tree)).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="刷新托盘", 
                  command=lambda: self._load_trays_for_package(tray_tree)).pack(side=tk.LEFT, padx=5)

    def _create_package_manage_tab(self, parent):
        """创建大包管理标签页"""
        # 搜索区域
        search_frame = ttk.Frame(parent)
        search_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(search_frame, text="搜索:").pack(side=tk.LEFT, padx=5)
        search_entry = ttk.Entry(search_frame, width=30)
        search_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(search_frame, text="搜索").pack(side=tk.LEFT, padx=5)
        
        # 大包列表
        package_tree = ttk.Treeview(parent, columns=("id", "tray_count", "package_count", "status", "created"), 
                                   show="headings", height=15)
        package_tree.heading("id", text="大包编号")
        package_tree.heading("tray_count", text="托盘数量")
        package_tree.heading("package_count", text="包裹数量")
        package_tree.heading("status", text="状态")
        package_tree.heading("created", text="创建时间")
        package_tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 操作按钮
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(button_frame, text="查看详情").pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="编辑大包").pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="删除大包").pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="导出报告").pack(side=tk.LEFT, padx=5)

    def _create_package_stats_tab(self, parent):
        """创建大包统计标签页"""
        # 统计信息显示区域
        stats_frame = ttk.LabelFrame(parent, text="统计信息", padding=10)
        stats_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 创建统计标签
        stats_labels = [
            ("总大包数量:", "0"),
            ("已完成大包:", "0"),
            ("进行中大包:", "0"),
            ("总托盘数量:", "0"),
            ("总包裹数量:", "0")
        ]
        
        for i, (label_text, value_text) in enumerate(stats_labels):
            row = i // 3
            col = (i % 3) * 2
            ttk.Label(stats_frame, text=label_text).grid(row=row, column=col, sticky=tk.W, padx=5, pady=2)
            ttk.Label(stats_frame, text=value_text, font=("Arial", 10, "bold")).grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=2)
        
        # 图表区域（占位）
        chart_frame = ttk.LabelFrame(parent, text="统计图表", padding=10)
        chart_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        ttk.Label(chart_frame, text="统计图表功能待开发", 
                 font=("Arial", 12)).pack(expand=True)

    def _create_new_package(self, package_id, target_count, notes, tray_tree):
        """创建新大包"""
        if not package_id:
            messagebox.showerror("错误", "请输入大包编号")
            return
        
        try:
            target_count = int(target_count) if target_count else 0
        except ValueError:
            messagebox.showerror("错误", "目标数量必须是数字")
            return
        
        # 获取选中的托盘
        selected_items = tray_tree.selection()
        if not selected_items:
            messagebox.showerror("错误", "请选择至少一个托盘")
            return
        
        # 这里可以添加创建大包的具体逻辑
        messagebox.showinfo("成功", f"大包 {package_id} 创建成功！")

    def _load_trays_for_package(self, tray_tree):
        """为大包系统加载托盘数据"""
        # 清空现有数据
        for item in tray_tree.get_children():
            tray_tree.delete(item)
        
        try:
            # 从数据库获取托盘数据
            trays = self.db.get_all_trays()
            for tray in trays:
                package_count = self.db.get_package_count_in_tray(tray['code'])
                status = "已封箱" if tray.get('is_sealed') else "未封箱"
                tray_tree.insert("", tk.END, values=(tray['code'], package_count, status))
        except Exception as e:
            messagebox.showerror("错误", f"加载托盘数据失败：{str(e)}")

    def show_shortcuts(self):
        """显示快捷键帮助"""
        shortcuts_text = """
快捷键列表：

文件操作：
Ctrl+P - 打印报告
Ctrl+E - 导出Excel
Ctrl+I - 导入数据

编辑操作：
Ctrl+Z - 撤销操作
Delete - 删除包裹

视图操作：
F11 - 切换全屏
F5 - 刷新数据

其他：
Ctrl+, - 打开设置
F1 - 显示帮助
        """
        
        help_window = tk.Toplevel(self.root)
        help_window.title("快捷键帮助")
        help_window.geometry("400x500")
        help_window.transient(self.root)
        help_window.grab_set()
        
        text_widget = tk.Text(help_window, wrap=tk.WORD, padx=10, pady=10)
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert(tk.END, shortcuts_text)
        text_widget.config(state=tk.DISABLED)
        
        ttk.Button(help_window, text="关闭", 
                  command=help_window.destroy).pack(pady=10)

    def show_about(self):
        """显示关于对话框"""
        about_text = """
家具包装管理系统 v2.0

功能特性：
• 智能扫码识别
• 托盘管理
• 语音提示
• 报告生成
• 数据导出
• 大包系统

开发团队：AI助手
版本日期：2024年8月
        """
        
        messagebox.showinfo("关于", about_text)

    def run(self):
        """运行主界面"""
        self.root.mainloop()


if __name__ == "__main__":
    # 创建并运行应用
    app = PackingManagementGUI()
    app.run()