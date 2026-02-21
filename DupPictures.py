import os
import time
import re
import datetime
from datetime import datetime
import shutil
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk
import imagehash
import piexif
import exifread

# HEIC support — graceful fallback if pillow-heif is not installed
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:
    HEIC_SUPPORTED = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
HASH_THRESHOLD = 10          # phash Hamming distance: 0 = identical, 64 = completely different
MAX_THUMBNAIL  = (300, 300)  # max display size for image thumbnails (width, height)

ValidImages    = ['jpg', 'tiff', 'heic', 'mov', 'mp4', 'png']
ExifImageTypes = ['jpg', 'tiff']
VideoTypes     = ['mov', 'mp4']


# ---------------------------------------------------------------------------
# Utility / Image helper functions
# ---------------------------------------------------------------------------

def GetImageType(ImageFolder, ImageFile):
    """
    Returns True if the image has an EXIF header, False if a valid type but
    no header, or -1 if not a known image type.
    """
    ImageFilePath = ImageFolder + '/' + ImageFile
    Type = -1
    regex = re.search(r'(\D+)(\d+).(\D+)', ImageFile)
    if regex is None or os.path.isdir(ImageFilePath):
        return Type
    ext = regex.group(3).casefold()
    if ext not in ExifImageTypes:
        Type = False
    else:
        try:
            exif_dict = piexif.load(ImageFilePath)
            if exif_dict is None:
                Type = False
            elif 306 in exif_dict.get('0th', {}):
                Type = True
            else:
                Type = False
        except Exception:
            Type = False
    return Type


def GetDate(ImageFolder, ImageName):
    """
    Get the date taken from EXIF metadata, or fall back to file modification time.

    Returns:
        str: Date string in format "YYYY:MM:DD HH:MM:SS", or None if unavailable.
    """
    ImageFilePath = ImageFolder + '/' + ImageName
    ImageType = GetImageType(ImageFolder, ImageName)
    if ImageType is True:
        datestr = ''
        try:
            with open(ImageFilePath, "rb") as Image_fd:
                tags = exifread.process_file(Image_fd, details=False)
                if 'EXIF DateTimeOriginal' in tags:
                    datestr = tags['EXIF DateTimeOriginal'].printable
                elif 'EXIF DateTimeDigitized' in tags:
                    datestr = tags['EXIF DateTimeDigitized'].printable
                elif 'Image DateTime' in tags:
                    datestr = tags['Image DateTime'].printable
                else:
                    return None
        except Exception:
            return None
        return datestr if datestr else None
    elif ImageType is False:
        try:
            timestamp = os.path.getmtime(ImageFilePath)
            datetime_object = datetime.fromtimestamp(timestamp)
            return datetime_object.strftime("%Y:%m:%d %H:%M:%S")
        except Exception:
            return None
    else:
        return None


def change_date(file_path, new_datetime):
    """
    Changes the "date taken" metadata of a file.

    Args:
        file_path (str): The path to the file.
        new_datetime (str): The new date and time string ("YYYY:MM:DD HH:MM:SS").
    """
    ImageFolder, ImageName = os.path.split(file_path)
    ImageType = GetImageType(ImageFolder, ImageName)
    datestr = new_datetime
    if ImageType:
        try:
            exif_dict = piexif.load(file_path)
            exif_dict['0th'][piexif.ImageIFD.DateTime] = datestr
            exif_dict['Exif'][piexif.ExifIFD.DateTimeOriginal] = datestr
            exif_dict['Exif'][piexif.ExifIFD.DateTimeDigitized] = datestr
            exif_bytes = piexif.dump(exif_dict)
            piexif.insert(exif_bytes, file_path)
            FrmDate = (new_datetime.split())[0]
            ToDate  = (datestr.split())[0]
            if FrmDate != ToDate:
                print(f'\tSource file {ImageName} was dated: {FrmDate} and was changed to: {ToDate}')
        except Exception as e:
            print(f'\tFailed to update EXIF for {ImageName}: {e}')
    try:
        datetimeobj = time.strptime(datestr, '%Y:%m:%d %H:%M:%S')
        epochtime   = time.mktime(datetimeobj)
        os.utime(file_path, (epochtime, epochtime))
        stat_info = os.stat(file_path)
        print(f'Access:{stat_info.st_atime} Modified: {stat_info.st_mtime}')
    except Exception as e:
        print(f'\tFailed to update OS timestamps for {ImageName}: {e}')


def calculate_image_hash(image_path, hash_type='phash'):
    """
    Calculate the perceptual hash of an image.

    Args:
        image_path (str): Absolute path to the image file.
        hash_type (str): 'phash' (default), 'average', 'dhash', or 'whash'.

    Returns:
        imagehash.ImageHash | None: Hash object (supports subtraction for Hamming distance),
                                    or None for videos or unreadable files.
    """
    ext = Path(image_path).suffix.lstrip('.').lower()
    if ext in VideoTypes:
        return None

    try:
        img = Image.open(image_path).convert('RGB')
        if hash_type == 'average':
            return imagehash.average_hash(img)
        elif hash_type == 'dhash':
            return imagehash.dhash(img)
        elif hash_type == 'whash':
            return imagehash.whash(img)
        else:
            return imagehash.phash(img)
    except Exception:
        return None


def scan_folder(folder_path, progress_callback=None):
    """
    Scan a folder for valid image/video files and return an attributes dictionary.

    Args:
        folder_path (str): Absolute path to the folder.
        progress_callback (callable | None): Called as progress_callback(current, total)
            after each file is processed.

    Returns:
        dict: { filename: { 'name_match', 'hash', 'date', 'size', 'resolution', 'path' } }
    """
    result = {}
    try:
        entries = os.listdir(folder_path)
    except OSError:
        return result

    valid_files = [
        f for f in entries
        if not os.path.isdir(os.path.join(folder_path, f))
        and Path(f).suffix.lstrip('.').lower() in ValidImages
    ]

    total = len(valid_files)
    for idx, filename in enumerate(valid_files, 1):
        full_path = os.path.join(folder_path, filename)
        ext = Path(filename).suffix.lstrip('.').lower()

        img_hash   = calculate_image_hash(full_path)
        date_taken = GetDate(folder_path, filename)
        file_size  = os.path.getsize(full_path)

        resolution = (0, 0)
        if ext not in VideoTypes:
            try:
                with Image.open(full_path) as img:
                    resolution = img.size  # (width, height)
            except Exception:
                resolution = (0, 0)

        result[filename] = {
            'name_match': False,
            'hash':       img_hash,
            'date':       date_taken,
            'size':       file_size,
            'resolution': resolution,
            'path':       full_path,
        }

        if progress_callback:
            progress_callback(idx, total)

    return result


def find_matches(src_dict, dst_dict, hash_threshold=HASH_THRESHOLD):
    """
    Compare source images to destination images and find the best hash-based match.

    Args:
        src_dict (dict): Output of scan_folder() for the source folder.
        dst_dict (dict): Output of scan_folder() for the destination folder.
        hash_threshold (int): Maximum phash Hamming distance to consider a match.

    Returns:
        tuple: (match_dict, src_dict, dst_dict)
            match_dict: { src_filename: dst_filename } for matched pairs only
    """
    match_dict  = {}
    matched_dst = set()   # prevent one dst file from matching multiple src files

    for src_name in sorted(src_dict.keys()):
        src_attrs    = src_dict[src_name]
        best_dst     = ''
        best_dist    = hash_threshold + 1

        for dst_name, dst_attrs in dst_dict.items():
            if dst_name in matched_dst:
                continue

            # Update name_match flag (informational only)
            if (src_name.lower() in dst_name.lower() or
                    dst_name.lower() in src_name.lower()):
                src_attrs['name_match'] = True
                dst_attrs['name_match'] = True

            # Hash-based match (primary criterion)
            if src_attrs['hash'] is not None and dst_attrs['hash'] is not None:
                dist = src_attrs['hash'] - dst_attrs['hash']
                if dist < best_dist:
                    best_dist = dist
                    best_dst  = dst_name

        if best_dist <= hash_threshold and best_dst:
            match_dict[src_name] = best_dst
            matched_dst.add(best_dst)

    return match_dict, src_dict, dst_dict


def get_image_display(path, max_size=MAX_THUMBNAIL):
    """
    Load an image and return a tkinter-compatible PhotoImage scaled to max_size.

    Returns:
        ImageTk.PhotoImage | None: PhotoImage for use in tk.Label, or None on failure.
    """
    ext = Path(path).suffix.lstrip('.').lower()
    if ext in VideoTypes:
        return None
    try:
        img = Image.open(path)
        img.thumbnail(max_size, Image.LANCZOS)
        return ImageTk.PhotoImage(img)
    except Exception:
        return None


def format_attributes(attrs, filename):
    """
    Format image attributes into a human-readable string for display below a thumbnail.
    """
    size_mb = attrs['size'] / (1024 * 1024)
    w, h    = attrs['resolution']
    res     = f"{w} x {h}" if (w, h) != (0, 0) else "N/A"
    date    = attrs['date'] if attrs['date'] else 'N/A'
    nm      = 'Yes' if attrs['name_match'] else 'No'
    return (
        f"{filename}\n"
        f"Date:       {date}\n"
        f"Size:       {size_mb:.1f} MB\n"
        f"Resolution: {res}\n"
        f"Image match:{nm}"
    )


# ---------------------------------------------------------------------------
# GUI Application
# ---------------------------------------------------------------------------

class DupPicturesApp:
    """Main tkinter application for comparing and moving duplicate images."""

    def __init__(self, root):
        self.root = root
        self.root.title("DupPictures")

        # Application state
        self.src_folder   = ''
        self.dst_folder   = ''
        self.src_dict     = {}
        self.dst_dict     = {}
        self.match_dict   = {}
        self.checkbox_vars = {}   # {src_name: tk.BooleanVar}
        self._photo_refs  = []    # keep PhotoImage objects alive (prevent GC)

        self._build_folder_selection_ui()

    # ------------------------------------------------------------------
    # Phase 1: Folder selection
    # ------------------------------------------------------------------

    def _build_folder_selection_ui(self):
        """Build the initial folder-selection screen."""
        self._folder_frame = tk.Frame(self.root, padx=20, pady=20)
        self._folder_frame.pack(fill='x')  # pin to top; fill width so path column is visible

        # Guarantee enough row height for path text on all DPI settings
        self._folder_frame.grid_rowconfigure(0, minsize=38)
        self._folder_frame.grid_rowconfigure(1, minsize=38)
        # Column 0 stays wide after button removal; column 1 expands to fill window
        self._folder_frame.grid_columnconfigure(0, minsize=190)
        self._folder_frame.grid_columnconfigure(1, weight=1)

        # Source row — button shown first; pre-built static label swaps in after selection
        self._src_btn = tk.Button(self._folder_frame, text="Select Source Folder",
                                  width=22, command=self._select_source)
        self._src_btn.grid(row=0, column=0, padx=8, pady=6, sticky='w')

        self._src_static = tk.Label(self._folder_frame, text="Source:",
                                    font=('Arial', 12, 'bold'), anchor='w')
        self._src_static.grid(row=0, column=0, padx=8, pady=6, sticky='w')
        self._src_static.grid_remove()   # hidden until folder is chosen

        self._src_var   = tk.StringVar(value="(not selected)")
        self._src_label = tk.Entry(self._folder_frame, textvariable=self._src_var,
                                   state='readonly', font=('Arial', 12, 'bold'), fg='grey',
                                   readonlybackground=self._folder_frame.cget('bg'),
                                   relief='flat')
        self._src_label.grid(row=0, column=1, padx=8, pady=6, sticky='ew')

        # Destination row — same pattern
        self._dst_btn = tk.Button(self._folder_frame, text="Select Destination Folder",
                                  width=22, command=self._select_destination)
        self._dst_btn.grid(row=1, column=0, padx=8, pady=6, sticky='w')

        self._dst_static = tk.Label(self._folder_frame, text="Destination:",
                                    font=('Arial', 12, 'bold'), anchor='w')
        self._dst_static.grid(row=1, column=0, padx=8, pady=6, sticky='w')
        self._dst_static.grid_remove()   # hidden until folder is chosen

        self._dst_var   = tk.StringVar(value="(not selected)")
        self._dst_label = tk.Entry(self._folder_frame, textvariable=self._dst_var,
                                   state='readonly', font=('Arial', 12, 'bold'), fg='grey',
                                   readonlybackground=self._folder_frame.cget('bg'),
                                   relief='flat')
        self._dst_label.grid(row=1, column=1, padx=8, pady=6, sticky='ew')

        # Processing message (replaces the old Compare button)
        self._process_label = tk.Label(self._folder_frame, text='',
                                       font=('Arial', 13, 'bold'), fg='navy')
        self._process_label.grid(row=2, column=0, columnspan=2, pady=(20, 4))

        # Status label (scanning progress)
        self._status_label = tk.Label(self._folder_frame, text='', fg='blue',
                                      font=('Arial', 12, 'bold'))
        self._status_label.grid(row=3, column=0, columnspan=2, pady=(0, 6))

        # Progress bar (hidden until scanning starts)
        self._progress_bar = ttk.Progressbar(self._folder_frame, orient='horizontal',
                                             mode='determinate', length=400)
        self._progress_bar.grid(row=4, column=0, columnspan=2, pady=(20, 0), sticky='ew')
        self._progress_bar.grid_remove()

        # Space savings label (shown after scan completes)
        self._savings_label = tk.Label(self._folder_frame, text='', fg='dark green',
                                       font=('Arial', 10, 'bold'))
        self._savings_label.grid(row=5, column=0, columnspan=2)

    def _select_source(self):
        path = filedialog.askdirectory(title="Select Source Folder")
        if path:
            self.src_folder = path
            self._src_btn.grid_remove()
            self._src_static.grid(row=0, column=0, padx=8, pady=6, sticky='w')
            self._src_var.set(path)
            self._src_label.config(fg='black')
            self.root.update_idletasks()
            if self.dst_folder:
                self._start_processing()

    def _select_destination(self):
        path = filedialog.askdirectory(title="Select Destination Folder")
        if path:
            self.dst_folder = path
            self._dst_btn.grid_remove()
            self._dst_static.grid(row=1, column=0, padx=8, pady=6, sticky='w')
            self._dst_var.set(path)
            self._dst_label.config(fg='black')
            self.root.update_idletasks()
            if self.src_folder:
                self._start_processing()

    def _start_processing(self):
        """Show the processing message and schedule the comparison."""
        self._process_label.config(text="Processing source and destination folders…")
        self.root.update_idletasks()
        self.root.after(50, self._on_compare)

    def _on_compare(self):
        """Scan both folders, find matches, then switch to results view."""
        if not os.path.isdir(self.src_folder):
            messagebox.showerror("Invalid Folder", f"Source folder does not exist:\n{self.src_folder}")
            return
        if not os.path.isdir(self.dst_folder):
            messagebox.showerror("Invalid Folder", f"Destination folder does not exist:\n{self.dst_folder}")
            return

        self._process_label.config(text='')
        self._savings_label.config(text='')
        self._progress_bar['value'] = 0
        self._progress_bar.grid(row=4, column=0, columnspan=2, pady=(20, 0), sticky='ew')
        self.root.update_idletasks()

        def src_progress(current, total):
            self._progress_bar['maximum'] = total
            self._progress_bar['value']   = current
            self._status_label.config(
                text=f"Scanning source folder… {current}/{total} files")
            self.root.update_idletasks()

        self.src_dict = scan_folder(self.src_folder, progress_callback=src_progress)
        src_count = len(self.src_dict)

        self._status_label.config(
            text=f"Found {src_count} image(s) in source.  Scanning destination folder…")
        self._progress_bar['value'] = 0
        self.root.update_idletasks()

        def dst_progress(current, total):
            self._progress_bar['maximum'] = total
            self._progress_bar['value']   = current
            self._status_label.config(
                text=f"Scanning destination folder… {current}/{total} files")
            self.root.update_idletasks()

        self.dst_dict = scan_folder(self.dst_folder, progress_callback=dst_progress)
        dst_count = len(self.dst_dict)

        self._status_label.config(text="Finding matches…")
        self._progress_bar['value'] = 0
        self.root.update_idletasks()

        self.match_dict, self.src_dict, self.dst_dict = find_matches(
            self.src_dict, self.dst_dict)

        if not self.match_dict:
            messagebox.showinfo("No Matches",
                                "No duplicate images were found between the selected folders.")
            self._process_label.config(text='')
            self._status_label.config(
                text=f"Source: {src_count} image(s)  |  Destination: {dst_count} image(s)")
            self._progress_bar.grid_remove()
            return

        # Compute potential space savings (sum of matched source file sizes)
        savings_bytes = sum(self.src_dict[n]['size'] for n in self.match_dict)
        savings_mb    = savings_bytes / (1024 * 1024)
        self._savings_label.config(
            text=f"Source: {src_count} image(s)  |  Destination: {dst_count} image(s)  "
                 f"|  {len(self.match_dict)} match(es) found  |  "
                 f"Potential savings: {savings_mb:.1f} MB")
        self._progress_bar.grid_remove()
        self.root.update_idletasks()

        # Transition to results view
        self._folder_frame.destroy()
        self._build_results_ui()

    # ------------------------------------------------------------------
    # Phase 2: Results display (scrollable matched pairs)
    # ------------------------------------------------------------------

    def _build_results_ui(self):
        """Build the scrollable results view showing matched image pairs."""
        # Outer container (fills entire window)
        outer = tk.Frame(self.root)
        outer.pack(fill='both', expand=True)

        # Summary bar at the top
        savings_bytes = sum(self.src_dict[n]['size'] for n in self.match_dict)
        savings_mb    = savings_bytes / (1024 * 1024)
        summary_text  = (
            f"Source: {len(self.src_dict)} image(s)   |   "
            f"Destination: {len(self.dst_dict)} image(s)   |   "
            f"Matches: {len(self.match_dict)}   |   "
            f"Potential savings: {savings_mb:.1f} MB"
        )
        src_name = os.path.basename(self.src_folder)
        dst_name = os.path.basename(self.dst_folder)
        folder_text = f"Source folder: {src_name}     \u2192     Destination folder: {dst_name}"

        summary_frame = tk.Frame(outer, bg='#dff0d8', pady=6)
        summary_frame.pack(side='top', fill='x')
        tk.Label(summary_frame, text=summary_text, bg='#dff0d8',
                 font=('Arial', 10, 'bold')).pack()
        tk.Label(summary_frame, text=folder_text, bg='#dff0d8',
                 font=('Arial', 9)).pack(pady=(0, 2))

        # Button bar at the bottom (packed first so it stays fixed)
        btn_frame = tk.Frame(outer, pady=8)
        btn_frame.pack(side='bottom', fill='x')

        move_btn   = tk.Button(btn_frame, text="Move",   width=14,
                               font=('Arial', 11, 'bold'), bg='#4CAF50', fg='white',
                               command=self._on_move)
        cancel_btn = tk.Button(btn_frame, text="Cancel", width=14,
                               font=('Arial', 11),
                               command=self._on_cancel)
        move_btn.pack(side='left',  padx=40)
        cancel_btn.pack(side='right', padx=40)
        tk.Label(btn_frame,
                 text="Checked source images will be moved to the destination folder.",
                 font=('Arial', 11), fg='grey').pack(side='top', pady=(6, 0))

        # Scrollable area
        scroll_outer = tk.Frame(outer)
        scroll_outer.pack(side='top', fill='both', expand=True)

        inner_frame = self._setup_scroll_canvas(scroll_outer)

        # Column headers
        header_font = ('Arial', 11, 'bold')
        tk.Label(inner_frame, text="Source Image",
                 font=header_font, anchor='center',
                 relief='ridge', pady=6).grid(row=0, column=0, sticky='ew', padx=2, pady=2)
        tk.Label(inner_frame, text="Match",
                 font=header_font, anchor='center',
                 relief='ridge', pady=6).grid(row=0, column=1, sticky='ew', padx=2, pady=2)
        tk.Label(inner_frame, text="Destination Image",
                 font=header_font, anchor='center',
                 relief='ridge', pady=6).grid(row=0, column=2, sticky='ew', padx=2, pady=2)

        # Column weights
        inner_frame.columnconfigure(0, weight=2)
        inner_frame.columnconfigure(1, weight=1)
        inner_frame.columnconfigure(2, weight=2)

        # One row per matched pair
        for row_num, (src_name, dst_name) in enumerate(self.match_dict.items(), start=1):
            self._add_match_row(inner_frame, row_num, src_name, dst_name)

    def _setup_scroll_canvas(self, parent):
        """
        Create a vertically scrollable canvas inside parent.
        Returns the inner Frame where content should be placed.
        """
        canvas     = tk.Canvas(parent)
        scrollbar  = tk.Scrollbar(parent, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)

        inner_frame = tk.Frame(canvas)
        win_id = canvas.create_window((0, 0), window=inner_frame, anchor='nw')

        # Keep inner frame as wide as the canvas
        def on_canvas_resize(event):
            canvas.itemconfig(win_id, width=event.width)
        canvas.bind('<Configure>', on_canvas_resize)

        # Update scroll region when content changes size
        def on_frame_resize(event):
            canvas.configure(scrollregion=canvas.bbox('all'))
        inner_frame.bind('<Configure>', on_frame_resize)

        # Mouse wheel scrolling
        def on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), 'units')
        canvas.bind_all('<MouseWheel>', on_mousewheel)           # Windows / macOS
        canvas.bind_all('<Button-4>',
                        lambda e: canvas.yview_scroll(-1, 'units'))  # Linux up
        canvas.bind_all('<Button-5>',
                        lambda e: canvas.yview_scroll( 1, 'units'))  # Linux down

        return inner_frame

    def _add_match_row(self, parent, row_num, src_name, dst_name):
        """Add one row showing a source/destination matched pair with a checkbox."""
        src_attrs = self.src_dict[src_name]
        dst_attrs = self.dst_dict[dst_name]

        # Sub-frames for each cell
        left   = tk.Frame(parent, borderwidth=1, relief='groove', padx=4, pady=4)
        center = tk.Frame(parent, borderwidth=1, relief='groove', padx=4, pady=4)
        right  = tk.Frame(parent, borderwidth=1, relief='groove', padx=4, pady=4)

        left.grid(  row=row_num, column=0, sticky='nsew', padx=2, pady=2)
        center.grid(row=row_num, column=1, sticky='ns',   padx=2, pady=2)
        right.grid( row=row_num, column=2, sticky='nsew', padx=2, pady=2)

        # Source thumbnail
        src_photo = get_image_display(src_attrs['path'])
        if src_photo:
            self._photo_refs.append(src_photo)
            tk.Label(left, image=src_photo).pack()
        else:
            tk.Label(left, text="[No Preview]", width=30, height=8,
                     relief='sunken').pack()

        tk.Label(left, text=format_attributes(src_attrs, src_name),
                 justify='left', font=('Courier', 9), anchor='w').pack(
                     fill='x', padx=4, pady=2)

        # Checkbox (unchecked by default)
        var = tk.BooleanVar(value=False)
        self.checkbox_vars[src_name] = var
        tk.Checkbutton(center, variable=var).pack(expand=True, pady=20)

        # Destination thumbnail
        dst_photo = get_image_display(dst_attrs['path'])
        if dst_photo:
            self._photo_refs.append(dst_photo)
            tk.Label(right, image=dst_photo).pack()
        else:
            tk.Label(right, text="[No Preview]", width=30, height=8,
                     relief='sunken').pack()

        tk.Label(right, text=format_attributes(dst_attrs, dst_name),
                 justify='left', font=('Courier', 9), anchor='w').pack(
                     fill='x', padx=4, pady=2)

    # ------------------------------------------------------------------
    # Phase 3: Actions
    # ------------------------------------------------------------------

    def _on_move(self):
        """Move checked source images to the destination folder."""
        to_move = [name for name, var in self.checkbox_vars.items() if var.get()]

        if not to_move:
            messagebox.showinfo("Nothing Selected",
                                "No images are checked. Select images to move.")
            return

        moved   = []
        failed  = []
        for src_name in to_move:
            src_path = self.src_dict[src_name]['path']
            dst_path = os.path.join(self.dst_folder, src_name)
            try:
                shutil.move(src_path, dst_path)
                moved.append(src_name)
            except Exception as e:
                failed.append(f"{src_name}: {e}")

        summary = f"Moved {len(moved)} file(s) to destination."
        if failed:
            summary += f"\n\nFailed ({len(failed)}):\n" + "\n".join(failed)

        messagebox.showinfo("Move Complete", summary)
        self.root.destroy()

    def _on_cancel(self):
        """Exit without moving any files."""
        self.root.destroy()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    root = tk.Tk()
    root.geometry("1000x700")
    root.minsize(800, 500)
    DupPicturesApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
