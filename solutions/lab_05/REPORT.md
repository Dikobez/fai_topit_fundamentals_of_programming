# Отчёт по лабораторной работе № 5. «CourseTracker»

## 1. Диаграмма классов

Объектная модель приложения **CourseTracker**: доменные сущности (`Student`, `Lab`, `Submission`), иерархия событий журнала (`CourseEvent` и наследники), ленивые представления (`ScoreView`, `FilteredJournalView`), обёртка записи (`SubmissionRecord`) и прикладной сервис (`CourseService`).

```mermaid
classDiagram
    class Student {
        +str student_id
        +str name
        +str group
        +bool is_active
        -_submissions: list~Submission~
        +submissions() tuple
        +average_score() float
        +from_full_name(student_id: str, full_name: str)$ Student
        +is_valid_id(student_id: str)$ bool
        +sorted_submissions(by_attempt: bool) list
        +add_submission(submission: Submission) None
        +best_score(laboratory_id: str) float
        +__len__() int
        +__iter__() Iterator~Submission~
    }

    class Lab {
        +str lab_id
        +str title
        +float max_score
        +str due_date
        +str description
        +frozenset~str~ tags
        +_normalize_tags(tags: Iterable~str~)$ frozenset~str~
    }

    class Submission {
        +str student_id
        +str laboratory_id
        +int attempt
        +float score
        +str comment
    }

    class SubmissionRecord {
        +Submission submission
        +str status
    }

    class CourseEvent {
        <<abstract>>
        +datetime created_at
        +student_id()* str
        +describe()* str
    }

    class SubmissionEvent {
        +Submission submission
        +student_id() str
        +describe() str
    }

    class AttendanceEvent {
        -_student_id: str
        +str lesson_topic
        +bool present
        +student_id() str
        +describe() str
    }

    class CommentEvent {
        -_student_id: str
        +str author
        +str text
        +student_id() str
        +describe() str
    }

    class DeadlineEvent {
        -_student_id: str
        +str laboratory_id
        +str due_date
        +student_id() str
        +describe() str
    }

    class CourseJournal {
        -_events: list~CourseEvent~
        +add_event(event: CourseEvent) None
        +events_for_student(student_id: str) Iterator~CourseEvent~
        +events_by_type(event_type: type~CourseEvent~) Iterator~CourseEvent~
        +summary() dict~str, int~
        +__len__() int
        +__iter__() Iterator~CourseEvent~
        +__getitem__(index: int | slice) CourseEvent | CourseJournal
    }

    class ScoreView {
        -_events: Iterable~CourseEvent~
        +__iter__() Iterator~float~
    }

    class FilteredJournalView {
        -_events: Iterable~CourseEvent~
        -_predicate: Callable
        +__iter__() Iterator~CourseEvent~
    }

    class CourseService {
        +dict~str, Student~ students
        +dict~str, Lab~ labs
        +list~SubmissionRecord~ records
        +CourseJournal journal
        -_snapshots: dict~str, dict~
        -_undo_stack: list~dict~
        +add_student(...) Student
        +add_lab(...) Lab
        +submit(...) Submission
        +set_submission_status(...) SubmissionRecord
        +create_snapshot(name: str) None
        +restore_snapshot(name: str) None
        +undo() bool
        +report_student(student_id: str) dict
        +report_group(group: str | None) dict
        +report_lab(lab_id: str) dict
        +report_missing() dict
        +top_students(limit: int) list
    }

    CourseEvent <|-- SubmissionEvent
    CourseEvent <|-- AttendanceEvent
    CourseEvent <|-- CommentEvent
    CourseEvent <|-- DeadlineEvent

    SubmissionEvent *-- Submission : содержит
    SubmissionRecord *-- Submission : оборачивает
    Student *-- Submission : хранит историю
    CourseJournal o-- CourseEvent : хранит
    ScoreView ..> CourseJournal : читает лениво
    FilteredJournalView ..> CourseJournal : фильтрует лениво

    CourseService *-- Student : управляет
    CourseService *-- Lab : управляет
    CourseService *-- SubmissionRecord : хранит
    CourseService *-- CourseJournal : ведёт
```

## 2. Диаграмма зависимостей модулей

Архитектура разделена на независимые слои. `__main__.py` запускает `cli.py`, который не содержит бизнес-логики и вычислений, а только разбирает команды и обращается к сервису, хранилищу и утилитам.

```mermaid
flowchart TD
    Main["__main__.py"] --> CLI["cli.py"]
    CLI --> Service["services/course_service.py"]
    CLI --> Storage["storage/ (json_store.py, csv_io.py)"]
    CLI --> Utils["utils/ (decorators.py, logging_setup.py, memory.py)"]
    CLI --> Exceptions["exceptions.py"]
    CLI --> Journal["models/journal.py"]

    Storage --> Service
    Storage --> Models["models/ (student.py, lab.py, submission.py, events.py)"]
    Storage --> Exceptions

    Service --> Models
    Service --> Journal
    Service --> Exceptions

    Journal --> Events["models/events.py"]
    Journal --> Exceptions
    Models --> Exceptions

    Tests["tests/ (test_models.py, test_services.py)"] --> Models
    Tests --> Service
    Tests --> Exceptions
```

## 3. Обоснование выбора коллекций

| Компонент | Коллекция | Причина выбора |
| --- | --- | --- |
| `CourseService.students` | `dict[str, Student]` | Уникальный доступ, проверка дубликатов и получение студента по `student_id` за $O(1)$ в среднем. |
| `CourseService.labs` | `dict[str, Lab]` | Быстрый поиск и контроль уникальности лабораторных работ по `lab_id` за $O(1)$ в среднем. |
| `CourseService.records` | `list[SubmissionRecord]` | Сохраняет хронологический порядок всех попыток сдачи, допускает несколько попыток для одной пары `(student_id, lab_id)`. |
| `Student._submissions` | `list[Submission]` | Хранит личную историю попыток студента в порядке добавления; наружу отдаётся через `@property` в виде кортежа `tuple` для защиты от внешнего изменения. |
| `Lab.tags` | `frozenset[str]` | Гарантирует уникальность нормализованных тегов, быструю проверку вхождения `tag in lab.tags` за $O(1)$ и неизменяемость после создания. |
| `CourseJournal._events` | `list[CourseEvent]` | Поддерживает индексирование, срезы (`journal[1:4]`) и последовательный обход в порядке поступления событий. |
| `CourseService._undo_stack` | `list[dict[str, object]]` | Работает как стек LIFO: `append()` и `pop()` с конца выполняются за $O(1)$. |
| `CourseService._snapshots` | `dict[str, dict[str, object]]` | Именованные снимки состояния с доступом по имени за $O(1)$. |
| Расчёт долгов (`report_missing`) | `set[str]` | Вычисление разности множеств `all_lab_ids - done` выполняется эффективно без вложенных циклов поиска. |

## 4. Псевдокод и сложность двух алгоритмов

### Алгоритм 1. Построение рейтинга студентов с учётом ничьих (`top_students`)

**Псевдокод:**
```text
FUNCTION top_students(students, limit):
    IF limit <= 0:
        RAISE ValidationError

    ranked = []
    FOR EACH s IN students.values():
        ranked.APPEND((s.student_id, s.average_score))

    SORT ranked BY (-score, student_id)

    IF len(ranked) <= limit:
        RETURN ranked

    cutoff = ranked[limit - 1].score
    result = []
    FOR EACH item IN ranked:
        IF item.score >= cutoff:
            result.APPEND(item)
    RETURN result
```

**Оценка сложности:**
* $N$ - число студентов, $M$ - среднее число попыток на одного студента (всего попыток: $K = N \cdot M$)
* **Время:** $O(K + N \log N)$ - вычисление среднего балла по всем попыткам занимает $O(K)$, встроенная сортировка Timsort занимает $O(N \log N)$, финальный проход - $O(N)$.
* **Память:** $O(N)$ для хранения списка `ranked` и результирующего списка `result`.

### Алгоритм 2. Определение списка несданных работ (`report_missing`)

**Псевдокод:**
```text
FUNCTION report_missing(students, labs):
    all_lab_ids = SET(labs.keys())
    missing = DICT()

    FOR EACH (sid, student) IN students.items():
        done = SET()
        FOR EACH sub IN student.submissions:
            done.ADD(sub.laboratory_id)
        diff = all_lab_ids - done
        missing[sid] = SORT(diff)

    RETURN missing
```

**Оценка сложности:**
* $N$ - число студентов, $L$ - число лабораторных работ, $K$ - суммарное число всех попыток сдачи.
* **Время:** $O(K + N \cdot L \log L)$ - построение множеств `done` суммарно требует $O(K)$, разность множеств для каждого студента - $O(L)$, сортировка оставшихся идентификаторов в худшем случае (ничего не сдано) - $O(L \log L)$ на студента.
* **Память:** $O(N \cdot L)$ в худшем случае для хранения итогового словаря `missing`.

## 5. Схема ссылок текущего состояния и снимка

Для обеспечения независимости снимков и стека `undo` от последующих изменений в `CourseService._capture_state()` применяется `copy.deepcopy()`. В отличие от поверхностного копирования (`copy()`), при котором словари и списки внутри снимка и текущего состояния продолжали бы ссылаться на одни и те же объекты `Student`, `Submission` и `CourseJournal`, глубокая копия полностью разрывает общие изменяемые ссылки:

```text
Текущее состояние (service)                  Снимок (backup / _snapshots["v1"])
┌───────────────────────────┐                ┌───────────────────────────┐
│ students (dict #1)        │                │ students (dict #2)        │
│   "s001" ──► Student #1   │   deepcopy()   │   "s001" ──► Student #2   │
│                └─ _subs #1│  ───────────►  │                └─ _subs #2│
│ labs (dict #1)            │  (нет общих    │ labs (dict #2)            │
│ records (list #1)         │   мутабельных  │ records (list #2)         │
│ journal (CourseJournal #1)│   ссылок)      │ journal (CourseJournal #2)│
└───────────────────────────┘                └───────────────────────────┘
```

При добавлении новой попытки в `Student #1._submissions #1` объект `Student #2._submissions #2` в снимке остаётся неизменным. При вызове `restore_snapshot()` в сервис записывается ещё одна глубокая копия сохранённого снимка (`deepcopy(self._snapshots[key])`), чтобы повторное восстановление того же снимка оставалось безопасным.

## 6. Сравнение памяти списка и генератора

В модуле `course_tracker/utils/memory.py` реализована функция `compare_list_vs_generator(sample_size=100_000)` (доступна через команду `memory profile`). Оба конвейера выполняют одинаковую цепочку преобразований над выборкой из `100 000` элементов и проверяют совпадение контрольной суммы (`sum`):

1. **Списковый конвейер:** на каждом шаге создаётся и хранится в памяти полный промежуточный список (`list_stage_1`, `list_stage_2`, `list_stage_3`). Все три списка одновременно находятся в ОЗУ до завершения расчёта, поэтому пиковая память растёт линейно: $O(N)$.
2. **Генераторный конвейер:** используются выражения-генераторы (`gen_stage_1`, `gen_stage_2`, `gen_stage_3`). Элементы вычисляются по одному по запросу функции `sum()` без материализации промежуточных списков, поэтому дополнительная память константна: $O(1)$.

| Подход | Размер выборки | Алгоритмическая память | Поведение при обработке |
| --- | --- | --- | --- |
| **Списки (`list comprehension`)** | `100 000` | $O(N)$ | Материализует все этапы целиком, пик памяти в сотни раз выше. |
| **Генераторы (`generator expr`)** | `100 000` | $O(1)$ | Потоковая обработка по одному элементу, минимальный пик памяти. |

В рамках приложения тот же ленивый принцип применён в `ScoreView`, `FilteredJournalView`, `CourseJournal.events_for_student()` и `CourseJournal.events_by_type()`.

## 7. Описание иерархии исключений

Все ошибки предметной области наследуются от общего базового класса `CourseTrackerError` (модуль `course_tracker/exceptions.py`), что позволяет в `cli.py` централизованно перехватывать ожидаемые прикладные ошибки, не скрывая системные сбои:

```text
Exception
└── CourseTrackerError          # базовое исключение приложения
    ├── ValidationError         # нарушение инвариантов (пустой ID, балл вне диапазона и т. д.)
    ├── DuplicateError          # попытка повторной регистрации существующего ID
    └── NotFoundError           # отсутствие запрашиваемого студента, работы, попытки или снимка
```

* `ValidationError` - возбуждается в моделях (`Student`, `Lab`, `Submission`), сервисе (`submit`, `set_submission_status`, `create_snapshot`, `top_students`) и при проверке входных файлов (`json_store.py`, `csv_io.py`).
* `DuplicateError` - возбуждается в `CourseService.add_student()` и `CourseService.add_lab()` при совпадении ключа.
* `NotFoundError` - возбуждается при обращении к несуществующему студенту, работе, попытке или снимку.

## 8. Описание атомарного сохранения и транзакции

### Атомарное сохранение в JSON (`_write_json_atomic`)

Запись состояния в `course_tracker/storage/json_store.py` выполняется в два шага:

1. Данные сначала полностью сериализуются во временный файл `state.json.tmp` в той же директории.
2. После успешного закрытия файла выполняется атомарная замена `tmp_path.replace(path)`.

Если процесс аварийно завершится во время сериализации или записи, исходный `state.json` останется неповреждённым.

### Транзакционность операций в памяти (`_run_atomic`)

Каждая изменяющая операция в `CourseService` (`add_student`, `add_lab`, `submit`, `set_student_active`) оборачивается в метод `_run_atomic(action)`:

1. Перед выполнением операции создаётся независимая точка отката `backup = self._capture_state()`.
2. Выполняется целевое действие `action()`.
3. При любом исключении вызывается `self._restore_state(backup)`, полностью возвращающий сервис в исходное согласованное состояние, после чего исключение пробрасывается выше.
4. При успехе `backup` помещается в стек `self._undo_stack` для последующей отмены командой `undo`.

## 9. Таблица тестовых сценариев

Автоматические модульные тесты выполнены на `pytest` и проверяют модели и сервис напрямую в памяти (без запуска CLI и без реальных файлов):

| № | Файл | Тестовый сценарий | Что проверяется | Ожидаемый результат |
| --- | --- | --- | --- | --- |
| 1 | `tests/test_models.py` | Создание корректного студента | Инициализация `Student` с валидными данными | Поля `student_id` и `name` сохранены корректно |
| 2 | `tests/test_models.py` | Пустой ID или имя студента | Проверка инвариантов `Student` | Возбуждается `ValidationError` |
| 3 | `tests/test_services.py` | Повторная регистрация ID | Проверка уникальности в `CourseService.add_student` | Возбуждается `DuplicateError` |
| 4 | `tests/test_models.py` | Создание корректной работы | Инициализация `Lab` и нормализация тегов | Поля и `frozenset` тегов корректны |
| 5 | `tests/test_models.py` | Балл за пределами диапазона | Инвариант `Submission` (и проверка `max_score` в сервисе) | Возбуждается `ValidationError` |
| 6 | `tests/test_services.py` | Несколько попыток и лучший балл | `submit()` и `best_score()` | Автоматическая нумерация попыток, возвращается максимум |
| 7 | `tests/test_services.py` | Расчёт среднего результата | `Student.average_score` через отчёт сервиса | Корректное среднее значение (`pytest.approx`) |
| 8 | `tests/test_services.py` | Список несданных работ | `CourseService.report_missing()` | Возвращаются только ID работ без попыток |

## 10. Два найденных и исправленных дефекта

### Дефект 1. Отсутствие вызова `_run_atomic(_op)` в `CourseService.add_lab`

* **Симптом:** тесты `test_multiple_attempts_best_and_average_score`, `test_missing_labs_report` и `test_submit_rejects_score_above_lab_max` падали с `NotFoundError: Работа 'lab_01' не найдена`, хотя `service.add_lab(...)` вызывался без ошибок.
* **Причина:** внутри метода `add_lab()` была объявлена вложенная функция `_op()`, но в конце метода отсутствовал вызов `return self._run_atomic(_op)` - словарь `self.labs` оставался пустым.
* **Исправление:** добавлен возврат `return self._run_atomic(_op)`, после чего лабораторные работы стали корректно сохраняться и все тесты прошли.

### Дефект 2. Общий список событий как атрибут класса в `CourseJournal` и потеря поля `group` в `Student`

* **Симптом:** при создании нескольких журналов `CourseJournal` события из одного журнала попадали в другой, а при срезе `journal[1:4]` возникал `TypeError` из-за отсутствия `__init__`. Дополнительно в `Student.__init__` аргументы `group` и `is_active` принимались в сигнатуре, но не сохранялись в атрибуты экземпляра, а в `json_store.py` не сохранялся флаг `is_active`.
* **Причина:** объявление изменяемой коллекции `_events: list[CourseEvent] = []` на уровне класса (общей для всех экземпляров) вместо инициализации внутри `__init__`, а также пропуск присваиваний `self.group` / `self.is_active`.
* **Исправление:** в `CourseJournal` добавлен `__init__`, создающий отдельный `self._events` для каждого экземпляра; в `Student` добавлено сохранение `self.group` и `self.is_active`, а в `json_store.py` - сериализация и восстановление `is_active` (и `journal`).

## 11. Вывод о применении тем всех разделов курса

В ходе выполнения лабораторной работы № 5 все ключевые механизмы Python были объединены в едином многофайловом приложении **CourseTracker**:

* **Типы данных и коллекции:** осознанный выбор `dict`, `list`, `tuple`, `set` и `frozenset` для баланса между скоростью операций ($O(1)$ для поиска и контроля уникальности) и неизменяемостью.
* **Ссылочная модель и копирование:** реализация независимых снимков состояния и стека `undo` с помощью `copy.deepcopy()`.
* **Алгоритмы и оценка сложности:** проектирование и анализ сортировки рейтинга с ничьими и вычисления долгов через операции над множествами.
* **Итераторы, генераторы и Python Data Model:** реализация протоколов `__len__`, `__iter__`, `__getitem__` со срезами, а также многоразовых ленивых представлений (`ScoreView`, `FilteredJournalView`).
* **Объектно-ориентированное проектирование:** применение наследования через `ABC` (`CourseEvent`), композиции (`CourseService`, `CourseJournal`, `SubmissionRecord`), `@dataclass`, `@property`, `@classmethod` и `@staticmethod`.
* **Исключения, файловый ввод-вывод и надёжность:** доменная иерархия исключений, атомарная запись в JSON, транзакционный откат `_run_atomic`, отказоустойчивый импорт CSV с `ImportReport`.
* **Инженерные практики:** структурирование пакета под запуск `python -m course_tracker`, декоратор аудита операций, файловое логирование, профилирование памяти через `sys.getsizeof()` и `tracemalloc`, модульное тестирование на `pytest` и ведение технической документации (`README.md` и `REPORT.md`).
