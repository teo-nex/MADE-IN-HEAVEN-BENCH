# FeatureBench v1.1 Lite

Все 30 задач авторского split `lite`. Условия в [tasks.jsonl](tasks.jsonl), исходный Parquet с материалами оценщика в `lite.parquet`. [Ревизии и SHA-256](source.json).

Агенту выдайте одно условие и чистое рабочее дерево, подготовленное стандартным FeatureBench runtime для данного уровня. Для level 1 используйте `RuntimeHandler.initialize_runtime(..., white_box=False)` и штатную очистку кешей пакетов. Исходный образ до подготовки может содержать реализацию. Оператор сохраняет Git diff с новыми файлами и проверяет его отдельно.

Оценщику нужны Python 3.12+, контейнерный движок и образы выбранных задач. Установите раннер в отдельное окружение. JSONL predictions содержит по одной строке с полями `instance_id`, `model_patch`, `model_name_or_path`, `n_attempt=1` на задание и режим. Для каждого режима используйте свой каталог результатов.

```sh
python -m pip install 'git+https://github.com/LiberCoders/FeatureBench.git@08b25d95421f65d4600d387c5cf74e5bb3756a20'
fb eval --predictions-path /absolute/path/output.jsonl --include-failed \
  --dataset LiberCoders/FeatureBench --split lite --n-concurrent 1 \
  --data-version 76b4a4566e04f4bcc13c35125d4f301791efa736
```

[Подготовка окружения](https://github.com/LiberCoders/FeatureBench/blob/08b25d95421f65d4600d387c5cf74e5bb3756a20/featurebench/infer/runtime.py) · [Оценщик](https://github.com/LiberCoders/FeatureBench/blob/08b25d95421f65d4600d387c5cf74e5bb3756a20/docs/eval.md) · [Карточка и лицензия датасета](DATASET-CARD.md)
