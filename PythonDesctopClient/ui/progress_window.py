from PyQt5.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget


class ProgressWindow(QWidget):
    def __init__(self, upload_number):
        super().__init__()

        self.upload_number = upload_number
        self.setWindowTitle(f"Processing status #{upload_number}")
        self.resize(520, 260)

        self.status_label = QLabel("Ready to process video")
        self.progress_bar = QProgressBar()
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)

        layout = QVBoxLayout()
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.result_label)
        self.setLayout(layout)

    def prepare_for_upload(self, file_path):
        self.status_label.setText(f"Uploading: {file_path}")
        self.progress_bar.setValue(0)
        self.result_label.setText("")

    def update_progress(self, value, stage):
        stage_titles = {
            "queued": "В черзі",
            "progressing": "Обробка відео",
            "llm_weight": "Оцінка ваги з LLM",
            "annotating": "Формування аннотацій",
            "completed": "Готово",
        }

        self.progress_bar.setValue(value)
        self.status_label.setText(f"{stage_titles.get(stage, stage)} ({value}%)")

    def show_result(self, result):
        self.status_label.setText("Готово")
        self.progress_bar.setValue(100)

        info_lines = [
            f"Task ID: {result.get('task_id', '-')}",
            f"Annotated video URL: {result.get('annotated_video_url', '-')}",
            f"Annotated video saved to: {result.get('local_annotated_video_path', '-')}",
            f"Weights JSON URL: {result.get('weights_file_url', '-')}",
            f"Weights JSON saved to: {result.get('local_weights_file_path', '-')}",
        ]

        self.result_label.setText("\n".join(info_lines))

    def show_error(self, error):
        self.status_label.setText(f"Error: {error}")
        self.progress_bar.setValue(0)
        self.result_label.setText("")
