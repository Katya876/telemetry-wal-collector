# JavaScript-часть задания

Python — основной сборщик телеметрии. На Node.js реализованы две части, чтобы
программа покрывала оба языка задания:

* `validate.js` — валидация скаляров (`bool`, `int`, `float`, отклонение `NaN`/`Inf`, строк и объектов);
* `window.js` — окно видимости на 3600 точек; читает JSON-снимок Python и пересчитывает окно.

## Запуск

```bash
python main.py --ticks 2        # сначала создать data/window_snapshot.json
cd js
node validate.js                # демо валидатора
node window.js                  # создать data/window_js.json
```

Можно указать свои пути: `node window.js ../data/window_snapshot.json ../data/window_js.json`.

Зависимостей нет — только встроенные `fs`/`path`, Node.js 18+.
