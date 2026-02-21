"""
TreePictures.py
---------------
Generates a hierarchical tree listing of directories containing image files.

For each subfolder:
  - Files with NO hyphen in the name are counted against the folder.
  - Files WITH a hyphen use the prefix (text before first '-') as a
    "section name"; files are grouped and counted per section.

Output is indented 4 spaces per level below the Top Level Directory (TLD).
Save options: Excel (.xlsx, preferred) or CSV (.csv).

Requires openpyxl for Excel export:  pip install openpyxl
"""

from collections import defaultdict
from pathlib import Path
import csv
import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False

VALID_EXTENSIONS = {'.jpg', '.tiff', '.heic', '.mov', '.mp4', '.png'}


# ---------------------------------------------------------------------------
# Core scan logic — returns structured data, not formatted text
# ---------------------------------------------------------------------------

def scan_directory(path: Path, level: int = 0) -> list:
    """Recursively scan *path* and return a list of entry dicts.

    Each dict has:
        level  : int   — depth below TLD (0 = TLD)
        name   : str   — folder or section name
        count  : int   — number of image files (0 if folder has only sections)
        kind   : str   — 'folder' or 'section'
    """
    entries = []
    no_hyphen_count = 0
    sections = defaultdict(int)
    subdirs = []

    try:
        items = sorted(path.iterdir(), key=lambda e: e.name.lower())
    except PermissionError:
        return [{'level': level, 'name': f'{path.name} [permission denied]',
                 'count': 0, 'kind': 'folder'}]

    for item in items:
        if item.is_file() and item.suffix.lower() in VALID_EXTENSIONS:
            stem = item.stem
            if '-' in stem:
                sections[stem.split('-')[0]] += 1
            else:
                no_hyphen_count += 1
        elif item.is_dir():
            subdirs.append(item)

    entries.append({'level': level, 'name': path.name,
                    'count': no_hyphen_count, 'kind': 'folder'})

    for section in sorted(sections):
        entries.append({'level': level + 1, 'name': section,
                        'count': sections[section], 'kind': 'section'})

    for subdir in subdirs:
        entries.extend(scan_directory(subdir, level + 1))

    return entries


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def entries_to_text(entries: list) -> str:
    """Convert structured entries to the indented text display."""
    lines = []
    for e in entries:
        indent = '    ' * e['level']
        count_label = f'  ({e["count"]} images)' if e['count'] else ''
        lines.append(f'{indent}{e["name"]}{count_label}')
    return '\n'.join(lines)


def save_as_excel(entries: list, file_path: str):
    """Write entries to an Excel workbook with basic formatting."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Tree'

    # Header row
    header_fill = PatternFill(fill_type='solid', fgColor='4472C4')
    header_font = Font(bold=True, color='FFFFFF')
    for col, heading in enumerate(['Level', 'Name', 'Images', 'Type'], start=1):
        cell = ws.cell(row=1, column=col, value=heading)
        cell.fill = header_fill
        cell.font = header_font

    # Data rows
    for row_num, e in enumerate(entries, start=2):
        indent = '    ' * e['level']
        ws.cell(row=row_num, column=1, value=e['level'])
        ws.cell(row=row_num, column=2, value=f"{indent}{e['name']}")
        ws.cell(row=row_num, column=3, value=e['count'] if e['count'] else '')
        ws.cell(row=row_num, column=4, value=e['kind'])
        # Dim section rows slightly
        if e['kind'] == 'section':
            for col in range(1, 5):
                ws.cell(row=row_num, column=col).font = Font(color='595959')

    # Column widths
    ws.column_dimensions['A'].width = 8
    ws.column_dimensions['B'].width = 50
    ws.column_dimensions['C'].width = 14
    ws.column_dimensions['D'].width = 10

    wb.save(file_path)


def save_as_csv(entries: list, file_path: str):
    """Write entries to a CSV file."""
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Level', 'Name', 'Images', 'Type'])
        for e in entries:
            writer.writerow([e['level'], e['name'],
                             e['count'] if e['count'] else '', e['kind']])


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class TreePicturesApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('TreePictures')
        self.minsize(640, 480)
        self._entries = []
        self._build_ui()

    def _build_ui(self):
        # --- Top bar ---
        top = tk.Frame(self, padx=8, pady=6)
        top.pack(fill='x')

        tk.Button(top, text='Select Folder', command=self._select_folder,
                  width=14).pack(side='left')

        self.path_var = tk.StringVar(value='No folder selected')
        tk.Label(top, textvariable=self.path_var, anchor='w',
                 fg='#444').pack(side='left', padx=10, fill='x', expand=True)

        # --- Output area ---
        self.output = scrolledtext.ScrolledText(
            self, font=('Courier New', 10), wrap='none',
            state='disabled', padx=6, pady=6
        )
        self.output.pack(fill='both', expand=True, padx=8, pady=(0, 4))

        # --- Bottom bar ---
        bottom = tk.Frame(self, padx=8, pady=6)
        bottom.pack(fill='x')

        tk.Button(bottom, text='Save as Text', command=self._save_text,
                  width=14).pack(side='left')
        tk.Button(bottom, text='Save as Spreadsheet', command=self._save_spreadsheet,
                  width=20).pack(side='left', padx=(6, 0))

        self.status_var = tk.StringVar(value='')
        tk.Label(bottom, textvariable=self.status_var,
                 anchor='w', fg='#444').pack(side='left', padx=10)

    def _select_folder(self):
        folder = filedialog.askdirectory(title='Select Top Level Directory')
        if not folder:
            return
        path = Path(folder)
        self.path_var.set(str(path))
        self.status_var.set('Scanning…')
        self.update_idletasks()

        self._entries = scan_directory(path)
        text = entries_to_text(self._entries)

        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('end', text)
        self.output.configure(state='disabled')

        self.status_var.set(f'Done — {len(self._entries)} entries listed.')

    def _save_text(self):
        if not self._entries:
            messagebox.showinfo('Nothing to save', 'Run a scan first.')
            return
        file_path = filedialog.asksaveasfilename(
            title='Save as text',
            defaultextension='.txt',
            filetypes=[('Text files', '*.txt'), ('All files', '*.*')]
        )
        if file_path:
            Path(file_path).write_text(entries_to_text(self._entries), encoding='utf-8')
            self.status_var.set(f'Saved → {file_path}')

    def _save_spreadsheet(self):
        if not self._entries:
            messagebox.showinfo('Nothing to save', 'Run a scan first.')
            return

        if EXCEL_AVAILABLE:
            filetypes = [('Excel workbook', '*.xlsx'), ('CSV file', '*.csv'),
                         ('All files', '*.*')]
            default_ext = '.xlsx'
        else:
            filetypes = [('CSV file', '*.csv'), ('All files', '*.*')]
            default_ext = '.csv'

        file_path = filedialog.asksaveasfilename(
            title='Save as spreadsheet',
            defaultextension=default_ext,
            filetypes=filetypes
        )
        if not file_path:
            return

        if file_path.lower().endswith('.xlsx'):
            if EXCEL_AVAILABLE:
                save_as_excel(self._entries, file_path)
            else:
                messagebox.showerror(
                    'openpyxl not installed',
                    'Install it with:  pip install openpyxl\n\nSaving as CSV instead.')
                file_path = file_path[:-5] + '.csv'
                save_as_csv(self._entries, file_path)
        else:
            save_as_csv(self._entries, file_path)

        self.status_var.set(f'Saved → {file_path}')


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    app = TreePicturesApp()
    app.mainloop()
