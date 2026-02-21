# TreePictures

## Purpose
Generate a hierarchical tree listing of directories containing image files,
showing file counts per folder and per named section (filename prefix).

## Key Logic
- **Top Level Directory (TLD)**: user-selected root folder (Level 0)
- **Image types**: `.jpg`, `.tiff`, `.heic`, `.mov`, `.mp4`, `.png`
- **Section detection**: if an image filename contains a hyphen (`-`), the
  text before the first hyphen is the "section name"; files are grouped and
  counted per section
- **No-hyphen files**: counted directly against the containing subfolder
- **Indentation**: 4 spaces per level below the TLD

## Stack
- Python 3, tkinter GUI
- No external dependencies required
