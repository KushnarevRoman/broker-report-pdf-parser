# Broker Report PDF Parser

CLI-скрипт для разборки PDF брокерского отчета Т-Банка на отдельные CSV-файлы по структурам таблиц.

## Что делает

- собирает многостраничные повторяющиеся таблицы в один CSV;
- раскладывает секции `1.1-7` по отдельным файлам;
- пишет `manifest.json` с найденными заголовками, количеством строк и списком выходных файлов.

## Важно

- не публикуйте исходные PDF-отчеты и распарсенные CSV, если в них есть персональные или финансовые данные;
- в `.gitignore` уже исключены `PDF`, каталоги `parsed*`, виртуальные окружения и служебный кэш Python.

## Установка

```bash
python3 -m venv .venv_broker_pdf
./.venv_broker_pdf/bin/pip install -r broker_report_pdf_parser/requirements.txt
```

## Запуск

```bash
./.venv_broker_pdf/bin/python broker_report_pdf_parser/parse_broker_report.py \
  --input "/Users/romakushnarev/Downloads/broker-report-2026-01-01-2026-05-21.pdf"
```

С выводом в свой каталог:

```bash
./.venv_broker_pdf/bin/python broker_report_pdf_parser/parse_broker_report.py \
  --input "/abs/path/report.pdf" \
  --output-dir "/abs/path/parsed-report"
```

## Основные выходные файлы

- `section_1_1_executed_trades.csv`
- `section_2_cash_balances.csv`
- `section_2_cash_operations.csv`
- `section_3_1_security_movements.csv`
- `section_3_2_derivative_movements.csv`
- `section_3_3_derivative_positions.csv`
- `section_3_4_accrued_unwithheld_service_fees.csv`
- `section_3_5_withheld_service_fees.csv`
- `section_4_1_securities_reference.csv`
- `section_4_3_derivatives_reference.csv`
- `section_5_report_codes.csv`
- `section_6_trading_modes.csv`
- `section_7_counterparties.csv`
- `manifest.json`

## Ограничение

Скрипт заточен под текущий формат PDF-отчетов Т-Банка с текстовым слоем. Если банк сильно поменяет верстку или PDF будет только сканом без текста, потребуется доработка.
