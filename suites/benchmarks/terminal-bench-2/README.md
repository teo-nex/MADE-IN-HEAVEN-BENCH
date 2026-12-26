# Terminal-Bench 2.0

Три полных задания в формате Harbor. В каталогах сохранены условия, контейнерные окружения, авторские решения и проверки. [Ревизия импорта](source.json).

| Задание | Результат |
| --- | --- |
| [multi-source-data-merger](tasks/multi-source-data-merger/instruction.md) | Объединённый Parquet и JSON-отчёт о конфликтах |
| [sqlite-with-gcov](tasks/sqlite-with-gcov/instruction.md) | Сборка SQLite с инструментированием gcov |
| [build-cython-ext](tasks/build-cython-ext/instruction.md) | Работающие расширения pyknotid, совместимые с заданной NumPy |

Из корня Skybench в окружении с Harbor и Docker можно проверить авторские решения. Образам и проверкам может потребоваться сеть для получения зависимостей.

```sh
harbor run --path benchmarks/terminal-bench-2/tasks --agent oracle --n-concurrent 1
```

Для сравнения выдайте каждому участнику одну и ту же инструкцию и начальное окружение задания. Каталоги `solution/` и `tests/` остаются у оператора. Фиксируйте версию Harbor и digest каждого образа. [Оригинал Terminal-Bench](https://github.com/harbor-framework/terminal-bench-2/tree/2fd12b88aafdd04a52c298e3940bcb189f9766d6) · [Harbor](https://github.com/harbor-framework/harbor)
