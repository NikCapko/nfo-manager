# AGENTS.md

Инструкции для AI-агентов и разработчиков, работающих с этим репозиторием.

## Что это

Десктопный редактор `.nfo`-файлов (XML-метаданные к видео) на Python + PyQt6.
Одно окно: список `.mp4` слева, форма метаданных в центре, предпросмотр видео справа.
Интерфейс, комментарии и тексты — на русском.

## Запуск и окружение

- Python 3.14, виртуальное окружение в `.venv/`.
- Единственная зависимость в `requirements.txt` — `PyQt6`.
- **Внешние бинарники:** `ffprobe` (метаданные видео, `video_info_worker.py`) и
  `ffmpeg` (кадр-превью, `preview_worker.py`). В `requirements.txt` их нет — должны
  быть в `PATH`. При их отсутствии соответствующие функции молча деградируют.

```bash
.venv/bin/python nfo_manager.py                # откроет последнюю папку или пустое окно
.venv/bin/python nfo_manager.py /path/to/dir   # папка с .mp4
.venv/bin/python nfo_manager.py file.mp4       # single-file режим
.venv/bin/python nfo_manager.py file.nfo       # загрузка nfo + поиск видео
```

Сборка бинарника (PyInstaller, не указан в зависимостях):

```bash
./build.sh   # onefile + windowed, копирует результат в ~/bin/nfo_manager
./install.sh # иконки hicolor, .desktop и dist/nfo_manager в ~/.local
```

Тестов, линтеров и CI нет. Проверка изменений — ручной запуск приложения.

## Структура

| Файл | Назначение |
| --- | --- |
| `nfo_manager.py` | Точка входа. `NfoDocument` (загрузка/сохранение XML) и `NfoEditorWindow` (весь UI, ~2500 строк) |
| `settings_dialog.py` | Диалог настроек (`QDialog`) |
| `styles.py` | Общие стили QSS и палитры тёмной/светлой темы VS Code |
| `templates_dialog.py` | Диалог шаблонов тегов/студий |
| `subtitle_parser.py` | Парсеры SRT (`SubtitleParser`) и ASS (`AssParser`) → `[(start_ms, end_ms, text)]` |
| `preview_worker.py` | `QThread`: кадр-превью через `ffmpeg` |
| `video_info_worker.py` | `QThread`: метаданные через `ffprobe` (разрешение, кодек, длительность, размер) |
| `aspect_ratio_label.py` | `QLabel` с сохранением пропорций |
| `video_view.py` | `QGraphicsView` с `QGraphicsVideoItem` и подписью субтитров поверх кадра |
| `clickable_slider.py` | `QSlider` с перемоткой по клику |
| `assets/app_icon.svg` | Исходная SVG-иконка приложения |
| `assets/icons/hicolor/` | Набор PNG/SVG-иконок для установки в тему hicolor |
| `assets/nfo_manager.desktop` | Пункт меню для Linux |
| `assets/nfo_manager-mime.xml` | MIME-пакет `text/x-nfo` для ассоциации `.nfo` |
| `install.sh` | Установка бинарника, иконок и пункта меню в `~/.local` |
| `nfo_manager_2.py` | Устаревшая версия. Нигде не импортируется — не трогать без явной просьбы |

## Конфигурация

Единый JSON: `~/.config/nfo_editor/history.json`. Там хранятся история ввода
(студии, теги, актёры), `last_folder`, `recursive`, `theme`, `templates`,
`show_preview`, `subtitle_font_size`, `show_subtitles`.

- Схема и значения по умолчанию — `DEFAULT_HISTORY` в `nfo_manager.py`.
- `load_history()` досыпает недостающие ключи из `DEFAULT_HISTORY`; новые настройки
  добавляй туда, иначе старые конфиги их не получат.
- Запись — только через `save_history()`; она создаёт каталог и глотает ошибки.

## Соглашения кода

- `from __future__ import annotations` в начале модулей, аннотации типов везде,
  современный синтаксис (`list[Path]`, `dict[str, dict]`, `Optional[...]`).
- Двойные кавычки, `snake_case`, приватные методы/поля с `_` (`_load_for_mp4`,
  `_dirty`), отступ 4 пробела, мягкий лимит строки ~90 символов.
- Qt-классы — `PascalCase`. Диалоги строят UI в `_build_ui()`; у диалогов
  результат отдаётся через `settings`/`templates` и принимается в `_on_accept()`.
- Сетевых запросов нет; работа с файлами — через `pathlib.Path`.
- XML парсится `xml.etree.ElementTree`; при сохранении обновляются только
  известные узлы, остальные сохраняются как есть (см. `NfoDocument`).
- Долгие операции (ffmpeg/ffprobe) — только в `QThread`-воркерах. Воркеры
  складываются в списки (`_preview_workers`, `_video_info_workers`) и убираются
  из них при завершении, чтобы не терять ссылки до доставки сигналов.

## Важные детали работы с медиа

- `.nfo` сопоставляется с `.mp4` по имени (одинаковый stem).
- `single_mode` включается, когда аргумент — существующий файл; папка — обычный режим.
- При рекурсивном сканировании скрытые каталоги пропускаются.
- Флаг `_dirty` + `_confirm_leave()` защищают от потери несохранённых правок
  при смене файла/закрытии окна. Не обходи их при добавлении новых полей.

## Git

- Ветка `master`, удалённый `origin`.
- Сообщения коммитов: короткие, в нижнем регистре, повелительное наклонение,
  без префиксов — например `add settings`, `fix show files`, `add show subtitles for video`.
- `build.sh`, `build/`, `dist/`, `*.spec`, `__pycache__`, `.idea` не коммитятся
  (`build.sh` сейчас фактически не отслеживается).

## Чего избегать

- Не переписывать `nfo_manager.py` целиком ради мелкой правки — делать точечные изменения.
- Не менять формат уже сохранённых `.nfo` (лишние/переставленные узлы) — это ломает
  совместимость с медиасерверами.
- Не добавлять блокирующие вызовы `subprocess` в UI-поток.
- Не вводить новые внешние зависимости без необходимости; PyQt6 покрывает UI.
