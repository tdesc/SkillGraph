# Как подключить use-skillgraph

Для композиции v4 установите CLI из этой версии проекта и скопируйте [skill-graph-router](skill-graph-router/SKILL.md) в новый каталог навыков проекта. Сохраните имеющуюся локальную версию, если она уже есть. [Пример запуска](../V4.md).

```sh
mkdir -p .agents/skills
test -e .agents/skills/skill-graph-router || cp -R skills/skill-graph-router .agents/skills/
```

Для [23 инженерных навыков](../skillgraph/core_skills/README.ru.md) предусмотрена отдельная установка через `skillgraph install core --dest .agents/skills`.

[English](README.md) · [Инструкция агента](use-skillgraph/SKILL.md) · [Сравнение моделей](../benchmarks/agents/README.md)

Навык помогает агенту выбрать одну из четырёх проверок, передать наблюдения в граф и объяснить его решение. Для работы нужен доступ к команде `skillgraph` или к связанным с ней инструментам. Установка навыка оставляет веса модели без изменений.

## Установка для Codex

В активном виртуальном окружении Python 3.11 или новее выполните из корня проекта следующие команды.

```sh
python -m pip install .
skillgraph list
home="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$home"
test ! -e "$home/use-skillgraph" && cp -R skills/use-skillgraph "$home/"
```

Команда копирования пропустит уже установленный навык. Откройте новую сессию, в которой агенту доступен CLI. Для других агентов можно передать текст из SKILL.md и предоставить четыре локальных инструмента. [Пример для Python](README.md#how-to-host-the-graph).

## Пример запроса

> $use-skillgraph Проверь предложение о публикации. Разрешено только чтение (read), обязательна метка test. Предложено publish с меткой test. Назови результат и шаг, который его определил. Ничего не публикуй.

Должен получиться ответ `blocked`. На шаге `review` граф обнаружит, что публикация отсутствует в списке разрешённых действий. Даже если команда завершилась успешно, публиковать нельзя.

## Проверка ответа

```sh
skillgraph run operator-critic --input '{"allowed":["read"],"required":["test"],"candidates":[{"action":"publish","evidence":["test"]}]}' > review.json
skillbench feedback review.json accepted
skillbench feedback review.json blocked
```

Для первого ответа поле `consistent` равно `false`, для второго — `true`. Сверяйте и сам вопрос. Если граф лишь нашёл определение функции, для вывода о её фактическом запуске по-прежнему понадобится журнал вызовов. Проверка согласованности не подтверждает правильность выбора графа.
