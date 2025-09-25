#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
板式家具打包管理系统 - 语音助手模块
提供语音提示功能，支持扫描成功等状态播报
"""

import pyttsx3
import threading
from typing import Optional, Dict, Any, List
import queue
import time
import json
import os
import subprocess
import sys

class VoiceAssistant:
    """语音助手类"""
    
    def __init__(self):
        """初始化语音引擎"""
        self.engine = None
        self.is_enabled = False  # 默认禁用，成功初始化后启用
        self.silent_mode = False  # 静默模式
        self.voice_queue = queue.Queue(maxsize=10)
        self.worker_thread = None
        self.is_running = False
        self.init_attempts = 0
        self.max_init_attempts = 3
        
        # 语音配置
        self.voice_config = {
            'rate': 150,        # 语速
            'volume': 0.8,      # 音量
            'voice_index': 0    # 语音索引
        }
        
        # 预定义语音消息
        self.messages = {
            'scan_success': "扫描成功",
            'scan_error': "扫描失败",
            'duplicate_package': "包裹重复",
            'tray_full': "托盘已满",
            'tray_created': "托盘创建成功",
            'package_added': "包裹添加成功",
            'package_moved': "包裹移动成功",
            'invalid_code': "无效编号",
            'system_ready': "系统就绪",
            'operation_complete': "操作完成",
            'error_occurred': "发生错误",
            'custom_code_generated': "自定义编号生成成功",
            'select_package_first': "请先选择包裹",
            'select_tray_first': "请先选择托盘",
            'tray_empty': "托盘为空",
            'no_operation_to_undo': "没有可撤销的操作",
            'operation_not_supported': "该操作暂不支持"
        }
        
        self._safe_init_engine()
        self._start_worker()
    
    def _safe_init_engine(self):
        """安全地初始化语音引擎"""
        self.init_attempts += 1
        
        if self.init_attempts > self.max_init_attempts:
            print(f"语音引擎初始化已尝试{self.max_init_attempts}次，启用静默模式")
            self.silent_mode = True
            self.is_enabled = False
            return
        
        try:
            print(f"第{self.init_attempts}次尝试初始化语音引擎...")
            self._init_engine()
            
            if self.engine and self.is_enabled:
                print("语音引擎初始化成功")
                self.silent_mode = False
            else:
                print(f"语音引擎初始化失败（第{self.init_attempts}次）")
                if self.init_attempts >= self.max_init_attempts:
                    print("达到最大尝试次数，启用静默模式")
                    self.silent_mode = True
                    self.is_enabled = False
                    
        except Exception as e:
            print(f"语音引擎初始化异常（第{self.init_attempts}次）: {e}")
            if self.init_attempts >= self.max_init_attempts:
                print("达到最大尝试次数，启用静默模式")
                self.silent_mode = True
                self.is_enabled = False
    
    def _init_engine(self):
        """初始化TTS引擎"""
        # Windows系统优先尝试的引擎列表
        init_methods = [
            ('SAPI5引擎', self._init_sapi5),
            ('默认引擎', self._init_default),
            ('备用SAPI5', self._init_sapi5_fallback),
        ]
        
        for method_name, init_func in init_methods:
            try:
                print(f"尝试初始化{method_name}...")
                if init_func():
                    print(f"{method_name}初始化成功")
                    self.is_enabled = True
                    return
                else:
                    print(f"{method_name}初始化失败")
                    
            except Exception as e:
                print(f"{method_name}初始化异常: {e}")
                continue
        
        # 所有方法都失败了
        print("所有语音引擎初始化方法都失败，语音功能将被禁用")
        self.engine = None
        self.is_enabled = False
    
    def _init_sapi5(self) -> bool:
        """初始化SAPI5引擎"""
        # 方法1: 尝试通过pyttsx3初始化SAPI5
        try:
            print("尝试pyttsx3 SAPI5引擎...")
            self.engine = pyttsx3.init('sapi5')
            if self.engine:
                self._configure_pyttsx3_engine()
                print("pyttsx3 SAPI5引擎初始化成功")
                return True
        except Exception as e:
            print(f"pyttsx3 SAPI5初始化失败: {e}")
        
        # 方法2: 尝试使用win32com直接创建SAPI引擎
        try:
            print("尝试win32com SAPI5引擎...")
            import win32com.client
            
            self.engine = win32com.client.Dispatch("SAPI.SpVoice")
            
            if self.engine:
                # 设置语音属性
                self.engine.Rate = 0  # SAPI5的语速范围是-10到10
                self.engine.Volume = 80  # SAPI5的音量范围是0到100
                
                # 创建pyttsx3包装器以保持接口一致性
                self._create_pyttsx3_wrapper()
                print("win32com SAPI5引擎初始化成功")
                return True
                
        except ImportError:
            print("win32com模块未安装，尝试自动安装...")
            if self._install_win32com():
                # 重新尝试导入和初始化
                try:
                    import win32com.client
                    self.engine = win32com.client.Dispatch("SAPI.SpVoice")
                    if self.engine:
                        self.engine.Rate = 0
                        self.engine.Volume = 80
                        self._create_pyttsx3_wrapper()
                        print("win32com安装后SAPI5引擎初始化成功")
                        return True
                except Exception as e:
                    print(f"win32com安装后初始化仍失败: {e}")
        except Exception as e:
            print(f"SAPI5直接初始化失败: {e}")
        
        # 方法3: 尝试使用系统命令行TTS作为备用
        try:
            print("尝试系统命令行TTS备用方案...")
            # 测试PowerShell TTS命令
            import subprocess
            test_cmd = ['powershell', '-Command', 'Add-Type -AssemblyName System.Speech; $speak = New-Object System.Speech.Synthesis.SpeechSynthesizer; $speak.Speak("测试")']
            result = subprocess.run(test_cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                # 创建一个简单的命令行TTS包装器
                self.engine = "powershell_tts"
                print("PowerShell TTS备用方案初始化成功")
                return True
        except Exception as e:
            print(f"PowerShell TTS备用方案失败: {e}")
        
        return False
    
    def _install_win32com(self) -> bool:
        """自动安装win32com模块"""
        try:
            print("正在安装pywin32模块...")
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "pywin32"],
                capture_output=True,
                text=True,
                timeout=120  # 2分钟超时
            )
            
            if result.returncode == 0:
                print("pywin32模块安装成功")
                # 运行post-install脚本
                try:
                    subprocess.run(
                        [sys.executable, "-m", "pywin32_postinstall", "-install"],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    print("pywin32 post-install完成")
                except Exception as e:
                    print(f"pywin32 post-install失败，但可能不影响使用: {e}")
                
                return True
            else:
                print(f"pywin32模块安装失败: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            print("pywin32模块安装超时")
            return False
        except Exception as e:
            print(f"安装pywin32模块时发生错误: {e}")
            return False
    
    def _init_default(self) -> bool:
        """初始化默认引擎"""
        # 尝试多种引擎类型
        engines_to_try = [None, 'sapi5', 'espeak', 'nsss']
        
        for engine_name in engines_to_try:
            try:
                print(f"尝试初始化引擎: {engine_name or '默认'}")
                if engine_name:
                    self.engine = pyttsx3.init(engine_name)
                else:
                    self.engine = pyttsx3.init()
                    
                if self.engine:
                    self._configure_pyttsx3_engine()
                    print(f"引擎 {engine_name or '默认'} 初始化成功")
                    return True
            except Exception as e:
                print(f"引擎 {engine_name or '默认'} 初始化失败: {e}")
                continue
        
        return False
    
    def _init_sapi5_fallback(self) -> bool:
        """SAPI5备用初始化方法"""
        try:
            # 尝试强制指定SAPI5驱动
            self.engine = pyttsx3.init(driverName='sapi5')
            if self.engine:
                self._configure_pyttsx3_engine()
                return True
        except Exception as e:
            print(f"SAPI5备用方法失败: {e}")
        
        return False
    
    def _configure_pyttsx3_engine(self):
        """配置pyttsx3引擎"""
        try:
            # 设置语音属性
            self.engine.setProperty('rate', self.voice_config['rate'])
            self.engine.setProperty('volume', self.voice_config['volume'])
            
            # 获取并设置中文语音（如果可用）
            voices = self.engine.getProperty('voices')
            if voices:
                # 优先选择中文语音
                chinese_voice = None
                for voice in voices:
                    if voice and hasattr(voice, 'languages'):
                        if any('zh' in lang.lower() or 'chinese' in lang.lower() 
                               for lang in voice.languages if lang):
                            chinese_voice = voice
                            break
                    elif voice and hasattr(voice, 'name'):
                        if any(keyword in voice.name.lower() 
                               for keyword in ['chinese', 'zh', '中文', 'mandarin']):
                            chinese_voice = voice
                            break
                
                if chinese_voice:
                    self.engine.setProperty('voice', chinese_voice.id)
                    print(f"已设置中文语音: {chinese_voice.name}")
                elif len(voices) > self.voice_config['voice_index']:
                    self.engine.setProperty('voice', voices[self.voice_config['voice_index']].id)
                    print(f"已设置语音: {voices[self.voice_config['voice_index']].name}")
            
        except Exception as e:
            print(f"引擎配置失败，使用默认设置: {e}")
    
    def _create_pyttsx3_wrapper(self):
        """为win32com引擎创建pyttsx3兼容的包装器"""
        class SAPI5Wrapper:
            def __init__(self, sapi_engine):
                self.sapi_engine = sapi_engine
                self._is_speaking = False
            
            def say(self, text):
                try:
                    self.sapi_engine.Speak(text, 1)  # 异步播放
                    self._is_speaking = True
                except Exception as e:
                    print(f"SAPI5播放失败: {e}")
            
            def runAndWait(self):
                try:
                    # 等待播放完成
                    import time
                    while self.sapi_engine.Status.RunningState == 2:  # 2表示正在播放
                        time.sleep(0.1)
                    self._is_speaking = False
                except Exception as e:
                    print(f"SAPI5等待失败: {e}")
            
            def stop(self):
                try:
                    self.sapi_engine.Speak("", 3)  # 3表示立即停止
                    self._is_speaking = False
                except Exception as e:
                    print(f"SAPI5停止失败: {e}")
            
            def setProperty(self, name, value):
                try:
                    if name == 'rate':
                        # 将pyttsx3的语速(50-300)转换为SAPI5的语速(-10到10)
                        sapi_rate = max(-10, min(10, (value - 150) // 15))
                        self.sapi_engine.Rate = sapi_rate
                    elif name == 'volume':
                        # 将pyttsx3的音量(0.0-1.0)转换为SAPI5的音量(0-100)
                        sapi_volume = int(value * 100)
                        self.sapi_engine.Volume = max(0, min(100, sapi_volume))
                except Exception as e:
                    print(f"SAPI5属性设置失败: {e}")
            
            def getProperty(self, name):
                if name == 'voices':
                    return []  # 简化处理，返回空列表
                return None
        
        # 如果当前引擎是win32com对象，包装它
        if hasattr(self.engine, 'Speak'):
            self.engine = SAPI5Wrapper(self.engine)
    
    def _start_worker(self):
        """启动语音播放工作线程"""
        if self.worker_thread and self.worker_thread.is_alive():
            return
        
        self.is_running = True
        self.worker_thread = threading.Thread(target=self._voice_worker, daemon=True)
        self.worker_thread.start()
    
    def _voice_worker(self):
        """语音播放工作线程"""
        while self.is_running:
            try:
                # 从队列获取语音任务，超时1秒
                voice_task = self.voice_queue.get(timeout=1)
                
                if voice_task is None:  # 停止信号
                    break
                
                if self.is_enabled and self.engine:
                    text = voice_task.get('text', '')
                    priority = voice_task.get('priority', 'normal')
                    
                    if text:
                        self._speak_text(text)
                
                self.voice_queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"语音播放错误: {e}")
    
    def _speak_text(self, text: str):
        """播放文本语音"""
        if not self.engine or not self.is_enabled:
            return
        
        try:
            # 检查文本是否为空
            if not text or not text.strip():
                return
            
            # 限制文本长度，避免过长的文本导致问题
            if len(text) > 500:
                text = text[:500] + "..."
            
            # 如果使用PowerShell TTS备用方案
            if self.engine == "powershell_tts":
                self._speak_with_powershell(text)
                return
            
            # 停止当前播放
            try:
                self.engine.stop()
            except:
                pass  # 忽略停止错误
            
            # 尝试播放语音
            self.engine.say(text)
            
            # 使用简化的播放机制
            try:
                self.engine.runAndWait()
            except Exception as e:
                print(f"语音播放runAndWait失败: {e}")
                # 如果runAndWait失败，尝试异步播放
                try:
                    import threading
                    def async_play():
                        try:
                            time.sleep(len(text) * 0.1)  # 根据文本长度估算播放时间
                        except:
                            pass
                    threading.Thread(target=async_play, daemon=True).start()
                except:
                    pass
            
            print(f"语音播放: {text}")
            
        except Exception as e:
            print(f"语音播放失败: {e}")
            # 尝试重新初始化引擎
            self._reinit_engine_if_needed()
    
    def _reinit_engine_if_needed(self):
        """在需要时重新初始化引擎"""
        try:
            # 标记当前引擎为不可用
            self.engine = None
            
            # 尝试重新初始化
            print("尝试重新初始化语音引擎...")
            self._init_engine()
            
            if self.engine:
                print("语音引擎重新初始化成功")
            else:
                print("语音引擎重新初始化失败，语音功能已禁用")
                self.is_enabled = False
                
        except Exception as e:
            print(f"重新初始化语音引擎失败: {e}")
            self.engine = None
            self.is_enabled = False
    
    def speak(self, text: str, priority: str = 'normal'):
        """添加语音播放任务
        
        Args:
            text: 要播放的文本
            priority: 优先级 ('high', 'normal', 'low')
        """
        # 如果处于静默模式，只打印不播放
        if self.silent_mode:
            print(f"[静默模式] 语音: {text}")
            return
        
        # 如果语音功能被禁用，尝试重新启用（但不超过最大尝试次数）
        if not self.is_enabled:
            if self.init_attempts < self.max_init_attempts:
                if not self._try_reenable():
                    print(f"[语音禁用] {text}")
                    return
            else:
                print(f"[语音禁用] {text}")
                return
        
        # 检查引擎是否可用
        if not self.engine:
            print(f"[语音引擎不可用] {text}")
            return
        
        voice_task = {
            'text': text,
            'priority': priority,
            'timestamp': time.time()
        }
        
        try:
            # 高优先级任务清空队列
            if priority == 'high':
                self._clear_queue()
            
            self.voice_queue.put(voice_task, timeout=1)
            
        except queue.Full:
            print(f"[语音队列已满] 跳过播放: {text}")
        except Exception as e:
            print(f"[语音任务添加失败] {text}: {e}")
    
    def _try_reenable(self) -> bool:
        """尝试重新启用语音功能"""
        try:
            if self.init_attempts >= self.max_init_attempts:
                return False
            
            print("尝试重新启用语音功能...")
            self._safe_init_engine()
            
            if self.engine and self.is_enabled and not self.silent_mode:
                print("语音功能重新启用成功")
                return True
            else:
                return False
                
        except Exception as e:
            print(f"重新启用语音功能时发生错误: {e}")
            return False
    
    def speak_message(self, message_key: str, **kwargs):
        """播放预定义消息
        
        Args:
            message_key: 消息键值
            **kwargs: 额外参数，用于格式化消息
        """
        if message_key in self.messages:
            text = self.messages[message_key]
            
            # 支持消息格式化
            if kwargs:
                try:
                    text = text.format(**kwargs)
                except KeyError:
                    pass  # 如果格式化失败，使用原始文本
            
            self.speak(text)
        else:
            print(f"未找到消息键值: {message_key}")
    
    def speak_scan_success(self, package_code: str, tray_code: str):
        """播放扫描成功消息"""
        text = f"扫描成功，包裹 {package_code} 已添加到托盘 {tray_code}"
        self.speak(text, priority='high')
    
    def speak_scan_error(self, error_msg: str = None):
        """播放扫描错误消息"""
        if error_msg:
            text = f"扫描失败，{error_msg}"
        else:
            text = "扫描失败，请重试"
        self.speak(text, priority='high')
    
    def speak_duplicate_package(self, package_code: str):
        """播放包裹重复消息"""
        text = f"包裹 {package_code} 已存在，请检查"
        self.speak(text, priority='high')
    
    def speak_tray_full(self, tray_code: str):
        """播放托盘已满消息"""
        text = f"托盘 {tray_code} 已满，请选择其他托盘"
        self.speak(text, priority='high')
    
    def speak_tray_created(self, tray_code: str):
        """播放托盘创建成功消息"""
        text = f"托盘 {tray_code} 创建成功"
        self.speak(text)
    
    def speak_package_moved(self, package_code: str, old_tray: str, new_tray: str):
        """播放包裹移动成功消息"""
        text = f"包裹 {package_code} 已从托盘 {old_tray} 移动到托盘 {new_tray}"
        self.speak(text)
    
    def speak_custom_code_generated(self, custom_code: str):
        """播放自定义编号生成成功消息"""
        text = f"自定义编号 {custom_code} 生成成功"
        self.speak(text)
    
    def speak_operation_complete(self, operation: str):
        """播放操作完成消息"""
        text = f"{operation}完成"
        self.speak(text)
    
    def speak_system_status(self, status: str):
        """播放系统状态消息"""
        status_messages = {
            'ready': '系统就绪',
            'busy': '系统忙碌',
            'error': '系统错误',
            'offline': '系统离线'
        }
        
        text = status_messages.get(status, f"系统状态：{status}")
        self.speak(text)
    
    def _clear_queue(self):
        """清空语音队列"""
        while not self.voice_queue.empty():
            try:
                self.voice_queue.get_nowait()
                self.voice_queue.task_done()
            except queue.Empty:
                break
    
    def set_enabled(self, enabled: bool):
        """启用/禁用语音功能"""
        self.is_enabled = enabled
        if not enabled:
            self._clear_queue()
    
    def is_voice_enabled(self) -> bool:
        """检查语音功能是否启用"""
        return self.is_enabled and self.engine is not None
    
    def set_voice_config(self, config: Dict[str, Any]):
        """设置语音配置"""
        if not self.engine:
            return
        
        try:
            if 'rate' in config:
                self.voice_config['rate'] = config['rate']
                self.engine.setProperty('rate', config['rate'])
            
            if 'volume' in config:
                self.voice_config['volume'] = config['volume']
                self.engine.setProperty('volume', config['volume'])
            
            if 'voice_index' in config:
                voices = self.engine.getProperty('voices')
                if voices and len(voices) > config['voice_index']:
                    self.voice_config['voice_index'] = config['voice_index']
                    self.engine.setProperty('voice', voices[config['voice_index']].id)
            
            print("语音配置更新成功")
            
        except Exception as e:
            print(f"语音配置更新失败: {e}")
    
    def get_available_voices(self) -> List[Dict[str, str]]:
        """获取可用语音列表"""
        if not self.engine:
            return []
        
        try:
            voices = self.engine.getProperty('voices')
            voice_list = []
            
            for i, voice in enumerate(voices):
                voice_info = {
                    'index': i,
                    'id': voice.id,
                    'name': voice.name,
                    'language': getattr(voice, 'languages', ['unknown'])[0] if hasattr(voice, 'languages') else 'unknown'
                }
                voice_list.append(voice_info)
            
            return voice_list
            
        except Exception as e:
            print(f"获取语音列表失败: {e}")
            return []
    
    def test_voice(self, text: str = "这是语音测试"):
        """测试语音功能"""
        self.speak(text, priority='high')
    
    def enable_silent_mode(self):
        """启用静默模式"""
        self.silent_mode = True
        print("语音功能已切换到静默模式")
    
    def disable_silent_mode(self):
        """禁用静默模式"""
        self.silent_mode = False
        if not self.is_enabled:
            self._try_reenable()
        print("语音功能已退出静默模式")
    
    def toggle_silent_mode(self):
        """切换静默模式"""
        if self.silent_mode:
            self.disable_silent_mode()
        else:
            self.enable_silent_mode()
    
    def get_status(self) -> dict:
        """获取语音助手状态"""
        return {
            'enabled': self.is_enabled,
            'silent_mode': self.silent_mode,
            'engine_available': self.engine is not None,
            'init_attempts': self.init_attempts,
            'max_attempts': self.max_init_attempts,
            'queue_size': self.voice_queue.qsize() if self.voice_queue else 0
        }
    
    def reset_init_attempts(self):
        """重置初始化尝试次数"""
        self.init_attempts = 0
        self.silent_mode = False
        print("已重置语音引擎初始化尝试次数")
    
    def stop(self):
        """停止语音助手"""
        self.is_running = False
        
        # 发送停止信号
        try:
            self.voice_queue.put(None, timeout=1)
        except queue.Full:
            pass
        
        # 等待工作线程结束
        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=2)
        
        # 停止语音引擎
        if self.engine:
            try:
                self.engine.stop()
            except:
                pass
    
    def __del__(self):
        """析构函数"""
        self.stop()


class VoiceConfig:
    """语音配置管理类"""
    
    def __init__(self):
        """初始化配置"""
        self.default_config = {
            'enabled': True,
            'rate': 150,
            'volume': 0.8,
            'voice_index': 0,
            'auto_announce': True,  # 自动播报
            'priority_mode': True   # 优先级模式
        }
        
        self.current_config = self.default_config.copy()
    
    def load_config(self, config_dict: Dict[str, Any]):
        """加载配置"""
        for key, value in config_dict.items():
            if key in self.default_config:
                self.current_config[key] = value
    
    def get_config(self) -> Dict[str, Any]:
        """获取当前配置"""
        return self.current_config.copy()
    
    def update_config(self, key: str, value: Any):
        """更新单个配置项"""
        if key in self.default_config:
            self.current_config[key] = value
    
    def reset_to_default(self):
        """重置为默认配置"""
        self.current_config = self.default_config.copy()
    
    def _speak_with_powershell(self, text: str):
        """使用PowerShell TTS播放语音"""
        try:
            # 转义特殊字符
            escaped_text = text.replace('"', '""').replace("'", "''")
            
            # 构建PowerShell命令
            cmd = [
                'powershell', '-Command',
                f'Add-Type -AssemblyName System.Speech; '
                f'$speak = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                f'$speak.Rate = {max(-10, min(10, (self.voice_config["rate"] - 150) // 15))}; '
                f'$speak.Volume = {int(self.voice_config["volume"] * 100)}; '
                f'$speak.Speak("{escaped_text}")'
            ]
            
            # 异步执行命令
            import subprocess
            import threading
            
            def run_powershell():
                try:
                    subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                except Exception as e:
                    print(f"PowerShell TTS执行失败: {e}")
            
            # 在后台线程中执行
            thread = threading.Thread(target=run_powershell, daemon=True)
            thread.start()
            
            print(f"PowerShell TTS播放: {text}")
            
        except Exception as e:
            print(f"PowerShell TTS播放失败: {e}")


if __name__ == "__main__":
    # 测试语音功能
    voice = VoiceAssistant()
    
    print("测试语音功能...")
    voice.test_voice()
    
    # 测试预定义消息
    voice.speak_message('system_ready')
    
    # 测试自定义消息
    voice.speak_scan_success("2508087554643", "T001")
    
    # 等待播放完成
    time.sleep(3)
    
    print("语音测试完成")
    voice.stop()