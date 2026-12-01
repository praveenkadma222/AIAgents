import os
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QPushButton, QComboBox, QLineEdit, QMessageBox, QGroupBox, QFormLayout
)
from dotenv import load_dotenv, set_key
from services.groq_service import improve_text
from services.hotkey_service import HotkeyWorker

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE)

class ImproveWorker(QThread):
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, text, tone, model):
        super().__init__()
        self.text, self.tone, self.model = text, tone, model

    def run(self):
        try:
            self.finished_text.emit(improve_text(self.text, self.tone, self.model))
        except Exception as exc:
            self.failed.emit(str(exc))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Teams English AI Copilot")
        self.resize(650, 590)
        self.setMinimumSize(560, 480)
        self.worker = None
        self.hotkey_worker = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)

        heading = QLabel("English AI Copilot")
        heading.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("Improve your Teams messages with one keyboard shortcut.")
        subtitle.setStyleSheet("color: #64748b;")
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        settings = QGroupBox("Groq settings")
        form = QFormLayout(settings)
        self.api_key = QLineEdit(os.getenv("GROQ_API_KEY", ""))
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("Paste your Groq API key")
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(["openai/gpt-oss-20b", "openai/gpt-oss-120b"])
        current_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
        self.model.setCurrentText(current_model)
        self.save_btn = QPushButton("Save settings")
        self.save_btn.clicked.connect(self.save_settings)
        form.addRow("API key", self.api_key)
        form.addRow("Model", self.model)
        form.addRow("", self.save_btn)
        layout.addWidget(settings)

        self.tone = QComboBox()
        self.tone.addItems(["Professional", "Simple", "Friendly", "Grammar only"])
        layout.addWidget(QLabel("Writing style"))
        layout.addWidget(self.tone)

        layout.addWidget(QLabel("Try it here"))
        self.input = QTextEdit()
        self.input.setPlaceholderText("Type or paste an English sentence...")
        self.input.setPlainText("Hi team, yesterday I am working on API issue and today I will completed it.")
        self.input.setMinimumHeight(105)
        layout.addWidget(self.input)

        buttons = QHBoxLayout()
        self.improve_btn = QPushButton("✦ Improve sentence")
        self.improve_btn.clicked.connect(self.improve_manual)
        self.copy_btn = QPushButton("Copy result")
        self.copy_btn.clicked.connect(self.copy_result)
        buttons.addWidget(self.improve_btn)
        buttons.addWidget(self.copy_btn)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("Improved version"))
        self.output = QTextEdit()
        self.output.setPlaceholderText("Your corrected sentence will appear here...")
        self.output.setMinimumHeight(105)
        layout.addWidget(self.output)

        self.status = QLabel("Shortcut: Ctrl + Shift + G  |  Select text in Teams first.")
        self.status.setStyleSheet("padding: 8px; background: #eaf2ff; color: #174ea6; border-radius: 6px;")
        layout.addWidget(self.status)

        self.hotkey_worker = HotkeyWorker(self.get_tone, self.get_model)
        self.hotkey_worker.status_changed.connect(self.set_status)
        self.hotkey_worker.start()

        self.setStyleSheet("""
            QMainWindow { background: #f8fafc; }
            QGroupBox { font-weight: 600; border: 1px solid #d8dee9; border-radius: 8px; margin-top: 8px; padding: 10px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QTextEdit, QLineEdit, QComboBox { background: white; border: 1px solid #cbd5e1; border-radius: 6px; padding: 7px; }
            QPushButton { background: #2563eb; color: white; border: 0; border-radius: 6px; padding: 10px 14px; font-weight: 600; }
            QPushButton:hover { background: #1d4ed8; }
        """)

    def get_tone(self):
        return self.tone.currentText()

    def get_model(self):
        return self.model.currentText().strip()

    def save_settings(self):
        key = self.api_key.text().strip()
        if not key:
            QMessageBox.warning(self, "API key required", "Enter your Groq API key before saving.")
            return
        if not ENV_FILE.exists():
            ENV_FILE.write_text("", encoding="utf-8")
        set_key(str(ENV_FILE), "GROQ_API_KEY", key)
        set_key(str(ENV_FILE), "GROQ_MODEL", self.get_model())
        os.environ["GROQ_API_KEY"] = key
        os.environ["GROQ_MODEL"] = self.get_model()
        self.set_status("Settings saved. Your API key is stored in the local .env file.")

    def improve_manual(self):
        text = self.input.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "Nothing to improve", "Enter a sentence first.")
            return
        if not self.api_key.text().strip() and not os.getenv("GROQ_API_KEY"):
            QMessageBox.warning(self, "API key required", "Add your Groq API key in Groq settings.")
            return
        self.improve_btn.setEnabled(False)
        self.set_status("Sending text to Groq...")
        self.worker = ImproveWorker(text, self.get_tone(), self.get_model())
        self.worker.finished_text.connect(self.show_result)
        self.worker.failed.connect(self.show_error)
        self.worker.start()

    def show_result(self, text):
        self.output.setPlainText(text)
        self.improve_btn.setEnabled(True)
        self.set_status("Text improved successfully.")

    def show_error(self, error):
        self.improve_btn.setEnabled(True)
        self.set_status("Error: " + error)
        QMessageBox.critical(self, "Groq error", error)

    def copy_result(self):
        text = self.output.toPlainText().strip()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("Corrected text copied to clipboard.")

    def set_status(self, message):
        self.status.setText(message)

    def closeEvent(self, event):
        if self.hotkey_worker:
            self.hotkey_worker.stop()
            self.hotkey_worker.wait(1500)
        event.accept()
