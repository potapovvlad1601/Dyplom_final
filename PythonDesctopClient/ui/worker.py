from PyQt5.QtCore import QThread, pyqtSignal
from network.api_client import (
    upload_video,
    wait_for_result,
    download_result_files
)


class UploadWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)

    def __init__(self, file_path, server_ip):
        super().__init__()
        self.file_path = file_path
        self.server_ip = server_ip

    def run(self):
        try:
            response = upload_video(
                self.file_path,
                self.server_ip
            )

            task_id = response["task_id"]

            def on_progress(p, stage):
                self.progress.emit(p, stage)

            result = wait_for_result(
                task_id,
                self.server_ip,
                on_progress
            )

            self.progress.emit(100, "completed")

            result = download_result_files(
                result,
                self.server_ip
            )

            self.finished.emit(result)

        except Exception as e:
            self.error.emit(str(e))