from fastapi import APIRouter
from ..models.schemas import ServiceInfo

router = APIRouter(tags=["Services"])

SERVICES_CATALOG: list[ServiceInfo] = [
    ServiceInfo(
        id="flood_monitoring",
        name_en="Flood Monitoring & Inundation Mapping",
        name_ar="رصد الفيضانات ورسم خرائط الغمر المائي",
        description_en="Detects standing water, inundation extents, and flooded areas using L-band radar backscatter and Otsu thresholding.",
        description_ar="رصد المسطحات المائية والمناطق المغمورة بالفيضانات باستخدام تشتت رادار النطاق L وعتبة أوتسو.",
        status="available",
        required_products=["GCOV"],
        legend={
            "classes": [
                {"label_en": "Open / Standing Water", "label_ar": "مياه راكدة / مفتوحة", "color": "#1e40af"},
                {"label_en": "Temporary Inundation", "label_ar": "غمر مائي مؤقت", "color": "#38bdf8"},
                {"label_en": "Dry Ground / Vegetation", "label_ar": "أرض جافة / غطاء نباتي", "color": "#e2e8f0"},
            ]
        },
    ),
    ServiceInfo(
        id="urban_change",
        name_en="Urban Growth & Infrastructure Change",
        name_ar="النمو العمراني وتغيرات البنية التحتية",
        description_en="Identifies new construction, infrastructure expansion, and structural alterations using dual-pass log-ratio backscatter change detection.",
        description_ar="تحديد الإنشاءات الجديدة والتوسع الحضري وتغيرات البنية التحتية عبر رصد التغيرات اللوغاريتمية للرادار.",
        status="available",
        required_products=["GCOV"],
        legend={
            "classes": [
                {"label_en": "New Construction / Significant Increase", "label_ar": "إنشاءات جديدة / زيادة ملحوظة", "color": "#ef4444"},
                {"label_en": "Unchanged Urban Fabric", "label_ar": "نسيج عمراني ثابت", "color": "#94a3b8"},
                {"label_en": "Demolition / Clearing", "label_ar": "إزالة / هدم", "color": "#3b82f6"},
            ]
        },
    ),
    ServiceInfo(
        id="land_subsidence",
        name_en="Land Subsidence & Ground Deformation",
        name_ar="هبوط الأرض والتشوهات الأرضية",
        description_en="Quantifies millimeter-to-centimeter ground displacement and sinkhole subsidence using Repeat-Pass InSAR unwrapped phase.",
        description_ar="قياس هبوط سطح الأرض والتشوهات التضاريسية بدقة المليمتر باستخدام تداخل الموجات الرادارية (InSAR).",
        status="available",
        required_products=["GUNW"],
        legend={
            "classes": [
                {"label_en": "Severe Subsidence (> -20 mm)", "label_ar": "هبوط حاد (> -20 ملم)", "color": "#b91c1c"},
                {"label_en": "Moderate Subsidence (-5 to -20 mm)", "label_ar": "هبوط متوسط (-5 إلى -20 ملم)", "color": "#f97316"},
                {"label_en": "Stable (-5 to +5 mm)", "label_ar": "مستقر (-5 إلى +5 ملم)", "color": "#22c55e"},
                {"label_en": "Uplift (> +5 mm)", "label_ar": "ارتفاع (> +5 ملم)", "color": "#0284c7"},
            ]
        },
    ),
    ServiceInfo(
        id="earthquake_deformation",
        name_en="Earthquake Fault Slip & Co-seismic Deformation",
        name_ar="إزاحة الصدوع الزلزالية والتشوه المصاحب للزلازل",
        description_en="Maps surface rupture and co-seismic displacement fields from seismic events using InSAR phase and pixel offset tracking.",
        description_ar="رسم خرائط تشوهات سطح الأرض والانزلاق الزلزالي للصدوع باستخدام تتبع الإزاحات وتداخل الرادار.",
        status="in_development",
        required_products=["GUNW", "GOFF"],
        legend={
            "tooltip_en": "In development: Full co-seismic fault slip inversion module.",
            "tooltip_ar": "قيد التطوير: نموذج محاكاة انزلاق الصدوع الزلزالية.",
        },
    ),
    ServiceInfo(
        id="soil_moisture",
        name_en="Root-Zone & Surface Soil Moisture",
        name_ar="رطوبة التربة السطحية والجذرية",
        description_en="Estimates volumetric soil moisture dynamics for agriculture and drought monitoring. In development for NISAR L3 SME2 release.",
        description_ar="تقدير محتوى رطوبة التربة الحجمية للزراعة ورصد الجفاف. قيد التطوير بانتظار إصدار منتج NISAR L3 SME2.",
        status="in_development",
        required_products=[],
        legend={
            "tooltip_en": "Soil Moisture product (NISAR L3 SME2) integration scheduled for upcoming platform release.",
            "tooltip_ar": "تكامل منتج رطوبة التربة (NISAR L3 SME2) مجدول للإصدار القادم من المنصة.",
        },
    ),
]


@router.get("/services", response_model=list[ServiceInfo])
async def list_services() -> list[ServiceInfo]:
    """Retrieve catalog of all supported and upcoming NISAR analysis services."""
    return SERVICES_CATALOG
