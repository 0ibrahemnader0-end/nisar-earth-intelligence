import asyncio
from datetime import datetime, timezone
import io
import json
import logging
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from shapely.geometry import shape

from ..core.config import get_settings
from ..core.logging import mask_sensitive_data
from ..core.security import rate_limit_jobs
from ..data.access import nisar_data_access
from ..data.cache import data_cache
from ..data.search import geojson_to_wkt, nisar_search
from ..models.database import AsyncSessionLocal, Job, get_db
from ..models.schemas import (
    AIInterpretation,
    AnalysisResultResponse,
    ClassificationLegend,
    ClassificationLegendItem,
    JobCreate,
    JobStatus,
    KPI,
    QualityMetrics,
    TimeSeriesPoint,
)

logger = logging.getLogger("app.api.jobs")
router = APIRouter(tags=["Jobs"])


# ---------------------------------------------------------------------------
# Background Task Execution Pipeline
# ---------------------------------------------------------------------------

async def update_job_stage(
    job_id: str,
    status_str: str,
    progress: int,
    stage_en: str,
    stage_ar: str,
    error: str | None = None,
    result_json: str | None = None,
    overlay_path: str | None = None,
) -> None:
    """Helper to update job progress in a dedicated database session."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return

        if job.status == "cancelled":
            logger.info(f"Job {job_id} was cancelled, skipping update to {status_str}")
            return

        job.status = status_str
        job.progress = progress
        job.stage_message = json.dumps({"en": stage_en, "ar": stage_ar})
        job.updated_at = datetime.now(timezone.utc)

        if error:
            job.error = mask_sensitive_data(error)
        if result_json is not None:
            job.result_json = result_json
        if overlay_path is not None:
            job.overlay_path = str(overlay_path)

        await session.commit()


async def check_is_cancelled(job_id: str) -> bool:
    """Check if job status has been set to cancelled."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Job.status).where(Job.id == job_id))
        status_val = result.scalar_one_or_none()
        return status_val == "cancelled"


def generate_overlay_png(
    data: np.ndarray,
    cmap_name: str = "Blues_r",
    title: str = "NISAR Observation",
) -> bytes:
    """Render a clean 2D array as a transparent PNG overlay."""
    fig, ax = plt.subplots(figsize=(8, 6), dpi=150)
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    # Filter out NaNs for contrast calculation
    valid = data[np.isfinite(data)]
    vmin, vmax = (np.percentile(valid, 2), np.percentile(valid, 98)) if len(valid) > 0 else (0, 1)

    im = ax.imshow(data, cmap=cmap_name, vmin=vmin, vmax=vmax, aspect="auto")
    ax.axis("off")
    plt.subplots_adjust(top=1, bottom=0, right=1, left=0, hspace=0, wspace=0)
    plt.margins(0, 0)

    buf = io.BytesIO()
    plt.savefig(buf, format="png", transparent=True, bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    return buf.getvalue()


async def run_analysis_job(job_id: str) -> None:
    """
    Main background processing pipeline:
    1. searching -> 2. fetching -> 3. processing -> 4. analyzing -> 5. ai_interpretation -> 6. completed
    """
    logger.info(f"Starting analysis job {job_id}")

    try:
        # Fetch initial job details
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(Job).where(Job.id == job_id))
            job = res.scalar_one_or_none()
            if not job:
                logger.error(f"Job {job_id} not found in database")
                return
            service = job.service
            aoi_dict = json.loads(job.aoi_geojson)
            start_date = job.start_date
            end_date = job.end_date
            lang = job.lang

        from ..ai.client import GeminiClient
        from ..models.schemas import calculate_polygon_area_km2
        from ..services.registry import canonical_service_id, get_service

        canonical_service = canonical_service_id(service)
        service_runner = get_service(canonical_service)

        # -------------------------------------------------------------
        # Stage 1: Searching (10% - 25%)
        # -------------------------------------------------------------
        await update_job_stage(
            job_id,
            "searching",
            15,
            "Searching ASF DAAC catalog for NISAR granules...",
            "جاري البحث في فهرس ASF DAAC عن لقطات قمر نيسار...",
        )
        await asyncio.sleep(0.3)

        if await check_is_cancelled(job_id):
            return

        poly_wkt = geojson_to_wkt(aoi_dict)
        avail = nisar_search.check_availability(canonical_service, poly_wkt, start_date, end_date)
        granules = avail.granules

        if not granules:
            logger.warning(f"No NISAR granules found for job {job_id}")
            await update_job_stage(
                job_id,
                "failed",
                0,
                "No suitable data for the selected area and period. Please choose another period.",
                "لا تتوفر بيانات مناسبة للمنطقة والفترة المحددة. يرجى اختيار فترة زمنية أخرى.",
                error="NO_DATA_AVAILABLE: No suitable data for the selected area and period. Please choose another period.",
            )
            return

        if canonical_service == "urban_change" and len(avail.dates) < 2:
            logger.warning(f"Insufficient observations for urban change in job {job_id}")
            await update_job_stage(
                job_id,
                "failed",
                0,
                "Urban change detection requires at least two distinct observation dates.",
                "يتطلب كشف التغير العمراني تاريخي رصد مختلفين على الأقل.",
                error="INSUFFICIENT_OBSERVATIONS: At least two distinct observation dates required.",
            )
            return

        granule_ids = [g.id for g in granules]
        logger.info(f"Found {len(granules)} granules for job {job_id}")

        if await check_is_cancelled(job_id):
            return

        # -------------------------------------------------------------
        # Stage 2: Fetching & Processing (30% - 75%)
        # -------------------------------------------------------------
        await update_job_stage(
            job_id,
            "fetching",
            35,
            f"Streaming and subsetting {len(granules)} radar granule(s)...",
            f"جاري جلب واقتطاع بيانات {len(granules)} لقطة رادارية...",
        )

        aoi_poly = shape(aoi_dict)
        loop = asyncio.get_running_loop()

        def sync_progress_cb(stage_msg: str, pct: int):
            st = "fetching" if pct < 45 else ("processing" if pct < 75 else "analyzing")
            asyncio.run_coroutine_threadsafe(
                update_job_stage(job_id, st, pct, stage_msg, stage_msg),
                loop,
            )

        # Run real scientific algorithm in thread pool
        raw_result = await asyncio.to_thread(
            service_runner.run,
            aoi_poly,
            start_date,
            end_date,
            granules,
            sync_progress_cb,
        )

        if await check_is_cancelled(job_id):
            return

        # -------------------------------------------------------------
        # Stage 4: Overlay & Spatial Cache (80%)
        # -------------------------------------------------------------
        await update_job_stage(
            job_id,
            "analyzing",
            80,
            "Synthesizing key indicators and rendering geospatial layer...",
            "جاري حساب المؤشرات الرئيسية وإنتاج الطبقة الجغرافية...",
        )

        overlay_bytes = raw_result.overlay_image
        overlay_bounds = raw_result.overlay_bounds
        overlay_path = data_cache.put_overlay(job_id, overlay_bytes, overlay_bounds)

        # -------------------------------------------------------------
        # Stage 5: AI Interpretation (88% - 95%)
        # -------------------------------------------------------------
        await update_job_stage(
            job_id,
            "ai_interpretation",
            90,
            "Generating bilingual AI intelligence interpretation...",
            "جاري استنتاج التفسيرات الذكية وتوصيات العمل...",
        )

        area_km2 = calculate_polygon_area_km2(aoi_poly)
        gemini = GeminiClient()

        ai_interp = await gemini.interpret(
            service_id=canonical_service,
            kpis=raw_result.kpis,
            time_series=raw_result.time_series,
            quality=raw_result.quality,
            spatial_summary=raw_result.spatial_summary,
            aoi_summary={
                "area_km2": round(area_km2, 2),
                "centroid": [float(aoi_poly.centroid.x), float(aoi_poly.centroid.y)],
            },
            period={
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": max(1, (end_date - start_date).days),
            },
            lang=lang,
        )

        final_response = AnalysisResultResponse(
            kpis=raw_result.kpis,
            time_series=raw_result.time_series,
            quality=raw_result.quality,
            ai_interpretation=ai_interp,
            legend=raw_result.legend,
            methodology_en=raw_result.methodology_en,
            methodology_ar=raw_result.methodology_ar,
            granule_ids=raw_result.granule_ids,
            overlay_url=f"/api/jobs/{job_id}/overlay",
        )

        # -------------------------------------------------------------
        # Stage 6: Completed (100%)
        # -------------------------------------------------------------
        await update_job_stage(
            job_id,
            "completed",
            100,
            "Analysis completed successfully.",
            "اكتمل التحليل بنجاح.",
            result_json=final_response.model_dump_json(),
            overlay_path=str(overlay_path),
        )
        logger.info(f"Job {job_id} successfully completed.")

    except Exception as exc:
        sanitized_msg = mask_sensitive_data(str(exc))
        logger.error(f"Job {job_id} failed with error: {sanitized_msg}", exc_info=True)
        # Check if Earthdata auth issue
        if "Earthdata" in sanitized_msg or "401" in sanitized_msg or "403" in sanitized_msg:
            user_msg_en = "Data service temporarily unavailable."
            user_msg_ar = "خدمة البيانات غير متاحة مؤقتاً."
        else:
            user_msg_en = "Analysis did not complete. Please retry."
            user_msg_ar = "لم يكتمل التحليل. يرجى المحاولة مرة أخرى."

        await update_job_stage(
            job_id,
            "failed",
            0,
            user_msg_en,
            user_msg_ar,
            error=sanitized_msg,
        )


# ---------------------------------------------------------------------------
# PDF Generation Helper
# ---------------------------------------------------------------------------

def generate_pdf_report(job: Job, result_data: AnalysisResultResponse) -> bytes:
    """Generate a clean executive PDF report using ReportLab."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        KeepTogether,
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    # Attempt Arabic shaping if requested and available
    is_ar = job.lang == "ar"
    
    def process_text(text: str) -> str:
        if not is_ar:
            return text
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            reshaped = arabic_reshaper.reshape(text)
            return get_display(reshaped)
        except Exception:
            return text

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0f172a"),
        alignment=2 if is_ar else 0,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#64748b"),
        alignment=2 if is_ar else 0,
    )
    section_style = ParagraphStyle(
        "ReportSection",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=6,
        alignment=2 if is_ar else 0,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
        alignment=2 if is_ar else 0,
    )

    story = []

    # Title & Subtitle
    title_text = "تقرير استخبارات الأرض - قمر نيسار (NISAR)" if is_ar else "NISAR Earth Intelligence Analysis Report"
    sub_text = f"Job ID: {job.id} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    story.append(Paragraph(process_text(title_text), title_style))
    story.append(Paragraph(process_text(sub_text), subtitle_style))
    story.append(Spacer(1, 15))

    # Job Metadata Table
    meta_data = [
        [process_text("Service / الخدمة"), process_text(job.service)],
        [process_text("Date Range / الفترة"), f"{job.start_date} -> {job.end_date}"],
        [process_text("Status / الحالة"), process_text(job.status.upper())],
        [process_text("Satellite / القمر"), "NASA-ISRO SAR (NISAR L-band)"],
    ]
    meta_table = Table(meta_data, colWidths=[150, 390])
    meta_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1e293b")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(meta_table)
    story.append(Spacer(1, 15))

    # KPI Table
    kpi_section_title = "المؤشرات التحليلية الرئيسية" if is_ar else "Key Performance Indicators"
    story.append(Paragraph(process_text(kpi_section_title), section_style))

    kpi_rows = [[
        process_text("المؤشر" if is_ar else "Metric"),
        process_text("القيمة" if is_ar else "Value"),
        process_text("الوحدة" if is_ar else "Unit"),
        process_text("الوصف" if is_ar else "Description"),
    ]]
    for kpi in result_data.kpis:
        label = kpi.label_ar if is_ar else kpi.label_en
        desc = kpi.description_ar if is_ar else kpi.description_en
        kpi_rows.append([
            process_text(label),
            str(kpi.value),
            process_text(kpi.unit),
            process_text(desc),
        ])

    kpi_table = Table(kpi_rows, colWidths=[140, 70, 50, 280])
    kpi_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284c7")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#94a3b8")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(kpi_table)
    story.append(Spacer(1, 15))

    # AI Interpretation Section
    interp_title = "تفسير الذكاء الاصطناعي والتوصيات" if is_ar else "AI Intelligence Interpretation & Recommendations"
    story.append(Paragraph(process_text(interp_title), section_style))

    interp = result_data.ai_interpretation
    story.append(Paragraph(process_text(f"<b>What Observed:</b> {interp.what_happened}"), body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph(process_text(f"<b>Hypothesis:</b> {interp.possible_explanation}"), body_style))
    story.append(Spacer(1, 6))

    story.append(Paragraph(process_text("<b>Recommended Actions:</b>"), body_style))
    for act in interp.recommended_actions:
        story.append(Paragraph(process_text(f"• {act}"), body_style))

    story.append(Spacer(1, 15))

    # Quality & Limitations
    qual_title = "جودة البيانات والقيود الفنية" if is_ar else "Data Quality & Operational Limitations"
    story.append(Paragraph(process_text(qual_title), section_style))
    q_text = f"Valid Pixel Coverage: {result_data.quality.valid_pixel_pct}% | Observations Used: {result_data.quality.num_observations}"
    story.append(Paragraph(process_text(q_text), body_style))
    for lim in result_data.quality.limitations:
        story.append(Paragraph(process_text(f"- {lim}"), body_style))

    doc.build(story)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------

@router.post("/jobs", response_model=dict[str, Any])
async def create_job(
    payload: JobCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_jobs),
) -> dict[str, Any]:
    """Create a new NISAR analysis job and dispatch background processing."""
    from ..services.registry import SERVICES, canonical_service_id

    canonical_service = canonical_service_id(payload.service)
    if canonical_service not in SERVICES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Invalid service",
                "code": "INVALID_SERVICE",
                "detail_en": f"Unknown service: {payload.service}",
                "detail_ar": f"الخدمة المطلوبة '{payload.service}' غير معروفة",
            },
        )

    if SERVICES[canonical_service].status == "in_development":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Service in development",
                "code": "SERVICE_IN_DEVELOPMENT",
                "detail_en": f"Service '{payload.service}' is currently in development.",
                "detail_ar": f"الخدمة '{payload.service}' قيد التطوير حالياً.",
            },
        )

    job_id = str(uuid.uuid4())
    job = Job(
        id=job_id,
        service=canonical_service,
        aoi_geojson=payload.aoi.model_dump_json(),
        start_date=payload.start,
        end_date=payload.end,
        lang=payload.lang,
        status="queued",
        progress=0,
        stage_message=json.dumps({
            "en": "Job queued for processing",
            "ar": "المهمة في قائمة الانتظار للبدء",
        }),
    )

    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Launch processing pipeline as background task
    background_tasks.add_task(run_analysis_job, job_id)

    return {"job_id": job.id, "status": job.status}


@router.get("/jobs/{job_id}", response_model=JobStatus)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> JobStatus:
    """Retrieve execution status and progress for a job."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Job not found", "code": "JOB_NOT_FOUND"},
        )

    stage_en, stage_ar = job.get_stage_messages()
    return JobStatus(
        job_id=job.id,
        status=job.status,
        progress=job.progress,
        stage_message_en=stage_en,
        stage_message_ar=stage_ar,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/jobs/{job_id}/result", response_model=AnalysisResultResponse)
async def get_job_result(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> AnalysisResultResponse:
    """Fetch structured analysis results for a completed job."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Job not found", "code": "JOB_NOT_FOUND"},
        )

    if job.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Job incomplete",
                "code": "JOB_NOT_COMPLETED",
                "detail_en": f"Job is in '{job.status}' status and has not finished yet.",
                "detail_ar": f"المهمة في حالة '{job.status}' ولم تكتمل بعد.",
            },
        )

    if not job.result_json:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Result payload missing", "code": "NO_RESULT_DATA"},
        )

    result_dict = json.loads(job.result_json)
    return AnalysisResultResponse(**result_dict)


@router.get("/jobs/{job_id}/overlay")
async def get_job_overlay(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Download or display the raster PNG overlay for a job."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Job not found", "code": "JOB_NOT_FOUND"},
        )

    overlay_path = data_cache.get_overlay(job_id)
    if not overlay_path and job.overlay_path:
        p = Path(job.overlay_path)
        if p.exists():
            overlay_path = p

    if not overlay_path or not overlay_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Overlay image not found", "code": "OVERLAY_NOT_FOUND"},
        )

    return FileResponse(overlay_path, media_type="image/png")


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Request cancellation of an active or queued job."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Job not found", "code": "JOB_NOT_FOUND"},
        )

    if job.status in ("completed", "failed", "cancelled"):
        return {"job_id": job.id, "status": job.status, "message": "Job is already finalized."}

    job.status = "cancelled"
    job.stage_message = json.dumps({
        "en": "Job was cancelled by user.",
        "ar": "تم إلغاء المهمة من قبل المستخدم.",
    })
    job.updated_at = datetime.now(timezone.utc)
    await db.commit()

    return {"job_id": job.id, "status": "cancelled"}


@router.get("/jobs/{job_id}/report.pdf")
async def download_pdf_report(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Generate and download executive PDF report for a completed job."""
    res = await db.execute(select(Job).where(Job.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Job not found", "code": "JOB_NOT_FOUND"},
        )

    if job.status != "completed" or not job.result_json:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Cannot generate report",
                "code": "JOB_INCOMPLETE",
                "detail_en": "PDF report is only available once job has successfully completed.",
                "detail_ar": "تقرير PDF متاح فقط بعد اكتمال المهمة بنجاح.",
            },
        )

    result_dict = json.loads(job.result_json)
    analysis_result = AnalysisResultResponse(**result_dict)

    overlay_bytes = None
    overlay_path = data_cache.get_overlay(job_id)
    if not overlay_path and job.overlay_path:
        p = Path(job.overlay_path)
        if p.exists():
            overlay_path = p
    if overlay_path and Path(overlay_path).exists():
        try:
            overlay_bytes = Path(overlay_path).read_bytes()
        except Exception:
            pass

    from ..reports.generator import ReportGenerator

    job_info = {
        "job_id": job.id,
        "service": job.service,
        "start": str(job.start_date),
        "end": str(job.end_date),
        "bounds": None,
    }
    pdf_bytes = ReportGenerator().generate(job_info, analysis_result, overlay_bytes, lang=job.lang)

    filename = f"NISAR_Analysis_{job.service}_{job_id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
