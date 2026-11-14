from datetime import datetime
import io
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import arabic_reshaper
from bidi.algorithm import get_display

from app.models.schemas import AnalysisResultResponse

logger = logging.getLogger(__name__)

# Register Arabic font if available, otherwise default to Helvetica
FONT_NAME = "Helvetica"
FONT_NAME_BOLD = "Helvetica-Bold"

try:
    font_candidates = [
        Path(__file__).parent / "fonts" / "NotoNaskhArabic-Regular.ttf",
        Path(__file__).parent / "fonts" / "NotoNaskhArabic.ttf",
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ]
    bold_candidates = [
        Path(__file__).parent / "fonts" / "NotoNaskhArabic-Bold.ttf",
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
    ]

    for candidate in font_candidates:
        if candidate.exists():
            pdfmetrics.registerFont(TTFont("ArabicFont", str(candidate)))
            FONT_NAME = "ArabicFont"
            break

    for candidate in bold_candidates:
        if candidate.exists():
            pdfmetrics.registerFont(TTFont("ArabicFont-Bold", str(candidate)))
            FONT_NAME_BOLD = "ArabicFont-Bold"
            break

except Exception as font_err:
    logger.warning(f"Could not load custom Arabic TTF font ({font_err}); falling back to standard Helvetica.")


def reshape_text(text: Any, is_arabic: bool = True) -> str:
    """Format Arabic text with cursive reshaping and BiDi visual ordering."""
    if text is None:
        return ""
    str_val = str(text)
    if not is_arabic or not str_val.strip():
        return str_val
    try:
        # Check if text contains Arabic characters
        if any("\u0600" <= c <= "\u06FF" or "\u0750" <= c <= "\u077F" for c in str_val):
            reshaped = arabic_reshaper.reshape(str_val)
            return get_display(reshaped)
    except Exception as e:
        logger.debug(f"BiDi reshape error for string '{str_val}': {e}")
    return str_val


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and stamp total page numbers and header/footer rules."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#718096"))

        # Header rule
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(36, A4[1] - 32, A4[0] - 36, A4[1] - 32)
        self.drawString(36, A4[1] - 28, "NISAR Earth Intelligence Platform | Scientific Mission Report")

        # Footer
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        footer_left = f"Generated: {now_str}"
        footer_right = f"Page {self._pageNumber} of {page_count}"
        self.drawString(36, 20, footer_left)
        self.drawRightString(A4[0] - 36, 20, footer_right)
        self.line(36, 30, A4[0] - 36, 30)

        self.restoreState()


class ReportGenerator:
    """Multi-page executive and scientific PDF report generator for NISAR analyses."""

    def __init__(self) -> None:
        self.styles = getSampleStyleSheet()
        self._init_styles()

    def _init_styles(self) -> None:
        self.title_style = ParagraphStyle(
            "DocTitle",
            parent=self.styles["Heading1"],
            fontName=FONT_NAME_BOLD,
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#1A365D"),
            alignment=1,  # Center
            spaceAfter=15,
        )
        self.subtitle_style = ParagraphStyle(
            "DocSubtitle",
            parent=self.styles["Heading2"],
            fontName=FONT_NAME,
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#2B6CB0"),
            alignment=1,
            spaceAfter=20,
        )
        self.h1_style = ParagraphStyle(
            "SectionH1",
            parent=self.styles["Heading2"],
            fontName=FONT_NAME_BOLD,
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#2D3748"),
            spaceBefore=10,
            spaceAfter=12,
        )
        self.h2_style = ParagraphStyle(
            "SectionH2",
            parent=self.styles["Heading3"],
            fontName=FONT_NAME_BOLD,
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#4A5568"),
            spaceBefore=8,
            spaceAfter=6,
        )
        self.body_style = ParagraphStyle(
            "DocBody",
            parent=self.styles["BodyText"],
            fontName=FONT_NAME,
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#2D3748"),
            spaceAfter=8,
        )
        self.caption_style = ParagraphStyle(
            "DocCaption",
            parent=self.styles["Italic"],
            fontName=FONT_NAME,
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#718096"),
            alignment=1,
            spaceAfter=10,
        )

    def _render_time_series_chart(self, time_series: list[Any]) -> bytes | None:
        """Render a matplotlib time series chart to PNG bytes."""
        if not time_series:
            return None

        dates = []
        values = []
        unit = time_series[0].unit if hasattr(time_series[0], "unit") else ""

        for pt in time_series:
            d = getattr(pt, "date", None)
            v = getattr(pt, "value", 0.0)
            if d:
                dates.append(d if isinstance(d, datetime) else datetime.combine(d, datetime.min.time()))
                values.append(float(v))

        if not dates:
            return None

        fig, ax = plt.subplots(figsize=(6.5, 2.8), dpi=150)
        fig.patch.set_facecolor("#FAFAFA")
        ax.set_facecolor("#FFFFFF")

        ax.plot(dates, values, color="#3182CE", marker="o", linewidth=2.2, markersize=5, label="Measured Value")
        ax.fill_between(dates, values, color="#EBF8FF", alpha=0.5)

        ax.set_ylabel(f"Magnitude ({unit})", fontsize=9, color="#4A5568")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
        fig.autofmt_xdate(rotation=25)

        ax.grid(True, linestyle="--", alpha=0.4, color="#CBD5E0")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#A0AEC0")
        ax.spines["bottom"].set_color("#A0AEC0")

        plt.title("Multi-Temporal Trendline", fontsize=11, fontweight="bold", color="#2D3748", pad=8)
        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        return buf.getvalue()

    def generate(
        self,
        job_data: dict[str, Any],
        result: AnalysisResultResponse,
        overlay_image: bytes | None,
        lang: str = "ar",
    ) -> bytes:
        """Generate a complete 5-page PDF report buffer."""
        is_ar = lang == "ar"
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=45,
            bottomMargin=45,
        )

        story: list[Any] = []

        service_id = job_data.get("service", "Analysis Service")
        start_date = job_data.get("start", "")
        end_date = job_data.get("end", "")
        job_id = job_data.get("job_id", "N/A")

        # -------------------------------------------------------------
        # PAGE 1: Executive Overview & Area of Interest
        # -------------------------------------------------------------
        title_text = (
            "تقرير استخبارات الأرض الرادارية – مشروع نيسار (NISAR)"
            if is_ar
            else "NISAR Earth Intelligence Analysis Report"
        )
        subtitle_text = (
            f"نوع الخدمة: {service_id.replace('_', ' ').title()}"
            if is_ar
            else f"Service Type: {service_id.replace('_', ' ').title()}"
        )
        story.append(Spacer(1, 15))
        story.append(Paragraph(reshape_text(title_text, is_ar), self.title_style))
        story.append(Paragraph(reshape_text(subtitle_text, is_ar), self.subtitle_style))
        story.append(Spacer(1, 15))

        # Metadata summary card table
        meta_data = [
            [
                Paragraph(reshape_text("<b>Job Identifier:</b>", is_ar), self.body_style),
                Paragraph(job_id, self.body_style),
            ],
            [
                Paragraph(reshape_text("<b>Analysis Period:</b>", is_ar), self.body_style),
                Paragraph(f"{start_date} to {end_date}", self.body_style),
            ],
            [
                Paragraph(reshape_text("<b>Report Language:</b>", is_ar), self.body_style),
                Paragraph("Arabic (العربية)" if is_ar else "English", self.body_style),
            ],
            [
                Paragraph(reshape_text("<b>Generated At:</b>", is_ar), self.body_style),
                Paragraph(datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"), self.body_style),
            ],
        ]
        meta_table = Table(meta_data, colWidths=[140, 360])
        meta_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7FAFC")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#E2E8F0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#EDF2F7")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(meta_table)
        story.append(Spacer(1, 25))

        # AOI Details block
        aoi_title = "نطاق ومنطقة الدراسة (AOI)" if is_ar else "Area of Interest (AOI) Specifications"
        story.append(Paragraph(reshape_text(aoi_title, is_ar), self.h1_style))

        aoi_desc = (
            "تم حصر منطقة الدراسة وفق الحدود الهندسية المحددة في طلب التحليل، وتم استخراج البيانات من "
            "مستودعات أرشيف ألاسكا للأقمار الصناعية (ASF DAAC) الخاصة بمهمة نيسار التابعة لناسا ومنظمة أبحاث الفضاء الهندية."
            if is_ar
            else "The analysis was scoped to the bounding geometry provided in the job specification. "
            "Data was retrieved from the ASF DAAC archive for the NASA-ISRO Synthetic Aperture Radar (NISAR) mission."
        )
        story.append(Paragraph(reshape_text(aoi_desc, is_ar), self.body_style))

        # Bounding box coordinates table if present
        bounds = job_data.get("bounds") or [0, 0, 0, 0]
        if bounds and len(bounds) == 4:
            bounds_data = [
                [
                    Paragraph(reshape_text("West (Min Lon)", is_ar), self.caption_style),
                    Paragraph(reshape_text("South (Min Lat)", is_ar), self.caption_style),
                    Paragraph(reshape_text("East (Max Lon)", is_ar), self.caption_style),
                    Paragraph(reshape_text("North (Max Lat)", is_ar), self.caption_style),
                ],
                [
                    Paragraph(f"{bounds[0]:.4f}°", self.body_style),
                    Paragraph(f"{bounds[1]:.4f}°", self.body_style),
                    Paragraph(f"{bounds[2]:.4f}°", self.body_style),
                    Paragraph(f"{bounds[3]:.4f}°", self.body_style),
                ],
            ]
            bounds_table = Table(bounds_data, colWidths=[125, 125, 125, 125])
            bounds_table.setStyle(
                TableStyle([
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDF2F7")),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E0")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ])
            )
            story.append(bounds_table)

        story.append(PageBreak())

        # -------------------------------------------------------------
        # PAGE 2: Spatial Impact Map & Classification Legend
        # -------------------------------------------------------------
        map_title = "خريطة تصنيف الأثر الجغرافي" if is_ar else "Geospatial Impact Classification Map"
        story.append(Paragraph(reshape_text(map_title, is_ar), self.h1_style))

        if overlay_image:
            img_buf = io.BytesIO(overlay_image)
            story.append(Image(img_buf, width=460, height=330))
            story.append(
                Paragraph(
                    reshape_text(
                        "خريطة الأثر الناتجة عن المعالجة الرادارية (طبقة شفافة مرجعية جغرافياً)"
                        if is_ar
                        else "Processed SAR thematic classification overlay (georeferenced representation)",
                        is_ar,
                    ),
                    self.caption_style,
                )
            )
        else:
            no_map_text = "لا توجد صورة خريطة متاحة لهذا التحليل." if is_ar else "No overlay image available for this analysis."
            story.append(Paragraph(reshape_text(no_map_text, is_ar), self.body_style))

        story.append(Spacer(1, 15))

        # Classification Legend Table
        legend_title = "دليل تصنيف الألوان" if is_ar else "Classification Legend"
        story.append(Paragraph(reshape_text(legend_title, is_ar), self.h2_style))

        legend_rows = [
            [
                Paragraph(reshape_text("Color", is_ar), self.caption_style),
                Paragraph(reshape_text("Class Label", is_ar), self.caption_style),
                Paragraph(reshape_text("Value Range / Description", is_ar), self.caption_style),
            ]
        ]

        if result.legend and result.legend.items:
            for item in result.legend.items:
                lbl = item.label_ar if is_ar else item.label_en
                rng = item.value_range or "-"
                color_hex = item.color or "#CCCCCC"
                color_block = Paragraph(f"<font color='{color_hex}'>■■■■</font> {color_hex}", self.body_style)
                legend_rows.append([
                    color_block,
                    Paragraph(reshape_text(lbl, is_ar), self.body_style),
                    Paragraph(reshape_text(rng, is_ar), self.body_style),
                ])

        leg_table = Table(legend_rows, colWidths=[90, 210, 200])
        leg_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDF2F7")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(leg_table)

        story.append(PageBreak())

        # -------------------------------------------------------------
        # PAGE 3: Key Performance Indicators & Time Series
        # -------------------------------------------------------------
        kpi_sec_title = "مؤشرات الأداء الرئيسية والمسار الزمني" if is_ar else "Key Performance Indicators & Temporal Evolution"
        story.append(Paragraph(reshape_text(kpi_sec_title, is_ar), self.h1_style))

        # KPI Table
        kpi_rows = [
            [
                Paragraph(reshape_text("Metric Name", is_ar), self.caption_style),
                Paragraph(reshape_text("Value", is_ar), self.caption_style),
                Paragraph(reshape_text("Unit", is_ar), self.caption_style),
                Paragraph(reshape_text("Description", is_ar), self.caption_style),
            ]
        ]
        for kpi in result.kpis:
            lbl = kpi.label_ar if is_ar else kpi.label_en
            desc = kpi.description_ar if is_ar else kpi.description_en
            kpi_rows.append([
                Paragraph(reshape_text(lbl, is_ar), self.body_style),
                Paragraph(f"<b>{kpi.value}</b>", self.body_style),
                Paragraph(str(kpi.unit), self.body_style),
                Paragraph(reshape_text(desc, is_ar), self.body_style),
            ])

        kpi_table = Table(kpi_rows, colWidths=[120, 80, 50, 250])
        kpi_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#2B6CB0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FFFFFF"), colors.HexColor("#F7FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )
        story.append(kpi_table)
        story.append(Spacer(1, 15))

        # Time series chart
        ts_chart_bytes = self._render_time_series_chart(result.time_series)
        if ts_chart_bytes:
            story.append(Image(io.BytesIO(ts_chart_bytes), width=480, height=210))
            story.append(
                Paragraph(
                    reshape_text(
                        "تطور القيم المقاسة عبر تواريخ الرصد المتاحة"
                        if is_ar
                        else "Observed parameter magnitude across sequential observation dates",
                        is_ar,
                    ),
                    self.caption_style,
                )
            )

        story.append(PageBreak())

        # -------------------------------------------------------------
        # PAGE 4: Scientific Interpretation & Governance
        # -------------------------------------------------------------
        interp_title = "التفسير التحليلي والتوصيات" if is_ar else "Automated Interpretation & Recommended Actions"
        story.append(Paragraph(reshape_text(interp_title, is_ar), self.h1_style))

        ai = result.ai_interpretation
        source_label = (
            f"طبيعة التوليد: {'ذكاء اصطناعي موثق' if ai.is_ai_generated else 'قالب علمي محدد مسبقاً'} ({ai.model_used or 'standard'})"
            if is_ar
            else f"Generation Mode: {'AI-Generated' if ai.is_ai_generated else 'Deterministic Template'} ({ai.model_used or 'standard'})"
        )
        story.append(Paragraph(reshape_text(source_label, is_ar), self.caption_style))
        story.append(Spacer(1, 10))

        # Block 1: What Happened
        b1_title = "1. القياسات المرصودة (What Happened)" if is_ar else "1. Measured Observations"
        story.append(Paragraph(reshape_text(b1_title, is_ar), self.h2_style))
        story.append(Paragraph(reshape_text(ai.what_happened, is_ar), self.body_style))
        story.append(Spacer(1, 10))

        # Block 2: Possible Explanations
        b2_title = "2. التفسيرات المحتملة (Possible Explanations)" if is_ar else "2. Plausible Physical Explanations"
        story.append(Paragraph(reshape_text(b2_title, is_ar), self.h2_style))
        disclaimer = (
            "<i>تنويه حوكمة: جميع الأسباب المذكورة أدناه هي 'تفسيرات محتملة' وليست حقائق مؤكدة.</i>"
            if is_ar
            else "<i>Governance Notice: Causes listed below represent plausible hypotheses, not confirmed facts.</i>"
        )
        story.append(Paragraph(reshape_text(disclaimer, is_ar), self.caption_style))
        story.append(Paragraph(reshape_text(ai.possible_explanation, is_ar), self.body_style))
        story.append(Spacer(1, 10))

        # Block 3: Recommended Actions
        b3_title = "3. الإجراءات والخطوات المقترحة (Recommended Actions)" if is_ar else "3. Recommended Actions"
        story.append(Paragraph(reshape_text(b3_title, is_ar), self.h2_style))
        for act in ai.recommended_actions:
            bullet = f"• {act}"
            story.append(Paragraph(reshape_text(bullet, is_ar), self.body_style))

        story.append(PageBreak())

        # -------------------------------------------------------------
        # PAGE 5: Data Quality, Methodology & Granules
        # -------------------------------------------------------------
        q_title = "جودة البيانات، المنهجية العلمية والقيود" if is_ar else "Data Quality, Methodology & Constraints"
        story.append(Paragraph(reshape_text(q_title, is_ar), self.h1_style))

        # Quality table
        q_rows = [
            [
                Paragraph(reshape_text("Quality Indicator", is_ar), self.caption_style),
                Paragraph(reshape_text("Reported Value", is_ar), self.caption_style),
            ],
            [
                Paragraph(reshape_text("Valid Pixel Percentage", is_ar), self.body_style),
                Paragraph(f"{result.quality.valid_pixel_pct}%", self.body_style),
            ],
            [
                Paragraph(reshape_text("Number of Granule Observations", is_ar), self.body_style),
                Paragraph(str(result.quality.num_observations), self.body_style),
            ],
            [
                Paragraph(reshape_text("Mean InSAR Coherence", is_ar), self.body_style),
                Paragraph(str(result.quality.coherence_mean if result.quality.coherence_mean is not None else "N/A"), self.body_style),
            ],
        ]
        q_table = Table(q_rows, colWidths=[200, 300])
        q_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDF2F7")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(q_table)
        story.append(Spacer(1, 15))

        # Methodology section
        m_title = "المنهجية العلمية المتبعة" if is_ar else "Scientific Methodology"
        story.append(Paragraph(reshape_text(m_title, is_ar), self.h2_style))
        meth_text = result.methodology_ar if is_ar else result.methodology_en
        story.append(Paragraph(reshape_text(meth_text, is_ar), self.body_style))
        story.append(Spacer(1, 10))

        # Granules list
        g_title = "معرفات حبيبات نيسار المستخدمة (Granule IDs)" if is_ar else "NISAR Source Product Granules"
        story.append(Paragraph(reshape_text(g_title, is_ar), self.h2_style))
        if result.granule_ids:
            for gid in result.granule_ids:
                story.append(Paragraph(f"<font size=8 face='Helvetica'>• {gid}</font>", self.body_style))
        else:
            story.append(Paragraph("None listed", self.body_style))
        story.append(Spacer(1, 10))

        # Limitations
        lim_title = "محددات البيانات والقيود الفنية" if is_ar else "Technical Constraints & Limitations"
        story.append(Paragraph(reshape_text(lim_title, is_ar), self.h2_style))
        for lim in result.quality.limitations:
            story.append(Paragraph(reshape_text(f"• {lim}", is_ar), self.body_style))

        # Build document
        doc.build(story, canvasmaker=NumberedCanvas)
        buf.seek(0)
        return buf.getvalue()
