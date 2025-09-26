import os
import sys
import subprocess
import re
import os  # 添加os模块导入
import time  # 添加time模块导入
import threading  # 添加threading模块导入
# 首先确保文件顶部导入了select模块（如果没有的话）
import sys
import subprocess
import re
import os
import time
import select  # 添加select模块导入
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QFileDialog, QLineEdit, QTextEdit, QDialog, QMessageBox, 
    QInputDialog, QGroupBox, QFormLayout, QFrame, QSplitter, QMenuBar, 
    QMenu, QStatusBar, QSizePolicy, QProgressBar, QGridLayout,QDateTimeEdit, QTableWidget, QTableWidgetItem, QHeaderView, QStyleFactory
)  # 添加QDateTimeEdit和QLineEdit到导入列表
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSettings, QSize, QDateTime, QUrl
from PyQt6.QtGui import QFont, QIcon, QColor, QPalette, QAction, QDesktopServices
from PyQt6.QtCore import QTimer

# 添加PortKillerTool的导入
from port_killer_tool import PortKillerTool

# 添加PostDialog类
class PostDialog(QDialog):
    """新建文章对话框，支持设置标题、自定义标题、日期、标签和分类"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建文章")
        self.setMinimumWidth(400)
        
        # 创建布局
        layout = QVBoxLayout(self)
        
        # 创建表单布局
        form_layout = QFormLayout()
        
        # 文章标题（必填）
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("请输入文章标题")
        form_layout.addRow("文章标题 *:", self.title_edit)
        
        # 自定义标题
        self.custom_title_edit = QLineEdit()
        self.custom_title_edit.setPlaceholderText("可选，自定义显示标题")
        form_layout.addRow("自定义标题:", self.custom_title_edit)
        
        # 日期
        self.date_edit = QDateTimeEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDateTime(QDateTime.currentDateTime())
        form_layout.addRow("日期:", self.date_edit)
        
        # 标签
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("多个标签用逗号分隔")
        form_layout.addRow("标签:", self.tags_edit)
        
        # 分类
        self.categories_edit = QLineEdit()
        self.categories_edit.setPlaceholderText("多个分类用逗号分隔")
        form_layout.addRow("分类:", self.categories_edit)
        
        # 添加表单布局到主布局
        layout.addLayout(form_layout)
        
        # 创建按钮区域
        button_layout = QHBoxLayout()
        
        # 创建取消按钮
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        
        # 创建确定按钮
        ok_btn = QPushButton("确定")
        ok_btn.clicked.connect(self.accept)
        ok_btn.setDefault(True)
        
        # 添加按钮到布局
        button_layout.addStretch()
        button_layout.addWidget(cancel_btn)
        button_layout.addWidget(ok_btn)
        
        # 添加按钮布局到主布局
        layout.addLayout(button_layout)
        
    def get_post_info(self):
        """获取用户输入的文章信息"""
        # 格式化日期为YYYY-MM-DD格式
        date_str = self.date_edit.dateTime().toString("yyyy-MM-dd")
        
        return {
            'title': self.title_edit.text().strip(),
            'custom_title': self.custom_title_edit.text().strip(),
            'date': date_str,
            'tags': self.tags_edit.text().strip(),
            'categories': self.categories_edit.text().strip()
        }

# 导入原始的HexoBlogManager类
# 确保hexo_blog_manager_pyqt6.py在同一目录下
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.append(script_dir)

# 尝试导入原始类
try:
    from hexo_blog_manager_pyqt6 import HexoBlogManager as OriginalHexoBlogManager
    from hexo_blog_manager_pyqt6 import CommandThread as OriginalCommandThread
    from hexo_blog_manager_pyqt6 import SettingsDialog
    original_imported = True
except ImportError:
    original_imported = False
    print("警告: 无法导入原始的HexoBlogManager类，将使用内置实现")

class EnhancedCommandThread(QThread):
    """增强版的命令执行线程，支持实时进度条"""
    output_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(int)
    started_signal = pyqtSignal()
    progress_updated = pyqtSignal(str, int)  # 发送进度条文本和进度值
    new_post_created = pyqtSignal(str)  # 新增信号，用于通知新文章创建完成并传递文件路径
    
    def __init__(self, command, working_dir=None):
        super().__init__()
        self.command = command
        self.working_dir = working_dir
        self.last_progress_line = ""
        self.is_progress_line = False
        self.process = None  # 保存进程引用，用于外部终止
        
    # 修改EnhancedCommandThread类的run方法，解决Windows平台select问题
    def run(self):
        self.started_signal.emit()
        try:
            # 在Windows上，使用shell=True并配置为支持ANSI颜色
            # 设置环境变量以支持颜色输出
            env = os.environ.copy()
            env["FORCE_COLOR"] = "1"  # 启用颜色输出
            
            # 使用二进制模式捕获输出，以保留ANSI转义序列
            self.process = subprocess.Popen(
                self.command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=self.working_dir,
                env=env,
                text=False,  # 二进制模式
                encoding=None,
                bufsize=0  # 禁用缓冲，确保实时输出
            )
            
            # 创建缓冲区
            self.stdout_buffer = b""
            self.stderr_buffer = b""
            self.lock = threading.Lock()  # 用于保护缓冲区的锁
            
            # 创建并启动读取stdout和stderr的线程
            stdout_thread = threading.Thread(target=self.read_stdout)
            stderr_thread = threading.Thread(target=self.read_stderr)
            
            stdout_thread.daemon = True
            stderr_thread.daemon = True
            
            stdout_thread.start()
            stderr_thread.start()
            
            # 等待进程结束
            while self.process.poll() is None:
                time.sleep(0.1)  # 避免CPU占用过高
            
            # 等待读取线程完成
            stdout_thread.join(timeout=1.0)
            stderr_thread.join(timeout=1.0)
            
            # 处理剩余的输出
            with self.lock:
                if self.stdout_buffer:
                    self.process_output_line(self.stdout_buffer)
                
                if self.stderr_buffer:
                    self.error_signal.emit(self.stderr_buffer.decode('utf-8', errors='replace'))
            
            # 发送退出码
            self.finished_signal.emit(self.process.returncode)
        except Exception as e:
            self.error_signal.emit(f"执行命令时出错: {str(e)}")
            self.finished_signal.emit(1)
    
    def read_stdout(self):
        """读取标准输出的线程函数"""
        try:
            while self.process.poll() is None:
                try:
                    # 使用非阻塞方式读取输出
                    chunk = self.process.stdout.read(4096)
                    if not chunk:
                        break
                    
                    with self.lock:
                        self.stdout_buffer += chunk
                        # 尝试分割完整的行进行处理
                        while True:
                            # 先检查是否有回车符（进度条）
                            if b'\r' in self.stdout_buffer:
                                parts = self.stdout_buffer.split(b'\r')
                                # 处理除最后一部分外的所有部分
                                for i in range(len(parts) - 1):
                                    self.process_output_line(parts[i], is_progress=True)
                                # 保存最后一部分到buffer
                                self.stdout_buffer = parts[-1]
                            # 再检查是否有换行符
                            elif b'\n' in self.stdout_buffer:
                                line, self.stdout_buffer = self.stdout_buffer.split(b'\n', 1)
                                self.process_output_line(line)
                            else:
                                # 没有可处理的完整行或进度更新，退出循环
                                break
                except IOError:
                    # 在非阻塞模式下，当没有数据可读时会抛出IOError
                    time.sleep(0.01)  # 短暂休眠，减少CPU占用
        except Exception as e:
            self.error_signal.emit(f"读取标准输出时出错: {str(e)}")
    
    def read_stderr(self):
        """读取标准错误的线程函数"""
        try:
            while self.process.poll() is None:
                try:
                    # 使用非阻塞方式读取输出
                    chunk = self.process.stderr.read(4096)
                    if not chunk:
                        break
                    
                    with self.lock:
                        self.stderr_buffer += chunk
                        # 尝试分割完整的行进行处理
                        while True:
                            # 检查是否有换行符
                            if b'\n' in self.stderr_buffer:
                                line, self.stderr_buffer = self.stderr_buffer.split(b'\n', 1)
                                self.error_signal.emit(line.decode('utf-8', errors='replace'))
                            else:
                                # 没有可处理的完整行，退出循环
                                break
                except IOError:
                    # 在非阻塞模式下，当没有数据可读时会抛出IOError
                    time.sleep(0.01)  # 短暂休眠，减少CPU占用
        except Exception as e:
            self.error_signal.emit(f"读取标准错误时出错: {str(e)}")
    
    # 其他方法保持不变
    def terminate_process(self):
        """终止正在运行的进程"""
        if self.process and self.process.poll() is None:
            try:
                # 在Windows上，使用taskkill命令终止整个进程树
                self.error_signal.emit(f"正在终止进程PID: {self.process.pid}")
                subprocess.call(f'taskkill /F /PID {self.process.pid} /T', shell=True)
                self.error_signal.emit("命令已被用户中断 (Ctrl+C)")
            except Exception as e:
                self.error_signal.emit(f"无法终止进程: {str(e)}")
        else:
            self.error_signal.emit("没有正在运行的进程可以终止")
    
    def process_output_line(self, line, is_progress=False):
        """处理单行输出，解析ANSI颜色代码和进度信息"""
        try:
            # 尝试解码为UTF-8，如果失败则使用替换错误模式
            text = line.decode('utf-8', errors='replace')
            
            # 尝试提取新创建文章的路径
            # 通常hexo new命令会输出类似：INFO  Created: F:\path\to\file.md
            if 'Created:' in text:
                # 提取文件路径
                parts = text.split('Created:')
                if len(parts) > 1:
                    file_path = parts[1].strip()
                    # 清理可能的ANSI颜色代码
                    file_path = re.sub(r'\x1b\[[0-9;]*m', '', file_path)
                    self.post_file_path = file_path
                    self.new_post_created.emit(file_path)  # 发送信号通知主窗口
            
            # 尝试提取进度信息
            progress_value = self.extract_progress(text)
            if progress_value > 0:
                # 发送进度更新信号
                self.progress_updated.emit(text, progress_value)
            elif is_progress:
                self.last_progress_line = text
                self.is_progress_line = True
                # 对于非百分比进度条，也发送更新信号
                self.progress_updated.emit(text, -1)
            else:
                # 如果之前有进度行，先发送进度行的完成版本
                if self.is_progress_line:
                    self.output_signal.emit(f"<progress_complete>{self.last_progress_line}</progress_complete>")
                    self.is_progress_line = False
                # 发送当前行
                self.output_signal.emit(text)
        except Exception as e:
            self.error_signal.emit(f"解码输出错误: {str(e)}")
    
    def extract_progress(self, text):
        """从文本中提取进度百分比"""
        # 匹配常见的进度格式，如 [12/100] 或 12%
        progress_match = re.search(r'(\d+)%', text)
        if not progress_match:
            progress_match = re.search(r'\[(\d+)\/(\d+)\]', text)
            if progress_match:
                try:
                    current = int(progress_match.group(1))
                    total = int(progress_match.group(2))
                    if total > 0:
                        return int((current / total) * 100)
                except ValueError:
                    pass
        else:
            try:
                return int(progress_match.group(1))
            except ValueError:
                pass
        
        # 检查是否包含hexo生成过程中的进度符号
        if any(char in text for char in ['█', '=', '>']):
            # 简单估算进度，实际应用中可以根据具体命令输出格式优化
            if 'Files loaded' in text or 'Processing file' in text:
                return -1  # 表示正在处理，但无法确定具体进度
        
        return 0

class HexoBlogManagerWithProgress(QMainWindow):
    """带有动态进度条的Hexo博客管理器"""
    # 修改HexoBlogManagerWithProgress类的__init__方法
    def __init__(self):
        super().__init__()
        self.blog_dir = ""
        self.settings = {
            'new_post_cmd': 'hexo new "{title}"',
            'clean_cmd': 'hexo clean',
            'deploy_cmd': 'hexo deploy',
            'generate_cmd': 'hexo generate'
        }
        self.command_thread = None  # 命令线程
        self.terminate_thread = None  # 终止操作的线程
        self.last_new_post_path = None  # 保存最后创建的文章路径
        self.is_new_post_command = False  # 标记当前命令是否为创建新文章的命令
        
        # 初始化应用字体
        self.init_font()
        self.init_apple_style()
        
        # 先初始化UI，创建所有组件
        self.init_ui()
        
        # 然后再加载配置，这样才能正确更新UI
        self.load_config()
        
        # 加载完配置后更新UI状态
        self.update_ui_state()
    def init_apple_style(self):
        """初始化苹果风格的UI"""
        # 设置窗口样式
        self.setStyle(QStyleFactory.create("Fusion"))
        
        # 创建全局调色板
        palette = QPalette()
        
        # 苹果风格的柔和颜色
        palette.setColor(QPalette.ColorRole.Window, QColor(242, 242, 247))  # 浅灰色背景
        palette.setColor(QPalette.ColorRole.WindowText, QColor(28, 28, 30))  # 深灰色文字
        palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))  # 白色基础色
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(242, 242, 247))  # 交替行背景色
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 255))  # 工具提示背景
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(28, 28, 30))  # 工具提示文字
        palette.setColor(QPalette.ColorRole.Text, QColor(28, 28, 30))  # 普通文字颜色
        palette.setColor(QPalette.ColorRole.Button, QColor(242, 242, 247))  # 按钮背景
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(28, 28, 30))  # 按钮文字
        palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 122, 255))  # 高亮颜色（蓝色）
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))  # 高亮文字
        
        # 应用调色板
        self.setPalette(palette)
        
        # 添加一些苹果风格特有的设置
        self.setWindowTitle("HexoDeployPlus")
        self.setMinimumSize(QSize(800, 650))  # 苹果风格偏好较大的窗口
        
        # 应用全局样式表，实现苹果风格的细节
        self.apply_apple_style_sheet()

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
        
        /* 表格样式 */
        QTableWidget {
            background-color: #ffffff;
            border: 1px solid #e5e5ea;
            border-radius: 12px;
            gridline-color: #e5e5ea;
        }
        
        QTableWidget::item {
            padding: 8px;
            border: none;
        }
        
        QTableWidget::item:selected {
            background-color: #007aff;
            color: #ffffff;
        }
        
        /* 进度条样式 */
        QProgressBar {
            background-color: #e5e5ea;
            border-radius: 8px;
            text-align: center;
            height: 20px;
        }
        
        QProgressBar::chunk {
            background-color: #007aff;
            border-radius: 8px;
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

    def init_font(self):
        """初始化应用程序字体"""
        # 创建应用程序字体，支持中文
        self.font = QFont()
        # 尝试多种字体以提高兼容性
        apple_fonts = ["SF Pro Display", "SF Pro", "Helvetica Neue", "Helvetica", "Microsoft YaHei UI", "SimHei"]
        # 获取系统可用字体
        font_families = QFont().families()
        
        # 选择系统支持的字体
        for font_name in apple_fonts:
            if font_name in font_families:
                self.font.setFamily(font_name)
                break
        
        # 设置字体大小和属性
        self.font.setPointSize(11)
        self.font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        
        # 设置全局应用程序字体
        QApplication.setFont(self.font)
        self.setFont(self.font)  # 为当前窗口设置字体
    def show_port_killer(self):
        """显示端口清理工具窗口"""
        self.port_killer_window = PortKillerTool()
        self.port_killer_window.show()
    def init_ui(self):
        # 设置窗口基本属性
        self.setWindowTitle("HexoDelopyPLus")
        self.setGeometry(100, 100, 800, 650)  # 稍微增加高度以容纳进度条
        
        # 添加应用图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hexo.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        # 设置窗口最小尺寸
        self.setMinimumSize(QSize(600, 550))  # 稍微增加最小高度
        
        # 创建菜单栏
        self.create_menu_bar()
        
        # 创建状态栏
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("就绪")
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        # 设置布局间距
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # 创建目录选择区域
        dir_group = QGroupBox("博客目录")
        dir_layout = QHBoxLayout()
        
        self.dir_label = QLabel("未选择博客目录")
        self.dir_label.setWordWrap(True)
        self.dir_label.setFont(self.font)
        
        select_dir_btn = QPushButton("选择目录")
        select_dir_btn.setMinimumSize(QSize(100, 35))
        select_dir_btn.setFont(self.font)
        select_dir_btn.clicked.connect(self.select_blog_dir)
        
        dir_layout.addWidget(self.dir_label, 1)  # 让标签占据大部分空间
        dir_layout.addWidget(select_dir_btn)
        
        dir_group.setLayout(dir_layout)
        
        # 创建功能按钮区域
        btn_group = QGroupBox("功能操作")
        btn_layout = QHBoxLayout()
        
        # 创建按钮
        self.new_post_btn = QPushButton("新建文章✍🏿")
        self.generate_btn = QPushButton("生成并启动本地服务🔗")
        self.deploy_btn = QPushButton("一键部署🆗")
        self.settings_btn = QPushButton("设置🔧")
        self.show_posts_btn = QPushButton("显示文章🖥️")
        self.delete_post_btn = QPushButton("操作文章🍴")  # 添加这行来初始化删除按钮
        
        # 设置按钮样式和尺寸
        buttons = [self.new_post_btn, self.generate_btn, self.deploy_btn, self.settings_btn, self.show_posts_btn, self.delete_post_btn]
        for btn in buttons:
            btn.setMinimumSize(QSize(100, 35))
            btn.setFont(self.font)
            # 设置按钮大小策略，使其可以适当扩展
            btn.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
        
        # 添加简洁清新风格的按钮样式
        button_style = """QPushButton {
            background-color: #f0f0f5;
            color: #333333;
            border: 1px solid #d1d1d6;
            border-radius: 8px;
            padding: 8px 16px;
            font-size: 14px;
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
        }"""

        for btn in buttons:
            btn.setStyleSheet(button_style)
        
        # 连接按钮信号和槽
        self.new_post_btn.clicked.connect(self.new_post)
        self.generate_btn.clicked.connect(self.generate)
        self.deploy_btn.clicked.connect(self.deploy)
        self.settings_btn.clicked.connect(self.open_settings)
        self.show_posts_btn.clicked.connect(self.show_posts)
        self.delete_post_btn.clicked.connect(self.delete_post)  # 确保添加这行来连接信号
        
        # 将按钮添加到布局
        for btn in buttons:
            btn_layout.addWidget(btn)
        
        btn_group.setLayout(btn_layout)
        
        # 创建进度条区域
        self.progress_group = QGroupBox("实时进度")
        self.progress_layout = QVBoxLayout()
        
        # 创建进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFont(self.font)
        self.progress_bar.hide()  # 初始隐藏
        
        # 创建进度文本标签
        self.progress_label = QLabel("")
        self.progress_label.setWordWrap(True)
        self.progress_label.setFont(self.font)
        self.progress_label.hide()  # 初始隐藏
        
        self.progress_layout.addWidget(self.progress_label)
        self.progress_layout.addWidget(self.progress_bar)
        self.progress_group.setLayout(self.progress_layout)
        
        # 命令输出区域
        output_group = QGroupBox("命令输出")
        output_layout = QVBoxLayout()
        
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        
        # 设置输出文本字体
        self.output_text.setFont(self.font)
        # 设置字体大小
        self.output_text.setFontPointSize(9)  # 确保字体大小设置正确
        
        output_layout.addWidget(self.output_text)
        output_group.setLayout(output_layout)
        
        # 添加所有组件到主布局
        main_layout.addWidget(dir_group)
        main_layout.addWidget(btn_group)
        main_layout.addWidget(self.progress_group)  # 添加进度条区域
        main_layout.addWidget(output_group, 1)  # 让输出区域占据剩余空间
        
        # 初始化禁用功能按钮，直到选择了博客目录
        self.update_ui_state()
    
    # 修改create_menu_bar方法，在工具菜单中添加终止命令选项
    def create_menu_bar(self):
        # 创建菜单栏
        menubar = self.menuBar()



        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        # 选择目录动作
        select_dir_action = QAction("选择博客目录", self)
        select_dir_action.triggered.connect(self.select_blog_dir)
        file_menu.addAction(select_dir_action)
        
        # 退出动作
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 工具菜单
        tools_menu = menubar.addMenu("工具")
        
        # 新建文章动作
        new_post_action = QAction("新建文章", self)
        new_post_action.triggered.connect(self.new_post)
        tools_menu.addAction(new_post_action)
        
        # 生成静态文件动作
        generate_action = QAction("生成静态文件", self)
        generate_action.triggered.connect(self.generate)
        tools_menu.addAction(generate_action)
        
        # 一键部署动作
        deploy_action = QAction("一键部署", self)
        deploy_action.triggered.connect(self.deploy)
        tools_menu.addAction(deploy_action)
        
        # 设置菜单
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self.open_settings)
        tools_menu.addAction(settings_action)
        
        # 添加显示文章菜单项
        show_posts_action = QAction("显示文章", self)
        show_posts_action.triggered.connect(self.show_posts)
        tools_menu.addAction(show_posts_action)
        
        # 添加终止命令菜单项
        terminate_action = QAction("终止命令", self)
        terminate_action.setShortcut("Ctrl+C")  # 设置快捷键
        terminate_action.triggered.connect(self.terminate_command)
        tools_menu.addAction(terminate_action)
        
        # 添加清除输出动作
        clear_output_action = QAction("清除输出", self)
        clear_output_action.setShortcut("Ctrl+F")
        clear_output_action.triggered.connect(self.clear_output)
        tools_menu.addAction(clear_output_action)

        # 添加清除端口占用菜单项
        kill_port_action = QAction("清除端口占用", self)
        kill_port_action.triggered.connect(self.show_port_killer)
        tools_menu.addAction(kill_port_action)

        about_menu = menubar.addMenu("关于我")
        about_action = QAction("传送门", self)
        about_action.triggered.connect(self.open_blog)
        about_menu.addAction(about_action)
    def open_blog(self):
        """打开博客网页"""
        url = QUrl("http://017328.xyz")
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(self, "打开失败", "无法打开博客网页，请手动访问: https://017328.xyz")
    def select_blog_dir(self):
        """选择博客目录"""
        dir_path = QFileDialog.getExistingDirectory(self, "选择博客目录")
        if dir_path:
            self.blog_dir = dir_path
            self.dir_label.setText(self.blog_dir)
            self.save_config()
            self.update_ui_state()
            self.append_output(f"已选择博客目录: {self.blog_dir}")
    
    def new_post(self):
        """创建新文章"""
        if not self.validate_blog_dir():
            return
        
        # 使用新的对话框替代原来的QInputDialog
        dialog = PostDialog(self)
        if dialog.exec():
            post_info = dialog.get_post_info()
            
            # 验证标题是否为空
            if not post_info['title']:
                QMessageBox.warning(self, "警告", "文章标题不能为空")
                return
            
            # 构建命令
            cmd = f'hexo new "{post_info['title']}"'  # 基础命令
            
            # 添加自定义标题参数
            if post_info['custom_title']:
                cmd += f' --title "{post_info['custom_title']}"'  # 注意这里是使用外部引号
            
            # 添加日期参数
            if post_info['date']:
                cmd += f' --date "{post_info['date']}"'  # 注意这里是使用外部引号
            
            # 添加标签参数
            if post_info['tags']:
                cmd += f' --tags "{post_info['tags']}"'  # 注意这里是使用外部引号
            
            # 添加分类参数
            if post_info['categories']:
                cmd += f' --categories "{post_info['categories']}"'  # 注意这里是使用外部引号
            
            # 标记这是一个创建新文章的命令
            self.is_new_post_command = True
            
            # 执行命令
            self.run_command(cmd)
    
    def generate(self):
        """生成静态文件"""
        if not self.validate_blog_dir():
            return
        
        self.run_command(self.settings['generate_cmd'])
    
    def deploy(self):
        """一键部署博客"""
        if not self.validate_blog_dir():
            return
        
        # 先清理再部署
        deploy_cmd = f"{self.settings['clean_cmd']} && {self.settings['deploy_cmd']}"
        self.run_command(deploy_cmd)
    
    def show_posts(self):
        """显示所有文章列表"""
        if not self.validate_blog_dir():
            return
        
        # 执行hexo list post命令
        self.run_command("hexo list post")

    def delete_post(self):
        """删除文章功能"""
        if not self.validate_blog_dir():
            return
        
        # 创建删除文章对话框
        dialog = DeletePostDialog(self)
        dialog.exec()
    
    def open_settings(self):
        """打开设置对话框"""
        settings_dialog = SettingsDialog(self, self.settings)
        settings_dialog.exec()
    
    def run_command(self, command, is_new_post=True):
        """在后台线程中执行命令"""
        # 验证目录
        if not self.validate_blog_dir():
            return
        
        # 重置进度条（但不隐藏）
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_label.setText(f"正在执行: {command}")
        # 立即显示进度条
        self.progress_bar.show()
        self.progress_label.show()
        
        # 标记是否为创建新文章的命令
        self.is_new_post_command = is_new_post
        self.last_new_post_path = None
        
        # 清除之前的输出
        self.clear_output()
        
        # 禁用按钮，防止重复点击
        self.disable_buttons(True)
        
        # 创建命令执行线程
        self.command_thread = EnhancedCommandThread(command, self.blog_dir)
        
        # 连接信号和槽
        self.command_thread.output_signal.connect(self.append_output)
        self.command_thread.error_signal.connect(self.append_error)
        self.command_thread.finished_signal.connect(self.on_command_finished)
        self.command_thread.started_signal.connect(lambda: self.statusBar.showMessage("执行中..."))
        self.command_thread.progress_updated.connect(self.on_progress_updated)
        # 连接新文章创建信号
        self.command_thread.new_post_created.connect(self.on_new_post_created)
        self.command_thread.start()
    
    def append_output(self, text, output_type="normal"):
        """向输出区域添加文本，并可指定输出类型"""
        # 处理进度条更新
        if text.startswith("<progress_complete>") and text.endswith("</progress_complete>"):
            # 移除进度条标记
            progress_text = text[20:-21]
            # 解析ANSI颜色代码并显示进度条完成版本
            self._append_text_with_ansi(progress_text)
            return
        
        # 特别处理部署完成的消息
        if "INFO  Deploy done: git" in text:
            # 当检测到部署完成消息时，将进度条设置为100%
            if not self.progress_bar.isVisible():
                self.progress_bar.show()
                self.progress_label.show()
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
            self.progress_label.setText("部署完成")
        
        # 检查是否包含ANSI转义序列
        if '\x1b[' in text:
            self._append_text_with_ansi(text)
        else:
            # 使用现有的颜色映射逻辑
            # 保存当前文本颜色
            current_color = self.output_text.textColor()
            
            # 根据输出类型设置不同颜色
            color_map = {
                "normal": QColor(0, 0, 0),      # 黑色
                "success": QColor(0, 128, 0),   # 绿色
                "error": QColor(255, 0, 0),     # 红色
                "warning": QColor(255, 140, 0), # 橙色
                "info": QColor(0, 0, 255)       # 蓝色
            }
            
            # 设置文本颜色
            self.output_text.setTextColor(color_map.get(output_type, QColor(0, 0, 0)))
            
            # 添加文本，不使用append以避免自动换行问题
            self.output_text.insertPlainText(text + '\n')
            
            # 恢复原始文本颜色
            self.output_text.setTextColor(current_color)
        
        # 自动滚动到底部
        self.output_text.verticalScrollBar().setValue(
            self.output_text.verticalScrollBar().maximum()
        )
    
    def _append_text_with_ansi(self, text):
        """解析ANSI颜色代码并在QTextEdit中显示彩色文本"""
        # ANSI颜色代码映射到Qt颜色
        ansi_color_map = {
            30: QColor(0, 0, 0),       # 黑色
            31: QColor(255, 0, 0),     # 红色
            32: QColor(0, 128, 0),     # 绿色
            33: QColor(255, 140, 0),   # 黄色/橙色
            34: QColor(0, 0, 255),     # 蓝色
            35: QColor(128, 0, 128),   # 洋红色
            36: QColor(0, 128, 128),   # 青色
            37: QColor(192, 192, 192), # 浅灰色
            90: QColor(128, 128, 128), # 深灰色
            91: QColor(255, 105, 180), # 浅红色
            92: QColor(0, 255, 0),     # 浅绿色
            93: QColor(255, 255, 0),   # 浅黄色
            94: QColor(173, 216, 230), # 浅蓝色
            95: QColor(218, 112, 214), # 浅洋红色
            96: QColor(0, 255, 255),   # 浅青色
            97: QColor(255, 255, 255)  # 白色
        }
        
        # 保存当前文本颜色
        current_color = self.output_text.textColor()
        
        # 分割文本和ANSI转义序列
        parts = re.split(r'(\x1b\[[0-9;]*m)', text)
        
        # 处理每个部分
        for part in parts:
            if part.startswith('\x1b[') and part.endswith('m'):
                # 提取颜色代码
                code_str = part[2:-1]
                if code_str == '0':  # 重置颜色
                    self.output_text.setTextColor(current_color)
                else:
                    try:
                        # 解析颜色代码
                        codes = [int(c) for c in code_str.split(';') if c]
                        # 寻找文本颜色代码
                        for code in codes:
                            if code in ansi_color_map:
                                self.output_text.setTextColor(ansi_color_map[code])
                                break
                    except ValueError:
                        pass  # 忽略无效的颜色代码
            else:
                # 普通文本，直接追加，不自动添加换行符
                self.output_text.insertPlainText(part)
        
        # 确保行末有换行符
        if text and not text.endswith('\n'):
            self.output_text.insertPlainText('\n')
        
        # 恢复原始文本颜色
        self.output_text.setTextColor(current_color)
    
    def append_error(self, text):
        """向输出区域添加错误文本，并保留原始颜色信息"""
        # 不再使用append_output强制设置为红色，而是直接使用_append_text_with_ansi处理
        # 这样可以保留stderr输出中的ANSI颜色代码
        self._append_text_with_ansi(text)
    
        # 自动滚动到底部
        self.output_text.verticalScrollBar().setValue(
            self.output_text.verticalScrollBar().maximum()
        )
    
    def on_new_post_created(self, file_path):
        """处理新文章创建完成的信号"""
        # 保存文件路径，供命令完成后使用
        self.last_new_post_path = file_path

    def on_command_finished(self, exit_code):
        """命令执行完成后的处理"""
        # 确保进度条可见
        if not self.progress_bar.isVisible():
            self.progress_bar.show()
            self.progress_label.show()
        
        # 更新进度条为完成状态
        self.progress_bar.setRange(0, 100)
        if exit_code == 0:
            self.progress_bar.setValue(100)
            self.progress_label.setText("命令执行成功")
        else:
            self.progress_bar.setValue(0)
            self.progress_label.setText("命令执行失败")
        
        self.append_output("=" * 60)
        if exit_code == 0:
            self.append_output("命令执行成功", "success")
            self.statusBar.showMessage("命令执行成功")
            
            # 如果是创建新文章的命令并且成功执行，尝试打开文件
            if self.is_new_post_command:
                self.is_new_post_command = False  # 重置标记
                
                if self.last_new_post_path and os.path.exists(self.last_new_post_path):
                    try:
                        # 使用系统默认应用打开文件
                        if sys.platform.startswith('win'):
                            # Windows平台
                            os.startfile(self.last_new_post_path)
                        elif sys.platform.startswith('darwin'):
                            # macOS平台
                            subprocess.run(['open', self.last_new_post_path])
                        else:
                            # Linux平台
                            subprocess.run(['xdg-open', self.last_new_post_path])
                        
                        self.append_output(f"已自动打开文件: {self.last_new_post_path}", "info")
                    except Exception as e:
                        self.append_output(f"无法自动打开文件: {str(e)}", "error")
                elif self.last_new_post_path:
                    self.append_output(f"创建的文件不存在: {self.last_new_post_path}", "warning")
        else:
            self.append_output(f"命令执行失败，退出码: {exit_code}", "error")
            self.statusBar.showMessage("命令执行失败")
            
            # 如果是创建新文章的命令但执行失败，重置标记
            if self.is_new_post_command:
                self.is_new_post_command = False
        
        # 启用所有功能按钮
        self.disable_buttons(False)
        
        # 延迟隐藏进度条，让用户看到完成状态（2秒后）
        QTimer.singleShot(2000, self.reset_progress)
    
    def on_progress_updated(self, progress_text, progress_value):
        """处理进度更新"""
        # 更新进度文本
        # 清理ANSI颜色代码，只显示纯文本
        clean_text = re.sub(r'\x1b\[[0-9;]*m', '', progress_text)
        self.progress_label.setText(clean_text)
        
        # 更新进度条值
        if progress_value > 0:
            self.progress_bar.setValue(progress_value)
        elif progress_value == -1:
            # 如果没有具体进度值，设置为繁忙模式
            self.progress_bar.setRange(0, 0)
    
    def reset_progress(self):
        """重置进度条"""
        self.progress_bar.hide()
        self.progress_label.hide()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_label.setText("")
    
    def validate_blog_dir(self):
        """验证博客目录是否有效"""
        if not self.blog_dir or not os.path.exists(self.blog_dir):
            QMessageBox.warning(self, "警告", "请先选择有效的博客目录")
            return False
        return True
    
    def update_ui_state(self):
        """根据当前状态更新UI"""
        is_valid_dir = bool(self.blog_dir and os.path.exists(self.blog_dir))
        self.new_post_btn.setEnabled(is_valid_dir)
        self.generate_btn.setEnabled(is_valid_dir)
        self.deploy_btn.setEnabled(is_valid_dir)
        self.show_posts_btn.setEnabled(is_valid_dir)
        self.delete_post_btn.setEnabled(is_valid_dir)
    
    def disable_buttons(self, disable=True):
        """禁用或启用所有功能按钮"""
        self.new_post_btn.setDisabled(disable)
        self.generate_btn.setDisabled(disable)
        self.deploy_btn.setDisabled(disable)
        self.settings_btn.setDisabled(disable)
        self.show_posts_btn.setDisabled(disable)
        self.delete_post_btn.setDisabled(disable)
    
    def keyPressEvent(self, event):
        """捕获键盘事件，处理快捷键"""
        # 检查是否按下了Ctrl+C组合键（终止命令）
        if event.key() == Qt.Key.Key_C and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.terminate_command()
        # 检查是否按下了Ctrl+F组合键（清除输出）
        elif event.key() == Qt.Key.Key_F and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.clear_output()
        else:
            # 调用父类方法处理其他按键事件
            super().keyPressEvent(event)
    
    def terminate_command(self):
        """终止正在执行的命令"""
        if self.command_thread and self.command_thread.isRunning():
            # 立即显示终止提示
            self.append_output("正在终止命令...", "warning")
            # 立即禁用按钮以防止重复操作
            self.disable_buttons(True)
            # 在线程中异步执行终止操作
            self.command_thread.terminate_process()
        else:
            QMessageBox.information(self, "提示", "当前没有正在执行的命令")
    
    def clear_output(self):
        """清除输出区域"""
        self.output_text.clear()
        self.append_output("输出区域已清除", "info")
    
    def load_config(self):
        """从配置文件加载设置"""
        try:
            settings = QSettings("HexoBlogManager", "HexoBlogManager")
            self.blog_dir = settings.value("blog_dir", "")
            if self.blog_dir:
                self.dir_label.setText(self.blog_dir)
            
            # 加载命令设置
            for key in ['new_post_cmd', 'clean_cmd', 'deploy_cmd', 'generate_cmd']:
                value = settings.value(f"commands/{key}")
                if value:
                    self.settings[key] = value
        except Exception as e:
            self.append_output(f"加载配置失败: {str(e)}", "error")
    
    def save_config(self):
        """保存博客目录到配置文件"""
        try:
            settings = QSettings("HexoBlogManager", "HexoBlogManager")
            settings.setValue("blog_dir", self.blog_dir)
        except Exception as e:
            self.append_output(f"保存配置失败: {str(e)}", "error")
    
    def save_settings(self):
        """保存命令设置到配置文件"""
        try:
            settings = QSettings("HexoBlogManager", "HexoBlogManager")
            for key, value in self.settings.items():
                settings.setValue(f"commands/{key}", value)
        except Exception as e:
            self.append_output(f"保存设置失败: {str(e)}", "error")

# 如果无法导入原始类，提供一个内置的SettingsDialog实现
if not original_imported:
    class SettingsDialog(QDialog):
        """设置对话框"""
        def __init__(self, parent=None, settings=None):
            super().__init__(parent)
            self.parent = parent
            self.settings = settings or {}
            
            # 设置对话框为模态
            self.setModal(True)
            # 设置窗口标题
            self.setWindowTitle("设置")
            # 设置窗口大小和位置
            self.resize(450, 320)
            # 设置窗口最小尺寸
            self.setMinimumSize(QSize(400, 300))
            # 如果有父窗口，则居中显示
            if parent:
                self.move(parent.rect().center() - self.rect().center())
            
            # 初始化UI
            self.init_ui()
            self.load_settings()
        
        def init_ui(self):
            # 设置字体
            font = QFont()
            available_fonts = ["Microsoft YaHei UI", "SimHei", "WenQuanYi Micro Hei", "Heiti TC", "Arial"]
            font_families = font.families()
            for font_name in available_fonts:
                if font_name in font_families:
                    font.setFamily(font_name)
                    break
            font.setPointSize(9)
            self.setFont(font)
            
            # 创建主布局
            main_layout = QVBoxLayout()
            main_layout.setContentsMargins(20, 20, 20, 20)  # 设置外边距
            main_layout.setSpacing(15)  # 设置组件间距
            
            # 命令设置分组
            cmd_group = QGroupBox("Hexo命令设置")
            cmd_group.setFont(font)  # 设置组标题字体
            cmd_layout = QFormLayout()
            cmd_layout.setSpacing(10)  # 设置表单间距
            
            self.new_post_cmd = QLineEdit()
            self.clean_cmd = QLineEdit()
            self.deploy_cmd = QLineEdit()
            self.generate_cmd = QLineEdit()
            
            # 为所有输入框设置字体和最小宽度
            for line_edit in [self.new_post_cmd, self.clean_cmd, self.deploy_cmd, self.generate_cmd]:
                line_edit.setFont(font)
                line_edit.setMinimumWidth(250)
            
            # 添加标签和输入框到表单布局
            cmd_layout.addRow("创建文章命令:", self.new_post_cmd)
            cmd_layout.addRow("清理命令:", self.clean_cmd)
            cmd_layout.addRow("部署命令:", self.deploy_cmd)
            cmd_layout.addRow("生成命令:", self.generate_cmd)
            
            cmd_group.setLayout(cmd_layout)
            
            # 按钮布局
            btn_layout = QHBoxLayout()
            btn_layout.setSpacing(10)
            btn_layout.setContentsMargins(0, 5, 0, 0)
            
            # 占位符，将按钮推到右侧
            btn_layout.addStretch(1)
            
            save_btn = QPushButton("保存")
            cancel_btn = QPushButton("取消")
            
            # 设置按钮样式和尺寸
            for btn in [save_btn, cancel_btn]:
                btn.setMinimumSize(QSize(80, 35))
                btn.setFont(font)
                btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            
            save_btn.clicked.connect(self.save_settings)
            cancel_btn.clicked.connect(self.close)
            
            btn_layout.addWidget(save_btn)
            btn_layout.addWidget(cancel_btn)
            
            main_layout.addWidget(cmd_group)
            main_layout.addLayout(btn_layout)
            
            self.setLayout(main_layout)
        
        def load_settings(self):
            # 加载当前设置
            self.new_post_cmd.setText(self.settings.get('new_post_cmd', 'hexo new "{title}"'))
            self.clean_cmd.setText(self.settings.get('clean_cmd', 'hexo clean'))
            self.deploy_cmd.setText(self.settings.get('deploy_cmd', 'hexo deploy'))
            self.generate_cmd.setText(self.settings.get('generate_cmd', 'hexo generate'))
        
        def save_settings(self):
            # 保存设置到父窗口
            self.settings['new_post_cmd'] = self.new_post_cmd.text()
            self.settings['clean_cmd'] = self.clean_cmd.text()
            self.settings['deploy_cmd'] = self.deploy_cmd.text()
            self.settings['generate_cmd'] = self.generate_cmd.text()
            
            # 通知父窗口保存设置
            if self.parent:
                self.parent.save_settings()
            
            # 显示保存成功的消息
            QMessageBox.information(self, "成功", "设置已保存")
            self.close()

# 主函数
class DeletePostDialog(QDialog):
    """删除文章对话框，显示文章列表并支持删除操作"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("删除文章")
        self.setMinimumWidth(700)
        self.setMinimumHeight(500)
        self.parent = parent
        
        # 创建布局
        layout = QVBoxLayout(self)
        
        # 创建表格视图
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(3)
        self.table_widget.setHorizontalHeaderLabels(["文件名", "大小", "修改日期"])
        
        # 设置表格样式
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_widget.setAlternatingRowColors(True)
        # 设置上下文菜单策略，启用右键菜单
        self.table_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table_widget.customContextMenuRequested.connect(self.show_context_menu)
        # 添加表格到布局
        layout.addWidget(self.table_widget)
        
        # 创建按钮区域
        button_layout = QHBoxLayout()
        
        # 创建刷新按钮
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self.load_posts)
        
        # 创建删除按钮
        delete_btn = QPushButton("删除所选")
        delete_btn.clicked.connect(self.delete_selected)
        # 添加打开所选按钮
        open_selected_btn = QPushButton("打开所选")
        open_selected_btn.clicked.connect(self.open_selected)
        # 创建关闭按钮
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        
        # 添加按钮到布局
        button_layout.addWidget(refresh_btn)
        button_layout.addStretch()
        button_layout.addWidget(delete_btn)
        button_layout.addWidget(close_btn)
        button_layout.addWidget(open_selected_btn)
        
        # 添加按钮布局到主布局
        layout.addLayout(button_layout)
        
        # 加载文章列表
        self.load_posts()
    def show_context_menu(self, position):
        """显示右键菜单"""
        # 获取当前选中的项
        selected_items = self.table_widget.selectedItems()
        if not selected_items:
            return
        
        # 获取当前单元格的行
        item = self.table_widget.itemAt(position)
        if not item:
            return
        
        # 创建右键菜单
        menu = QMenu()
        
        # 添加"打开"菜单项
        open_action = QAction("打开文件", self)
        open_action.triggered.connect(lambda: self.open_file(item.row()))
        menu.addAction(open_action)
        
        # 显示菜单在鼠标位置
        menu.exec(self.table_widget.mapToGlobal(position))
    def open_selected(self):
        """打开所有选中的md文件"""
        selected_items = self.table_widget.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "提示", "请先选择要打开的文章")
            return
        
        selected_rows = set()
        for item in selected_items:
            selected_rows.add(item.row())
        
        # 对每一行执行打开操作
        for row in sorted(selected_rows):
            self.open_file(row)
        
        # 显示操作结果
        if len(selected_rows) == 1:
            QMessageBox.information(self, "提示", "已打开选中的文章")
        else:
            QMessageBox.information(self, "提示", f"已打开选中的 {len(selected_rows)} 篇文章")
    def open_file(self, row):
        """打开选中的md文件"""
        try:
            file_item = self.table_widget.item(row, 0)
            file_path = file_item.data(Qt.ItemDataRole.UserRole)
            
            if not file_path or not os.path.exists(file_path):
                QMessageBox.warning(self, "警告", "文件不存在")
                return
            
            # 使用系统默认应用打开文件
            if sys.platform.startswith('win'):
                # Windows平台
                os.startfile(file_path)
            elif sys.platform.startswith('darwin'):
                # macOS平台
                subprocess.run(['open', file_path])
            else:
                # Linux平台
                subprocess.run(['xdg-open', file_path])
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"打开文件失败: {str(e)}")
    
    def load_posts(self):
        """加载文章列表"""
        # 清空表格
        self.table_widget.setRowCount(0)
        
        # 检查文章目录
        posts_dir = os.path.join("G:", "myblog", "source", "_posts")
        if not os.path.exists(posts_dir):
            QMessageBox.warning(self, "警告", f"文章目录不存在: {posts_dir}")
            return
        
        try:
            # 获取所有md文件
            md_files = []
            for file in os.listdir(posts_dir):
                if file.lower().endswith(".md"):
                    file_path = os.path.join(posts_dir, file)
                    md_files.append(file_path)
            
            # 按修改时间排序（最新的在前）
            md_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
            
            # 添加到表格
            for file_path in md_files:
                file_name = os.path.basename(file_path)
                file_size = os.path.getsize(file_path)
                file_size_str = f"{file_size} B"
                if file_size > 1024:
                    file_size_str = f"{file_size/1024:.2f} KB"
                if file_size > 1048576:
                    file_size_str = f"{file_size/1048576:.2f} MB"
                
                # 获取修改时间
                modify_time = os.path.getmtime(file_path)
                modify_time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(modify_time))
                
                # 添加到表格
                row = self.table_widget.rowCount()
                self.table_widget.insertRow(row)
                
                # 文件名项
                name_item = QTableWidgetItem(file_name)
                name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                name_item.setData(Qt.ItemDataRole.UserRole, file_path)
                self.table_widget.setItem(row, 0, name_item)
                
                # 文件大小项
                size_item = QTableWidgetItem(file_size_str)
                size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                size_item.setFlags(size_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_widget.setItem(row, 1, size_item)
                
                # 修改日期项
                date_item = QTableWidgetItem(modify_time_str)
                date_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                date_item.setFlags(date_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_widget.setItem(row, 2, date_item)
                
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载文章列表失败: {str(e)}")
            
    def delete_selected(self):
        """删除选中的文章"""
        selected_items = self.table_widget.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "提示", "请先选择要删除的文章")
            return
        
        selected_rows = set()
        for item in selected_items:
            selected_rows.add(item.row())
        
        count = len(selected_rows)
        reply = QMessageBox.question(
            self, "确认删除", 
            f"确定要删除选中的{count}篇文章及其相关文件夹吗？此操作不可撤销！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, 
            QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        deleted_count = 0
        failed_count = 0
        failed_files = []
        
        for row in sorted(selected_rows, reverse=True):
            file_item = self.table_widget.item(row, 0)
            file_path = file_item.data(Qt.ItemDataRole.UserRole)
            file_name = os.path.basename(file_path)
            
            try:
                folder_name = os.path.splitext(file_name)[0]
                posts_dir = os.path.dirname(file_path)
                folder_path = os.path.join(posts_dir, folder_name)
                
                if os.path.exists(file_path):
                    os.remove(file_path)
                    
                if os.path.exists(folder_path) and os.path.isdir(folder_path):
                    import shutil
                    shutil.rmtree(folder_path)
                
                self.table_widget.removeRow(row)
                deleted_count += 1
                
            except Exception as e:
                failed_count += 1
                failed_files.append(f"{file_name}: {str(e)}")
        
        if failed_count == 0:
            QMessageBox.information(self, "成功", f"成功删除{deleted_count}篇文章")
        else:
            message = f"删除结果：成功{deleted_count}篇，失败{failed_count}篇\n\n失败列表：\n" + "\n".join(failed_files)
            QMessageBox.warning(self, "部分失败", message)

if __name__ == "__main__":
    # 设置环境变量以确保中文显示正常
    os.environ["QT_FONT_DPI"] = "96"  # 防止字体过小
    os.environ["QT_SCALE_FACTOR"] = "1"  # 防止缩放问题
    
    # 允许高DPI缩放
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    
    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle(QStyleFactory.create("Fusion"))
    
    # 应用苹果风格调色板
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(242, 242, 247))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(28, 28, 30))
    palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(242, 242, 247))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(28, 28, 30))
    palette.setColor(QPalette.ColorRole.Text, QColor(28, 28, 30))
    palette.setColor(QPalette.ColorRole.Button, QColor(242, 242, 247))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(28, 28, 30))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 122, 255))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)
    
    # 创建并显示主窗口
    window = HexoBlogManagerWithProgress()
    window.show()
    
    # 运行应用程序
    sys.exit(app.exec())