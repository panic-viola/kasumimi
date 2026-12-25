<div align="center">

<img src="assets/kasumimi_mascot.png" alt="Kasumimi Mascot" width="140" />

# Kasumimi

**Интеллектуальный программный комплекс: интерактивный десктопный ассистент эргономики, продуктивности и профилактики профессиональных заболеваний пользователей ПК**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/UI-PyQt6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://riverbankcomputing.com/software/pyqt/)
[![SQLite WAL](https://img.shields.io/badge/Storage-SQLite%203%20WAL-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-FDBA74?style=flat-square)](LICENSE)

</div>

---

## О проекте

**Kasumimi** — неинвазивный десктопный ассистент для специалистов, проводящих за монитором 6–10 часов в сутки (разработчиков, дизайнеров, аналитиков, редакторов и преподавателей). Продукт разработан в рамках курса «Человеко-машинное взаимодействие».

### Ключевые возможности
- **Плавающий оверлей `120×120 px`**: располагается поверх окон в правом нижнем углу, **не перехватывает фокус** активных приложений, поддерживает отсрочку перерыва в один клик или клавишей `Space`.
- **Хаб «Kasumimi Hub» (8 разделов)**: Главный хаб (Bento-сетка), Оверлей, Таймер Pomodoro, Комната маскота (дыхательный тренажёр `4-4-4-4`), Гардероб, Магазин, Аналитика, Настройки.
- **Таймер Pomodoro и правило 20-20-20**: интервалы 25/50 мин, состояния `Работа`, `Микропауза`, `Длинный отдых`, `Отложено`.
- **Локальный контроль осанки и моргания**: анализ каждого 3-го кадра в отдельном потоке `QThread` (MediaPipe Face Mesh — 468 точек лица + OpenCV). Видеопоток **не записывается на диск и не передаётся по сети**. При отказе камеры или освещённости `< 50` люкс выполняется автоматический переход в таймерный режим деградации.
- **Локальная база SQLite 3 (WAL)** и экспорт недельной аналитики в **CSV** (UTF-8 BOM для Excel).
- **Геймификация**: `+15` фокус-звёзд за завершённую разминку, рост энергии маскота (`88 % → 95 %`), аксессуары в магазине и гардеробе.

---

## Превью интерфейсов (Дизайн-система «Kasumi Indigo & Peach Fuzz»)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/01_dashboard.png" alt="Главный хаб Kasumimi" width="100%" /><br />
      <sub>Главный хаб «Kasumimi Hub»</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/02_desktop_overlay.png" alt="Плавающий оверлей поверх IDE" width="100%" /><br />
      <sub>Плавающий оверлей поверх VS Code</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="assets/screenshots/03_pomodoro.png" alt="Таймер Pomodoro" width="100%" /><br />
      <sub>Таймер глубокого фокуса Pomodoro</sub>
    </td>
    <td width="50%" align="center">
      <img src="assets/screenshots/04_analytics.png" alt="Недельная аналитика" width="100%" /><br />
      <sub>Аналитика, индекс внимания и экспорт CSV</sub>
    </td>
  </tr>
</table>

---

## Архитектура и структура репозитория

```text
kasumimi/
├── .github/workflows/ci.yml   # CI/CD: Ruff, pytest, сборка Kasumimi.exe (PyInstaller)
├── assets/                    # Спрайт маскота и скриншоты интерфейсов
├── docs/                      # Программная документация по ГОСТ 19 / ГОСТ 34
│   ├── TECHNICAL_SPEC.md      # Техническое задание (ГОСТ 34.602-2020)
│   ├── TEST_PLAN.md           # Программа и методика испытаний (ГОСТ 19.301-79)
│   ├── USER_GUIDE.md          # Руководство пользователя и B2B-развёртывание (ГОСТ 19.505-79)
│   └── PRIVACY_POLICY.md      # Политика локальной обработки видеоданных (ФЗ-152)
├── src/kasumimi/
│   ├── app.py                 # Контроллер, системный трей и QThread зрения
│   ├── config.py              # Конфигурация и цветовые токены
│   ├── core/                  # Таймер Pomodoro, геймификация, аналитика
│   ├── data/                  # Слой SQLite 3 (WAL): sessions, breaks, daily_metrics, rewards, settings
│   ├── vision/                # MediaPipe Face Mesh / OpenCV + деградация
│   └── ui/                    # Плавающий оверлей и Kasumimi Hub (PyQt6)
├── tests/                     # Модульные тесты pytest
├── CHANGELOG.md               # Журнал изменений (SemVer)
├── LICENSE                    # Лицензия MIT
├── pyproject.toml             # Конфигурация пакета, Ruff и pytest
└── requirements.txt           # Зависимости Python
```

---

## Быстрый старт

```bash
git clone https://github.com/panic-viola/kasumimi.git
cd kasumimi
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
pip install -e . --no-deps
python -m kasumimi
```

### Проверка и запуск тестов

```bash
ruff check src tests
pytest -v
python -m kasumimi --headless-check
```

### Сборка автономного `.exe` (Windows)

```bash
pyinstaller --onefile --windowed --name Kasumimi --add-data "assets;assets" src/kasumimi/__main__.py
```

---

## Нормативная база и документация

- [Техническое задание (ГОСТ 34.602-2020)](docs/TECHNICAL_SPEC.md)
- [Программа и методика испытаний (ГОСТ 19.301-79)](docs/TEST_PLAN.md)
- [Руководство пользователя (ГОСТ 19.505-79)](docs/USER_GUIDE.md)
- [Политика локальной обработки видеоданных (ФЗ-152)](docs/PRIVACY_POLICY.md)
- [Журнал изменений](CHANGELOG.md)

## Автор

**Panic viola** — автор учебного проекта (2026).  
Репозиторий: [github.com/panic-viola/kasumimi](https://github.com/panic-viola/kasumimi)
