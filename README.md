# Cattle Monitoring — анализ видео с КРС

Система принимает видео с крупным рогатым скотом, в фоне анализирует его средствами компьютерного зрения и формирует результаты: размеченное видео и JSON-файл с прогнозом веса животных. Репозиторий включает сервер обработки и настольный клиент для Windows.

## Возможности

- загрузка видео через desktop-клиент;
- асинхронная обработка без блокировки HTTP-запроса;
- отслеживание животных, оценка позы и определение породы на базе моделей YOLO;
- расчёт измерений по ключевым точкам и калибровочному стикеру;
- оценка веса через Anthropic API по снимку животного и извлечённым признакам;
- отображение прогресса обработки и автоматическое скачивание результатов;
- хранение задач и структурированных результатов в PostgreSQL.

## Архитектура

```text
┌──────────────────────┐       HTTP        ┌──────────────────────────┐
│ Desktop client       │ ────────────────► │ Django API / Gunicorn    │
│ PyQt5 + requests     │ ◄──────────────── │ загрузка, статус, файлы  │
└──────────────────────┘                   └────────────┬─────────────┘
       │                                                │
       │ опрос статуса и скачивание                     ├── PostgreSQL: VideoTask, CowResult
       │                                                └── Redis: очередь Celery
       │                                                             │
       │                                                   ┌─────────▼────────┐
       └────────────────────────────────────────────────── │ Celery worker    │
                                                           │ CV + LLM pipeline│
                                                           └─────────┬────────┘
                                                                     │
                                          media/ — исходные и промежуточные файлы
                                          client/ — annotated.mp4 и weights.json
```

## Структура репозитория

```text
Dyplom2/
├── MainServerv2/                 # серверная часть
│   ├── CowApi/                   # Django-приложение и ML-конвейер
│   │   ├── pipeline/             # обработка кадров и аннотации
│   │   ├── model_classes/        # трекер, поза, классификатор, LLM
│   │   ├── views.py              # HTTP API
│   │   ├── tasks.py              # Celery-задачи и статусы
│   │   └── models.py             # VideoTask и CowResult
│   ├── MainServerv2/             # настройки Django и Celery
│   ├── models/                   # CPU- и GPU-модели YOLO
│   ├── media/                    # загрузки и промежуточные артефакты
│   ├── client/                   # готовые файлы для выдачи клиенту
│   ├── docker-compose.yml        # основной Docker-стек
│   └── docker-compose.gpu.yml    # GPU-расширение стека
└── PythonDesctopClient/          # настольный PyQt5-клиент
    ├── main.py                   # точка входа
    ├── ui/                       # главное окно, окно прогресса, worker
    ├── network/api_client.py     # вызовы REST API
    └── downloads/                # скачанные результаты по task_id
```

> Название каталога `PythonDesctopClient` сохранено в соответствии с текущей структурой проекта.

## Сервер

### Компоненты

| Компонент | Назначение |
| --- | --- |
| Django | Принимает видео, выдаёт статус задачи и готовые файлы. |
| Gunicorn | Запускает Django-приложение в контейнере на порту `8000`. |
| Celery | Выполняет длительную обработку видео в отдельном процессе. |
| Redis | Брокер сообщений и backend результатов Celery. |
| PostgreSQL | Хранит задачи обработки и результаты по животным. |
| OpenCV, Ultralytics YOLO, Torch, ONNX Runtime | Анализ кадров, аннотации и выполнение ML-моделей. |
| Anthropic API | Оценивает вес по изображению животного и числовым признакам. |

### Поток обработки

1. Клиент отправляет видео в `POST /CowApi/upload/`.
2. Django сохраняет файл в `media/results/<task_id>/`, создаёт `VideoTask` и ставит задание Celery в Redis.
3. Worker обрабатывает кадры: отслеживает животных, определяет позу и породу, рассчитывает измерения и создаёт размеченное видео.
4. Для подходящих снимков формируется запрос к Anthropic API для оценки веса.
5. Worker сохраняет `annotated.mp4` и `weights.json` в `client/<task_id>/`, а структурированные данные — в PostgreSQL.
6. Клиент опрашивает API до завершения задачи, затем скачивает оба итоговых файла.

### Статусы задачи

| Статус | Значение |
| --- | --- |
| `queued` | Задача принята и ожидает worker. |
| `progressing` | Анализируются кадры видео. |
| `llm_weight` | Выполняется оценка веса через LLM. |
| `annotating` | Формируются финальные артефакты. |
| `completed` | Обработка успешно завершена. |
| `error` | Обработка завершилась ошибкой; поле `error` содержит описание. |
| `not_found` | Задача с указанным идентификатором отсутствует. |

### API

Базовый адрес: `http://<server-ip>:8000/CowApi`.

| Метод и путь | Описание |
| --- | --- |
| `POST /upload/` | Принимает multipart-поле `video`, возвращает идентификатор задачи. |
| `GET /result/<task_id>/` | Возвращает прогресс, статус либо ссылки на готовые файлы. |
| `GET /result/<task_id>/files/annotated.mp4` | Скачивает размеченное видео. |
| `GET /result/<task_id>/files/weights.json` | Скачивает JSON с оценками веса. |

Пример ответа после загрузки:

```json
{
  "task_id": "8f9b9e8d-4c06-4f4b-9a7a-f4d2c3b0f123",
  "status": "queued"
}
```

Пример ответа во время обработки:

```json
{
  "task_id": "8f9b9e8d-4c06-4f4b-9a7a-f4d2c3b0f123",
  "status": "progressing",
  "progress": 42,
  "stage": "progressing"
}
```

Пример успешного результата:

```json
{
  "task_id": "8f9b9e8d-4c06-4f4b-9a7a-f4d2c3b0f123",
  "status": "completed",
  "progress": 100,
  "stage": "completed",
  "annotated_video_name": "annotated.mp4",
  "annotated_video_url": "/CowApi/result/<task_id>/files/annotated.mp4",
  "weights_file_name": "weights.json",
  "weights_file_url": "/CowApi/result/<task_id>/files/weights.json"
}
```

### Данные в PostgreSQL

- `VideoTask` — одна задача обработки: `task_id`, имя исходного видео, дата поступления, статус, прогресс, этап и ошибка.
- `CowResult` — результат для одного животного: номер трека, измерения, порода, прогноз веса и уверенность прогноза.

Для пары «задача — животное» действует ограничение уникальности: в одной задаче не может быть двух записей с одинаковым `cow_id`.

### Запуск сервера через Docker

Требования: Docker Desktop (или Docker Engine с Compose) и файл `MainServerv2/.env` с параметрами окружения. Не добавляйте `.env` с ключами в Git.

Минимальная конфигурация `.env`:

```dotenv
POSTGRES_DB=djangodb
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<надёжный-пароль>
ANTHROPIC_API_KEY=<ваш-ключ-Anthropic>
ALLOWED_HOSTS=localhost,127.0.0.1,<ip-сервера>
```

Из корня серверной части выполните:

```bash
cd MainServerv2
docker compose up --build
```

Compose поднимет PostgreSQL, Redis, веб-сервер и один Celery worker. Миграции Django применяются при старте веб-контейнера. API будет доступен на порту `8000` хоста, а PostgreSQL — на `5433` по умолчанию.

Для запуска на NVIDIA GPU нужны Docker с поддержкой NVIDIA Container Toolkit, совместимый драйвер и GPU-модели в `models/gpu/`. Запуск:

```bash
cd MainServerv2
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build
```

Переменная `MODEL_BACKEND` принимает значения `auto`, `cpu` и `gpu`. При `auto` сервер выбирает GPU, если CUDA доступна и файлы GPU-моделей существуют; иначе используется CPU-версия ONNX-моделей из `models/cpu/`.

### Важные переменные окружения

| Переменная | Назначение |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Параметры базы данных. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Адрес PostgreSQL; в Compose задаются автоматически. |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Подключение Celery к Redis. |
| `ANTHROPIC_API_KEY` | Ключ доступа к Anthropic API. |
| `ANTHROPIC_MODEL`, `ANTHROPIC_MAX_TOKENS` | Модель и лимит ответа LLM. |
| `MODEL_BACKEND` | Выбор `auto`, `cpu` или `gpu`. |
| `ALLOWED_HOSTS` | Список разрешённых хостов Django. |
| `DEBUG` | Режим отладки Django. |
| `TIME_ZONE` | Часовой пояс; по умолчанию `Europe/Kiev`. |

## Desktop-клиент

Клиент расположен в `PythonDesctopClient/`. Он написан на PyQt5 и запускается из `main.py`.

### Как работает клиент

1. Пользователь вводит IP-адрес сервера и выбирает видео.
2. `MainWindow` проверяет IP-адрес и создаёт отдельное `ProgressWindow` для загрузки.
3. `UploadWorker` в фоновом потоке отправляет файл, опрашивает статус раз в секунду и передаёт прогресс через сигналы Qt.
4. После `completed` клиент скачивает `annotated.mp4` и `weights.json` в `downloads/<task_id>/`.
5. Окно прогресса показывает идентификатор задачи, URL и локальные пути итоговых файлов.

Поддерживаются видео форматов `.mp4`, `.avi`, `.mov`, `.mkv`, `.wmv`, `.flv` и `.webm`.

### Запуск клиента

Требования: Python 3 и пакеты `PyQt5`, `requests`.

```bash
cd PythonDesctopClient
python -m venv .venv
.venv\Scripts\activate
pip install PyQt5 requests
python main.py
```

В поле **Server IP address** укажите IP-адрес машины, на которой запущен сервер. Клиент автоматически обращается к `http://<IP>:8000/CowApi`.

## Результаты и хранилища

| Расположение | Содержимое |
| --- | --- |
| `MainServerv2/media/results/<task_id>/` | Исходное видео, снимки, признаки и промежуточные данные. |
| `MainServerv2/client/<task_id>/annotated.mp4` | Размеченное видео, доступное через API. |
| `MainServerv2/client/<task_id>/weights.json` | Компактный JSON с оценками веса. |
| PostgreSQL | Записи задач и структурированные результаты животных. |
| `PythonDesctopClient/downloads/<task_id>/` | Копии файлов, скачанные desktop-клиентом. |

Файл `weights.json` хранит результаты по идентификатору животного. Для каждой записи сохраняются `weight`, `weight_confidence` и `weight_error`.

## Технологии

- Python, Django 5, Gunicorn;
- Celery и Redis;
- PostgreSQL и psycopg;
- PyQt5 и requests;
- OpenCV, NumPy, Ultralytics YOLO, PyTorch, ONNX Runtime;
- Anthropic SDK;
- Docker Compose.

## Примечания по безопасности

- Храните `ANTHROPIC_API_KEY`, пароли базы данных и `SECRET_KEY` только в `.env`.
- Для развёртывания вне локальной сети задайте надёжный `SECRET_KEY`, отключите `DEBUG` и ограничьте `ALLOWED_HOSTS`.
- API загрузки помечен как CSRF-exempt и не содержит аутентификации. Перед публикацией в открытой сети добавьте аутентификацию, ограничение размера файлов и проверку типов содержимого.
