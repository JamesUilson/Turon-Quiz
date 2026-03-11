import openpyxl
from io import BytesIO
from database.db import add_question

async def parse_excel_questions(file_bytes: bytes, quiz_id: int) -> tuple[int, list]:
    """Parse excel file and add questions to DB. Returns (count, errors)"""
    wb = openpyxl.load_workbook(BytesIO(file_bytes))
    ws = wb.active
    errors = []
    count = 0

    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not row or not row[0]:
            continue
        try:
            question, a, b, c, d, correct = row[0], row[1], row[2], row[3], row[4], str(row[5]).strip().upper()
            if not all([question, a, b, c, d, correct]):
                errors.append(f"Qator {i}: Bo'sh qiymat")
                continue
            if correct not in ('A', 'B', 'C', 'D'):
                errors.append(f"Qator {i}: Noto'g'ri javob '{correct}'")
                continue
            await add_question(quiz_id, str(question), str(a), str(b), str(c), str(d), correct, i)
            count += 1
        except Exception as e:
            errors.append(f"Qator {i}: {str(e)}")

    return count, errors

def create_sample_excel() -> bytes:
    """Create sample excel template"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Savollar"

    headers = ["Savol", "A variant", "B variant", "C variant", "D variant", "To'g'ri javob (A/B/C/D)"]
    ws.append(headers)

    # Style headers
    from openpyxl.styles import Font, PatternFill, Alignment
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    for col, cell in enumerate(ws[1], 1):
        cell.font = Font(bold=True, color="FFFFFF", size=12)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = 25

    # Sample rows
    samples = [
        ["O'zbekiston poytaxti qaysi shahar?", "Samarqand", "Toshkent", "Buxoro", "Namangan", "B"],
        ["2+2 nechaga teng?", "3", "5", "4", "6", "C"],
        ["Quyosh tizimidagi eng katta sayyora?", "Saturn", "Yer", "Mars", "Yupiter", "D"],
    ]
    for row in samples:
        ws.append(row)
        for cell in ws[ws.max_row]:
            cell.alignment = Alignment(wrap_text=True, vertical='center')

    ws.row_dimensions[1].height = 30

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()