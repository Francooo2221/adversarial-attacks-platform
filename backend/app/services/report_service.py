import io
import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.constants import AVAILABLE_ATTACKS, AVAILABLE_MODELS
from app.exceptions.reports import AttackNotCompletedError, ReportNotFoundError, TaskResultNotFoundError
from app.exceptions.tasks import TaskNotFoundError
from app.repositories.custom_model_repository import CustomModelRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.task_result_store import TaskResultStore


_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_DEJAVU_REGULAR_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_DEJAVU_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
try:
    if os.path.exists(_DEJAVU_REGULAR_PATH) and os.path.exists(_DEJAVU_BOLD_PATH):
        pdfmetrics.registerFont(TTFont("DejaVuSans", _DEJAVU_REGULAR_PATH))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", _DEJAVU_BOLD_PATH))
        _FONT_REGULAR = "DejaVuSans"
        _FONT_BOLD = "DejaVuSans-Bold"
except Exception as e:
    print(f"Nie udało się zarejestrować czcionki DejaVuSans, polskie znaki mogą być wyświetlane niepoprawnie: {e}")


def _fmt(value, suffix=""):
    return "brak danych" if value is None else f"{value}{suffix}"


_TRAINING_MODE_LABELS = {"finetune": "fine-tuning", "full": "pełne uczenie"}


def _fmt_frozen_layers(frozen: int | None, total: int | None) -> str:
    if not frozen:
        return "brak (trenowane wszystkie warstwy)"
    return f"{frozen} z {total}" if total else str(frozen)


def _fmt_datetime(value: str | None) -> str:
    if not value:
        return "brak danych"
    try:
        return datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M:%S")
    except ValueError:
        return value


class ReportService:
    def __init__(
        self,
        task_repository: TaskRepository,
        task_result_store: TaskResultStore,
        custom_model_repository: CustomModelRepository,
    ):
        self._tasks = task_repository
        self._results = task_result_store
        self._custom_models = custom_model_repository

    async def generate_and_store(self, task_id: str) -> dict:
        result = self._results.read(task_id)
        if result is None:
            raise TaskResultNotFoundError()

        if result.get('status') != 'COMPLETED':
            raise AttackNotCompletedError()

        task = await self._tasks.find_by_id(task_id)
        if task is None:
            raise TaskNotFoundError()

        model_display_name = await self._resolve_model_display_name(task.get('model'), task.get('modelName'))

        report = {
            "analysisName": task.get("name"),
            "model": model_display_name,
            "attackName": result.get("attack_type"),
            "attackParams": self._label_attack_params(task.get("attack"), task.get("attackParams")),
            "samplesTested": result.get("samples_tested"),
            "successfulAttacks": result.get("successful_attacks"),
            "attackSuccessRate": result.get("attack_success_rate"),
            "accuracy": result.get("accuracy"),
            "cleanAccuracy": result.get("clean_accuracy"),
            "robustAccuracy": result.get("robust_accuracy"),
            "lpips": result.get("lpips"),
            "ssim": result.get("ssim"),
            "exampleOriginalPath": result.get("example_original_path"),
            "exampleAttackedPath": result.get("example_attacked_path"),
            "startTime": task.get("startTime"),
            "endTime": result.get("endTime"),
            "trainingMode": result.get("training_mode"),
            "epochs": result.get("epochs"),
            "learningRate": result.get("learning_rate"),
            "finalLoss": result.get("final_loss"),
            "trainingDurationSeconds": result.get("training_duration_seconds"),
            "frozenLayers": result.get("frozen_layers"),
            "totalLayers": result.get("total_layers"),
            "generatedAt": datetime.now(timezone.utc).isoformat()
        }

        matched = await self._tasks.set_report(task_id, report)
        if not matched:
            raise TaskNotFoundError()

        return report

    @staticmethod
    def _label_attack_params(attack: str | None, params: dict | None) -> list[dict]:
        specs = {spec["key"]: spec for spec in AVAILABLE_ATTACKS.get(attack, {}).get("params", [])}
        return [
            {"key": key, "label": specs.get(key, {}).get("label", key), "value": value}
            for key, value in (params or {}).items()
        ]

    async def _resolve_model_display_name(self, model_id: str | None, stored_name: str | None = None) -> str:
        if not model_id:
            return "brak danych"
        if model_id.startswith("custom:"):
            custom_model_id = model_id[len("custom:"):]
            custom_model = await self._custom_models.find_by_id(custom_model_id)
            if custom_model:
                return custom_model.get("name", model_id)
            return stored_name or model_id
        return AVAILABLE_MODELS.get(model_id, {}).get("name", model_id)

    async def get_report_pdf(self, task_id: str) -> bytes:
        report = await self._tasks.find_report(task_id)
        if report is None:
            raise ReportNotFoundError()
        return self._build_pdf(task_id, report)

    def _build_pdf(self, task_id: str, report: dict) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=15 * mm, bottomMargin=15 * mm)
        base_styles = getSampleStyleSheet()
        title_style = ParagraphStyle("Title", parent=base_styles["Title"], fontName=_FONT_BOLD)
        normal_style = ParagraphStyle("Normal", parent=base_styles["Normal"], fontName=_FONT_REGULAR)
        heading_style = ParagraphStyle("Heading2", parent=base_styles["Heading2"], fontName=_FONT_BOLD)
        label_style = ParagraphStyle("Label", parent=normal_style, fontName=_FONT_BOLD, fontSize=9, leading=11)
        note_style = ParagraphStyle("Note", parent=normal_style, fontSize=7.5, leading=9, textColor=colors.grey)

        elements = [
            Paragraph("Raport", title_style),
            Paragraph(f"Nazwa analizy: {_fmt(report.get('analysisName'))}", normal_style),
            Paragraph(f"ID zadania: {task_id}", normal_style),
            Spacer(1, 6 * mm)
        ]

        rows = [
            ["Model", _fmt(report.get("model"))],
            ["Atak", _fmt(report.get("attackName"))],
            ["Liczba przetestowanych zdjęć", _fmt(report.get("samplesTested"))],
            ["Udane ataki", _fmt(report.get("successfulAttacks"))],
            [
                [
                    Paragraph("Skuteczność ataku", label_style),
                    Paragraph("odsetek poprawnie rozpoznanych zdjęć, które atak oszukał", note_style),
                ],
                _fmt(report.get("attackSuccessRate"), "%"),
            ],
            ["Dokładność przed atakiem", _fmt(report.get("cleanAccuracy"), "%")],
            ["Dokładność po ataku", _fmt(report.get("robustAccuracy"), "%")],
            ["SSIM (podobieństwo strukturalne obrazów)", _fmt(report.get("ssim"))],
            ["LPIPS (percepcyjna różnica obrazów)", _fmt(report.get("lpips"))],
            ["Czas rozpoczęcia", _fmt_datetime(report.get("startTime"))],
            ["Czas zakończenia", _fmt_datetime(report.get("endTime"))],
        ]
        table = Table(rows, colWidths=[95 * mm, 65 * mm])
        table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("FONTNAME", (0, 0), (-1, -1), _FONT_REGULAR),
            ("FONTNAME", (0, 0), (0, -1), _FONT_BOLD),
        ]))
        elements.append(table)

        attack_params = report.get("attackParams") or []
        if attack_params:
            elements.append(Spacer(1, 6 * mm))
            elements.append(Paragraph("Parametry ataku", heading_style))
            elements.append(Spacer(1, 3 * mm))
            params_table = Table(
                [[param["label"], _fmt(param["value"])] for param in attack_params],
                colWidths=[95 * mm, 65 * mm],
            )
            params_table.setStyle(TableStyle([
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("FONTNAME", (0, 0), (-1, -1), _FONT_REGULAR),
                ("FONTNAME", (0, 0), (0, -1), _FONT_BOLD),
            ]))
            elements.append(params_table)

        if report.get("epochs") is not None:
            elements.append(Spacer(1, 6 * mm))
            elements.append(Paragraph("Parametry treningu", heading_style))
            elements.append(Spacer(1, 3 * mm))
            training_rows = [
                ["Tryb treningu", _fmt(_TRAINING_MODE_LABELS.get(report.get("trainingMode")))],
                ["Liczba epok", _fmt(report.get("epochs"))],
                ["Learning rate", _fmt(report.get("learningRate"))],
                ["Finalna strata (loss)", _fmt(report.get("finalLoss"))],
                ["Czas treningu", _fmt(report.get("trainingDurationSeconds"), " s")],
                ["Zamrożone warstwy", _fmt_frozen_layers(report.get("frozenLayers"), report.get("totalLayers"))],
            ]
            training_table = Table(training_rows, colWidths=[95 * mm, 65 * mm])
            training_table.setStyle(TableStyle([
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                ("FONTNAME", (0, 0), (-1, -1), _FONT_REGULAR),
                ("FONTNAME", (0, 0), (0, -1), _FONT_BOLD),
            ]))
            elements.append(training_table)

        original_path = report.get("exampleOriginalPath")
        attacked_path = report.get("exampleAttackedPath")
        if original_path and attacked_path and os.path.exists(original_path) and os.path.exists(attacked_path):
            elements.append(Spacer(1, 6 * mm))
            elements.append(Paragraph("Przykład: obraz oryginalny vs zaatakowany", heading_style))
            elements.append(Spacer(1, 3 * mm))
            img_size = 60 * mm
            image_table = Table(
                [
                    [RLImage(original_path, width=img_size, height=img_size),
                     RLImage(attacked_path, width=img_size, height=img_size)],
                    ["Oryginalny", "Zaatakowany"]
                ],
                colWidths=[img_size + 10, img_size + 10]
            )
            image_table.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, -1), _FONT_REGULAR),
            ]))
            elements.append(image_table)

        doc.build(elements)
        return buffer.getvalue()
