from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .services import get_filtered_entries, get_user_settings


def _pdf_currency(symbol: str) -> str:
    """Replace symbols unsupported by ReportLab's built-in Helvetica font."""
    return 'Rs.' if symbol == '₹' else symbol


def _safe_excel_text(value: str) -> str:
    """Neutralize leading formula characters in user-supplied Excel text cells."""
    text = str(value or '')
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + text
    return text


@require_GET
@login_required
def export_excel(request):
    """Export filtered milk hisab ledger and summary as a formatted .xlsx workbook."""
    month_param = request.GET.get('month', timezone.localdate().strftime('%Y-%m'))
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    entries, summary = get_filtered_entries(request.user, month_param, date_from, date_to)
    user_settings = get_user_settings(request.user)
    currency = user_settings.currency_symbol

    wb = Workbook()
    ws = wb.active
    ws.title = 'Milk Hisab'

    # Styling definitions
    title_font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
    title_fill = PatternFill(start_color='0D6EFD', end_color='0D6EFD', fill_type='solid')
    header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='1E3A8A', end_color='1E3A8A', fill_type='solid')
    alt_fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
    total_fill = PatternFill(start_color='DBEAFE', end_color='DBEAFE', fill_type='solid')
    bold_font = Font(name='Calibri', size=11, bold=True)
    thin_side = Side(style='thin', color='CBD5E1')
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Banner
    ws.merge_cells('A1:H1')
    ws['A1'] = f"Milk Hisab Report - {summary['period_label']}"
    ws['A1'].font = title_font
    ws['A1'].fill = title_fill
    ws['A1'].alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws.row_dimensions[1].height = 32

    display_name = request.user.first_name or request.user.username
    vendor_info = f" | Vendor: {user_settings.vendor_name}" if user_settings.vendor_name else ''
    ws.merge_cells('A2:H2')
    ws['A2'] = _safe_excel_text(f"Account: {display_name}{vendor_info} | Generated: {timezone.localtime().strftime('%d %b %Y, %I:%M %p')}")
    ws['A2'].font = Font(name='Calibri', size=10, italic=True, color='475569')
    ws.row_dimensions[2].height = 20

    # Summary bar
    ws['A4'] = 'Days Recorded'
    ws['B4'] = summary['days_count']
    ws['C4'] = 'Total Milk (L)'
    ws['D4'] = float(summary['total_liters'])
    ws['D4'].number_format = '0.00'
    ws['E4'] = f'Total Spent ({currency})'
    ws['F4'] = float(summary['total_amount'])
    ws['F4'].number_format = '#,##0.00'
    ws['G4'] = f'Unpaid ({currency})'
    ws['H4'] = float(summary['unpaid_amount'])
    ws['H4'].number_format = '#,##0.00'
    for col in ('A', 'C', 'E', 'G'):
        ws[f'{col}4'].font = bold_font

    # Table headers
    headers = ['Date', 'Session', 'Milk Type', 'Quantity (L)', f'Rate ({currency}/L)', f'Amount ({currency})', 'Status', 'Notes']
    header_row = 6
    ws.row_dimensions[header_row].height = 24
    for col_idx, heading in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=heading)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center' if col_idx in (1, 2, 7) else ('right' if col_idx in (4, 5, 6) else 'left'), vertical='center')
        cell.border = border

    # Sort chronologically ascending for ledger export
    sorted_entries = sorted(entries, key=lambda e: (e.date, e.created_at))
    data_start_row = header_row + 1
    for idx, entry in enumerate(sorted_entries):
        row_num = data_start_row + idx
        row_values = [
            entry.date.strftime('%Y-%m-%d'),
            entry.get_session_display(),
            entry.milk_type,
            float(entry.quantity_liters),
            float(entry.rate_per_liter),
            float(entry.total_amount),
            'Paid' if entry.is_paid else 'Unpaid',
            _safe_excel_text(entry.notes),
        ]
        for col_idx, val in enumerate(row_values, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.border = border
            if idx % 2 == 1:
                cell.fill = alt_fill
            if col_idx == 4:
                cell.number_format = '0.00'
                cell.alignment = Alignment(horizontal='right')
            elif col_idx in (5, 6):
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal='right')
            elif col_idx in (1, 2, 7):
                cell.alignment = Alignment(horizontal='center')

    # Totals row
    total_row = data_start_row + len(sorted_entries)
    ws.cell(row=total_row, column=1, value='TOTAL').font = bold_font
    if sorted_entries:
        last_data_row = total_row - 1
        qty_cell = ws.cell(row=total_row, column=4, value=f'=SUM(D{data_start_row}:D{last_data_row})')
        amt_cell = ws.cell(row=total_row, column=6, value=f'=SUM(F{data_start_row}:F{last_data_row})')
    else:
        qty_cell = ws.cell(row=total_row, column=4, value=0)
        amt_cell = ws.cell(row=total_row, column=6, value=0)
    qty_cell.number_format = '0.00'
    amt_cell.number_format = '#,##0.00'
    for col_idx in range(1, 9):
        c = ws.cell(row=total_row, column=col_idx)
        c.font = bold_font
        c.fill = total_fill
        c.border = border

    # Auto column widths
    col_widths = [14, 12, 14, 14, 15, 16, 12, 32]
    for col_idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"milk_hisab_{summary['period_slug']}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@require_GET
@login_required
def export_pdf(request):
    """Export filtered milk hisab ledger and summary as a printable A4 PDF."""
    month_param = request.GET.get('month', timezone.localdate().strftime('%Y-%m'))
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    entries, summary = get_filtered_entries(request.user, month_param, date_from, date_to)
    user_settings = get_user_settings(request.user)
    cur = _pdf_currency(user_settings.currency_symbol)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'HisabTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#0D6EFD'),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'HisabSub',
        parent=styles['Normal'],
        fontSize=9.5,
        textColor=colors.HexColor('#475569'),
        spaceAfter=10,
    )

    display_name = xml_escape(request.user.first_name or request.user.username)
    vendor_text = f' &bull; Vendor: {xml_escape(user_settings.vendor_name)}' if user_settings.vendor_name else ''
    period_label = xml_escape(summary['period_label'])
    elements = [
        Paragraph(f"Milk Hisab Statement &mdash; {period_label}", title_style),
        Paragraph(
            f"User: {display_name}{vendor_text} &bull; Generated: {timezone.localtime().strftime('%d %b %Y, %I:%M %p')}",
            sub_style,
        ),
    ]

    # Summary KPI table
    kpi_data = [
        ['Days Recorded', 'Total Milk', 'Avg Rate', 'Total Spent', 'Unpaid Balance'],
        [
            str(summary['days_count']),
            f"{summary['total_liters']:.2f} L",
            f"{cur} {summary['avg_rate']:.2f}/L",
            f"{cur} {summary['total_amount']:,.2f}",
            f"{cur} {summary['unpaid_amount']:,.2f}",
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[30 * mm, 34 * mm, 36 * mm, 41 * mm, 41 * mm])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFF6FF')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#1E3A8A')),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8.5),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, 1), 10.5),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#BFDBFE')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#DBEAFE')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.extend([kpi_table, Spacer(1, 8 * mm)])

    # Daily entries table
    table_data = [['Date', 'Session', 'Type', 'Qty (L)', f'Rate ({cur})', f'Total ({cur})', 'Status', 'Notes']]
    sorted_entries = sorted(entries, key=lambda e: (e.date, e.created_at))
    for entry in sorted_entries:
        table_data.append([
            entry.date.strftime('%d %b %Y'),
            entry.get_session_display(),
            entry.milk_type,
            f'{entry.quantity_liters:.2f}',
            f'{entry.rate_per_liter:.2f}',
            f'{entry.total_amount:,.2f}',
            'Paid' if entry.is_paid else 'Unpaid',
            (entry.notes[:28] + '...') if len(entry.notes) > 31 else entry.notes,
        ])

    if not sorted_entries:
        table_data.append(['No entries recorded for this period.', '', '', '', '', '', '', ''])

    table_data.append([
        'TOTAL', '', '',
        f"{summary['total_liters']:.2f}",
        '',
        f"{cur} {summary['total_amount']:,.2f}",
        '', '',
    ])

    col_widths = [24 * mm, 19 * mm, 20 * mm, 17 * mm, 21 * mm, 25 * mm, 17 * mm, 39 * mm]
    ledger_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    ledger_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E3A8A')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F8FAFC')]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#DBEAFE')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('ALIGN', (3, 0), (5, -1), 'RIGHT'),
        ('ALIGN', (6, 0), (6, -1), 'CENTER'),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#94A3B8')),
        ('INNERGRID', (0, 0), (-1, -1), 0.35, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(ledger_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    filename = f"milk_hisab_{summary['period_slug']}.pdf"
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
