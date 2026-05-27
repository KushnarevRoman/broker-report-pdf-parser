#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

import pandas as pd
import pdfplumber


HEADING_QUERIES = {
    "1.1": "1.1 Информация о совершенных",
    "1.2": "1.2 Информация о неисполненных",
    "1.3": "1.3 Сделки за расчетный период",
    "2": "2. Операции с денежными средствами",
    "3.1": "3.1 Движение по ценным бумагам инвестора",
    "3.2": "3.2 Движение по производным финансовым инструментам",
    "3.3": "3.3 Информация о позиционном состоянии",
    "3.4": "3.4 Информация по начисленной и неудержанной",
    "3.5": "3.5 Информация по удержанной",
    "4.1": "4.1 Информация о ценных бумагах",
    "4.2": "4.2 Информация об инструментах",
    "4.3": "4.3 Информация о производных финансовых инструментах",
    "4.4": "4.4 Информация о драгоценных металлах",
    "5": "5. Расшифровка дополнительных кодов",
    "6": "6. Информация о режимах торгов",
    "7": "7. Информация о контрагентах",
}

OUTPUT_FILES = {
    "section_1_1_executed_trades": "section_1_1_executed_trades.csv",
    "section_1_2_open_trades": "section_1_2_open_trades.csv",
    "section_1_3_terminated_without_execution": "section_1_3_terminated_without_execution.csv",
    "section_2_cash_balances": "section_2_cash_balances.csv",
    "section_2_cash_operations": "section_2_cash_operations.csv",
    "section_3_1_security_movements": "section_3_1_security_movements.csv",
    "section_3_2_derivative_movements": "section_3_2_derivative_movements.csv",
    "section_3_3_derivative_positions": "section_3_3_derivative_positions.csv",
    "section_3_4_accrued_unwithheld_service_fees": "section_3_4_accrued_unwithheld_service_fees.csv",
    "section_3_5_withheld_service_fees": "section_3_5_withheld_service_fees.csv",
    "section_4_1_securities_reference": "section_4_1_securities_reference.csv",
    "section_4_2_non_security_instruments_reference": "section_4_2_non_security_instruments_reference.csv",
    "section_4_3_derivatives_reference": "section_4_3_derivatives_reference.csv",
    "section_4_4_precious_metals_reference": "section_4_4_precious_metals_reference.csv",
    "section_5_report_codes": "section_5_report_codes.csv",
    "section_6_trading_modes": "section_6_trading_modes.csv",
    "section_7_counterparties": "section_7_counterparties.csv",
}

TRADE_COLUMNS = [
    "trade_id",
    "order_id",
    "execution_flag",
    "trade_date",
    "trade_time",
    "exchange",
    "trade_side",
    "asset_name",
    "asset_code",
    "unit_price",
    "price_currency",
    "quantity",
    "amount_excl_accrued_interest",
    "accrued_interest",
    "trade_amount",
    "settlement_currency",
    "broker_commission",
    "broker_commission_currency",
    "exchange_commission",
    "exchange_commission_currency",
    "clearing_commission",
    "clearing_commission_currency",
    "stamp_duty",
    "stamp_duty_currency",
    "repo_rate_pct",
    "settlement_date_plan",
    "settlement_date_fact",
    "delivery_date_plan",
    "delivery_date_fact",
    "broker_status",
    "agreement_type",
    "agreement_number",
    "agreement_date",
    "settlement_type",
    "trading_mode",
    "counterparty",
    "source_page",
]

CASH_BALANCE_COLUMNS = [
    "currency",
    "opening_balance",
    "closing_balance",
    "planned_closing_balance",
    "client_debt",
    "uncovered_position",
    "depository_debt_reference",
    "source_page",
]

CASH_OPERATION_COLUMNS = [
    "currency",
    "operation_date",
    "operation_time",
    "execution_date",
    "operation",
    "credit_amount",
    "debit_amount",
    "note",
    "note_asset_code",
    "note_quantity",
    "is_planned",
    "source_page",
]

SECURITY_MOVEMENT_COLUMNS = [
    "asset_name",
    "asset_code",
    "isin",
    "custody_location",
    "opening_balance",
    "credit",
    "debit",
    "closing_balance",
    "planned_closing_balance",
    "source_page",
]

DERIVATIVE_MOVEMENT_COLUMNS = [
    "contract_name",
    "contract_code",
    "asset_name",
    "opening_balance",
    "credit",
    "debit",
    "closing_balance",
    "planned_closing_balance",
    "source_page",
]

DERIVATIVE_POSITION_COLUMNS = [
    "calculation_date",
    "contract_name",
    "contract_code",
    "position_start_of_day",
    "position_end_of_day",
    "variation_margin_end_of_day",
    "source_page",
]

ACCRUED_FEE_COLUMNS = [
    "fee_number",
    "fee_type",
    "accrual_date",
    "planned_settlement_date",
    "currency",
    "accrued_amount",
    "repaid_amount",
    "unrepaid_amount",
    "calculation_period_start",
    "calculation_period_end",
    "debt_amount",
    "source_page",
]

WITHHELD_FEE_COLUMNS = [
    "fee_number",
    "fee_type",
    "withheld_date",
    "withheld_currency",
    "withheld_amount",
    "source_page",
]

SECURITIES_REFERENCE_COLUMNS = [
    "asset_name",
    "asset_code",
    "isin",
    "state_registration_code",
    "instrument_type",
    "issuer_name",
    "source_page",
]

NON_SECURITY_REFERENCE_COLUMNS = [
    "asset_name",
    "asset_code",
    "isin",
    "state_registration_code",
    "instrument_type",
    "issuer_name",
    "source_page",
]

DERIVATIVE_REFERENCE_COLUMNS = [
    "contract_kind",
    "contract_name",
    "contract_code",
    "asset_name",
    "contract_type",
    "price_point",
    "price_point_currency",
    "source_page",
]

PRECIOUS_METAL_REFERENCE_COLUMNS = [
    "asset_name",
    "asset_code",
    "source_page",
]

CODE_REFERENCE_COLUMNS = [
    "code",
    "description",
    "source_page",
]

TRADING_MODE_COLUMNS = [
    "trading_mode_code",
    "description",
    "source_page",
]

COUNTERPARTY_COLUMNS = [
    "counterparty",
    "short_name",
    "tax_id",
    "source_page",
]

DATE_RX = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
TIME_RX = re.compile(r"^\d{2}:\d{2}:\d{2}$")
NUMBER_RX = re.compile(r"^[-+]?\d[\d,]*(?:\.\d+)?$")
CURRENCY_CODE_RX = re.compile(r"^[A-Z][A-Z0-9_() -]{1,}$")
NOTE_ASSET_RX = re.compile(r"Торговый код:\s*([^,]+)")
NOTE_QTY_RX = re.compile(r"Количество:\s*(-?\d+)")


@dataclass(frozen=True)
class HeadingMarker:
    key: str
    query: str
    page_number: int
    top: float
    bottom: float


def normalize_cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("\xa0", " ").replace("\r", "\n").strip()
    if not text:
        return ""
    text = re.sub(r"[ \t]*\n[ \t]*", " ", text)
    text = re.sub(r"(?<=[\d.,])\s+(?=[\d.,])", "", text)
    text = re.sub(r"-\s+(?=\d)", "-", text)
    text = re.sub(r"\s*/\s*", " / ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("Продаж а", "Продажа")
    text = text.replace("SPBF UT", "SPBFUT")
    return text


def compact_row(row: Iterable[object]) -> list[str]:
    values = [normalize_cell(cell) for cell in row]
    return [value for value in values if value]


def fixed_row(row: Iterable[object], width: int) -> list[str]:
    values = [normalize_cell(cell) for cell in row]
    if len(values) < width:
        values.extend([""] * (width - len(values)))
    return values[:width]


def is_date(text: str) -> bool:
    return bool(DATE_RX.fullmatch(text))


def is_time(text: str) -> bool:
    return bool(TIME_RX.fullmatch(text))


def is_number_like(text: str) -> bool:
    return bool(NUMBER_RX.fullmatch(text))


def parse_number(text: str) -> int | float | None:
    value = normalize_cell(text)
    if not value or not is_number_like(value):
        return None
    try:
        decimal = Decimal(value.replace(",", ""))
    except InvalidOperation:
        return None
    if decimal == decimal.to_integral():
        return int(decimal)
    return float(decimal)


def parse_date(text: str) -> str | None:
    value = normalize_cell(text)
    if not value or not is_date(value):
        return None
    return datetime.strptime(value, "%d.%m.%Y").date().isoformat()


def parse_plan_fact_dates(text: str) -> tuple[str | None, str | None]:
    value = normalize_cell(text)
    if not value:
        return None, None
    parts = [part.strip() for part in value.split("/") if part.strip()]
    if not parts:
        return None, None
    if len(parts) == 1:
        parsed = parse_date(parts[0])
        return parsed, parsed
    return parse_date(parts[0]), parse_date(parts[1])


def as_bool(value: bool) -> bool:
    return bool(value)


def find_heading(doc: pdfplumber.PDF, key: str, query: str) -> HeadingMarker:
    for page_number, page in enumerate(doc.pages, start=1):
        matches = page.search(query)
        if not matches:
            continue
        match = min(matches, key=lambda item: item["top"])
        return HeadingMarker(
            key=key,
            query=query,
            page_number=page_number,
            top=float(match["top"]),
            bottom=float(match["bottom"]),
        )
    raise RuntimeError(f"Не найден заголовок секции: {key} / {query!r}")


def find_all_headings(doc: pdfplumber.PDF) -> dict[str, HeadingMarker]:
    return {key: find_heading(doc, key, query) for key, query in HEADING_QUERIES.items()}


def crop_tables(page: pdfplumber.page.Page, top: float = 0.0, bottom: float | None = None) -> list[list[list[object]]]:
    crop_bottom = page.height if bottom is None else min(bottom, page.height)
    crop_top = max(top, 0.0)
    if crop_bottom - crop_top <= 2:
        return []
    cropped = page.crop((0, crop_top, page.width, crop_bottom))
    return cropped.extract_tables() or []


def iter_region_tables(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker | None,
) -> Iterable[tuple[int, list[list[object]]]]:
    end_page = end.page_number if end else len(doc.pages)
    for page_number in range(start.page_number, end_page + 1):
        page = doc.pages[page_number - 1]
        top = start.top if page_number == start.page_number else 0.0
        bottom = end.top if end and page_number == end.page_number else page.height
        for table in crop_tables(page, top=top, bottom=bottom):
            yield page_number, table


def find_left_marker_top(page: pdfplumber.page.Page, text: str, x0_max: float = 60.0) -> float | None:
    matches = [match for match in page.search(text) if float(match["x0"]) <= x0_max]
    if not matches:
        return None
    return min(float(match["top"]) for match in matches)


def clean_note_fields(note: str) -> tuple[str | None, int | None]:
    value = normalize_cell(note)
    asset_match = NOTE_ASSET_RX.search(value)
    qty_match = NOTE_QTY_RX.search(value)
    asset_code = asset_match.group(1).strip() if asset_match else None
    quantity = int(qty_match.group(1)) if qty_match else None
    return asset_code, quantity


def extract_trades_section(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = fixed_row(raw_row, 34)
            trade_id_candidate = row[0].strip()
            if not trade_id_candidate or not re.fullmatch(r"[\d ]+", trade_id_candidate):
                continue
            settlement_plan, settlement_fact = parse_plan_fact_dates(row[25])
            delivery_plan, delivery_fact = parse_plan_fact_dates(row[26])
            rows.append(
                {
                    "trade_id": row[0],
                    "order_id": row[1],
                    "execution_flag": row[2],
                    "trade_date": parse_date(row[3]),
                    "trade_time": row[4] or None,
                    "exchange": row[5] or None,
                    "trade_side": row[6] or None,
                    "asset_name": row[7] or None,
                    "asset_code": row[8] or None,
                    "unit_price": parse_number(row[9]),
                    "price_currency": row[10] or None,
                    "quantity": parse_number(row[11]),
                    "amount_excl_accrued_interest": parse_number(row[12]),
                    "accrued_interest": parse_number(row[13]),
                    "trade_amount": parse_number(row[14]),
                    "settlement_currency": row[15] or None,
                    "broker_commission": parse_number(row[16]),
                    "broker_commission_currency": row[17] or None,
                    "exchange_commission": parse_number(row[18]),
                    "exchange_commission_currency": row[19] or None,
                    "clearing_commission": parse_number(row[20]),
                    "clearing_commission_currency": row[21] or None,
                    "stamp_duty": parse_number(row[22]),
                    "stamp_duty_currency": row[23] or None,
                    "repo_rate_pct": parse_number(row[24]),
                    "settlement_date_plan": settlement_plan,
                    "settlement_date_fact": settlement_fact,
                    "delivery_date_plan": delivery_plan,
                    "delivery_date_fact": delivery_fact,
                    "broker_status": row[27] or None,
                    "agreement_type": row[28] or None,
                    "agreement_number": row[29] or None,
                    "agreement_date": parse_date(row[30]),
                    "settlement_type": row[31] or None,
                    "trading_mode": row[32] or None,
                    "counterparty": row[33] or None,
                    "source_page": page_number,
                }
            )
    return rows


def extract_cash_section(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    summary_rows: list[dict[str, object]] = []
    operation_rows: list[dict[str, object]] = []

    start_page = doc.pages[start.page_number - 1]
    first_page_tables = crop_tables(start_page, top=start.top)
    summary_rows.extend(parse_cash_balance_rows(first_page_tables, start.page_number))

    next_page_number = start.page_number + 1
    if next_page_number <= len(doc.pages):
        next_page = doc.pages[next_page_number - 1]
        rub_top = find_left_marker_top(next_page, "RUB")
        if rub_top is None:
            rub_top = 0.0
        summary_tables = crop_tables(next_page, top=0.0, bottom=rub_top)
        summary_rows.extend(parse_cash_balance_rows(summary_tables, next_page_number))
        current_currency = "RUB"
        operation_tables = crop_tables(next_page, top=rub_top)
        current_currency = parse_cash_operation_rows(
            operation_tables,
            next_page_number,
            current_currency,
            operation_rows,
        )
    else:
        current_currency = "RUB"

    for page_number in range(next_page_number + 1, end.page_number + 1):
        page = doc.pages[page_number - 1]
        bottom = end.top if page_number == end.page_number else page.height
        tables = crop_tables(page, bottom=bottom)
        current_currency = parse_cash_operation_rows(tables, page_number, current_currency, operation_rows)

    return summary_rows, operation_rows


def parse_cash_balance_rows(
    tables: Iterable[list[list[object]]],
    page_number: int,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for table in tables:
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 7 or row[0] == "Валюта":
                continue
            if not CURRENCY_CODE_RX.fullmatch(row[0]):
                continue
            if not all(is_number_like(value) for value in row[1:]):
                continue
            rows.append(
                {
                    "currency": row[0],
                    "opening_balance": parse_number(row[1]),
                    "closing_balance": parse_number(row[2]),
                    "planned_closing_balance": parse_number(row[3]),
                    "client_debt": parse_number(row[4]),
                    "uncovered_position": parse_number(row[5]),
                    "depository_debt_reference": parse_number(row[6]),
                    "source_page": page_number,
                }
            )
    return rows


def parse_cash_operation_rows(
    tables: Iterable[list[list[object]]],
    page_number: int,
    current_currency: str,
    output_rows: list[dict[str, object]],
) -> str:
    for table in tables:
        for raw_row in table:
            row = compact_row(raw_row)
            if not row:
                continue
            first = row[0]
            if first.startswith("3.1"):
                return current_currency
            if len(row) == 1 and CURRENCY_CODE_RX.fullmatch(first):
                current_currency = first
                continue
            if first == "Дата":
                continue

            parsed = parse_cash_operation_row(row, current_currency, page_number)
            if parsed:
                output_rows.append(parsed)
    return current_currency


def parse_cash_operation_row(
    row: list[str],
    current_currency: str,
    page_number: int,
) -> dict[str, object] | None:
    operation_date = ""
    operation_time = ""
    execution_date = ""
    operation = ""
    credit = ""
    debit = ""
    note = ""

    if len(row) >= 6 and is_date(row[0]) and is_time(row[1]) and is_date(row[2]):
        operation_date, operation_time, execution_date, operation, credit, debit = row[:6]
        note = row[6] if len(row) > 6 else ""
    elif len(row) >= 4 and is_date(row[0]):
        operation_date = row[0]
        execution_date = row[0]
        operation = row[1]
        credit = row[2]
        debit = row[3]
        note = row[4] if len(row) > 4 else ""
    else:
        return None

    asset_code, quantity = clean_note_fields(note)
    is_planned = normalize_cell(note).startswith("План;")
    return {
        "currency": current_currency,
        "operation_date": parse_date(operation_date),
        "operation_time": operation_time or None,
        "execution_date": parse_date(execution_date),
        "operation": operation or None,
        "credit_amount": parse_number(credit),
        "debit_amount": parse_number(debit),
        "note": note or None,
        "note_asset_code": asset_code,
        "note_quantity": quantity,
        "is_planned": as_bool(is_planned),
        "source_page": page_number,
    }


def extract_security_movements(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 9 or row[0].startswith("3.1") or row[0] == "Наименование актива":
                continue
            rows.append(
                {
                    "asset_name": row[0],
                    "asset_code": row[1],
                    "isin": row[2],
                    "custody_location": row[3],
                    "opening_balance": parse_number(row[4]),
                    "credit": parse_number(row[5]),
                    "debit": parse_number(row[6]),
                    "closing_balance": parse_number(row[7]),
                    "planned_closing_balance": parse_number(row[8]),
                    "source_page": page_number,
                }
            )
    return rows


def extract_derivative_movements(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 8 or row[0].startswith("3.2") or row[0] == "Наименование контракта":
                continue
            rows.append(
                {
                    "contract_name": row[0],
                    "contract_code": row[1],
                    "asset_name": row[2],
                    "opening_balance": parse_number(row[3]),
                    "credit": parse_number(row[4]),
                    "debit": parse_number(row[5]),
                    "closing_balance": parse_number(row[6]),
                    "planned_closing_balance": parse_number(row[7]),
                    "source_page": page_number,
                }
            )
    return rows


def extract_derivative_positions(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 6 or row[0].startswith("3.3") or row[0] == "Дата расчета":
                continue
            if not is_date(row[0]):
                continue
            rows.append(
                {
                    "calculation_date": parse_date(row[0]),
                    "contract_name": row[1],
                    "contract_code": row[2],
                    "position_start_of_day": parse_number(row[3]),
                    "position_end_of_day": parse_number(row[4]),
                    "variation_margin_end_of_day": parse_number(row[5]),
                    "source_page": page_number,
                }
            )
    return rows


def extract_accrued_fees(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 11 or row[0].startswith("3.4") or row[0] == "Номер":
                continue
            rows.append(
                {
                    "fee_number": row[0],
                    "fee_type": row[1],
                    "accrual_date": parse_date(row[2]),
                    "planned_settlement_date": parse_date(row[3]),
                    "currency": row[4],
                    "accrued_amount": parse_number(row[5]),
                    "repaid_amount": parse_number(row[6]),
                    "unrepaid_amount": parse_number(row[7]),
                    "calculation_period_start": parse_date(row[8]),
                    "calculation_period_end": parse_date(row[9]),
                    "debt_amount": parse_number(row[10]),
                    "source_page": page_number,
                }
            )
    return rows


def extract_withheld_fees(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 5 or row[0].startswith("3.5") or row[0] == "Номер комиссии":
                continue
            rows.append(
                {
                    "fee_number": row[0],
                    "fee_type": row[1],
                    "withheld_date": parse_date(row[2]),
                    "withheld_currency": row[3],
                    "withheld_amount": parse_number(row[4]),
                    "source_page": page_number,
                }
            )
    return rows


def extract_reference_rows(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
    expected_len: int,
    title_prefix: str,
    header_value: str,
    builder,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != expected_len or not row:
                continue
            if row[0].startswith(title_prefix) or row[0] == header_value:
                continue
            built = builder(row, page_number)
            if built:
                rows.append(built)
    return rows


def extract_fixed_reference_rows(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
    expected_len: int,
    title_prefix: str,
    header_value: str,
    builder,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = fixed_row(raw_row, expected_len)
            first = row[0]
            if not first:
                continue
            if first.startswith(title_prefix) or first == header_value:
                continue
            built = builder(row, page_number)
            if built:
                rows.append(built)
    return rows


def extract_codes(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    return extract_reference_rows(
        doc,
        start,
        end,
        expected_len=2,
        title_prefix="5.",
        header_value="Код",
        builder=lambda row, page_number: {
            "code": row[0],
            "description": row[1],
            "source_page": page_number,
        },
    )


def extract_trading_modes(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker,
) -> list[dict[str, object]]:
    return extract_reference_rows(
        doc,
        start,
        end,
        expected_len=2,
        title_prefix="6.",
        header_value="Код режима торгов",
        builder=lambda row, page_number: {
            "trading_mode_code": row[0],
            "description": row[1],
            "source_page": page_number,
        },
    )


def extract_counterparties(
    doc: pdfplumber.PDF,
    start: HeadingMarker,
    end: HeadingMarker | None,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for page_number, table in iter_region_tables(doc, start, end):
        for raw_row in table:
            row = compact_row(raw_row)
            if len(row) != 3 or row[0].startswith("7.") or row[0] == "Контрагент":
                continue
            rows.append(
                {
                    "counterparty": row[0],
                    "short_name": row[1],
                    "tax_id": row[2],
                    "source_page": page_number,
                }
            )
    return rows


def parse_pdf(pdf_path: Path) -> tuple[dict[str, list[dict[str, object]]], dict[str, HeadingMarker], int]:
    with pdfplumber.open(str(pdf_path)) as doc:
        headings = find_all_headings(doc)

        datasets = {
            "section_1_1_executed_trades": extract_trades_section(doc, headings["1.1"], headings["1.2"]),
            "section_1_2_open_trades": extract_trades_section(doc, headings["1.2"], headings["1.3"]),
            "section_1_3_terminated_without_execution": extract_trades_section(doc, headings["1.3"], headings["2"]),
        }

        cash_balances, cash_operations = extract_cash_section(doc, headings["2"], headings["3.1"])
        datasets["section_2_cash_balances"] = cash_balances
        datasets["section_2_cash_operations"] = cash_operations

        datasets["section_3_1_security_movements"] = extract_security_movements(doc, headings["3.1"], headings["3.2"])
        datasets["section_3_2_derivative_movements"] = extract_derivative_movements(doc, headings["3.2"], headings["3.3"])
        datasets["section_3_3_derivative_positions"] = extract_derivative_positions(doc, headings["3.3"], headings["3.4"])
        datasets["section_3_4_accrued_unwithheld_service_fees"] = extract_accrued_fees(doc, headings["3.4"], headings["3.5"])
        datasets["section_3_5_withheld_service_fees"] = extract_withheld_fees(doc, headings["3.5"], headings["4.1"])

        datasets["section_4_1_securities_reference"] = extract_fixed_reference_rows(
            doc,
            headings["4.1"],
            headings["4.2"],
            expected_len=6,
            title_prefix="4.1",
            header_value="Наименование актива",
            builder=lambda row, page_number: {
                "asset_name": row[0],
                "asset_code": row[1],
                "isin": row[2] or None,
                "state_registration_code": row[3] or None,
                "instrument_type": row[4] or None,
                "issuer_name": row[5] or None,
                "source_page": page_number,
            },
        )
        datasets["section_4_2_non_security_instruments_reference"] = extract_fixed_reference_rows(
            doc,
            headings["4.2"],
            headings["4.3"],
            expected_len=6,
            title_prefix="4.2",
            header_value="Наименование актива",
            builder=lambda row, page_number: {
                "asset_name": row[0],
                "asset_code": row[1] or None,
                "isin": row[2] or None,
                "state_registration_code": row[3] or None,
                "instrument_type": row[4] or None,
                "issuer_name": row[5] or None,
                "source_page": page_number,
            },
        )
        datasets["section_4_3_derivatives_reference"] = extract_reference_rows(
            doc,
            headings["4.3"],
            headings["4.4"],
            expected_len=7,
            title_prefix="4.3",
            header_value="Вид контракта",
            builder=lambda row, page_number: {
                "contract_kind": row[0],
                "contract_name": row[1],
                "contract_code": row[2],
                "asset_name": row[3],
                "contract_type": row[4],
                "price_point": parse_number(row[5]),
                "price_point_currency": row[6],
                "source_page": page_number,
            },
        )
        datasets["section_4_4_precious_metals_reference"] = extract_reference_rows(
            doc,
            headings["4.4"],
            headings["5"],
            expected_len=2,
            title_prefix="4.4",
            header_value="Наименование актива",
            builder=lambda row, page_number: {
                "asset_name": row[0],
                "asset_code": row[1],
                "source_page": page_number,
            },
        )

        datasets["section_5_report_codes"] = extract_codes(doc, headings["5"], headings["6"])
        datasets["section_6_trading_modes"] = extract_trading_modes(doc, headings["6"], headings["7"])
        datasets["section_7_counterparties"] = extract_counterparties(doc, headings["7"], None)

        return datasets, headings, len(doc.pages)


def write_dataset(rows: list[dict[str, object]], columns: list[str], output_path: Path) -> int:
    frame = pd.DataFrame(rows, columns=columns)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False, encoding="utf-8-sig")
    return len(frame)


def build_output(pdf_path: Path, output_dir: Path) -> dict[str, object]:
    datasets, headings, page_count = parse_pdf(pdf_path)

    column_map = {
        "section_1_1_executed_trades": TRADE_COLUMNS,
        "section_1_2_open_trades": TRADE_COLUMNS,
        "section_1_3_terminated_without_execution": TRADE_COLUMNS,
        "section_2_cash_balances": CASH_BALANCE_COLUMNS,
        "section_2_cash_operations": CASH_OPERATION_COLUMNS,
        "section_3_1_security_movements": SECURITY_MOVEMENT_COLUMNS,
        "section_3_2_derivative_movements": DERIVATIVE_MOVEMENT_COLUMNS,
        "section_3_3_derivative_positions": DERIVATIVE_POSITION_COLUMNS,
        "section_3_4_accrued_unwithheld_service_fees": ACCRUED_FEE_COLUMNS,
        "section_3_5_withheld_service_fees": WITHHELD_FEE_COLUMNS,
        "section_4_1_securities_reference": SECURITIES_REFERENCE_COLUMNS,
        "section_4_2_non_security_instruments_reference": NON_SECURITY_REFERENCE_COLUMNS,
        "section_4_3_derivatives_reference": DERIVATIVE_REFERENCE_COLUMNS,
        "section_4_4_precious_metals_reference": PRECIOUS_METAL_REFERENCE_COLUMNS,
        "section_5_report_codes": CODE_REFERENCE_COLUMNS,
        "section_6_trading_modes": TRADING_MODE_COLUMNS,
        "section_7_counterparties": COUNTERPARTY_COLUMNS,
    }

    files_manifest = []
    for dataset_key, file_name in OUTPUT_FILES.items():
        row_count = write_dataset(datasets[dataset_key], column_map[dataset_key], output_dir / file_name)
        files_manifest.append(
            {
                "dataset": dataset_key,
                "file": file_name,
                "rows": row_count,
                "columns": column_map[dataset_key],
            }
        )

    manifest = {
        "source_pdf": str(pdf_path.resolve()),
        "parsed_at_utc": datetime.now(timezone.utc).isoformat(),
        "page_count": page_count,
        "headings": {
            key: {
                "page": marker.page_number,
                "top": round(marker.top, 3),
                "query": marker.query,
            }
            for key, marker in headings.items()
        },
        "files": files_manifest,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Парсер PDF брокерского отчета Т-Банка в набор структурированных CSV-файлов."
    )
    parser.add_argument("--input", required=True, help="Путь до PDF-отчета.")
    parser.add_argument(
        "--output-dir",
        help="Каталог для CSV/JSON. По умолчанию: ./parsed/<имя_pdf>",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    pdf_path = Path(args.input).expanduser().resolve()
    if not pdf_path.exists():
        raise SystemExit(f"Файл не найден: {pdf_path}")
    output_dir = (
        Path(args.output_dir).expanduser().resolve()
        if args.output_dir
        else Path.cwd() / "parsed" / pdf_path.stem
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_output(pdf_path, output_dir)
    print(json.dumps({"output_dir": str(output_dir), "files": manifest["files"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
