# SWE-fficiency

Три задачи на оптимизацию. Для pandas это сравнение временных рядов, для NumPy — производительность `einsum`, для SciPy — `binned_statistic_2d`. В [tasks.jsonl](tasks.jsonl) сохранены условия и оригинальные workload-скрипты. [Исходники и фиксированные ревизии](source.json).

Выдайте агенту исходное дерево на `base_commit`, условие и workload. Для оценки используйте выделенный Linux-хост с Docker, одинаковые CPU и память, последовательные замеры. На этом же хосте сначала измерьте авторский патч. По документации авторов для одного worker рекомендуется 4 vCPU и 16 ГБ RAM.

Команды из каталога набора, с отдельным окружением Python 3.12. Каждая запись predictions содержит `instance_id`, `model_patch`, `model_name_or_path`. В примере метка модели в файле — `agent`. Для каждого режима и повторения выбирайте уникальный идентификатор.

```sh
python -m pip install 'git+https://github.com/swefficiency/swefficiency.git@12d32a2d6800824a7d84bdb6797b5708e7b7957f'
gzip -dc evaluator.jsonl.gz > /tmp/skybench-efficiency.jsonl
swefficiency eval --dataset /tmp/skybench-efficiency.jsonl --run_id perf-clean-01 --num_workers 1
swefficiency eval --dataset /tmp/skybench-efficiency.jsonl --run_id perf-clean-01 --num_workers 1 --prediction_path /absolute/path/predictions.jsonl
swefficiency report --gold_run logs/run_evaluation/perf-clean-01/gold --pred_run logs/run_evaluation/perf-clean-01/agent
```

Выборка составлена из работ Jeffrey J. Ma и соавторов. Авторские условия распространения указывают Apache 2.0 для программ и CC BY 4.0 для остальных материалов. Строки датасета отобраны из трёх исходных шардов. [Публикация авторов](https://swefficiency.com/) · [Исходный README и лицензирование](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/README.md)
