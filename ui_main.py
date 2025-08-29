import sys
import os
import csv
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QPushButton, QListWidget, 
                             QTextEdit, QFileDialog, QLabel, QProgressBar, QVBoxLayout, QWidget, QLineEdit)
from PyQt5.QtCore import QThread, pyqtSignal, QMutex, QWaitCondition
from pynput.mouse import Listener as MouseListener
from pynput.keyboard import Controller, Key
import time
import random
from datetime import datetime


# Worker thread để thực hiện tự động nhập liệu
class WorkerThread(QThread):
    update_progress = pyqtSignal(int)
    update_log = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    update_current_index = pyqtSignal(int)

    def __init__(self, csv_data=None, start_index=0, current_date=None, parent=None):
        super().__init__(parent)
        self.csv_data = csv_data
        self.start_index = start_index
        self.running = True
        self.keyboard = Controller()
        self._is_running = True
        self._pause = False
        self._lock = QMutex()
        self._wait_condition = QWaitCondition()
        self.input_date = current_date
        
        # Load ky_tu_tinh mapping
        self.ky_tu_tinh_map = self.load_ky_tu_tinh_mapping()

    def load_ky_tu_tinh_mapping(self):
        """Load mapping ký tự tỉnh từ file JSON"""
        try:
            with open('data/ky_tu_tinh.json', 'r', encoding='utf-8') as file:
                data = json.load(file)
                mapping = {}
                for item in data:
                    for key, value in item.items():
                        mapping[key] = value
                return mapping
        except Exception as e:
            print(f"Lỗi load ky_tu_tinh.json: {str(e)}")
            return {}

    def get_ky_tu_tinh(self, tinh_name):
        """Lấy ký tự tỉnh từ tên tỉnh"""
        if not tinh_name:
            return ""
        
        # Tìm kiếm chính xác
        if tinh_name in self.ky_tu_tinh_map:
            return self.ky_tu_tinh_map[tinh_name]
        
        # Tìm kiếm gần đúng
        for key, value in self.ky_tu_tinh_map.items():
            if tinh_name.lower() in key.lower() or key.lower() in tinh_name.lower():
                return value
        
        return ""

    def get_first_value(self, row_data, keys):
        """Lấy giá trị đầu tiên không rỗng/không 'null' theo danh sách key"""
        for key in keys:
            value = row_data.get(key, "")
            if value is None:
                continue
            s = str(value).strip()
            if s and s.lower() != "null":
                return s
        return ""

    def pause(self):
        """Tạm dừng thread"""
        self._lock.lock()
        self._pause = True
        self._lock.unlock()

    def resume(self):
        """Tiếp tục thread"""
        self._lock.lock()
        self._pause = False
        self._lock.unlock()

    def stop(self):
        """Dừng thread"""
        self._lock.lock()
        self._is_running = False
        self._pause = False
        self._lock.unlock()
        self.wait()

    def is_running(self):
        """Kiểm tra thread có đang chạy không"""
        self._lock.lock()
        is_running = self._is_running
        self._lock.unlock()
        return is_running

    def vietnamese_to_telex(self, text):
        """Chuyển đổi tiếng Việt sang telex"""
        telex_map = {
            'à': 'af', 'á': 'as', 'ả': 'ar', 'ã': 'ax', 'ạ': 'aj',
            'è': 'ef', 'é': 'es', 'ẻ': 'er', 'ẽ': 'ex', 'ẹ': 'ej',
            'ì': 'if', 'í': 'is', 'ỉ': 'ir', 'ĩ': 'ix', 'ị': 'ij',
            'ò': 'of', 'ó': 'os', 'ỏ': 'or', 'õ': 'ox', 'ọ': 'oj',
            'ù': 'uf', 'ú': 'us', 'ủ': 'ur', 'ũ': 'ux', 'ụ': 'uj',
            'ỳ': 'yf', 'ý': 'ys', 'ỷ': 'yr', 'ỹ': 'yx', 'ỵ': 'yj',
            'ă': 'aw', 'ằ': 'awf', 'ắ': 'aws', 'ẳ': 'awr', 'ẵ': 'awx', 'ặ': 'awj',
            'â': 'aa', 'ầ': 'aaf', 'ấ': 'aas', 'ẩ': 'aar', 'ẫ': 'aax', 'ậ': 'aaj',
            'ê': 'ee', 'ề': 'eef', 'ế': 'ees', 'ể': 'eer', 'ễ': 'eex', 'ệ': 'eej',
            'ô': 'oo', 'ồ': 'oof', 'ố': 'oos', 'ổ': 'oor', 'ỗ': 'oox', 'ộ': 'ooj',
            'ơ': 'ow', 'ờ': 'owf', 'ớ': 'ows', 'ở': 'owr', 'ỡ': 'owx', 'ợ': 'owj',
            'ư': 'uw', 'ừ': 'uwf', 'ứ': 'uws', 'ử': 'uwr', 'ữ': 'uwx', 'ự': 'uwj',
            'đ': 'dd'
        }
        unaccented_map = {
            'à': 'a', 'á': 'a', 'ả': 'a', 'ã': 'a', 'ạ': 'a',
            'è': 'e', 'é': 'e', 'ẻ': 'e', 'ẽ': 'e', 'ẹ': 'e',
            'ì': 'i', 'í': 'i', 'ỉ': 'i', 'ĩ': 'i', 'ị': 'i',
            'ò': 'o', 'ó': 'o', 'ỏ': 'o', 'õ': 'o', 'ọ': 'o',
            'ù': 'u', 'ú': 'u', 'ủ': 'u', 'ũ': 'u', 'ụ': 'u',
            'ỳ': 'y', 'ý': 'y', 'ỷ': 'y', 'ỹ': 'y', 'ỵ': 'y',
            'ă': 'a', 'ằ': 'a', 'ắ': 'a', 'ẳ': 'a', 'ẵ': 'a', 'ặ': 'a',
            'â': 'a', 'ầ': 'a', 'ấ': 'a', 'ẩ': 'a', 'ẫ': 'a', 'ậ': 'a',
            'ê': 'e', 'ề': 'e', 'ế': 'e', 'ể': 'e', 'ễ': 'e', 'ệ': 'e',
            'ô': 'o', 'ồ': 'o', 'ố': 'o', 'ổ': 'o', 'ỗ': 'o', 'ộ': 'o',
            'ơ': 'o', 'ờ': 'o', 'ớ': 'o', 'ở': 'o', 'ỡ': 'o', 'ợ': 'o',
            'ư': 'u', 'ừ': 'u', 'ứ': 'u', 'ử': 'u', 'ữ': 'u', 'ự': 'u',
            'đ': 'd'
        }
        result = ""
        for char in text.lower():
            if char in telex_map:
                result += telex_map[char]
            elif char in unaccented_map:
                result += unaccented_map[char]
            else:
                result += char
        return result

    def type_text(self, text):
        """Gõ text với độ trễ ngẫu nhiên"""
        for char in text:
            if not self.is_running():
                return
            
            delay = 0.25 + (random.random() * 0.1)
            
            self.keyboard.press(char)
            self.keyboard.release(char)
            
            if not self.is_running():
                return
            time.sleep(delay)

    def press_tab(self):
        """Nhấn phím Tab"""
        if not self.is_running():
            return
        self.keyboard.press(Key.tab)
        self.keyboard.release(Key.tab)
        time.sleep(0.15)

    def press_enter(self):
        """Nhấn phím Enter"""
        if not self.is_running():
            return
        self.keyboard.press(Key.enter)
        self.keyboard.release(Key.enter)
        time.sleep(0.1)

    def convert_date_format(self, date_str):
        """Chuyển đổi định dạng ngày từ DD/MM/YYYY sang DDMMYYYY"""
        try:
            if not date_str:
                return ""
            # Xử lý các định dạng ngày khác nhau
            if '/' in date_str:
                parts = date_str.split('/')
                if len(parts) == 3:
                    day, month, year = parts
                    return f"{day.zfill(2)}{month.zfill(2)}{year}"
            elif '-' in date_str:
                parts = date_str.split('-')
                if len(parts) == 3:
                    year, month, day = parts
                    return f"{day.zfill(2)}{month.zfill(2)}{year}"
            return date_str
        except:
            return date_str

    def prepare_form_data(self, row_data, current_date):
        """Chuẩn bị dữ liệu form từ CSV"""
        # Mapping các trường từ CSV (ưu tiên cấu trúc như customers-5.csv, có fallback cho cấu trúc cũ)
        document_number = self.get_first_value(row_data, ['\ufeffdocument_number'])
        full_name = self.get_first_value(row_data, ['full_name'])
        gender = self.get_first_value(row_data, ['gender'])
        day_of_birth = self.get_first_value(row_data, ['day_of_birth'])
        province_new = self.get_first_value(row_data, ['province_new'])
        card_id = self.get_first_value(row_data, ['id_card_number', 'card_id', 'id_card'])
        card_created_at = self.get_first_value(row_data, ['card_created_at'])
        card_province = self.get_first_value(row_data, ['place_of_birth', 'card_province', 'province_new'])
        full_address = self.get_first_value(row_data, ['address', 'full_address'])
        commune_new = self.get_first_value(row_data, ['commune_new'])
        if not full_address:
            parts_source = [
                self.get_first_value(row_data, ['village']),
                self.get_first_value(row_data, ['commune_new']),
                province_new
            ]
            full_address = ", ".join([p for p in parts_source if p])

        # Chuyển đổi giới tính
        gioi_tinh = "M" if gender.lower() == "nam" else "F"
        
        # Chuyển đổi định dạng ngày
        ngay_sinh = self.convert_date_format(day_of_birth)
        ngay_cccd = self.convert_date_format(card_created_at)
        
        # Lấy ký tự tỉnh từ mapping
        ky_tu_tinh = self.get_ky_tu_tinh(card_province)
        if not ky_tu_tinh:
            ky_tu_tinh = self.get_ky_tu_tinh(province_new)
        
        # Xử lý địa chỉ
        address_parts = [part.strip() for part in full_address.split(',') if part.strip()]
        if len(address_parts) >= 3:
            dia_chi = address_parts[0]
            quan_huyen = address_parts[1] if len(address_parts) > 1 else ""
            tinh = address_parts[-1]
        else:
            dia_chi = full_address
            quan_huyen = ""
            tinh = province_new
        print("so cong van", document_number)
        # Tạo form data theo thứ tự nhập
        form = [
            {"text": document_number, "tab": True, "enter": None},
            {"text": self.vietnamese_to_telex(full_name), "tab": True, "enter": None},
            {"text": gioi_tinh, "tab": True, "enter": None},
            {"text": ngay_sinh, "tab": None, "enter": None},
            {"text": "D", "tab": True, "enter": None},
            {"text": ky_tu_tinh, "tab": True, "enter": None},  # Ký tự nơi sinh
            {"text": "1", "tab": True, "enter": None},
            {"text": "8", "tab": True, "enter": None},
            {"text": card_id, "tab": True if len(card_id) < 11 else None, "enter": None},
            {"text": ngay_cccd, "tab": None, "enter": None},
            {"text": ky_tu_tinh, "tab": True, "enter": None},  # Ký tự tỉnh
            {"text": ky_tu_tinh, "tab": True, "enter": None},  # Ký tự tỉnh
            {"text": "", "tab": True, "enter": None},  # Mã huyện (để trống)
            {"text": "", "tab": True, "enter": None},  # Mã xã (để trống)
            {"text": self.vietnamese_to_telex(f"{dia_chi}, {commune_new}, {province_new}"), "tab": True, "enter": None},
            {"text": "", "tab": True, "enter": None},
            {"text": "1", "tab": True, "enter": None},
            {"text": "2", "tab": True, "enter": None},
            {"text": self.vietnamese_to_telex("tự do"), "tab": True, "enter": None},
            {"text": "", "tab": True, "enter": None},
            {"text": "", "tab": True, "enter": None},
            {"text": "", "tab": True, "enter": None},
            {"text": "", "tab": True, "enter": None},
            {"text": current_date, "tab": None, "enter": True}
        ]
        return form

    def run(self):
        """Chạy thread chính"""
        try:
            self._run_typing_mode()
        except Exception as e:
            self.error.emit(f"Lỗi trong quá trình xử lý: {str(e)}")
        finally:
            self.finished.emit()

    def _run_typing_mode(self):
        """Xử lý chế độ nhập liệu"""
        try:
            if not self.csv_data:
                self.error.emit("Không có dữ liệu CSV để xử lý!")
                return

            # Sử dụng ngày nhập từ UI nếu có, ngược lại mặc định hôm nay
            if self.input_date:
                current_date = self.convert_date_format(self.input_date.strip())
            else:
                current_date = datetime.now().strftime("%d%m%Y")
            all_forms = []

            # Chuẩn bị tất cả form data
            for row_data in self.csv_data:
                print("row_data", row_data)
                form = self.prepare_form_data(row_data, current_date)
                all_forms.append(form)

            self.update_log.emit("Click chuột trái vào ứng dụng thứ 3 để bắt đầu nhập...")
            with MouseListener(on_click=self.on_click) as listener:
                listener.join()

            self._process_forms(all_forms)

        except Exception as e:
            self.error.emit(f"Lỗi trong chế độ nhập: {str(e)}")

    def _check_pause(self):
        """Kiểm tra và xử lý tạm dừng"""
        self._lock.lock()
        while self._pause and self._is_running:
            self._wait_condition.wait(self._lock)
        self._lock.unlock()

    def _process_forms(self, all_forms):
        """Xử lý nhập liệu form với khả năng tiếp tục từ index"""
        total_forms = len(all_forms)
        
        for idx in range(self.start_index, total_forms):
            if not self.is_running():
                break

            self._check_pause()
            self.update_current_index.emit(idx)

            form_data = all_forms[idx]
            total_fields = len(form_data)
            
            for i, field in enumerate(form_data):
                if not self.is_running():
                    return

                self._check_pause()
                self.type_text(field["text"])
                
                if not self.is_running():
                    return
                    
                if idx == total_forms - 1 and i == total_fields - 1:
                    break
                if field.get("tab"):
                    self.press_tab()
                elif field.get("enter"):
                    self.press_enter()

            if not self.is_running():
                return
                
            self.update_progress.emit(int((idx + 1) / total_forms * 100))
            if idx < total_forms - 1:
                self.update_log.emit(f"Đã xong Form {idx + 1}")
                time.sleep(1)

        if self.is_running():
            self.update_log.emit("Đã gõ xong tất cả các form!")
        else:
            self.update_log.emit("Đã hủy nhập form!")

    def on_click(self, x, y, button, pressed):
        """Xử lý sự kiện click chuột"""
        if pressed and str(button) == "Button.left":
            return False


# Giao diện chính
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CSV Auto Typer Tool")
        self.setGeometry(100, 100, 800, 600)
        
        # Khởi tạo các biến
        self.csv_data = []
        self.worker = None
        self.current_index = 0
        
        self.setup_ui()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        # Button import CSV
        self.import_csv_btn = QPushButton("Import CSV File")
        
        # Hiển thị danh sách dữ liệu CSV
        self.csv_list = QListWidget()
        self.csv_list.setMaximumHeight(200)
        
        # Log và progress
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.progress_bar = QProgressBar()
        
        # Status và control buttons
        self.status_label = QLabel("Import file CSV để bắt đầu.")
        self.start_btn = QPushButton("Start Typing")
        self.start_btn.setEnabled(False)
        self.stop_btn = QPushButton("Stop Now")
        self.stop_btn.setEnabled(False)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        
        # Label hiển thị index hiện tại
        self.current_index_label = QLabel("Index hiện tại: 0")
        self.total_records_label = QLabel("Tổng số bản ghi: 0")

        # Thêm các widget vào layout
        layout.addWidget(self.import_csv_btn)
        # Ngày nhập (tùy chọn)
        self.date_label = QLabel("Ngày nhập (DD/MM/YYYY hoặc DDMMYYYY, để trống = hôm nay):")
        self.date_input = QLineEdit()
        self.date_input.setPlaceholderText("VD: 31/12/2024 hoặc 31122024")
        layout.addWidget(self.date_label)
        layout.addWidget(self.date_input)
        layout.addWidget(QLabel("Dữ liệu CSV:"))
        layout.addWidget(self.csv_list)
        layout.addWidget(self.total_records_label)
        layout.addWidget(self.log_text)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.current_index_label)
        layout.addWidget(self.status_label)
        layout.addWidget(self.start_btn)
        layout.addWidget(self.stop_btn)
        layout.addWidget(self.cancel_btn)

        # Kết nối các nút với hàm xử lý
        self.import_csv_btn.clicked.connect(self.import_csv)
        self.start_btn.clicked.connect(self.start_typing)
        self.stop_btn.clicked.connect(self.stop_at_current)
        self.cancel_btn.clicked.connect(self.cancel_process)

    def import_csv(self):
        """Import file CSV"""
        try:
            self.log_text.append("Đang chọn file CSV...")
            file_path, _ = QFileDialog.getOpenFileName(
                self, 
                "Chọn file CSV", 
                "", 
                "CSV Files (*.csv)"
            )
            
            if not file_path:
                return
                
            self.csv_data = self.read_csv_file(file_path)
            if not self.csv_data:
                self.log_text.append("Không thể đọc dữ liệu từ file CSV!")
                return
                
            # Hiển thị toàn bộ nội dung CSV, bỏ header và thay "," bằng space
            self.csv_list.clear()
            total_display = 0
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                for line in lines[1:]:  # bỏ header
                    text = line.strip().replace(',', ' ')
                    if text:
                        self.csv_list.addItem(text)
                        total_display += 1
            except Exception as e:
                self.log_text.append(f"Lỗi khi hiển thị CSV: {str(e)}")
            
            self.total_records_label.setText(f"Tổng số bản ghi: {total_display}")
            self.log_text.append(f"Đã import thành công {total_display} dòng từ {os.path.basename(file_path)}")
            
            # Bật nút start typing
            self.start_btn.setEnabled(True)
            
        except Exception as e:
            self.log_text.append(f"Lỗi khi import CSV: {str(e)}")

    def read_csv_file(self, file_path):
        """Đọc file CSV và trả về dữ liệu"""
        try:
            data = []
            with open(file_path, 'r', encoding='utf-8') as file:
                csv_reader = csv.DictReader(file)
                for row in csv_reader:
                    data.append(row)
            return data
        except Exception as e:
            self.log_text.append(f"Lỗi đọc file CSV: {str(e)}")
            return []

    def start_typing(self):
        """Bắt đầu nhập liệu tự động"""
        try:
            if not self.csv_data:
                self.log_text.append("Vui lòng import file CSV trước!")
                return
                
            time.sleep(1)
            
            # Khởi tạo worker với start_index hiện tại và ngày nhập từ UI (nếu có)
            input_date_text = self.date_input.text().strip()
            self.worker = WorkerThread(csv_data=self.csv_data, start_index=self.current_index, current_date=input_date_text if input_date_text else None)
            self.worker.update_progress.connect(self.progress_bar.setValue)
            self.worker.update_log.connect(self.log_text.append)
            self.worker.update_current_index.connect(self.update_current_index)
            self.worker.finished.connect(self.process_finished)
            self.worker.start()
            
            # Cập nhật trạng thái UI
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.cancel_btn.setEnabled(True)
            self.import_csv_btn.setEnabled(False)
            
        except Exception as e:
            self.log_text.append(f"Lỗi khi bắt đầu nhập: {str(e)}")
            self.reset_ui_state()

    def stop_at_current(self):
        """Dừng typing tại đối tượng hiện tại"""
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            
            if not self.worker.wait(1000):
                self.worker.terminate()
                self.worker.wait()
            
            self.log_text.append(f"Đã dừng ngay lập tức tại index {self.current_index}")
            self.reset_ui_state()
            self.status_label.setText(f"Đã dừng tại index {self.current_index}, có thể tiếp tục từ đây.")

    def update_current_index(self, index):
        """Cập nhật index hiện tại"""
        self.current_index = index
        self.current_index_label.setText(f"Index hiện tại: {index}")

    def cancel_process(self):
        """Hủy quá trình"""
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
            self.cancel_btn.setEnabled(False)
            self.log_text.append("Đã hủy quá trình!")

    def process_finished(self):
        """Xử lý khi hoàn thành"""
        self.reset_ui_state()
        self.status_label.setText("Quá trình hoàn tất hoặc đã hủy.")

    def reset_ui_state(self):
        """Reset trạng thái UI về mặc định"""
        self.import_csv_btn.setEnabled(True)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setValue(0)

    def closeEvent(self, event):
        """Xử lý sự kiện đóng cửa sổ"""
        try:
            if self.worker and self.worker.isRunning():
                print("Stopping worker thread...")
                self.worker.stop()
                self.worker.wait()
                print("Worker thread stopped")
            event.accept()
        except Exception as e:
            print(f"Error during shutdown: {str(e)}")
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())