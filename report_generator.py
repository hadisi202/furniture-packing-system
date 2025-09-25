#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统 - 报表生成模块
提供清单生成、Excel导出、打印等功能
"""

import os
import json
import io
import base64
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

# Excel相关库
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as ExcelImage

# PDF相关库
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from database import DatabaseManager

class ReportGenerator:
    """报表生成器"""
    
    def __init__(self, db_manager: DatabaseManager):
        """初始化报表生成器"""
        self.db = db_manager
        self.reports_dir = Path("reports")
        self.reports_dir.mkdir(exist_ok=True)
        
        # 报表模板配置
        self.report_config = {
            'company_name': '哈迪斯',
            'report_title': '包裹打托清单',
            'font_size': 12,
            'header_font_size': 16,
            'margin': 20
        }
    
    def _get_package_type_display(self, package: Dict) -> str:
        """获取包裹类型的显示文本，与包裹列表界面保持一致"""
        if package['package_type'] == 'existing':
            # 纯数字包裹，默认显示为"板件"
            return "板件"
        elif package['package_type'] == 'custom':
            # 自定义包裹，显示自定义名称或"自定义"
            return package.get('custom_type_name') or "自定义"
        else:
            return "未知"
    
    def generate_print_report(self, tray_code: str) -> str:
        """生成打印报告"""
        try:
            # 获取托盘信息
            tray_info = self.db.get_tray_info(tray_code)
            if not tray_info:
                raise ValueError(f"托盘 {tray_code} 不存在")
            
            # 获取包裹列表
            packages = self.db.get_tray_packages(tray_code)
            
            # 生成HTML格式的打印报告
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"print_report_{tray_code}_{timestamp}.html"
            file_path = self.reports_dir / filename
            
            html_content = self._generate_print_html(tray_info, packages)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            return str(file_path)
            
        except Exception as e:
            print(f"生成打印报告错误: {e}")
            return None
    
    def _generate_print_html(self, tray_info: Dict, packages: List[Dict]) -> str:
        """生成打印用的HTML内容"""
        html = f'''
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>托盘清单 - {tray_info['tray_code']}</title>
    <style>
        @media print {{
            body {{ margin: 0; }}
            .no-print {{ display: none; }}
        }}
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            font-size: 12px;
        }}
        .header {{
            text-align: center;
            margin-bottom: 20px;
            border-bottom: 2px solid #333;
            padding-bottom: 10px;
        }}
        .company-name {{
            font-size: 18px;
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .report-title {{
            font-size: 16px;
            margin-bottom: 10px;
        }}
        .tray-info {{
            margin-bottom: 20px;
            background-color: #f5f5f5;
            padding: 10px;
            border-radius: 5px;
        }}
        .info-row {{
            margin-bottom: 5px;
        }}
        .label {{
            font-weight: bold;
            display: inline-block;
            width: 100px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }}
        th, td {{
            border: 1px solid #333;
            padding: 8px;
            text-align: left;
            vertical-align: middle;
        }}
        th {{
            background-color: #f0f0f0;
            font-weight: bold;
        }}
        .qr-cell {{
            text-align: center;
            padding: 5px;
        }}
        .qr-img {{
            width: 60px;
            height: 60px;
        }}
        .footer {{
            margin-top: 30px;
            text-align: center;
            font-size: 10px;
            color: #666;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="company-name">{self.report_config['company_name']}</div>
        <div class="report-title">{self.report_config['report_title']}</div>
    </div>
    
    <div class="tray-info">
        <div class="info-row">
            <span class="label">托盘编号:</span>
            <span>{tray_info['tray_code']}</span>
        </div>
        <div class="info-row">
            <span class="label">托盘类型:</span>
            <span>{'实体托盘' if tray_info['tray_type'] == 'physical' else '虚拟托盘'}</span>
        </div>
        <div class="info-row">
            <span class="label">容量限制:</span>
            <span>{tray_info['max_capacity']} 件</span>
        </div>
        <div class="info-row">
            <span class="label">当前数量:</span>
            <span>{tray_info['current_count']} 件</span>
        </div>
        <div class="info-row">
            <span class="label">创建时间:</span>
            <span>{tray_info['created_at']}</span>
        </div>
        <div class="info-row">
            <span class="label">打印时间:</span>
            <span>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</span>
        </div>
    </div>
    
    <table>
        <thead>
            <tr>
                <th style="width: 10%">序号</th>
                <th style="width: 30%">包裹编号</th>
                <th style="width: 15%">包裹类型</th>
                <th style="width: 15%">状态</th>
                <th style="width: 30%">二维码</th>
            </tr>
        </thead>
        <tbody>
'''
        
        # 导入二维码处理器
        from qr_handler import QRCodeHandler
        import base64
        
        qr_handler = QRCodeHandler()
        
        for i, package in enumerate(packages, 1):
            package_type = self._get_package_type_display(package)
            status_map = {'pending': '待处理', 'packed': '已打包', 'shipped': '已发货'}
            status = status_map.get(package['status'], package['status'])
            
            # 生成二维码
            qr_base64 = ""
            try:
                qr_img = qr_handler.create_qr_code(package['package_code'])
                # 将二维码转换为base64编码
                img_bytes = io.BytesIO()
                qr_img.save(img_bytes, format='PNG')
                img_bytes.seek(0)
                qr_base64 = base64.b64encode(img_bytes.getvalue()).decode('utf-8')
            except Exception as e:
                print(f"生成二维码失败: {package['package_code']}, 错误: {e}")
            
            html += f'''
            <tr>
                <td>{i}</td>
                <td>{package['package_code']}</td>
                <td>{package_type}</td>
                <td>{status}</td>
                <td class="qr-cell">
                    {f'<img src="data:image/png;base64,{qr_base64}" class="qr-img" alt="QR Code">' if qr_base64 else '二维码生成失败'}
                </td>
            </tr>
'''
        
        html += f'''
        </tbody>
    </table>
    
    <div class="footer">
        <p>共 {len(packages)} 件包裹 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p>板式家具打包管理系统 v1.0</p>
    </div>
    
    <script>
        // 自动打印（可选）
        // window.onload = function() {{ window.print(); }}
    </script>
</body>
</html>
'''
        return html
    
    def generate_tray_report(self, tray_code: str, format_type: str = 'txt') -> str:
        """生成托盘清单报表
        
        Args:
            tray_code: 托盘编号
            format_type: 报表格式 ('txt', 'json', 'html')
            
        Returns:
            生成的报表文件路径
        """
        # 获取托盘信息
        tray_info = self.db.get_tray_info(tray_code)
        if not tray_info:
            raise ValueError(f"托盘 {tray_code} 不存在")
        
        # 获取包裹列表
        packages = self.db.get_tray_packages(tray_code)
        
        # 生成报表数据
        report_data = self._prepare_report_data(tray_info, packages)
        
        # 根据格式生成报表
        if format_type == 'txt':
            return self._generate_text_report(report_data)
        elif format_type == 'json':
            return self._generate_json_report(report_data)
        elif format_type == 'html':
            return self._generate_html_report(report_data)
        else:
            raise ValueError(f"不支持的报表格式: {format_type}")
    
    def _prepare_report_data(self, tray_info: Dict, packages: List[Dict]) -> Dict:
        """准备报表数据"""
        # 统计信息
        total_packages = len(packages)
        existing_packages = sum(1 for p in packages if p['package_type'] == 'existing')
        custom_packages = sum(1 for p in packages if p['package_type'] == 'custom')
        
        # 按状态分组
        status_counts = {}
        for package in packages:
            status = package['status']
            status_counts[status] = status_counts.get(status, 0) + 1
        
        # 按创建日期分组
        date_groups = {}
        for package in packages:
            date_str = package['created_at'][:10] if package['created_at'] else '未知'
            if date_str not in date_groups:
                date_groups[date_str] = []
            date_groups[date_str].append(package)
        
        return {
            'tray_info': tray_info,
            'packages': packages,
            'statistics': {
                'total_packages': total_packages,
                'existing_packages': existing_packages,
                'custom_packages': custom_packages,
                'status_counts': status_counts,
                'date_groups': date_groups
            },
            'generated_at': datetime.now().isoformat(),
            'generated_by': 'PackingManagementSystem v1.0'
        }
    
    def _generate_text_report(self, report_data: Dict) -> str:
        """生成文本格式报表"""
        tray_info = report_data['tray_info']
        packages = report_data['packages']
        stats = report_data['statistics']
        
        # 构建报表内容
        lines = []
        lines.append("=" * 60)
        lines.append(f"{self.report_config['company_name']}")
        lines.append(f"{self.report_config['report_title']}")
        lines.append("=" * 60)
        lines.append("")
        
        # 托盘信息
        lines.append("托盘信息:")
        lines.append("-" * 30)
        lines.append(f"托盘编号: {tray_info['tray_code']}")
        lines.append(f"托盘类型: {'实体托盘' if tray_info['tray_type'] == 'physical' else '虚拟托盘'}")
        lines.append(f"最大容量: {tray_info['max_capacity']}")
        lines.append(f"当前数量: {tray_info['current_count']}")
        lines.append(f"托盘状态: {tray_info['status']}")
        lines.append(f"创建时间: {tray_info['created_at'][:19] if tray_info['created_at'] else '未知'}")
        lines.append("")
        
        # 统计信息
        lines.append("统计信息:")
        lines.append("-" * 30)
        lines.append(f"包裹总数: {stats['total_packages']}")
        lines.append(f"现有包裹: {stats['existing_packages']}")
        lines.append(f"自定义包裹: {stats['custom_packages']}")
        lines.append("")
        
        # 状态统计
        if stats['status_counts']:
            lines.append("状态分布:")
            for status, count in stats['status_counts'].items():
                status_name = {
                    'pending': '待处理',
                    'packed': '已打包',
                    'shipped': '已发货'
                }.get(status, status)
                lines.append(f"  {status_name}: {count}")
            lines.append("")
        
        # 包裹列表
        lines.append("包裹清单:")
        lines.append("-" * 30)
        lines.append(f"{'序号':<4} {'包裹编号':<20} {'类型':<8} {'状态':<8} {'创建时间':<19}")
        lines.append("-" * 70)
        
        for i, package in enumerate(packages, 1):
            package_type = '现有' if package['package_type'] == 'existing' else '自定义'
            status_name = {
                'pending': '待处理',
                'packed': '已打包',
                'shipped': '已发货'
            }.get(package['status'], package['status'])
            created_time = package['created_at'][:19] if package['created_at'] else '未知'
            
            lines.append(f"{i:<4} {package['package_code']:<20} {package_type:<8} {status_name:<8} {created_time:<19}")
        
        lines.append("")
        lines.append("-" * 60)
        lines.append(f"报表生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"生成系统: {report_data['generated_by']}")
        lines.append("=" * 60)
        
        # 保存到文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"tray_report_{tray_info['tray_code']}_{timestamp}.txt"
        file_path = self.reports_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        return str(file_path)
    
    def _generate_json_report(self, report_data: Dict) -> str:
        """生成JSON格式报表"""
        tray_code = report_data['tray_info']['tray_code']
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"tray_report_{tray_code}_{timestamp}.json"
        file_path = self.reports_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        
        return str(file_path)
    
    def _generate_html_report(self, report_data: Dict) -> str:
        """生成HTML格式报表"""
        tray_info = report_data['tray_info']
        packages = report_data['packages']
        stats = report_data['statistics']
        
        # HTML模板
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.report_config['report_title']} - {tray_info['tray_code']}</title>
    <style>
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            text-align: center;
            border-bottom: 2px solid #333;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .company-name {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
            margin-bottom: 10px;
        }}
        .report-title {{
            font-size: 20px;
            color: #666;
        }}
        .section {{
            margin-bottom: 30px;
        }}
        .section-title {{
            font-size: 18px;
            font-weight: bold;
            color: #333;
            border-bottom: 1px solid #ddd;
            padding-bottom: 10px;
            margin-bottom: 15px;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}
        .info-item {{
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            border-left: 4px solid #007bff;
        }}
        .info-label {{
            font-weight: bold;
            color: #333;
            margin-bottom: 5px;
        }}
        .info-value {{
            color: #666;
            font-size: 16px;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
        }}
        .stat-number {{
            font-size: 28px;
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .stat-label {{
            font-size: 14px;
            opacity: 0.9;
        }}
        .table-container {{
            overflow-x: auto;
            margin-top: 20px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            background-color: white;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background-color: #f8f9fa;
            font-weight: bold;
            color: #333;
        }}
        tr:hover {{
            background-color: #f5f5f5;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            text-align: center;
            color: #666;
            font-size: 14px;
        }}
        .status-pending {{ color: #ffc107; }}
        .status-packed {{ color: #28a745; }}
        .status-shipped {{ color: #17a2b8; }}
        /* 移动端适配 */
        @media (max-width: 768px) {{
            body {{
                margin: 10px;
                font-size: 14px;
            }}
            .container {{
                padding: 15px;
                margin: 0;
                border-radius: 0;
            }}
            .company-name {{
                font-size: 20px;
            }}
            .report-title {{
                font-size: 16px;
            }}
            .info-grid {{
                grid-template-columns: 1fr;
                gap: 10px;
            }}
            .stats-grid {{
                grid-template-columns: repeat(2, 1fr);
                gap: 10px;
            }}
            .stat-card {{
                padding: 15px;
            }}
            .stat-number {{
                font-size: 24px;
            }}
            .table-container {{
                font-size: 12px;
            }}
            th, td {{
                padding: 8px 4px;
            }}
            .section-title {{
                font-size: 16px;
            }}
        }}
        
        @media (max-width: 480px) {{
            .stats-grid {{
                grid-template-columns: 1fr;
            }}
            .stat-number {{
                font-size: 20px;
            }}
            th, td {{
                padding: 6px 2px;
                font-size: 11px;
            }}
        }}
        
        @media print {{
            body {{ background-color: white; }}
            .container {{ box-shadow: none; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="company-name">{self.report_config['company_name']}</div>
            <div class="report-title">{self.report_config['report_title']}</div>
        </div>
        
        <div class="section">
            <div class="section-title">托盘信息</div>
            <div class="info-grid">
                <div class="info-item">
                    <div class="info-label">托盘编号</div>
                    <div class="info-value">{tray_info['tray_code']}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">托盘类型</div>
                    <div class="info-value">{'实体托盘' if tray_info['tray_type'] == 'physical' else '虚拟托盘'}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">最大容量</div>
                    <div class="info-value">{tray_info['max_capacity']}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">当前数量</div>
                    <div class="info-value">{tray_info['current_count']}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">托盘状态</div>
                    <div class="info-value">{tray_info['status']}</div>
                </div>
                <div class="info-item">
                    <div class="info-label">创建时间</div>
                    <div class="info-value">{tray_info['created_at'][:19] if tray_info['created_at'] else '未知'}</div>
                </div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-title">统计信息</div>
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number">{stats['total_packages']}</div>
                    <div class="stat-label">包裹总数</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{stats['existing_packages']}</div>
                    <div class="stat-label">现有包裹</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{stats['custom_packages']}</div>
                    <div class="stat-label">自定义包裹</div>
                </div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-title">包裹清单</div>
            <div class="table-container">
                <table>
                    <thead>
                        <tr>
                            <th>序号</th>
                            <th>包裹编号</th>
                            <th>类型</th>
                            <th>状态</th>
                            <th>创建时间</th>
                        </tr>
                    </thead>
                    <tbody>
"""
        
        # 添加包裹行
        for i, package in enumerate(packages, 1):
            package_type = '现有' if package['package_type'] == 'existing' else '自定义'
            status_name = {
                'pending': '待处理',
                'packed': '已打包',
                'shipped': '已发货'
            }.get(package['status'], package['status'])
            status_class = f"status-{package['status']}"
            created_time = package['created_at'][:19] if package['created_at'] else '未知'
            
            html_content += f"""
                        <tr>
                            <td>{i}</td>
                            <td>{package['package_code']}</td>
                            <td>{package_type}</td>
                            <td class="{status_class}">{status_name}</td>
                            <td>{created_time}</td>
                        </tr>
"""
        
        # 结束HTML
        html_content += f"""
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="footer">
            <p>报表生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>生成系统: {report_data['generated_by']}</p>
        </div>
    </div>
</body>
</html>
"""
        
        # 保存到文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"tray_report_{tray_info['tray_code']}_{timestamp}.html"
        file_path = self.reports_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(file_path)
    
    def export_to_excel(self, tray_code: str, file_path: str = None) -> str:
        """导出到Excel文件，按照打印清单的格式和样式"""
        # 获取数据
        tray_info = self.db.get_tray_info(tray_code)
        if not tray_info:
            raise ValueError(f"托盘 {tray_code} 不存在")
        
        packages = self.db.get_tray_packages(tray_code)
        
        # 统计信息
        total_packages = len(packages)
        existing_packages = sum(1 for p in packages if p['package_type'] == 'existing')
        custom_packages = sum(1 for p in packages if p['package_type'] == 'custom')
        
        # 创建工作簿
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"托盘{tray_code}清单"
        
        # 设置样式
        title_font = Font(name='微软雅黑', size=16, bold=True)
        header_font = Font(name='微软雅黑', size=12, bold=True)
        normal_font = Font(name='微软雅黑', size=11)
        table_header_font = Font(name='微软雅黑', size=11, bold=True, color='FFFFFF')
        
        header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
        info_fill = PatternFill(start_color='F2F2F2', end_color='F2F2F2', fill_type='solid')
        
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # 标题行
        ws.merge_cells('A1:E1')
        ws['A1'] = f"{self.report_config['company_name']} - {self.report_config['report_title']}"
        ws['A1'].font = title_font
        ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[1].height = 30
        
        # 托盘信息和统计信息并排显示
        row = 3
        
        # 托盘信息标题
        ws[f'A{row}'] = "托盘信息"
        ws[f'A{row}'].font = header_font
        
        # 统计信息标题
        ws[f'D{row}'] = "统计信息"
        ws[f'D{row}'].font = header_font
        
        row += 1
        
        # 托盘信息内容
        tray_info_items = [
            ('托盘编号', tray_info['tray_code']),
            ('托盘类型', '实体托盘' if tray_info['tray_type'] == 'physical' else '虚拟托盘'),
            ('托盘状态', tray_info['status']),
            ('表单创建时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        ]
        
        # 统计信息内容
        stats_items = [
            ('包裹总数', total_packages),
            ('现有包裹', existing_packages),
            ('自定义包裹', custom_packages),
            ('', '')  # 空行对齐
        ]
        
        for i, ((tray_label, tray_value), (stat_label, stat_value)) in enumerate(zip(tray_info_items, stats_items)):
            current_row = row + i
            
            # 托盘信息
            ws[f'A{current_row}'] = tray_label
            ws[f'B{current_row}'] = tray_value
            ws[f'A{current_row}'].font = normal_font
            ws[f'B{current_row}'].font = normal_font
            ws[f'A{current_row}'].fill = info_fill
            ws[f'A{current_row}'].border = border
            ws[f'B{current_row}'].border = border
            
            # 统计信息
            if stat_label:  # 跳过空行
                ws[f'D{current_row}'] = stat_label
                ws[f'E{current_row}'] = stat_value
                ws[f'D{current_row}'].font = normal_font
                ws[f'E{current_row}'].font = normal_font
                ws[f'D{current_row}'].fill = info_fill
                ws[f'D{current_row}'].border = border
                ws[f'E{current_row}'].border = border
        
        # 包裹清单
        row += len(tray_info_items) + 2
        ws[f'A{row}'] = "包裹清单"
        ws[f'A{row}'].font = header_font
        row += 1
        
        # 表头
        headers = ['序号', '包裹编号', '类型', '状态', '订单号', '二维码']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=row, column=col, value=header)
            cell.font = table_header_font
            cell.fill = header_fill
            cell.border = border
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        ws.row_dimensions[row].height = 25
        row += 1
        
        # 导入二维码处理器
        from qr_handler import QRCodeHandler
        qr_handler = QRCodeHandler()
        
        # 数据行
        for i, package in enumerate(packages, 1):
            package_type = self._get_package_type_display(package)
            status_name = {
                'pending': '待处理',
                'packed': '已打包',
                'shipped': '已发货'
            }.get(package['status'], package['status'])
            
            # 基本数据
            order_id = package.get('order_id', '') or ''
            data = [i, package['package_code'], package_type, status_name, order_id]
            
            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.font = normal_font
                cell.border = border
                cell.alignment = Alignment(horizontal='center' if col == 1 else 'left', vertical='center')
            
            # 生成并插入二维码
            try:
                # 创建二维码图片
                qr_img = qr_handler.create_qr_code(package['package_code'])
                
                # 将图片保存到内存中的字节流
                img_bytes = io.BytesIO()
                qr_img.save(img_bytes, format='PNG')
                img_bytes.seek(0)
                
                # 创建Excel图片对象，直接从字节流创建
                excel_img = ExcelImage(img_bytes)
                excel_img.width = 60
                excel_img.height = 60
                
                # 先清空单元格内容
                cell = ws.cell(row=row, column=6, value="")
                cell.border = border
                
                # 插入图片到单元格
                excel_img.anchor = f'F{row}'
                ws.add_image(excel_img)
                
                # 设置行高以适应二维码
                ws.row_dimensions[row].height = 45
                
                print(f"成功插入二维码: {package['package_code']}")
                
            except Exception as e:
                print(f"二维码生成失败: {package['package_code']}, 错误: {str(e)}")
                # 如果二维码生成失败，显示文本
                cell = ws.cell(row=row, column=6, value=f"QR:{package['package_code']}")
                cell.font = Font(name='微软雅黑', size=8)
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            row += 1
        
        # 调整列宽
        column_widths = [8, 25, 12, 12, 15, 15]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width
        
        # 生成文件路径
        if not file_path:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"tray_excel_{tray_code}_{timestamp}.xlsx"
            file_path = str(self.reports_dir / filename)
        
        # 保存文件
        wb.save(file_path)
        
        # 不再需要清理临时文件，因为我们使用内存字节流
        
        return file_path
    
    def export_multiple_trays_to_excel(self, tray_codes: List[str], file_path: str = None) -> str:
        """导出多个托盘到Excel文件"""
        if not tray_codes:
            raise ValueError("托盘列表不能为空")
        
        # 创建工作簿
        wb = openpyxl.Workbook()
        
        # 设置样式
        title_font = Font(name='微软雅黑', size=16, bold=True)
        header_font = Font(name='微软雅黑', size=12, bold=True)
        normal_font = Font(name='微软雅黑', size=11)
        table_header_font = Font(name='微软雅黑', size=11, bold=True, color='FFFFFF')
        
        header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
        info_fill = PatternFill(start_color='F2F2F2', end_color='F2F2F2', fill_type='solid')
        
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # 导入二维码处理器
        from qr_handler import QRCodeHandler
        qr_handler = QRCodeHandler()
        
        # 为每个托盘创建一个工作表
        for i, tray_code in enumerate(tray_codes):
            # 获取托盘数据
            tray_info = self.db.get_tray_info(tray_code)
            if not tray_info:
                print(f"警告: 托盘 {tray_code} 不存在，跳过")
                continue
            
            packages = self.db.get_tray_packages(tray_code)
            
            # 创建或使用工作表
            if i == 0:
                ws = wb.active
                ws.title = f"托盘{tray_code}"
            else:
                ws = wb.create_sheet(title=f"托盘{tray_code}")
            
            # 统计信息
            total_packages = len(packages)
            existing_packages = sum(1 for p in packages if p['package_type'] == 'existing')
            custom_packages = sum(1 for p in packages if p['package_type'] == 'custom')
            
            # 标题行
            ws.merge_cells('A1:E1')
            ws['A1'] = f"{self.report_config['company_name']} - {self.report_config['report_title']}"
            ws['A1'].font = title_font
            ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[1].height = 30
            
            # 托盘信息和统计信息并排显示
            row = 3
            
            # 托盘信息标题
            ws[f'A{row}'] = "托盘信息"
            ws[f'A{row}'].font = header_font
            
            # 统计信息标题
            ws[f'D{row}'] = "统计信息"
            ws[f'D{row}'].font = header_font
            
            row += 1
            
            # 托盘信息内容
            tray_info_items = [
                ('托盘编号', tray_info['tray_code']),
                ('托盘类型', '实体托盘' if tray_info['tray_type'] == 'physical' else '虚拟托盘'),
                ('托盘状态', tray_info['status']),
                ('表单创建时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            ]
            
            # 统计信息内容
            stats_items = [
                ('包裹总数', total_packages),
                ('现有包裹', existing_packages),
                ('自定义包裹', custom_packages),
                ('', '')  # 空行对齐
            ]
            
            for j, ((tray_label, tray_value), (stat_label, stat_value)) in enumerate(zip(tray_info_items, stats_items)):
                current_row = row + j
                
                # 托盘信息
                ws[f'A{current_row}'] = tray_label
                ws[f'B{current_row}'] = tray_value
                ws[f'A{current_row}'].font = normal_font
                ws[f'B{current_row}'].font = normal_font
                ws[f'A{current_row}'].fill = info_fill
                ws[f'A{current_row}'].border = border
                ws[f'B{current_row}'].border = border
                
                # 统计信息
                if stat_label:  # 跳过空行
                    ws[f'D{current_row}'] = stat_label
                    ws[f'E{current_row}'] = stat_value
                    ws[f'D{current_row}'].font = normal_font
                    ws[f'E{current_row}'].font = normal_font
                    ws[f'D{current_row}'].fill = info_fill
                    ws[f'D{current_row}'].border = border
                    ws[f'E{current_row}'].border = border
            
            # 包裹清单
            row += len(tray_info_items) + 2
            ws[f'A{row}'] = "包裹清单"
            ws[f'A{row}'].font = header_font
            row += 1
            
            # 表头
            headers = ['序号', '包裹编号', '类型', '状态', '订单号', '二维码']
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=row, column=col, value=header)
                cell.font = table_header_font
                cell.fill = header_fill
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center')
            
            ws.row_dimensions[row].height = 25
            row += 1
            
            # 数据行
            for j, package in enumerate(packages, 1):
                package_type = self._get_package_type_display(package)
                status_name = {
                    'pending': '待处理',
                    'packed': '已打包',
                    'shipped': '已发货'
                }.get(package['status'], package['status'])
                
                # 基本数据
                order_id = package.get('order_id', '') or ''
                data = [j, package['package_code'], package_type, status_name, order_id]
                
                for col, value in enumerate(data, 1):
                    cell = ws.cell(row=row, column=col, value=value)
                    cell.font = normal_font
                    cell.border = border
                    cell.alignment = Alignment(horizontal='center' if col == 1 else 'left', vertical='center')
                
                # 生成并插入二维码
                try:
                    # 创建二维码图片
                    qr_img = qr_handler.create_qr_code(package['package_code'])
                    
                    # 将图片保存到内存中的字节流
                    img_bytes = io.BytesIO()
                    qr_img.save(img_bytes, format='PNG')
                    img_bytes.seek(0)
                    
                    # 创建Excel图片对象，直接从字节流创建
                    excel_img = ExcelImage(img_bytes)
                    excel_img.width = 60
                    excel_img.height = 60
                    
                    # 先清空单元格内容
                    cell = ws.cell(row=row, column=6, value="")
                    cell.border = border
                    
                    # 插入图片到单元格
                    excel_img.anchor = f'F{row}'
                    ws.add_image(excel_img)
                    
                    # 设置行高以适应二维码
                    ws.row_dimensions[row].height = 45
                    
                except Exception as e:
                    print(f"二维码生成失败: {package['package_code']}, 错误: {str(e)}")
                    # 如果二维码生成失败，显示文本
                    cell = ws.cell(row=row, column=6, value=f"QR:{package['package_code']}")
                    cell.font = Font(name='微软雅黑', size=8)
                    cell.border = border
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                
                row += 1
            
            # 调整列宽
            column_widths = [8, 25, 12, 12, 15, 15]
            for col, width in enumerate(column_widths, 1):
                ws.column_dimensions[get_column_letter(col)].width = width
        
        # 生成文件路径
        if not file_path:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            if len(tray_codes) == 1:
                filename = f"tray_excel_{tray_codes[0]}_{timestamp}.xlsx"
            else:
                filename = f"multi_trays_excel_{len(tray_codes)}trays_{timestamp}.xlsx"
            file_path = str(self.reports_dir / filename)
        
        # 保存文件
        wb.save(file_path)
        
        return file_path
    
    def generate_summary_report(self, start_date: str = None, end_date: str = None) -> str:
        """生成汇总报表"""
        # 获取所有托盘和包裹数据
        all_trays = self.db.get_all_trays()
        
        # 统计数据
        total_trays = len(all_trays)
        total_packages = 0
        tray_types = {'physical': 0, 'virtual': 0}
        tray_statuses = {}
        
        for tray in all_trays:
            total_packages += tray['current_count']
            tray_types[tray['tray_type']] += 1
            status = tray['status']
            tray_statuses[status] = tray_statuses.get(status, 0) + 1
        
        # 生成汇总报表
        lines = []
        lines.append("=" * 60)
        lines.append(f"{self.report_config['company_name']}")
        lines.append("系统汇总报表")
        lines.append("=" * 60)
        lines.append("")
        
        lines.append("总体统计:")
        lines.append("-" * 30)
        lines.append(f"托盘总数: {total_trays}")
        lines.append(f"包裹总数: {total_packages}")
        lines.append(f"实体托盘: {tray_types['physical']}")
        lines.append(f"虚拟托盘: {tray_types['virtual']}")
        lines.append("")
        
        lines.append("托盘状态分布:")
        for status, count in tray_statuses.items():
            lines.append(f"  {status}: {count}")
        lines.append("")
        
        lines.append("托盘详情:")
        lines.append("-" * 30)
        lines.append(f"{'托盘编号':<12} {'类型':<8} {'包裹数':<8} {'容量':<8} {'状态':<10}")
        lines.append("-" * 50)
        
        for tray in all_trays:
            tray_type = '实体' if tray['tray_type'] == 'physical' else '虚拟'
            lines.append(f"{tray['tray_code']:<12} {tray_type:<8} {tray['current_count']:<8} {tray['max_capacity']:<8} {tray['status']:<10}")
        
        lines.append("")
        lines.append("-" * 60)
        lines.append(f"报表生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)
        
        # 保存到文件
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"summary_report_{timestamp}.txt"
        file_path = self.reports_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        return str(file_path)
    
    def get_reports_list(self) -> List[Dict[str, Any]]:
        """获取已生成的报表列表"""
        reports = []
        
        if not self.reports_dir.exists():
            return reports
        
        for file_path in self.reports_dir.iterdir():
            if file_path.is_file():
                stat = file_path.stat()
                reports.append({
                    'filename': file_path.name,
                    'path': str(file_path),
                    'size': stat.st_size,
                    'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat()
                })
        
        # 按修改时间排序
        reports.sort(key=lambda x: x['modified_at'], reverse=True)
        return reports
    
    def delete_report(self, filename: str) -> bool:
        """删除报表文件"""
        file_path = self.reports_dir / filename
        if file_path.exists() and file_path.is_file():
            file_path.unlink()
            return True
        return False
    
    def cleanup_old_reports(self, days: int = 30) -> int:
        """清理旧报表文件"""
        if not self.reports_dir.exists():
            return 0
        
        cutoff_time = datetime.now().timestamp() - (days * 24 * 60 * 60)
        deleted_count = 0
        
        for file_path in self.reports_dir.iterdir():
            if file_path.is_file() and file_path.stat().st_mtime < cutoff_time:
                file_path.unlink()
                deleted_count += 1
        
        return deleted_count


if __name__ == "__main__":
    # 测试报表生成
    from database import DatabaseManager
    
    db = DatabaseManager()
    generator = ReportGenerator(db)
    
    # 测试生成报表
    try:
        report_path = generator.generate_tray_report("T001", "html")
        print(f"报表已生成: {report_path}")
    except Exception as e:
        print(f"生成报表失败: {e}")