import os
import sys
import subprocess
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QInputDialog, QStyleFactory,QMessageBox, QGroupBox
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont

class PortKillerTool(QMainWindow):
    """端口清理工具主窗口"""
    def __init__(self):
        super().__init__()
        self.init_ui()
    
    def init_ui(self):
        # 设置窗口基本属性
        self.setWindowTitle("端口清理工具")
        self.setGeometry(100, 100, 400, 200)
        self.setMinimumSize(QSize(300, 150))
        
        # 初始化字体，确保中文显示正常
        self.init_font()
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 创建主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # 创建功能区域
        function_group = QGroupBox("端口清理")
        function_layout = QVBoxLayout()
        
        # 添加说明文字
        info_label = QLabel("请点击按钮输入要清理的端口号")
        info_label.setFont(self.font)
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        function_layout.addWidget(info_label)
        
        # 创建按钮布局
        button_layout = QHBoxLayout()
        
        # 创建清除端口按钮
        kill_port_btn = QPushButton("清除端口占用")
        kill_port_btn.setMinimumSize(QSize(150, 40))
        kill_port_btn.setFont(self.font)
        kill_port_btn.clicked.connect(self.kill_port_process)
        
        button_layout.addStretch(1)
        button_layout.addWidget(kill_port_btn)
        button_layout.addStretch(1)
        
        function_layout.addLayout(button_layout)
        function_group.setLayout(function_layout)
        
        main_layout.addWidget(function_group)
        
        # 应用苹果风格样式
        self.apply_apple_style_sheet()
    
    def init_font(self):
        """初始化应用程序字体"""
        # 创建应用程序字体，支持中文
        self.font = QFont()
        # 尝试多种中文字体以提高兼容性
        available_fonts = ["SF Pro Display", "SF Pro Text", "Microsoft YaHei UI", "SimHei", "WenQuanYi Micro Hei", "Heiti TC", "Arial"]
        
        # 获取系统可用字体
        font_families = QFont().families()
        
        # 选择系统支持的字体
        for font_name in available_fonts:
            if font_name in font_families:
                self.font.setFamily(font_name)
                break
        
        # 设置字体大小
        self.font.setPointSize(14)
        
        # 设置全局应用程序字体
        QApplication.setFont(self.font)
    
    def apply_apple_style_sheet(self):
        """应用苹果风格的样式表"""
        style_sheet = """
        /* 窗口背景 */
        QWidget {
            background-color: #f2f2f7;
            color: #1c1c1e;
            font-size: 14px;
        }
        
        /* 按钮样式 - 苹果风格的圆角按钮 */
        QPushButton {
            background-color: #f2f2f7;
            color: #1c1c1e;
            border: 1px solid #d1d1d6;
            border-radius: 12px;
            padding: 8px 16px;
            font-weight: 500;
        }
        
        QPushButton:hover {
            background-color: #e5e5ea;
            border-color: #c7c7cc;
        }
        
        QPushButton:pressed {
            background-color: #d1d1d6;
        }
        
        QPushButton:disabled {
            background-color: #f5f5f7;
            color: #aaaaaa;
            border-color: #e5e5ea;
        }
        
        /* 输入框样式 */
        QLineEdit, QTextEdit {
            background-color: #ffffff;
            color: #1c1c1e;
            border: 1px solid #d1d1d6;
            border-radius: 12px;
            padding: 8px 12px;
        }
        
        QLineEdit:focus, QTextEdit:focus {
            border-color: #007aff;
            background-color: #ffffff;
        }
        
        /* 分组框样式 */
        QGroupBox {
            background-color: #ffffff;
            border: 1px solid #e5e5ea;
            border-radius: 12px;
            padding: 10px;
            margin: 5px;
        }
        
        QGroupBox::title {
            color: #8e8e93;
            font-weight: 500;
            subcontrol-position: top left;
            padding: 0 5px;
        }
        
        /* 苹果风格滚动条样式 - 垂直滚动条 */
        QScrollBar:vertical {
            background-color: #f2f2f7;
            width: 12px;
            margin: 0;
            border-radius: 6px;
        }
        
        QScrollBar::handle:vertical {
            background-color: #8e8e93;
            min-height: 20px;
            border-radius: 6px;
        }
        
        QScrollBar::handle:vertical:hover {
            background-color: #636366;
        }
        
        QScrollBar::handle:vertical:pressed {
            background-color: #007aff;
        }
        
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0;
            width: 0;
        }
        
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background-color: transparent;
        }
        
        /* 苹果风格滚动条样式 - 水平滚动条 */
        QScrollBar:horizontal {
            background-color: #f2f2f7;
            height: 12px;
            margin: 0;
            border-radius: 6px;
        }
        
        QScrollBar::handle:horizontal {
            background-color: #8e8e93;
            min-width: 20px;
            border-radius: 6px;
        }
        
        QScrollBar::handle:horizontal:hover {
            background-color: #636366;
        }
        
        QScrollBar::handle:horizontal:pressed {
            background-color: #007aff;
        }
        
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {
            height: 0;
            width: 0;
        }
        
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {
            background-color: transparent;
        }
        """
        
        # 应用样式表
        self.setStyleSheet(style_sheet)
    
    def kill_port_process(self):
        """清除指定端口的占用"""
        # 获取用户输入的端口号
        port, ok = QInputDialog.getInt(
            self, 
            "清除端口占用", 
            "请输入要清除的端口号:",
            value=4000,  # 默认端口号4000
            min=1, 
            max=65535, 
            step=1
        )
        
        if not ok:
            return
        
        try:
            # 执行netstat命令查找占用指定端口的进程
            netstat_cmd = f'netstat -ano | findstr :{port}'
            result = subprocess.run(
                netstat_cmd, 
                shell=True, 
                capture_output=True, 
                text=True, 
                timeout=5
            )
            
            if result.returncode != 0 or not result.stdout.strip():
                QMessageBox.information(self, "提示", f"端口 {port} 未被占用")
                return
            
            # 解析输出，提取PID
            pid = None
            lines = result.stdout.strip().split('\n')
            for line in lines:
                parts = line.strip().split()
                if len(parts) >= 5:
                    # 通常输出格式是: 协议  本地地址  外部地址  状态  PID
                    pid = parts[-1]
                    break
            
            if pid:
                # 执行taskkill命令终止进程
                taskkill_cmd = f'taskkill /F /PID {pid}'
                kill_result = subprocess.run(
                    taskkill_cmd, 
                    shell=True, 
                    capture_output=True, 
                    text=True
                )
                
                if kill_result.returncode == 0:
                    QMessageBox.information(self, "成功", f"已成功清除端口 {port} 的占用\n进程PID: {pid}")
                else:
                    QMessageBox.critical(self, "失败", f"无法终止PID为 {pid} 的进程\n错误: {kill_result.stderr}")
            else:
                QMessageBox.warning(self, "警告", "无法从命令输出中提取进程ID")
                
        except subprocess.TimeoutExpired:
            QMessageBox.warning(self, "警告", "命令执行超时")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"执行命令时出错: {str(e)}")

# 独立运行的入口
if __name__ == '__main__':
    app = QApplication(sys.argv)
    # 设置应用程序样式为Fusion，为苹果风格提供良好基础
    app.setStyle(QStyleFactory.create("Fusion"))
    window = PortKillerTool()
    window.show()
    sys.exit(app.exec())