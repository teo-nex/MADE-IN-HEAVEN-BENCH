# SWE-bench Multilingual

Выборка из четырёх задач. Каждая строка [tasks.jsonl](tasks.jsonl) содержит условие и исходный commit проекта. У оператора есть полные исходные строки для оценщика в `evaluator.jsonl.gz`. [Источник и ревизии](source.json).

| Задание | Что исправить |
| --- | --- |
| `burntsushi__ripgrep-2576` | Неполные совпадения при поиске с `--word-regexp` в Rust |
| `hashicorp__terraform-34580` | Обработка файлов `.tfmock.hcl` командой форматирования в Go |
| `apache__druid-14136` | Пустой интервал ошибочно включает данные в Java |
| `vuejs__core-11915` | Обработка фигурных скобок в textarea с директивой `v-pre` в TypeScript |

Запускайте независимый оценщик с Docker из этого каталога в отдельном Python-окружении. Агент получает рабочее дерево на `base_commit` и `problem_statement`. Для каждого режима сохраните отдельный JSONL патчей с полями `instance_id`, `model_patch` и `model_name_or_path`. Укажите уникальный `--run-id` для каждой попытки, поскольку раннер кеширует результаты.

```sh
python -m pip install 'git+https://github.com/SWE-bench/SWE-bench.git@02e7a74ffd0b707aab73d203fe87bdc7c76afc8e'
gzip -dc evaluator.jsonl.gz > /tmp/skybench-multilingual.jsonl
swebench eval /tmp/skybench-multilingual.jsonl -p /absolute/path/predictions.jsonl --run-id multilingual-clean-01 -j 1
```

[Официальный оценщик](https://github.com/SWE-bench/SWE-bench/tree/02e7a74ffd0b707aab73d203fe87bdc7c76afc8e) · [Карточка датасета](DATASET-CARD.md)
