import requests
import time
import os
import mimetypes
from urllib.parse import urljoin


ALLOWED_EXTENSIONS = {
    ".mp4",
    ".avi",
    ".mov",
    ".mkv",
    ".wmv",
    ".flv",
    ".webm"
}


def get_base_url(server_ip):
    return f"http://{server_ip}:8000/CowApi"


def is_video_file(file_path):
    ext = os.path.splitext(file_path)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return False

    mime_type, _ = mimetypes.guess_type(file_path)

    return mime_type is not None and mime_type.startswith("video/")


def upload_video(file_path, server_ip):
    if not is_video_file(file_path):
        raise Exception("Можно отправлять только видеофайлы")

    base_url = get_base_url(server_ip)
    url = f"{base_url}/upload/"

    with open(file_path, "rb") as f:
        files = {"video": f}

        response = requests.post(url, files=files)
        response.raise_for_status()

    return response.json()


def _build_absolute_url(file_url, server_ip):
    if not file_url:
        return file_url

    if file_url.startswith(("http://", "https://")):
        return file_url

    base_url = get_base_url(server_ip)

    origin = base_url.split("/CowApi", 1)[0].split("/api", 1)[0]

    return urljoin(f"{origin}/", file_url.lstrip("/"))


def wait_for_result(task_id, server_ip, progress_callback=None):
    base_url = get_base_url(server_ip)
    url = f"{base_url}/result/{task_id}/"

    active_statuses = {
        "queued",
        "progressing",
        "llm_weight",
        "annotating",
    }

    while True:
        response = requests.get(url)
        response.raise_for_status()

        data = response.json()
        status = data.get("status")

        if status == "error" or data.get("error"):
            raise Exception(data.get("error", "unknown_error"))

        if status == "not_found":
            raise Exception(f"Задача {task_id} не найдена")

        if status in active_statuses:
            if progress_callback:
                progress_callback(
                    data.get("progress", 0),
                    data.get("stage", status)
                )

        elif status == "completed":
            data["annotated_video_url"] = _build_absolute_url(
                data.get("annotated_video_url"),
                server_ip
            )

            data["weights_file_url"] = _build_absolute_url(
                data.get("weights_file_url"),
                server_ip
            )

            if progress_callback:
                progress_callback(
                    data.get("progress", 100),
                    data.get("stage", "completed")
                )

            return data

        else:
            raise Exception(f"Неизвестный статус задачи: {status}")

        time.sleep(1)


def download_file(file_url, save_path):
    response = requests.get(file_url, stream=True)
    response.raise_for_status()

    os.makedirs(os.path.dirname(save_path), exist_ok=True)

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)

    return save_path


def download_result_files(result, server_ip, download_dir="downloads"):
    task_id = result["task_id"]

    task_dir = os.path.join(download_dir, task_id)

    video_name = result.get("annotated_video_name", "annotated.mp4")
    json_name = result.get("weights_file_name", "weights.json")

    video_path = os.path.join(task_dir, video_name)
    json_path = os.path.join(task_dir, json_name)

    download_file(result["annotated_video_url"], video_path)
    download_file(result["weights_file_url"], json_path)

    result["local_annotated_video_path"] = video_path
    result["local_weights_file_path"] = json_path

    return result