import ipaddress

from PyQt5.QtWidgets import (
    QFileDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.progress_window import ProgressWindow
from ui.worker import UploadWorker


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Cattle Monitoring Client")
        self.resize(400, 160)

        self.label = QLabel("Select video file")

        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText("Input server ip")
        self.ip_input.setText("192.168.0.143")

        self.button = QPushButton("Download video")
        self.button.clicked.connect(self.select_file)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Server IP address:"))
        layout.addWidget(self.ip_input)
        layout.addWidget(self.label)
        layout.addWidget(self.button)
        self.setLayout(layout)

        self.upload_counter = 0
        self.active_uploads = []
        self.progress_windows = []

    def select_file(self):
        server_ip = self.ip_input.text().strip()

        if not server_ip:
            QMessageBox.warning(
                self,
                "Error",
                "Input server ip"
            )
            return

        if not self.validate_ip(server_ip):
            QMessageBox.warning(
                self,
                "Error",
                "IP is not correct"
            )
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select video file",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv *.wmv *.flv *.webm)"
        )

        if file_path:
            self.upload_counter += 1

            progress_window = ProgressWindow(self.upload_counter)
            progress_window.prepare_for_upload(file_path)
            progress_window.show()
            progress_window.raise_()
            progress_window.activateWindow()

            worker = UploadWorker(file_path, server_ip)
            worker.progress.connect(progress_window.update_progress)
            worker.finished.connect(self.on_finished)
            worker.error.connect(self.on_error)

            self.progress_windows.append(progress_window)
            self.active_uploads.append({
                "worker": worker,
                "window": progress_window,
            })

            self.label.setText("Select video file")
            worker.start()

    def validate_ip(self, ip):
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False

    def on_finished(self, result):
        upload = self._take_upload(self.sender())
        if upload is None:
            return

        self.label.setText("Select video file")
        upload["window"].show_result(result)

    def on_error(self, error):
        upload = self._take_upload(self.sender())
        if upload is None:
            return

        self.label.setText("Select video file")
        upload["window"].show_error(error)
        upload["window"].show()
        upload["window"].raise_()
        upload["window"].activateWindow()

    def _take_upload(self, worker):
        for index, upload in enumerate(self.active_uploads):
            if upload["worker"] is worker:
                return self.active_uploads.pop(index)
        return None
