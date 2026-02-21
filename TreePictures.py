"""
TreePictures.py
---------------
Generates a hierarchical tree listing of directories containing image files.

For each subfolder:
  - Files with NO hyphen in the name are counted against the folder.
  - Files WITH a hyphen use the prefix (text before first '-') as a
    "section name"; files are grouped and counted per section.

Output is indented 4 spaces per level below the Top Level Directory (TLD).
"""

import os
from collections import defaultdict
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox

VALID_EXTENSIONS = {'.jpg', '.tiff', '.heic', '.mov', '.mp4', '.png'}


# ---------------------------------------------------------------------------
# Core scan logic
# ---------------------------------------------------------------------------

def scan_directory(path: Path, level: int = 0) -> list:
    """Recursively scan *path* and return a list of formatted output lines."""
    indent = '    ' * level
    lines = []

    # Separate image files from subdirectories
    no_hyphen_count = 0
    sections = defaultdict(int)
    subdirs = []

    try:
        entries = sorted(path.iterdir(), key=lambda e: e.name.lower())
    except PermissionError:
        return [f'{indent}{path.name}  [permission denied]']

    for entry in entries:
        if entry.is_file() and entry.suffix.lower() in VALID_EXTENSIONS:
            stem = entry.stem
            if '-' in stem:
                prefix = stem.split('-')[0]
                sections[prefix] += 1
            else:
                no_hyphen_count += 1
        elif entry.is_dir():
            subdirs.append(entry)

    # Build the line for this directory
    count_label = f'  ({no_hyphen_count} images)' if no_hyphen_count else ''
    if level == 0:
        lines.append(f'{path.name}{count_label}')
    else:
        lines.append(f'{indent}{path.name}{count_label}')

    # List sections (prefixed-filename groups) indented one extra level
    section_indent = '    ' * (level + 1)
    for section in sorted(sections):
        lines.append(f'{section_indent}{section}  ({sections[section]} images)')

    # Recurse into subdirectories
    for subdir in subdirs:
        lines.extend(scan_directory(subdir, level + 1))

    return lines


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class TreePicturesApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('TreePictures')
        self.minsize(640, 480)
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

        tk.Button(bottom, text='Save Output', command=self._save_output,
                  width=14).pack(side='left')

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

        lines = scan_directory(path)
        text = '\n'.join(lines)

        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('end', text)
        self.output.configure(state='disabled')

        self.status_var.set(f'Done — {len(lines)} entries listed.')

    def _save_output(self):
        text = self.output.get('1.0', 'end').strip()
        if not text:
            messagebox.showinfo('Nothing to save', 'Run a scan first.')
            return
        file_path = filedialog.asksaveasfilename(
            title='Save tree output',
            defaultextension='.txt',
            filetypes=[('Text files', '*.txt'), ('All files', '*.*')]
        )
        if file_path:
            Path(file_path).write_text(text, encoding='utf-8')
            self.status_var.set(f'Saved → {file_path}')


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    app = TreePicturesApp()
    app.mainloop()
