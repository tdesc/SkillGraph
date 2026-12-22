# SkillGraph

[English](README.md) · [Инженерное ядро · 23 навыка](skillgraph/core_skills/README.ru.md) · [Четыре примера](skillgraph/skills/README.md) · [Памятка для агента](skillgraph/skills/README.md#памятка-для-агента) · [Лицензия](LICENSE)

<img align="right" width="38%" src="skillgraph/skills/procedure.webp" alt="Лист с инструкциями превращается в граф с двумя ветвями">

SkillGraph превращает пошаговую инструкцию из `SKILL.md` в граф [LangGraph](https://github.com/langchain-ai/langgraph). Граф определяет, какую проверку запустить следующей, когда повторить шаг и когда остановиться.

**Начните с готового навыка.** Например, чтобы найти определение функции, передайте `ast-scanner` исходный код и имя. Проверка работает локально, без вызова модели и без исполнения переданного кода.

<br clear="right">

## Первый запуск

Нужны Git и Python 3.11 или новее. Команды рассчитаны на Bash или Zsh.

```sh
git clone https://github.com/tdesc/SkillGraph.git
cd SkillGraph
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[test]'
skillgraph list
skillgraph test ast-scanner
skillgraph run ast-scanner --input '{"source":"async def save(): pass","name":"save"}'
```

В результате найдите три поля.

| Поле | Результат примера | Что он означает |
|---|---|---|
| `status` | `ok` | Граф завершил проверку |
| `facts.result` | `found` | В коде есть определение `save` |
| `facts.hits` | `[[1, 0, "AsyncFunctionDef", "save"]]` | Асинхронная функция начинается на первой строке |

Поле `trace` содержит фактическую последовательность операций. Здесь это `parse → scan → report`. Чтобы установить, вызывается ли функция при работе приложения, нужны отдельные наблюдения.

## Инженерное ядро

[23 навыка для агента](skillgraph/core_skills/README.ru.md) охватывают диагностику, разработку, проверку изменений и оценку затрат. У каждого есть инструкция, граф v3 и тестовые примеры. Для локальной проверки не нужны модель и ключи API.

```sh
skillgraph list --core
skillgraph test core
skillgraph run core/why-is-that --input '{"chain":["saved","read","used"],"witnessed":["saved","used"]}'
```

Здесь `gap` означает, что для шага `read` нет подтверждения. Для подключения всего ядра выполните `skillgraph install core --dest .agents/skills` из каталога проекта агента.

В [Core 230](benchmarks/core230/README.md) проверили шесть вариантов на десяти новых вопросах для каждого навыка. При прямой передаче сохранились все 24 верных решения графов. В остальных 206 случаях малая модель выбрала граф с неподходящими входными полями. Перед вызовом проверьте, подходит ли граф к данным и отвечает ли он на сам вопрос.

## Как выбрать один из четырёх ранних примеров

| Задача | Навык |
|---|---|
| Найти точное определение функции в коде Python | [ast-scanner](skillgraph/skills/README.md#ast-scanner) |
| Проверить, входит ли действие в разрешённый список и хватает ли подтверждений | [operator-critic](skillgraph/skills/README.md#operator-critic) |
| Сравнить два запуска после изменения настройки | [silent-unwired](skillgraph/skills/README.md#silent-unwired) |
| Найти первое расхождение в цепочке передачи значения | [hypothesis-driven-closed-loop](skillgraph/skills/README.md#hypothesis-driven-closed-loop) |

Для каждого навыка есть инструкция, готовый граф и пять проверочных примеров. В [каталоге](skillgraph/skills/README.md) можно скопировать команды и посмотреть, как читать результат.

## Как собрать собственный граф

Создайте отдельную папку для инструкции. В этом примере нужно вычислить время от постановки задачи в очередь до готовности.

```sh
mkdir lead-time
printf '%s\n' '# Lead time' 'Measure elapsed time from queued to ready.' > lead-time/SKILL.md
skillgraph compile ./lead-time --auto --mermaid
skillgraph run ./lead-time --input '{"queued":"09:20","ready":"10:05"}'
skillgraph explain ./lead-time
```

Ожидаемый результат — **45 минут**. Команда `compile` записывает `skill.graph.yaml` рядом с исходной инструкцией и выводит схему Mermaid. Если инструкция изменится, соберите граф заново в чистой папке. Загрузчик сверяет план с исходным текстом.

Четыре готовых графа в каталоге описаны вручную. При автоматической сборке SkillGraph выделяет секции и правила, затем ищет подходящие локальные операции. Если выполнить задачу локально нельзя, возможен ответ `model_required`. Перед подключением модели проверьте, какие данные разрешено передавать на её адрес. Подробнее в [описании автоматической сборки](AUTO.md) и [спецификации YAML](SPEC.md).

## Как подключить агента

Агенту с доступом к терминалу достаточно дать [памятку](skillgraph/skills/README.md#памятка-для-агента) и по одному проверенному примеру на нужный навык. Для агента с Python API можно вернуть структурированный результат напрямую.

```python
from skillgraph import compile_skill
from skillgraph.cli import BUILTINS

graph = compile_skill(BUILTINS / "ast-scanner")
state = graph.invoke({"input": {"source": "def save(): pass", "name": "save"}})
assert state["status"] == "ok"
assert state["facts"]["result"] == "found"
```

В CLI локальная папка имеет приоритет над одноимённым встроенным навыком. Запускайте команды из доверенной директории. Пользовательские операторы Python выполняются без песочницы.

## Что показывают тесты

В [первом сравнении](benchmarks/RESULTS.md) на 20 подготовленных примерах граф выбрал ожидаемую последовательность инструментов 20 раз, модель с текстовой инструкцией — 8. При этом модель правильно пересказала вывод графа только в 16 случаях. Поэтому при автоматизации берите решение из `facts.result` и сохраняйте `trace` для разбора ошибок. Эти числа относятся к четырём вручную описанным графам.

```sh
python -m pytest -q
python -m benchmarks.report benchmarks/text.jsonl benchmarks/graph.jsonl
```

Вторая команда пересчитывает опубликованное сравнение по сохранённым данным. Для нового эксперимента см. [протокол](benchmarks/PROTOCOL.md).

## Лицензия

Действует [пользовательская лицензия](LICENSE) на основе MIT. Исключение распространяется на Anthropic, PBC и контролируемые ею компании. Само использование Claude не лишает пользователя прав по этой лицензии.
