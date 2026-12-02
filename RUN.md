# Запуск KARDON

KARDON работает локально на Windows, Linux и macOS. Нужен только Python 3.10+;
Node.js не нужен, если используется release ZIP с готовым `web/static`.

## Windows

Двойной клик по `START.bat` или:

```powershell
py -3 start.py
```

## macOS / Linux

```sh
chmod +x start.sh
./start.sh
```

или:

```sh
python3 start.py
```

Первый запуск создаёт `.venv`, ставит веб-зависимости и открывает
`http://127.0.0.1:8000`. Если порт занят, лаунчер выберет следующий свободный.

## Полезные флаги

```text
python start.py --check        только проверить окружение
python start.py --no-browser   не открывать браузер
python start.py --rebuild      пересобрать frontend (нужен Node.js)
python start.py --port 8010    другой стартовый порт
```

## Если что-то не запускается

- Нет Python: установите 3.10+ с python.org и включите `Add Python to PATH`.
- Нет моделей: появятся предупреждения, интерфейс откроется, но анализ может
  быть недоступен. В предварительной сборке фронтенда веса устанавливаются отдельно. После первого запуска выполните `tools/fetch_model.py --all` через Python из `.venv`.
- Нет `web/static`: используйте release ZIP или установите Node.js и запустите
  `python start.py --rebuild`.
- Порт занят: лаунчер сам возьмёт следующий; адрес печатается в консоли.
