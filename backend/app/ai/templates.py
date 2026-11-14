from typing import Any
from app.models.schemas import AIInterpretation, KPI, QualityMetrics


def _get_kpi_value(kpis: list[Any], index: int, default: str = "N/A") -> str:
    """Helper to safely extract formatted KPI value by index."""
    if index < len(kpis):
        k = kpis[index]
        val = getattr(k, "value", None) or (k.get("value") if isinstance(k, dict) else str(k))
        return str(val)
    return default


def generate_template(
    service_id: str,
    kpis: list[Any],
    quality: QualityMetrics | None = None,
    lang: str = "ar",
) -> AIInterpretation:
    """
    Generate deterministic, scientifically rigorous interpretation text when AI is unavailable.
    Guarantees strict compliance with satellite analysis guidelines and zero hallucinated numbers.
    """
    is_ar = lang == "ar"

    status = _get_kpi_value(kpis, 0, "No Significant Change Detected")
    affected_area = _get_kpi_value(kpis, 1, "0.0")
    max_change = _get_kpi_value(kpis, 2, "0.0")
    period = _get_kpi_value(kpis, 3, "1 days")

    if service_id == "flood_monitoring":
        if is_ar:
            status_ar = "تم رصد تغيرات" if "Changes Detected" in status else "لم يتم رصد تغيرات ملحوظة"
            what_happened = (
                f"بناءً على قياسات الارتداد الراداري لنيسار بالحزمة L، تُشير الحالة العامة إلى: {status_ar}. "
                f"بلغت المساحة الكلية المغمورة {affected_area} كم²، مع رصد كتلة غمر متصلة عظمى بمساحة {max_change} كم² "
                f"خلال فترة المراقبة البالغة {period}."
            )
            possible_explanation = (
                "تتطابق مناطق الارتداد الراداري المنخفض مع الانعكاس المرآتي للأسطح المائية، والتي قد ترتبط بهطول أمطار غزيرة، "
                "أو فيضان مجاري السيول، أو تشبع قنوات تصريف المياه السطحية. يُشار إلى أن الغطاء النباتي ورياح السطح قد تؤثر أيضاً على شدة الارتداد الراداري."
            )
            recommended_actions = [
                "مطابقة امتدادات الغمر المرصودة عبر الأقمار الصناعية مع قراءات محطات القياس الهيدرولوجية الأرضية.",
                "إرسال فرق استطلاع ميدانية للتأكد من حالة البنية التحتية والمناطق المنخفضة الحرجة.",
                "متابعة دورات الرصد الرادارية اللاحقة (دورة نيسار نحو 12 يوماً) لمراقبة ذروة وانحسار المياه.",
            ]
        else:
            what_happened = (
                f"Based on NISAR L-band SAR backscatter measurements, the general status indicates '{status}'. "
                f"The total flooded extent is measured at {affected_area} km², with a maximum contiguous inundation cluster of "
                f"{max_change} km² observed over the {period} monitoring period."
            )
            possible_explanation = (
                "Observed low backscatter surfaces are consistent with specular reflection from surface water accumulation, "
                "which may be associated with recent heavy precipitation, riverbank overtopping, or localized drainage saturation. "
                "Note that canopy attenuation and surface wind effects can also influence radar reflectivity."
            )
            recommended_actions = [
                "Cross-reference satellite inundation extents with municipal hydrologic gauge stations.",
                "Deploy ground or aerial reconnaissance to verify critical low-lying infrastructure.",
                "Monitor subsequent orbital passes (approx. 12-day repeat) for flood peak and recession rates.",
            ]

    elif service_id == "urban_change":
        if is_ar:
            status_ar = "تم رصد تغيرات" if "Changes Detected" in status else "لم يتم رصد تغيرات ملحوظة"
            what_happened = (
                f"يُشير تحليل نسبة الارتداد الراداري متعدد الفترات إلى: {status_ar}. "
                f"بلغت المساحة الإجمالية المتغيرة {affected_area} كم²، مع تسجيل أقصى تغير في السعة الرادارية قدره {max_change} ديسيبل "
                f"خلال فترة الرصد البالغة {period}."
            )
            possible_explanation = (
                "ترتبط الزيادة الملحوظة في الارتداد الراداري عادةً بظاهرة الارتداد المزدوج من الهياكل الرأسية ومواد البناء الجديدة. "
                "في المقابل، قد يعود انخفاض الارتداد إلى أعمال الهدم، أو تجريف الأراضي، أو إزالة الغطاء السطحي."
            )
            recommended_actions = [
                "مطابقة مواقع التغير المرصودة مع سجلات وتراخيص البناء البلدية المعتمدة.",
                "إجراء فحص بصري عالي الدقة لتأكيد طبيعة الهياكل الإنشائية المتغيرة.",
                "مراجعة النطاقات الجغرافية مع المخطط العمراني العام لرصد أي تعديات أو توسعات غير مصرح بها.",
            ]
        else:
            what_happened = (
                f"Multi-temporal SAR backscatter ratio analysis indicates '{status}'. "
                f"The total altered area is {affected_area} km², with a peak amplitude variation of {max_change} dB "
                f"across the {period} observation period."
            )
            possible_explanation = (
                "Significant backscatter increases are typically associated with double-bounce radar returns from newly erected "
                "vertical structures or metallic construction materials. Conversely, backscatter reductions may correspond to "
                "land clearing, demolition, or vegetation removal."
            )
            recommended_actions = [
                "Verify identified change clusters against local municipal building permits and zoning records.",
                "Perform high-resolution optical imagery inspection to confirm structural characteristics.",
                "Audit spatial boundaries against urban planning master plans to detect unauthorized developments.",
            ]

    elif service_id == "land_subsidence":
        if is_ar:
            status_ar = "تم رصد تغيرات" if "Changes Detected" in status else "لم يتم رصد تغيرات ملحوظة"
            what_happened = (
                f"يُظهر قياس التداخل الراداري التفاضلي حالة عامة: {status_ar}. "
                f"تم قياس أقصى إزاحة رأسية للهبوط عند {max_change} مم، بمساحة متأثرة قدرها {affected_area} كم² "
                f"تشهد تشوهاً يتجاوز 5 مم خلال فترة {period}."
            )
            possible_explanation = (
                "قد تعود أنماط الهبوط الأرضي المرصودة إلى استخراج السوائل الجوفية (مثل الضخ الكثيف للمياه الجوفية أو المواد الهيدروكربونية)، "
                "أو انضغاط الطبقات الرسوبية الحديثة، أو حركات تكتونية عميقة."
            )
            recommended_actions = [
                "مقارنة نطاقات الهبوط مع مواقع ومعدلات الضخ في آبار المياه الجوفية بالمنطقة.",
                "تركيب أو فحص محطات الرصد المساحي المستمر (GNSS) عالية الدقة للمعايرة الميدانية.",
                "إجراء تقييمات هندسية لسلامة المنشآت الحيوية وشبكات البنية التحتية في بؤر الهبوط القصوى.",
            ]
        else:
            what_happened = (
                f"Differential InSAR interferometry shows general status '{status}'. "
                f"The maximum downward displacement is measured at {max_change} mm, affecting an estimated {affected_area} km² "
                f"with displacement exceeding 5 mm during {period}."
            )
            possible_explanation = (
                "Ground displacement patterns may be related to localized subsurface fluid withdrawal (such as intensive groundwater "
                "pumping or hydrocarbon extraction), compaction of unconsolidated sedimentary strata, or tectonic readjustment."
            )
            recommended_actions = [
                "Correlate deformation gradients with spatial distribution of groundwater extraction wells.",
                "Install or inspect high-precision in-situ GNSS continuous monitoring stations.",
                "Conduct structural integrity assessments on major civil structures within peak subsidence zones.",
            ]

    else:
        if is_ar:
            what_happened = f"تم إنجاز التحليل الراداري لخدمة {service_id} بالحالة: {status}، ومساحة متأثرة {affected_area} كم²."
            possible_explanation = "تغيرات رادارية سطحية محتملة تتطلب تحليلاً قطاعياً إضافياً."
            recommended_actions = ["الرجوع إلى القياسات الميدانية ذات الصلة."]
        else:
            what_happened = f"Radar analysis completed for service {service_id} with status: {status}, affecting {affected_area} km²."
            possible_explanation = "Potential surface radar variations requiring supplementary sectoral investigation."
            recommended_actions = ["Consult relevant in-situ measurements."]

    return AIInterpretation(
        what_happened=what_happened,
        possible_explanation=possible_explanation,
        recommended_actions=recommended_actions,
        is_ai_generated=False,
        model_used="template",
    )
