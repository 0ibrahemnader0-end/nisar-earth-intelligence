import asyncio
import logging
from typing import Any

from app.ai.prompts import SYSTEM_PROMPT, format_user_prompt
from app.ai.templates import generate_template
from app.ai.validators import validate_response
from app.core.config import get_settings
from app.models.schemas import AIInterpretation

logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Client for Google Gemini 2.0 Flash AI interpretation of NISAR satellite analysis results.
    Includes automated validation against scientific hallucination and risk language rules,
    with automatic single retry and graceful deterministic template fallback.
    """

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or get_settings().GEMINI_API_KEY

    @property
    def is_available(self) -> bool:
        """Return True if a valid non-empty Gemini API key is configured."""
        return bool(self.api_key and self.api_key.strip())

    async def interpret(
        self,
        service_id: str,
        kpis: list[Any],
        time_series: list[Any],
        quality: Any,
        spatial_summary: dict[str, Any],
        aoi_summary: dict[str, Any],
        period: dict[str, Any],
        lang: str = "ar",
    ) -> AIInterpretation:
        """
        Generate AI interpretation for satellite measurements.
        Falls back to verified template if API key is missing or validation fails.
        """
        if not self.is_available:
            logger.info("Gemini API key is not configured; generating deterministic template summary.")
            return generate_template(service_id, kpis, quality, lang)

        # Assemble input dictionary for hallucination validation
        def dump_obj(obj):
            if hasattr(obj, "model_dump"):
                return obj.model_dump()
            if hasattr(obj, "__dict__"):
                return vars(obj)
            return obj

        input_data = {
            "service_id": service_id,
            "kpis": [dump_obj(k) for k in kpis],
            "time_series": [dump_obj(t) for t in time_series],
            "quality": dump_obj(quality),
            "spatial_summary": spatial_summary,
            "aoi_summary": aoi_summary,
            "period": period,
        }

        lang_name = "Arabic" if lang == "ar" else "English"
        system_instruction = SYSTEM_PROMPT.format(language=lang_name)
        user_prompt = format_user_prompt(
            service_id=service_id,
            aoi_summary=aoi_summary,
            period=period,
            kpis=kpis,
            spatial_summary=spatial_summary,
            time_series=time_series,
            quality=quality,
        )

        # Call Gemini with up to 1 retry upon validation error
        last_error = None
        for attempt in range(2):
            try:
                # Import google.genai dynamically
                from google import genai

                client = genai.Client(api_key=self.api_key)

                # Run synchronous call in thread pool for async execution
                loop = asyncio.get_running_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: client.models.generate_content(
                        model="gemini-2.0-flash",
                        contents=user_prompt,
                        config=genai.types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.3,
                            response_mime_type="application/json",
                        ),
                    ),
                )

                response_text = response.text or ""
                is_valid, parsed_dict, err = validate_response(response_text, input_data)

                if is_valid and parsed_dict:
                    return AIInterpretation(
                        what_happened=parsed_dict.get("what_happened", ""),
                        possible_explanation=parsed_dict.get("possible_explanation", ""),
                        recommended_actions=parsed_dict.get("recommended_actions", []),
                        is_ai_generated=True,
                        model_used="gemini-2.0-flash",
                    )

                logger.warning(
                    f"Gemini response validation failed on attempt {attempt + 1}: {err}"
                )
                last_error = err

            except Exception as e:
                logger.error(f"Gemini API call error on attempt {attempt + 1}: {e}")
                last_error = str(e)

        logger.warning(
            f"All AI generation attempts failed ({last_error}); falling back to deterministic template."
        )
        return generate_template(service_id, kpis, quality, lang)
