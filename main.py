import os
import json
import platform
import subprocess
from pathlib import Path
from string import Template
from html import escape

import pandas as pd
from weasyprint import HTML


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = BASE_DIR / "templates"
OUTPUT_DIR = BASE_DIR / "output"


def get_data_files():
    files = []
    for pattern in ("*.csv", "*.json"):
        files.extend(DATA_DIR.glob(pattern))
    return sorted(files)


def get_templates():
    return sorted(TEMPLATES_DIR.glob("*.html"))


def load_data(file_path):
    if file_path.suffix.lower() == ".csv":
        # Keep invoice IDs such as 00123 as strings.
        df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
        return df.to_dict(orient="records")

    if file_path.suffix.lower() == ".json":
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            if isinstance(data.get("invoices"), list):
                return data["invoices"]
            return [data]

    raise ValueError("Поддерживаются только CSV и JSON.")


def select_item(items, title, display=lambda item: str(item)):
    if not items:
        raise ValueError(f"Нет доступных элементов: {title}")

    print("\n" + "=" * 56)
    print(title)
    print("=" * 56)
    for index, item in enumerate(items, start=1):
        print(f"{index:>2}. {display(item)}")

    while True:
        choice = input("\nВведите номер: ").strip()
        try:
            number = int(choice)
            if 1 <= number <= len(items):
                return items[number - 1]
        except ValueError:
            pass
        print(f"Введите число от 1 до {len(items)}.")


def get_invoice_ids(data):
    ids = []
    seen = set()
    for row in data:
        value = row.get("invoice_id")
        if value is not None and str(value).strip():
            value = str(value).strip()
            if value not in seen:
                ids.append(value)
                seen.add(value)
    return ids


def find_invoice(data, invoice_id):
    for row in data:
        if str(row.get("invoice_id", "")).strip() == str(invoice_id):
            return row
    return None


def generate_pdf(invoice, template_path):
    with template_path.open("r", encoding="utf-8") as file:
        html_template = file.read()

    # Escape values before inserting them into HTML.
    safe_invoice = {
        str(key): escape("" if value is None else str(value))
        for key, value in invoice.items()
    }
    html_content = Template(html_template).safe_substitute(safe_invoice)

    invoice_id = "".join(
        char if char.isalnum() or char in "-_" else "_"
        for char in str(invoice.get("invoice_id", "unknown"))
    )
    output_file = OUTPUT_DIR / f"invoice_{invoice_id}.pdf"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    HTML(
        string=html_content,
        base_url=str(template_path.parent)
    ).write_pdf(output_file)

    return output_file


def open_pdf(file_path):
    system = platform.system()
    try:
        if system == "Windows":
            os.startfile(str(file_path))
        elif system == "Darwin":
            subprocess.Popen(["open", str(file_path)])
        elif system == "Linux":
            subprocess.Popen(["xdg-open", str(file_path)])
        else:
            print("Автоматическое открытие не поддерживается этой ОС.")
            return
        print("PDF передан системной программе для открытия.")
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Не удалось автоматически открыть PDF: {error}")


def main():
    print("\n" + "=" * 56)
    print("                 ГЕНЕРАТОР PDF-ЧЕКОВ")
    print("=" * 56)

    data_files = get_data_files()
    templates = get_templates()

    print("\nДОСТУПНЫЕ ФАЙЛЫ ДАННЫХ:")
    if data_files:
        for index, path in enumerate(data_files, start=1):
            print(f"{index}. {path.name}")
    else:
        print("CSV/JSON файлы не найдены в папке data.")

    print("\nДОСТУПНЫЕ HTML-ШАБЛОНЫ:")
    if templates:
        for index, path in enumerate(templates, start=1):
            print(f"{index}. {path.name}")
    else:
        print("HTML-шаблоны не найдены в папке templates.")

    if not data_files or not templates:
        print("\nДобавьте файлы в соответствующие папки и запустите программу снова.")
        return

    selected_data_file = select_item(
        data_files, "ВЫБЕРИТЕ ФАЙЛ ДАННЫХ", lambda path: path.name
    )
    selected_template = select_item(
        templates, "ВЫБЕРИТЕ HTML-ШАБЛОН", lambda path: path.name
    )

    try:
        data = load_data(selected_data_file)
    except Exception as error:
        print(f"\nОшибка загрузки данных: {error}")
        return

    invoice_ids = get_invoice_ids(data)
    if not invoice_ids:
        print("\nВ выбранном файле не найдены непустые значения invoice_id.")
        return

    selected_id = select_item(invoice_ids, "ДОСТУПНЫЕ ЧЕКИ (INVOICE ID)")
    invoice = find_invoice(data, selected_id)
    if invoice is None:
        print("Чек не найден.")
        return

    try:
        pdf_path = generate_pdf(invoice, selected_template)
        print(f"\nPDF успешно создан:\n{pdf_path}")
        open_pdf(pdf_path)
    except Exception as error:
        print(f"\nОшибка генерации PDF: {error}")


if __name__ == "__main__":
    main()
