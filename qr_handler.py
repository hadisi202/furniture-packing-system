#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统 - 二维码处理模块
支持识别现有二维码和生成自定义二维码
"""

import qrcode
import cv2
import numpy as np
from pyzbar import pyzbar
from PIL import Image, ImageDraw, ImageFont
import re
from datetime import datetime
from typing import Optional, List, Tuple
import os

class QRCodeHandler:
    """二维码处理类"""
    
    def __init__(self, settings: dict = None):
        """初始化二维码处理器
        
        Args:
            settings: 设置字典，包含包裹编号验证规则
        """
        # 默认设置
        self.default_settings = {
            'existing_package': {
                'length': 13,
                'type': 'digits',  # 'digits', 'letters', 'mixed'
                'pattern': '',  # 自定义正则表达式（可选）
                'prefix': '',   # 前缀（可选）
                'suffix': ''    # 后缀（可选）
            }
        }
        
        # 应用设置
        self.settings = settings or self.default_settings
        self._update_patterns()
        
        # 自定义格式保持不变
        self.custom_pattern = re.compile(r'^HDS\d{8}\d{3}$')  # 自定义格式：HDS+日期+序号
    
    def _update_patterns(self):
        """根据设置更新验证模式"""
        existing_config = self.settings.get('existing_package', self.default_settings['existing_package'])
        
        # 如果有自定义正则表达式，直接使用
        if existing_config.get('pattern'):
            self.existing_pattern = re.compile(existing_config['pattern'])
            return
        
        # 根据配置生成正则表达式
        length = existing_config.get('length', 13)
        type_setting = existing_config.get('type', 'digits')
        prefix = existing_config.get('prefix', '')
        suffix = existing_config.get('suffix', '')
        
        # 根据类型生成字符类
        if type_setting == 'digits':
            char_class = r'\d'
        elif type_setting == 'letters':
            char_class = r'[A-Za-z]'
        elif type_setting == 'mixed':
            char_class = r'[A-Za-z0-9]'
        else:
            char_class = r'\d'  # 默认为数字
        
        # 构建正则表达式
        pattern = f'^{re.escape(prefix)}{char_class}{{{length}}}{re.escape(suffix)}$'
        self.existing_pattern = re.compile(pattern)
    
    def validate_package_code(self, code: str) -> Tuple[bool, str]:
        """验证包裹编号格式
        
        Returns:
            (is_valid, package_type): 是否有效，包裹类型('existing'/'custom'/'invalid')
        """
        if not code or not isinstance(code, str):
            return False, 'invalid'
        
        code = code.strip()
        
        if self.existing_pattern.match(code):
            return True, 'existing'
        elif self.custom_pattern.match(code):
            return True, 'custom'
        else:
            return False, 'invalid'
    
    def update_settings(self, new_settings: dict):
        """更新设置并重新生成验证模式
        
        Args:
            new_settings: 新的设置字典
        """
        self.settings.update(new_settings)
        self._update_patterns()
    
    def get_current_settings(self) -> dict:
        """获取当前设置
        
        Returns:
            当前设置字典
        """
        return self.settings.copy()
    
    def get_validation_info(self) -> str:
        """获取当前验证规则的描述信息
        
        Returns:
            验证规则描述
        """
        existing_config = self.settings.get('existing_package', self.default_settings['existing_package'])
        
        if existing_config.get('pattern'):
            return f"自定义正则表达式: {existing_config['pattern']}"
        
        length = existing_config.get('length', 13)
        type_setting = existing_config.get('type', 'digits')
        prefix = existing_config.get('prefix', '')
        suffix = existing_config.get('suffix', '')
        
        type_desc = {
            'digits': '数字',
            'letters': '字母',
            'mixed': '字母和数字'
        }.get(type_setting, '数字')
        
        desc = f"{length}位{type_desc}"
        if prefix:
            desc = f"前缀'{prefix}' + " + desc
        if suffix:
            desc = desc + f" + 后缀'{suffix}'"
        
        return desc
    
    def generate_custom_code(self, sequence: int, date_str: str = None) -> str:
        """生成自定义包裹编号
        
        Args:
            sequence: 序号
            date_str: 日期字符串，格式YYYYMMDD，默认为今天
        
        Returns:
            自定义包裹编号，格式：HDS+YYYYMMDD+XXX
        """
        if date_str is None:
            date_str = datetime.now().strftime('%Y%m%d')
        
        # 确保序号为3位数字
        sequence_str = f"{sequence:03d}"
        
        return f"HDS{date_str}{sequence_str}"
    
    def create_qr_code(self, data: str, save_path: str = None) -> Image.Image:
        """创建二维码图片
        
        Args:
            data: 要编码的数据
            save_path: 保存路径，可选
        
        Returns:
            PIL Image对象
        """
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        
        qr.add_data(data)
        qr.make(fit=True)
        
        # 创建二维码图片
        img = qr.make_image(fill_color="black", back_color="white")
        
        # 添加文字标签
        img_with_text = self._add_text_to_qr(img, data)
        
        if save_path:
            img_with_text.save(save_path)
        
        return img_with_text
    
    def _add_text_to_qr(self, qr_img: Image.Image, text: str) -> Image.Image:
        """在二维码下方添加文字标签"""
        # 确保二维码图片是RGB模式
        if qr_img.mode != 'RGB':
            qr_img = qr_img.convert('RGB')
        
        # 创建新的图片，高度增加以容纳文字
        width, height = qr_img.size
        new_height = height + 60
        new_img = Image.new('RGB', (width, new_height), 'white')
        
        # 粘贴二维码
        new_img.paste(qr_img, (0, 0))
        
        # 添加文字
        draw = ImageDraw.Draw(new_img)
        
        try:
            # 尝试使用系统字体
            font = ImageFont.truetype("arial.ttf", 16)
        except:
            # 如果没有找到字体，使用默认字体
            font = ImageFont.load_default()
        
        # 计算文字位置（居中）
        try:
            # 新版本PIL使用textbbox
            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
        except AttributeError:
            # 旧版本PIL使用textsize
            text_width, _ = draw.textsize(text, font=font)
        
        text_x = (width - text_width) // 2
        text_y = height + 10
        
        draw.text((text_x, text_y), text, fill='black', font=font)
        
        return new_img
    
    def decode_qr_from_image(self, image_path: str) -> List[str]:
        """从图片文件中解码二维码
        
        Args:
            image_path: 图片文件路径
        
        Returns:
            解码出的数据列表
        """
        try:
            # 读取图片
            image = cv2.imread(image_path)
            if image is None:
                print(f"无法读取图片: {image_path}")
                return []
            
            return self.decode_qr_from_array(image)
            
        except Exception as e:
            print(f"解码图片二维码错误: {e}")
            return []
    
    def decode_qr_from_array(self, image_array: np.ndarray) -> List[str]:
        """从图片数组中解码二维码
        
        Args:
            image_array: OpenCV图片数组
        
        Returns:
            解码出的数据列表
        """
        try:
            # 转换为灰度图
            if len(image_array.shape) == 3:
                gray = cv2.cvtColor(image_array, cv2.COLOR_BGR2GRAY)
            else:
                gray = image_array
            
            # 解码二维码
            decoded_objects = pyzbar.decode(gray)
            
            results = []
            for obj in decoded_objects:
                data = obj.data.decode('utf-8')
                results.append(data)
            
            return results
            
        except Exception as e:
            print(f"解码二维码错误: {e}")
            return []
    
    def decode_qr_from_camera(self, camera_index: int = 0) -> Optional[str]:
        """从摄像头实时解码二维码
        
        Args:
            camera_index: 摄像头索引
        
        Returns:
            解码出的数据，如果没有则返回None
        """
        try:
            cap = cv2.VideoCapture(camera_index)
            
            if not cap.isOpened():
                print("无法打开摄像头")
                return None
            
            print("摄像头已启动，请将二维码对准摄像头，按 'q' 退出")
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # 解码当前帧
                results = self.decode_qr_from_array(frame)
                
                if results:
                    # 找到二维码，返回第一个结果
                    cap.release()
                    cv2.destroyAllWindows()
                    return results[0]
                
                # 显示视频帧
                cv2.imshow('QR Code Scanner', frame)
                
                # 按 'q' 退出
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            
            cap.release()
            cv2.destroyAllWindows()
            return None
            
        except Exception as e:
            print(f"摄像头扫描错误: {e}")
            return None
    
    def batch_create_qr_codes(self, codes: List[str], output_dir: str) -> List[str]:
        """批量创建二维码
        
        Args:
            codes: 要生成的编号列表
            output_dir: 输出目录
        
        Returns:
            成功生成的文件路径列表
        """
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        success_files = []
        
        for code in codes:
            try:
                filename = f"qr_{code}.png"
                filepath = os.path.join(output_dir, filename)
                
                self.create_qr_code(code, filepath)
                success_files.append(filepath)
                
            except Exception as e:
                print(f"生成二维码失败 {code}: {e}")
        
        return success_files
    
    def is_valid_existing_code(self, code: str) -> bool:
        """检查是否为有效的现有包裹编号"""
        is_valid, package_type = self.validate_package_code(code)
        return is_valid and package_type == 'existing'
    
    def is_valid_custom_code(self, code: str) -> bool:
        """检查是否为有效的自定义包裹编号"""
        is_valid, package_type = self.validate_package_code(code)
        return is_valid and package_type == 'custom'
    
    def extract_date_from_custom_code(self, code: str) -> Optional[str]:
        """从自定义编号中提取日期
        
        Args:
            code: 自定义编号，格式HDS+YYYYMMDD+XXX
        
        Returns:
            日期字符串YYYYMMDD，如果无效则返回None
        """
        if not self.is_valid_custom_code(code):
            return None
        
        # 提取日期部分（第4到11位字符）
        return code[3:11]
    
    def extract_sequence_from_custom_code(self, code: str) -> Optional[int]:
        """从自定义编号中提取序号
        
        Args:
            code: 自定义编号，格式HDS+YYYYMMDD+XXX
        
        Returns:
            序号整数，如果无效则返回None
        """
        if not self.is_valid_custom_code(code):
            return None
        
        # 提取序号部分（最后3位字符）
        try:
            return int(code[-3:])
        except ValueError:
            return None


class QRCodeScanner:
    """二维码扫描器类，用于GUI集成"""
    
    def __init__(self, qr_handler: QRCodeHandler):
        """初始化扫描器"""
        self.qr_handler = qr_handler
        self.is_scanning = False
        self.camera = None
    
    def start_camera_scan(self, callback_func, camera_index: int = 0):
        """启动摄像头扫描（非阻塞）
        
        Args:
            callback_func: 扫描成功时的回调函数，参数为扫描结果
            camera_index: 摄像头索引
        """
        import threading
        
        def scan_thread():
            try:
                self.camera = cv2.VideoCapture(camera_index)
                if not self.camera.isOpened():
                    callback_func(None, "无法打开摄像头")
                    return
                
                self.is_scanning = True
                
                while self.is_scanning:
                    ret, frame = self.camera.read()
                    if not ret:
                        break
                    
                    results = self.qr_handler.decode_qr_from_array(frame)
                    
                    if results:
                        self.stop_camera_scan()
                        callback_func(results[0], None)
                        return
                
            except Exception as e:
                callback_func(None, f"扫描错误: {e}")
            finally:
                self.stop_camera_scan()
        
        thread = threading.Thread(target=scan_thread, daemon=True)
        thread.start()
    
    def stop_camera_scan(self):
        """停止摄像头扫描"""
        self.is_scanning = False
        if self.camera:
            self.camera.release()
            self.camera = None
        cv2.destroyAllWindows()


if __name__ == "__main__":
    # 测试二维码功能
    handler = QRCodeHandler()
    
    # 测试生成自定义编号
    custom_code = handler.generate_custom_code(1)
    print(f"生成的自定义编号: {custom_code}")
    
    # 测试验证
    is_valid, package_type = handler.validate_package_code(custom_code)
    print(f"验证结果: {is_valid}, 类型: {package_type}")
    
    # 测试生成二维码
    qr_img = handler.create_qr_code(custom_code)
    print("二维码生成完成")