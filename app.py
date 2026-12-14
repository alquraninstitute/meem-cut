"""MEEM Cut — Professional Video Editor
Video Editor Software by MEEM ONLINE ACADEMY
CapCut-style layout: preview on top, timeline below, toolbar at the bottom.
Learn • Create • Innovate — A Product by MEEM ONLINE ACADEMY
"""
import json
import os
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap, QPainter
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QSlider, QSpinBox, QSplashScreen,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget)

try:
    from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
    from PySide6.QtMultimediaWidgets import QVideoWidget
    HAS_PLAYER = True
except Exception:
    HAS_PLAYER = False

NAVY, GOLD, LGOLD = "#092B4D", "#E8B84E", "#F7D889"
BG, PANEL, PANEL2, TEXT, MUTED = "#14161a", "#1e2126", "#262a31", "#f2f2f2", "#9aa3ad"
DATA_DIR = os.path.join(os.path.expanduser("~"), ".meem-cut")
os.makedirs(DATA_DIR, exist_ok=True)
DB = os.path.join(DATA_DIR, "history.db")

STYLE = f"""
QMainWindow, QWidget {{ background:{BG}; color:{TEXT}; font-family:'Segoe UI'; font-size:13px; }}
QPushButton {{ background:{PANEL2}; color:{TEXT}; border:1px solid #343a42; padding:8px 13px;
  border-radius:7px; font-weight:bold; }}
QPushButton:hover {{ background:#31363f; border-color:{GOLD}; }}
QPushButton:disabled {{ color:#666; }}
QPushButton#gold {{ background:{GOLD}; color:{NAVY}; font-size:15px; padding:12px; border:none; }}
QPushButton#tool {{ background:transparent; border:none; padding:7px 10px; font-size:12px; }}
QPushButton#tool:hover {{ background:{PANEL2}; color:{LGOLD}; }}
QPushButton#tool:checked {{ color:{GOLD}; background:{PANEL2}; }}
QGroupBox {{ border:1px solid #343a42; border-radius:8px; margin-top:12px; background:{PANEL}; }}
QGroupBox::title {{ subcontrol-origin:margin; left:10px; color:{LGOLD}; font-weight:bold; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ background:{PANEL2}; color:{TEXT};
  border:1px solid #343a42; border-radius:5px; padding:5px; }}
QListWidget, QTextEdit {{ background:{PANEL}; color:{TEXT}; border:1px solid #343a42; border-radius:6px; }}
QProgressBar {{ border:1px solid #343a42; border-radius:6px; text-align:center; background:{PANEL}; }}
QProgressBar::chunk {{ background:{GOLD}; border-radius:5px; }}
QSlider::groove:horizontal {{ height:5px; background:#343a42; border-radius:3px; }}
QSlider::handle:horizontal {{ background:{GOLD}; width:15px; margin:-5px 0; border-radius:7px; }}
"""


def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, ts REAL, action TEXT, detail TEXT)")
    return c


def log(action, detail):
    try:
        c = db()
        c.execute("INSERT INTO history(ts,action,detail) VALUES(?,?,?)", (time.time(), action, detail))
        c.commit(); c.close()
    except Exception:
        pass


class Worker(QThread):
    progress = Signal(int); done = Signal(str); failed = Signal(str)
    def __init__(self, fn):
        super().__init__(); self.fn = fn; self.cancelled = False
    def run(self):
        try:
            self.done.emit(str(self.fn(lambda p: self.progress.emit(p), lambda: self.cancelled)))
        except Exception as e:
            self.failed.emit(str(e))


class MainWindow(QMainWindow):
    TOOLS = [("✂\nEdit", 0), ("🎵\nAudio", 1), ("T\nText", 2), ("✨\nEffects", 3),
             ("▦\nOverlay", 4), ("◐\nFilters", 5), ("⏩\nSpeed", 6),
             ("🤖\nAI Transform", 7), ("📤\nExport", 8)]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("MEEM Cut — Professional Video Editor")
        self.resize(1280, 840)
        self.src = None; self.info = None; self.clips = []
        self.music = None; self.subtitle = None; self.worker = None
        self.project_path = None
        icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
        if os.path.isfile(icon):
            self.setWindowIcon(QIcon(icon))

        root = QWidget(); layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        layout.addWidget(self._header())
        # preview (top) + properties panel (right)
        mid = QHBoxLayout()
        mid.addLayout(self._preview_area(), 3)
        self.pages = QStackedWidget()
        for page in (self._edit_page(), self._audio_page(), self._text_page(),
                     self._effects_page(), self._overlay_page(), self._filters_page(),
                     self._speed_page(), self._transform_page(), self._export_page()):
            self.pages.addWidget(page)
        self.pages.setMaximumWidth(430)
        mid.addWidget(self.pages, 2)
        layout.addLayout(mid, 3)
        layout.addWidget(self._timeline_area(), 1)   # timeline (below preview)
        layout.addWidget(self._toolbar())           # toolbar (bottom)
        footer = QLabel("A Product by MEEM ONLINE ACADEMY   •   Learn • Create • Innovate")
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet(f"background:{NAVY};color:{LGOLD};padding:6px;font-weight:bold;")
        layout.addWidget(footer)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Import a video to begin. " + engine.COPYRIGHT_NOTE)

    # ---------------------------------------------------------- header
    def _header(self):
        w = QWidget(); w.setStyleSheet(f"background:{NAVY};")
        lay = QHBoxLayout(w)
        col = QVBoxLayout()
        title = QLabel("MEEM Cut — Professional Video Editor")
        title.setStyleSheet(f"color:{GOLD};font-size:21px;font-weight:bold;background:transparent;")
        sub = QLabel("Video Editor Software by MEEM ONLINE ACADEMY  •  Learn • Create • Innovate")
        sub.setStyleSheet(f"color:{LGOLD};font-size:11px;background:transparent;")
        col.addWidget(title); col.addWidget(sub)
        lay.addLayout(col); lay.addStretch()
        for text, fn in (("New", self.new_project), ("Open", self.open_project),
                         ("Save", self.save_project), ("＋ Import", self.import_video)):
            b = QPushButton(text); b.clicked.connect(fn); lay.addWidget(b)
        exp = QPushButton("Export"); exp.setObjectName("gold")
        exp.clicked.connect(lambda: self.show_tool(8)); lay.addWidget(exp)
        return w

    # ---------------------------------------------------------- preview
    def _preview_area(self):
        lay = QVBoxLayout()
        self.video_label = QLabel("No video yet.\nClick ＋ Import to add a video\n(MP4, MOV, MKV, AVI, WebM).")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumHeight(300)
        self.video_label.setStyleSheet(f"background:#000;color:{LGOLD};font-size:15px;")
        if HAS_PLAYER:
            self.video_widget = QVideoWidget(); self.video_widget.setMinimumHeight(300)
            self.video_widget.setStyleSheet("background:#000;")
            self.player = QMediaPlayer(); self.audio_out = QAudioOutput()
            self.player.setAudioOutput(self.audio_out)
            self.player.setVideoOutput(self.video_widget)
            self.video_widget.hide(); lay.addWidget(self.video_widget)
            self.player.positionChanged.connect(self._pos_changed)
        lay.addWidget(self.video_label)
        self.info_label = QLabel(""); lay.addWidget(self.info_label)
        row = QHBoxLayout()
        play = QPushButton("▶ / ❚❚"); play.clicked.connect(self.toggle_play)
        self.seek = QSlider(Qt.Horizontal); self.seek.setRange(0, 1000)
        self.seek.sliderMoved.connect(self.seek_to)
        self.time_label = QLabel("0.0s")
        row.addWidget(play); row.addWidget(self.seek); row.addWidget(self.time_label)
        lay.addLayout(row)
        return lay

    # ---------------------------------------------------------- timeline
    def _timeline_area(self):
        box = QGroupBox("Timeline")
        lay = QVBoxLayout(box)
        self.clip_list = QListWidget(); self.clip_list.setMaximumHeight(92)
        self.clip_list.currentRowChanged.connect(self._clip_selected)
        lay.addWidget(self.clip_list)
        row = QHBoxLayout()
        for text, fn in (("✂ Split", self.split_clip), ("Duplicate", self.dup_clip),
                         ("Delete", self.del_clip), ("◀ Move", lambda: self.move_clip(-1)),
                         ("Move ▶", lambda: self.move_clip(1))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch()
        self.progress = QProgressBar(); self.progress.setMaximumWidth(320)
        row.addWidget(self.progress)
        lay.addLayout(row)
        return box

    # ---------------------------------------------------------- toolbar
    def _toolbar(self):
        w = QWidget(); w.setStyleSheet(f"background:{PANEL};border-top:1px solid #343a42;")
        lay = QHBoxLayout(w); lay.setContentsMargins(6, 2, 6, 2)
        self.tool_btns = []
        for text, idx in self.TOOLS:
            b = QPushButton(text); b.setObjectName("tool"); b.setCheckable(True)
            b.clicked.connect(lambda _=False, i=idx: self.show_tool(i))
            lay.addWidget(b); self.tool_btns.append(b)
        lay.addStretch()
        hist = QPushButton("🕘\nHistory"); hist.setObjectName("tool")
        hist.clicked.connect(self.show_history); lay.addWidget(hist)
        about = QPushButton("ℹ\nAbout"); about.setObjectName("tool")
        about.clicked.connect(self.show_about); lay.addWidget(about)
        self.tool_btns[0].setChecked(True)
        return w

    def show_tool(self, idx):
        self.pages.setCurrentIndex(idx)
        for i, b in enumerate(self.tool_btns):
            b.setChecked(i == idx)

    # ---------------------------------------------------------- tool pages
    def _page(self, title):
        w = QWidget(); lay = QVBoxLayout(w)
        t = QLabel(title); t.setStyleSheet(f"color:{LGOLD};font-size:16px;font-weight:bold;")
        lay.addWidget(t)
        return w, lay

    def _edit_page(self):
        w, lay = self._page("Edit — trim selected clip")
        form = QFormLayout()
        self.clip_start = QDoubleSpinBox(); self.clip_start.setSuffix(" s"); self.clip_start.setMaximum(86400)
        self.clip_end = QDoubleSpinBox(); self.clip_end.setSuffix(" s"); self.clip_end.setMaximum(86400)
        form.addRow("Clip start", self.clip_start); form.addRow("Clip end", self.clip_end)
        lay.addLayout(form)
        b = QPushButton("Apply trim"); b.clicked.connect(self.apply_clip); lay.addWidget(b)
        lay.addWidget(QLabel("Tip: set Clip start inside a clip, then press ✂ Split "
                             "in the timeline. Original file is never changed."))
        lay.addStretch(); return w

    def _audio_page(self):
        w, lay = self._page("Audio")
        form = QFormLayout()
        self.volume = QSlider(Qt.Horizontal); self.volume.setRange(0, 200); self.volume.setValue(100)
        self.music_label = QLabel("No background music")
        mus = QPushButton("Add background music"); mus.clicked.connect(self.import_music)
        self.music_vol = QSlider(Qt.Horizontal); self.music_vol.setRange(0, 100); self.music_vol.setValue(25)
        self.normalize = QCheckBox("Normalize volume (loudness)")
        self.noise = QCheckBox("Reduce background noise")
        self.fade_in = QDoubleSpinBox(); self.fade_in.setSuffix(" s"); self.fade_in.setMaximum(30)
        self.fade_out = QDoubleSpinBox(); self.fade_out.setSuffix(" s"); self.fade_out.setMaximum(30)
        form.addRow("Video volume %", self.volume); form.addRow(mus, self.music_label)
        form.addRow("Music volume %", self.music_vol); form.addRow(self.normalize)
        form.addRow(self.noise); form.addRow("Fade in", self.fade_in); form.addRow("Fade out", self.fade_out)
        lay.addLayout(form)
        ext = QPushButton("Extract audio as MP3"); ext.clicked.connect(self.extract_audio)
        lay.addWidget(ext); lay.addStretch(); return w

    def _text_page(self):
        w, lay = self._page("Text & subtitles")
        form = QFormLayout()
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Title / caption (Urdu, Arabic, English)")
        self.text_pos = QComboBox(); self.text_pos.addItems(["Bottom", "Top", "Center"])
        self.sub_label = QLabel("No subtitle file")
        sub = QPushButton("Import SRT / VTT"); sub.clicked.connect(self.import_subtitle)
        form.addRow("Text overlay", self.text_input); form.addRow("Position", self.text_pos)
        form.addRow(sub, self.sub_label)
        lay.addLayout(form); lay.addStretch(); return w

    def _effects_page(self):
        w, lay = self._page(f"Effects — {len(engine.PRESETS)} presets")
        self.fx_list = QListWidget()
        for name, (cat, _) in engine.PRESETS.items():
            self.fx_list.addItem(f"{cat}  •  {name}")
        lay.addWidget(self.fx_list)
        b = QPushButton("Use on selected clip"); b.clicked.connect(self.use_effect)
        lay.addWidget(b); return w

    def _overlay_page(self):
        w, lay = self._page("Overlay")
        lay.addWidget(QLabel("Text overlay and subtitle burn-in are in the Text tool. "
                             "Background music overlay is in the Audio tool."))
        b1 = QPushButton("Open Text tool"); b1.clicked.connect(lambda: self.show_tool(2))
        b2 = QPushButton("Open Audio tool"); b2.clicked.connect(lambda: self.show_tool(1))
        lay.addWidget(b1); lay.addWidget(b2); lay.addStretch(); return w

    def _filters_page(self):
        w, lay = self._page("Filters — color looks")
        self.filter_list = QListWidget()
        for name, (cat, _) in engine.PRESETS.items():
            if cat in ("Cinematic", "Color Grading", "Nature", "Minimal"):
                self.filter_list.addItem(name)
        lay.addWidget(self.filter_list)
        b = QPushButton("Use filter on selected clip")
        b.clicked.connect(lambda: self.use_effect(self.filter_list)); lay.addWidget(b)
        return w

    def _speed_page(self):
        w, lay = self._page("Speed — selected clip")
        self.clip_speed = QComboBox()
        self.clip_speed.addItems(["0.5x", "0.75x", "1x", "1.25x", "1.5x", "2x"])
        self.clip_speed.setCurrentText("1x")
        lay.addWidget(self.clip_speed)
        b = QPushButton("Apply speed"); b.clicked.connect(self.apply_clip); lay.addWidget(b)
        lay.addStretch(); return w

    def _transform_page(self):
        w, lay = self._page("AI Transformation Studio")
        intro = QLabel("Give any authorized video — its visual style changes with "
                       "professional effects at your chosen interval, while the main "
                       "characters, script, dialogue and story order stay the same.")
        intro.setWordWrap(True); lay.addWidget(intro)
        form = QFormLayout()
        self.interval = QComboBox()
        self.interval.addItems(["Every 2 seconds", "Every 3 seconds", "Every 4 seconds",
                                "Every 5 seconds", "Custom interval"])
        self.interval.setCurrentText("Every 3 seconds")
        self.custom_interval = QDoubleSpinBox(); self.custom_interval.setRange(1, 30)
        self.custom_interval.setValue(3); self.custom_interval.setSuffix(" s")
        self.style = QComboBox(); self.style.addItems(list(engine.STYLES.keys()))
        self.intensity = QComboBox(); self.intensity.addItems(["Subtle", "Medium", "Strong"])
        self.intensity.setCurrentText("Medium")
        self.authorized = QCheckBox("My own video, or I have permission/license to edit it")
        form.addRow("Interval", self.interval); form.addRow("Custom", self.custom_interval)
        form.addRow("Visual style", self.style); form.addRow("Intensity", self.intensity)
        form.addRow(self.authorized)
        lay.addLayout(form)
        analyze = QPushButton("🔍 Analyze video (scenes)"); analyze.clicked.connect(self.analyze)
        lay.addWidget(analyze)
        btn = QPushButton("✨ TRANSFORM ENTIRE VIDEO"); btn.setObjectName("gold")
        btn.clicked.connect(self.transform); lay.addWidget(btn)
        self.analysis = QTextEdit(); self.analysis.setReadOnly(True)
        self.analysis.setPlaceholderText("Analysis and plan will appear here…")
        lay.addWidget(self.analysis)
        note = QLabel(engine.COPYRIGHT_NOTE); note.setWordWrap(True); lay.addWidget(note)
        return w

    def _export_page(self):
        w, lay = self._page("Export")
        form = QFormLayout()
        self.aspect = QComboBox(); self.aspect.addItems(list(engine.ASPECTS.keys()))
        self.resolution = QComboBox(); self.resolution.addItems(list(engine.RESOLUTIONS.keys()))
        self.resolution.setCurrentText("720p")
        self.fps = QComboBox(); self.fps.addItems(["24", "25", "30", "50", "60"])
        self.fps.setCurrentText("30")
        self.fmt = QComboBox(); self.fmt.addItems(list(engine.FORMATS.keys()))
        self.bitrate = QSpinBox(); self.bitrate.setRange(0, 50000)
        self.bitrate.setSuffix(" kbps (0=auto)")
        self.out_path = QLineEdit(os.path.join(os.path.expanduser("~"), "Videos",
                                               "MEEM-Cut-Output.mp4"))
        browse = QPushButton("Browse…"); browse.clicked.connect(self.browse_out)
        form.addRow("Aspect ratio", self.aspect); form.addRow("Resolution", self.resolution)
        form.addRow("Frame rate", self.fps); form.addRow("Format", self.fmt)
        form.addRow("Bitrate", self.bitrate); form.addRow("Output file", self.out_path)
        form.addRow("", browse)
        lay.addLayout(form)
        row = QHBoxLayout()
        exp = QPushButton("📤 EXPORT VIDEO"); exp.setObjectName("gold")
        exp.clicked.connect(lambda: self.render(transform=False))
        self.cancel_btn = QPushButton("Cancel"); self.cancel_btn.clicked.connect(self.cancel_render)
        self.cancel_btn.setEnabled(False)
        row.addWidget(exp); row.addWidget(self.cancel_btn); lay.addLayout(row)
        self.export_status = QLabel(""); self.export_status.setWordWrap(True)
        lay.addWidget(self.export_status); lay.addStretch(); return w

    # ---------------------------------------------------------- actions
    def show_history(self):
        lines = []
        try:
            c = db()
            for ts, action, detail in c.execute(
                    "SELECT ts,action,detail FROM history ORDER BY id DESC LIMIT 50"):
                lines.append(time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
                             + f"  {action}: {detail}")
            c.close()
        except Exception:
            pass
        QMessageBox.information(self, "History", "\n".join(lines) or "No activity yet.")

    def show_about(self):
        QMessageBox.information(
            self, "About MEEM Cut",
            f"MEEM Cut — Professional Video Editor\n"
            f"Video Editor Software by MEEM ONLINE ACADEMY\nVersion {engine.VERSION}\n"
            "Learn • Create • Innovate\n\n" + engine.COPYRIGHT_NOTE +
            "\n\nA Product by MEEM ONLINE ACADEMY\n"
            "Copyright © 2026 MEEM ONLINE ACADEMY. All Rights Reserved.")

    def import_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import video", "", "Videos (*.mp4 *.mov *.mkv *.avi *.webm *.m4v);;All files (*)")
        if path:
            self.load_video(path)

    def load_video(self, path):
        try:
            self.info = engine.probe(path)
        except Exception as e:
            QMessageBox.warning(self, "MEEM Cut", str(e)); return
        self.src = path
        self.clips = [{"start": 0.0, "end": round(self.info["duration"], 2),
                       "speed": 1.0, "effect": "None (Original Look)"}]
        self.refresh_clips()
        i = self.info
        self.info_label.setText(
            f"{os.path.basename(path)}  •  {i['duration']:.1f}s  •  {i['width']}×{i['height']}  •  "
            f"{i['fps']} fps  •  {i['vcodec']}  •  audio: {i['acodec'] or 'none'}  •  "
            f"{i['size']/1048576:.1f} MB")
        if HAS_PLAYER:
            self.player.setSource(QUrl.fromLocalFile(path))
            self.video_widget.show(); self.video_label.hide()
        else:
            thumb = os.path.join(DATA_DIR, "thumb.png")
            if engine.extract_thumbnail(path, thumb):
                self.video_label.setPixmap(QPixmap(thumb).scaled(
                    720, 405, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        log("import", path)
        self.statusBar().showMessage(f"Imported {os.path.basename(path)}")

    def toggle_play(self):
        if not HAS_PLAYER or not self.src:
            QMessageBox.information(self, "MEEM Cut", "Import a video first."); return
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def seek_to(self, value):
        if HAS_PLAYER and self.info:
            self.player.setPosition(int(value / 1000 * self.info["duration"] * 1000))

    def _pos_changed(self, pos):
        if self.info and self.info["duration"]:
            self.seek.setValue(int(pos / 1000 / self.info["duration"] * 1000))
            self.time_label.setText(f"{pos/1000:.1f}s / {self.info['duration']:.1f}s")

    def refresh_clips(self):
        self.clip_list.clear()
        for n, c in enumerate(self.clips, 1):
            self.clip_list.addItem(
                f"🎞 Clip {n}   {c['start']:.1f}s → {c['end']:.1f}s   •   {c['speed']}x   •   {c['effect']}")
        if self.clips:
            self.clip_list.setCurrentRow(0)

    def _clip_selected(self, row):
        if 0 <= row < len(self.clips):
            c = self.clips[row]
            self.clip_start.setValue(c["start"]); self.clip_end.setValue(c["end"])
            self.clip_speed.setCurrentText(f"{c['speed']}x".replace(".0x", "x"))

    def apply_clip(self):
        row = self.clip_list.currentRow()
        if row < 0:
            return
        if self.clip_end.value() <= self.clip_start.value():
            QMessageBox.warning(self, "MEEM Cut", "Clip end must be after clip start."); return
        old = self.clips[row]
        self.clips[row] = {"start": self.clip_start.value(), "end": self.clip_end.value(),
                           "speed": float(self.clip_speed.currentText().rstrip("x")),
                           "effect": old.get("effect", "None (Original Look)")}
        self.refresh_clips(); self.clip_list.setCurrentRow(row)

    def split_clip(self):
        row = self.clip_list.currentRow()
        if row < 0:
            return
        c = self.clips[row]; at = self.clip_start.value()
        if not (c["start"] < at < c["end"]):
            QMessageBox.information(self, "MEEM Cut",
                                    "In Edit tool set Clip start inside the clip, then Split.")
            return
        self.clips[row:row+1] = [dict(c, end=at), dict(c, start=at)]
        self.refresh_clips()

    def dup_clip(self):
        row = self.clip_list.currentRow()
        if row >= 0:
            self.clips.insert(row + 1, dict(self.clips[row])); self.refresh_clips()

    def del_clip(self):
        row = self.clip_list.currentRow()
        if row >= 0 and len(self.clips) > 1:
            del self.clips[row]; self.refresh_clips()

    def move_clip(self, delta):
        row = self.clip_list.currentRow(); new = row + delta
        if 0 <= row < len(self.clips) and 0 <= new < len(self.clips):
            self.clips[row], self.clips[new] = self.clips[new], self.clips[row]
            self.refresh_clips(); self.clip_list.setCurrentRow(new)

    def use_effect(self, lst=None):
        lst = lst or self.fx_list
        item = lst.currentItem(); row = self.clip_list.currentRow()
        if not item or row < 0:
            return
        name = item.text().split("•", 1)[-1].strip()
        self.clips[row]["effect"] = name
        self.refresh_clips(); self.clip_list.setCurrentRow(row)
        self.statusBar().showMessage(f"Effect applied: {name}")

    def import_music(self):
        path, _ = QFileDialog.getOpenFileName(self, "Background music", "",
                                              "Audio (*.mp3 *.wav *.m4a *.ogg *.flac)")
        if path:
            self.music = path; self.music_label.setText(os.path.basename(path))

    def import_subtitle(self):
        path, _ = QFileDialog.getOpenFileName(self, "Subtitles", "", "Subtitles (*.srt *.vtt)")
        if path:
            self.subtitle = path; self.sub_label.setText(os.path.basename(path))

    def extract_audio(self):
        if not self.src:
            QMessageBox.information(self, "MEEM Cut", "Import a video first."); return
        dst, _ = QFileDialog.getSaveFileName(self, "Save MP3", "", "MP3 (*.mp3)")
        if dst:
            self._run_worker(lambda p, c: engine.extract_audio(self.src, dst),
                             lambda r: QMessageBox.information(self, "MEEM Cut", f"Audio saved:\n{r}"))

    def analyze(self):
        if not self.src:
            QMessageBox.information(self, "MEEM Cut", "Import a video first."); return
        self.analysis.setPlainText("Analyzing scenes…")
        def work(progress, cancelled):
            scenes = engine.detect_scenes(self.src)
            segs = engine.plan_segments(self.clips, self._interval(),
                                        self.style.currentText(), self._intensity(), True)
            lines = [f"Duration: {self.info['duration']:.1f}s   "
                     f"{self.info['width']}×{self.info['height']}   {self.info['fps']} fps",
                     f"Scene cuts detected: {len(scenes)}"
                     + (f" at {', '.join(str(s)+'s' for s in scenes[:20])}" if scenes else ""),
                     f"Plan: {len(segs)} segments, every {self._interval():g}s, "
                     f"style {self.style.currentText()}"]
            lines += [f"  {s['start']:.1f}–{s['end']:.1f}s  {s['preset']}  ({s['move']})"
                      for s in segs[:40]]
            if len(segs) > 40:
                lines.append(f"  … and {len(segs)-40} more segments")
            lines.append("Characters, dialogue and story order are preserved.")
            return "\n".join(lines)
        self._run_worker(work, lambda r: self.analysis.setPlainText(r))

    def _interval(self):
        t = self.interval.currentText()
        return self.custom_interval.value() if t.startswith("Custom") else float(t.split()[1])

    def _intensity(self):
        return {"Subtle": 0.35, "Medium": 0.65, "Strong": 1.0}[self.intensity.currentText()]

    def transform(self):
        if not self.authorized.isChecked():
            QMessageBox.information(self, "MEEM Cut",
                                    "Please tick the box confirming this is your own "
                                    "video or you have permission/license to edit it.")
            return
        self.render(transform=True)

    def settings(self, transform):
        return {"clips": self.clips, "transform": transform,
                "interval": self._interval(), "style": self.style.currentText(),
                "intensity": self._intensity(), "aspect": self.aspect.currentText(),
                "resolution": self.resolution.currentText(), "fps": int(self.fps.currentText()),
                "format": self.fmt.currentText(), "bitrate_kbps": self.bitrate.value(),
                "volume": self.volume.value() / 100, "music": self.music,
                "music_volume": self.music_vol.value() / 100,
                "normalize": self.normalize.isChecked(), "noise_reduce": self.noise.isChecked(),
                "fade_in": self.fade_in.value(), "fade_out": self.fade_out.value(),
                "text": self.text_input.text(), "text_position": self.text_pos.currentText(),
                "subtitle_file": self.subtitle}

    def render(self, transform):
        if not self.src:
            QMessageBox.information(self, "MEEM Cut", "Import a video first."); return
        dst = self.out_path.text().strip()
        if not dst:
            QMessageBox.warning(self, "MEEM Cut", "Choose an output file in Export."); return
        if os.path.abspath(dst) == os.path.abspath(self.src):
            QMessageBox.warning(self, "MEEM Cut",
                                "Output must be a different file — original is never changed.")
            return
        settings = self.settings(transform)
        self.progress.setValue(0); self.cancel_btn.setEnabled(True)
        self.export_status.setText("Rendering… original file stays untouched.")
        def done(path):
            self.cancel_btn.setEnabled(False)
            self.export_status.setText(f"Done: {path}")
            log("transform" if transform else "export", path)
            QMessageBox.information(self, "MEEM Cut", f"Video ready:\n{path}")
        self._run_worker(lambda p, c: engine.render(self.src, dst, settings, p, c), done)

    def cancel_render(self):
        if self.worker:
            self.worker.cancelled = True

    def _run_worker(self, fn, on_done):
        self.worker = Worker(fn)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.done.connect(on_done)
        self.worker.failed.connect(
            lambda e: (self.cancel_btn.setEnabled(False),
                       self.export_status.setText(e),
                       QMessageBox.warning(self, "MEEM Cut", e)))
        self.worker.start()

    def browse_out(self):
        path, _ = QFileDialog.getSaveFileName(self, "Output file", self.out_path.text(),
                                              "Video (*.mp4 *.mov *.mkv *.webm)")
        if path:
            self.out_path.setText(path)

    # ---------------------------------------------------------- projects
    def project_data(self):
        return {"app": "MEEM Cut — Professional Video Editor", "version": engine.VERSION,
                "src": self.src, "clips": self.clips, "music": self.music,
                "subtitle": self.subtitle, "text": self.text_input.text(),
                "interval": self._interval(), "style": self.style.currentText(),
                "aspect": self.aspect.currentText(), "resolution": self.resolution.currentText()}

    def new_project(self):
        self.src = None; self.info = None; self.clips = []; self.music = None
        self.subtitle = None; self.project_path = None
        self.refresh_clips(); self.info_label.setText("")
        self.video_label.setText("New project — import a video to begin.")
        self.video_label.show()
        if HAS_PLAYER:
            self.player.stop(); self.video_widget.hide()

    def save_project(self):
        path = self.project_path
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, "Save project", "",
                                                  "MEEM Cut Project (*.meemcut.json)")
            if not path:
                return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.project_data(), f, ensure_ascii=False, indent=2)
        self.project_path = path; log("save-project", path)
        self.statusBar().showMessage(f"Project saved: {path}")

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "",
                                              "MEEM Cut Project (*.meemcut.json *.json)")
        if not path:
            return
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.project_path = path
        if data.get("src") and os.path.isfile(data["src"]):
            self.load_video(data["src"])
        self.clips = data.get("clips") or self.clips
        self.music = data.get("music"); self.subtitle = data.get("subtitle")
        self.text_input.setText(data.get("text", ""))
        if data.get("style"):
            self.style.setCurrentText(data["style"])
        self.refresh_clips(); log("open-project", path)


def make_splash():
    pix = QPixmap(680, 420); pix.fill(QColor(NAVY))
    p = QPainter(pix)
    p.setPen(QColor(GOLD))
    f = QFont("Segoe UI", 42); f.setBold(True); p.setFont(f)
    p.drawText(pix.rect().adjusted(0, -120, 0, 0), Qt.AlignCenter, "MEEM Cut")
    p.setPen(QColor(LGOLD))
    f = QFont("Segoe UI", 16); f.setBold(True); p.setFont(f)
    p.drawText(pix.rect().adjusted(0, -40, 0, 0), Qt.AlignCenter,
               "Professional Video Editor")
    p.setPen(QColor("#FBFAF6")); p.setFont(QFont("Segoe UI", 13))
    p.drawText(pix.rect().adjusted(0, 25, 0, 0), Qt.AlignCenter,
               "Video Editor Software by MEEM ONLINE ACADEMY")
    f = QFont("Segoe UI", 12); f.setItalic(True); p.setFont(f)
    p.drawText(pix.rect().adjusted(0, 85, 0, 0), Qt.AlignCenter,
               "Learn • Create • Innovate")
    p.setPen(QColor(GOLD)); p.drawRect(10, 10, 659, 399)
    p.end()
    return QSplashScreen(pix)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MEEM Cut")
    app.setOrganizationName("MEEM ONLINE ACADEMY")
    app.setStyleSheet(STYLE)
    icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
    if os.path.isfile(icon):
        app.setWindowIcon(QIcon(icon))
    splash = make_splash(); splash.show(); app.processEvents()
    window = MainWindow(); window.show()
    splash.finish(window)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
