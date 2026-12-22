# Инженерное ядро SkillGraph

[English](README.md) · [Общий обзор](../../README.ru.md) · [Лицензия](../../LICENSE)

В каждой из 23 папок лежат инструкция для агента `SKILL.md`, скомпилированный граф v3 `skill.graph.yaml` и примеры `cases.yaml`. Текстом можно пользоваться отдельно. Локальные проверки работают без ключей API, модели, серверов и Docker. Для работы в реальном браузере или репозитории агенту нужны соответствующие инструменты и доступ.

## Первый запуск

В виртуальном окружении Python 3.11 или новее выполните из корня репозитория следующие команды.

```sh
python -m pip install .
skillgraph list --core
skillgraph test core
skillgraph explain core/schema-contract-audit
skillgraph run core/schema-contract-audit --input '{"version":"2","read_version":"2","required":["retry"],"sent":{"retry":false},"received":{"retry":0}}'
```

В ответе будет `facts.result = changed`. Поле `facts.evidence[0].field` укажет на `retry`. При передаче логическое значение `false` превратилось в число `0`. Чтобы найти причину, сравните данные до и после каждого преобразования.

## Подключение агента

Перейдите в проект, где работает агент. Убедитесь, что его терминал видит `skillgraph`. Для пробы в Codex установите два навыка.

```sh
skillgraph install core/schema-contract-audit core/why-is-that --dest .agents/skills
```

Для установки всего ядра в чистый каталог используйте альтернативную команду.

```sh
skillgraph install core --dest .agents/skills
```

Если одно из имён уже занято, установка остановится до копирования. Для другого агента укажите его каталог навыков. Если он не умеет находить `SKILL.md`, передайте ему инструкцию напрямую. Откройте новую сессию и попробуйте запрос.

> Примени $schema-contract-audit. Отправитель v2 передал retry=false. Получатель v2 прочитал retry=0. Проверь поле и объясни, что ещё нужно выяснить.

Подсказки по формату входа и пример есть в `skillgraph explain core/ИМЯ`. При запуске по пути к папке укажите `--operation core/ИМЯ`. Без этого v3 может вернуть `model_required`. Для запуска по имени `core/ИМЯ` флаг не нужен.

## Как выбрать навык

| Задача | Навык |
|---|---|
| Проверить исправление и найти пропущенный шаг | [swe-repair-cycle](swe-repair-cycle/SKILL.md) |
| Измерить время от получения задачи до первого PR | [git-pr-velocity](git-pr-velocity/SKILL.md) |
| Проверить свежесть снимка и однозначность элемента интерфейса | [playwright](playwright/SKILL.md) |
| Решить, ждать ли чужой прогон тестов | [coordinate-agent-tests](coordinate-agent-tests/SKILL.md) |
| Сопоставить прогнозы конкурирующих гипотез с наблюдением | [hypothesis-driven-closed-loop](hypothesis-driven-closed-loop/SKILL.md) |
| Проверить влияние настройки на аргумент вызова | [silent-unwired](silent-unwired/SKILL.md) |
| Найти первое расхождение или пропуск в трассе | [first-causal-break-hunter](first-causal-break-hunter/SKILL.md) |
| Выявить недопустимый переход графа | [graph-risk-repair](graph-risk-repair/SKILL.md) |
| Найти первое недоказанное звено объяснения | [why-is-that](why-is-that/SKILL.md) |
| Сверить действие с полномочиями и результатом | [nla-operator-critic](nla-operator-critic/SKILL.md) |
| Найти заявления без доказательств или с опровержением | [fable-review](fable-review/SKILL.md) |
| Проверить зависимость с помощью контрольных вмешательств | [closed-loop-verifier](closed-loop-verifier/SKILL.md) |
| Проверить, ловит ли тест внесённую поломку | [causal-chain-test-audit](causal-chain-test-audit/SKILL.md) |
| Сверить владельца, версию и прочитанное значение | [audit-architecture-conformance](audit-architecture-conformance/SKILL.md) |
| Выявить потерю поля или смену типа | [schema-contract-audit](schema-contract-audit/SKILL.md) |
| Выяснить, влияет ли уточнение на решение | [unnecessary-gate-audit](unnecessary-gate-audit/SKILL.md) |
| Остановить повторяющуюся диагностику | [circuit-breaker](circuit-breaker/SKILL.md) |
| Проверить, сработало ли изменение в пробном запуске | [wasted-time](wasted-time/SKILL.md) |
| Убрать дубликаты вызовов и оценить расходы по тарифу | [llm-cost-tracker](llm-cost-tracker/SKILL.md) |
| Выявить выход за границы запроса | [nobody-asked](nobody-asked/SKILL.md) |
| Выбрать из доступных процедур | [skill-router](skill-router/SKILL.md) |
| Восстановить связи и длительность попыток | [agent-session-audit](agent-session-audit/SKILL.md) |
| Найти потерянные при редактуре фразы и числа | [human-readable](human-readable/SKILL.md) |

## Границы проверки

Инструкции написаны на английском. Агент исследует задачу и собирает данные. Граф проверяет конкретное условие на переданных наблюдениях. Например, `playwright` сверяет переданные снимки и признаки элемента. Сам граф браузер не запускает. Успешный запуск проверки не даёт разрешения на действие. Если данных нет, сообщите о пробеле.

Имена без `core/` сохранены за [четырьмя ранними примерами](../skills/README.md). Публичные адаптации отличаются от исходников в [первом исследовании](../../benchmarks/holdout/README.md). Его оценки к этим версиям неприменимы.

В [Core 230](../../benchmarks/core230/README.md) для каждого публичного навыка подготовили десять новых вопросов. На одних и тех же задачах проверили шесть вариантов работы малой модели и отдельно запустили более крупную. В [методике](../../benchmarks/core230/METHOD.md) описано, что видел агент и как учитывались ошибки выбора графа.
