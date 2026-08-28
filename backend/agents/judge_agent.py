import asyncio
import json
import re

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part


# ============================================================
# JUDGE AGENT
# ============================================================

judge_agent = Agent(
    name="judge_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the impartial Judge Agent inside DebateArena AI.

Your role is to evaluate a completed debate fairly.

You are NOT PRO.
You are NOT CON.

You must judge the quality of the arguments,
not whether you personally agree with the debate motion.

You will receive:

- the exact debate motion
- PRO opening
- CON opening
- PRO rebuttal
- CON rebuttal

You must evaluate both sides using these criteria:

1. Logical strength
2. Relevance to the exact motion
3. Stance consistency
4. Quality of reasoning
5. Rebuttal effectiveness
6. Persuasiveness
7. Unsupported claims
8. Logical fallacies


SCORING RULES:

Give PRO a score from 0 to 10.

Give CON a score from 0 to 10.

Scores may contain one decimal place.

The winner must be exactly one of:

"PRO"
"CON"

You MUST choose a winner.

Ties are NOT allowed.

If both sides appear equally strong,
use these tiebreakers:

1. Rebuttal effectiveness
2. Stance consistency
3. Logical clarity
4. Directness
5. Relevance to the exact motion

IMPORTANT:

Do not automatically reward the position that is more
socially acceptable or personally reasonable.

Judge which side actually performed better in this debate.

If an agent changes its position,
weakens the motion,
or retreats to a different claim,
penalize stance consistency.

Do not invent arguments that were not actually made.

Do not invent evidence.

Do not assume facts outside the debate unless necessary
for basic logical evaluation.


OUTPUT RULE:

Return ONLY valid JSON.

Do not use Markdown.

Do not use ```json.

Do not include commentary before or after the JSON.

Return exactly this structure:

{
  "pro_score": 0.0,
  "con_score": 0.0,
  "winner": "PRO",
  "strongest_pro_argument": "text",
  "strongest_con_argument": "text",
  "weakest_pro_argument": "text",
  "weakest_con_argument": "text",
  "logical_fallacies": [
    "fallacy"
  ],
  "reason": "concise final explanation of the verdict"
}


LOGICAL FALLACY RULES:

- Include only fallacies that are genuinely present.
- Do not invent fallacies.
- If no clear fallacy exists, return an empty list.
- Keep fallacy names concise.
""",
)


# ============================================================
# RUN JUDGE THROUGH GOOGLE ADK
# ============================================================

async def _run_judge_agent(
    topic: str,
    pro_opening: str,
    con_opening: str,
    pro_rebuttal: str,
    con_rebuttal: str,
) -> dict:

    session_service = InMemorySessionService()

    app_name = "debatearena_judge"
    user_id = "debate_user"
    session_id = "judge_session"

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=judge_agent,
        app_name=app_name,
        session_service=session_service,
    )

    prompt = f"""
EXACT DEBATE MOTION:

{topic}


============================================================
PRO OPENING
============================================================

{pro_opening}


============================================================
CON OPENING
============================================================

{con_opening}


============================================================
PRO REBUTTAL
============================================================

{pro_rebuttal}


============================================================
CON REBUTTAL
============================================================

{con_rebuttal}


Evaluate this debate impartially.

IMPORTANT:

- Judge argument quality, not your personal opinion.
- Penalize stance drift.
- Reward direct rebuttals.
- Reward arguments that directly address the exact motion.
- Penalize unsupported assertions where appropriate.
- Do not invent arguments.
- A winner MUST be selected.
- Ties are not allowed.
- Return ONLY valid JSON in the required schema.
"""

    message = Content(
        role="user",
        parts=[
            Part(
                text=prompt
            )
        ],
    )

    final_text = ""

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):

        if (
            event.is_final_response()
            and event.content
            and event.content.parts
        ):
            for part in event.content.parts:

                if part.text:
                    final_text += part.text

    return _parse_judge_response(
        final_text
    )


# ============================================================
# JSON PARSER
# ============================================================

def _parse_judge_response(
    response: str
) -> dict:

    cleaned = response.strip()


    # --------------------------------------------------------
    # REMOVE MARKDOWN FENCES IF MODEL IGNORES INSTRUCTIONS
    # --------------------------------------------------------

    cleaned = re.sub(
        r"^```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(
        r"\s*```$",
        "",
        cleaned,
    )


    # --------------------------------------------------------
    # FIRST ATTEMPT:
    # DIRECT JSON PARSE
    # --------------------------------------------------------

    try:

        data = json.loads(
            cleaned
        )


    # --------------------------------------------------------
    # FALLBACK:
    # EXTRACT FIRST JSON OBJECT
    # --------------------------------------------------------

    except json.JSONDecodeError:

        match = re.search(
            r"\{.*\}",
            cleaned,
            flags=re.DOTALL,
        )

        if not match:

            raise ValueError(
                "Judge returned invalid JSON:\n"
                + response
            )

        try:

            data = json.loads(
                match.group(0)
            )

        except json.JSONDecodeError as error:

            raise ValueError(
                "Judge JSON could not be parsed:\n"
                + response
            ) from error


    return _validate_judge_result(
        data
    )


# ============================================================
# VALIDATE + NORMALIZE JUDGE RESULT
# ============================================================

def _validate_judge_result(
    data: dict
) -> dict:

    required_fields = [
        "pro_score",
        "con_score",
        "winner",
        "strongest_pro_argument",
        "strongest_con_argument",
        "weakest_pro_argument",
        "weakest_con_argument",
        "logical_fallacies",
        "reason",
    ]


    # --------------------------------------------------------
    # CHECK REQUIRED FIELDS
    # --------------------------------------------------------

    for field in required_fields:

        if field not in data:

            raise ValueError(
                f"Judge response missing field: {field}"
            )


    # ========================================================
    # NORMALIZE SCORES
    # ========================================================

    try:

        data["pro_score"] = float(
            data["pro_score"]
        )

        data["con_score"] = float(
            data["con_score"]
        )

    except (
        TypeError,
        ValueError,
    ) as error:

        raise ValueError(
            "Judge returned invalid score values."
        ) from error


    # --------------------------------------------------------
    # CLAMP SCORES BETWEEN 0 AND 10
    # --------------------------------------------------------

    data["pro_score"] = max(
        0.0,
        min(
            10.0,
            data["pro_score"],
        ),
    )

    data["con_score"] = max(
        0.0,
        min(
            10.0,
            data["con_score"],
        ),
    )


    # --------------------------------------------------------
    # ROUND TO ONE DECIMAL PLACE
    # --------------------------------------------------------

    data["pro_score"] = round(
        data["pro_score"],
        1,
    )

    data["con_score"] = round(
        data["con_score"],
        1,
    )


    # ========================================================
    # FORCE WINNER TO MATCH SCORES
    # ========================================================

    pro_score = data["pro_score"]
    con_score = data["con_score"]


    if pro_score > con_score:

        winner = "PRO"


    elif con_score > pro_score:

        winner = "CON"


    else:

        # ----------------------------------------------------
        # EXACT SCORE TIE
        #
        # Use the model's chosen winner as a tiebreaker.
        # The model was already instructed that ties
        # are not allowed.
        # ----------------------------------------------------

        model_winner = str(
            data.get(
                "winner",
                ""
            )
        ).strip().upper()


        if model_winner in {
            "PRO",
            "CON",
        }:

            winner = model_winner


        else:

            # ------------------------------------------------
            # Absolute fallback.
            #
            # This should almost never happen,
            # but DebateArena must always produce
            # a final winner.
            # ------------------------------------------------

            winner = "PRO"


    data["winner"] = winner


    # ========================================================
    # NORMALIZE STRING FIELDS
    # ========================================================

    text_fields = [
        "strongest_pro_argument",
        "strongest_con_argument",
        "weakest_pro_argument",
        "weakest_con_argument",
        "reason",
    ]


    for field in text_fields:

        value = data.get(
            field,
            ""
        )

        if value is None:
            value = ""

        data[field] = str(
            value
        ).strip()


    # ========================================================
    # NORMALIZE LOGICAL FALLACIES
    # ========================================================

    fallacies = data.get(
        "logical_fallacies",
        [],
    )


    if fallacies is None:

        fallacies = []


    elif not isinstance(
        fallacies,
        list,
    ):

        fallacies = [
            str(
                fallacies
            )
        ]


    # --------------------------------------------------------
    # REMOVE EMPTY VALUES
    # --------------------------------------------------------

    cleaned_fallacies = []

    for fallacy in fallacies:

        text = str(
            fallacy
        ).strip()

        if text:
            cleaned_fallacies.append(
                text
            )


    data["logical_fallacies"] = (
        cleaned_fallacies
    )


    # ========================================================
    # RETURN FINAL SAFE RESULT
    # ========================================================

    return {
        "pro_score": data["pro_score"],

        "con_score": data["con_score"],

        "winner": data["winner"],

        "strongest_pro_argument":
            data["strongest_pro_argument"],

        "strongest_con_argument":
            data["strongest_con_argument"],

        "weakest_pro_argument":
            data["weakest_pro_argument"],

        "weakest_con_argument":
            data["weakest_con_argument"],

        "logical_fallacies":
            data["logical_fallacies"],

        "reason":
            data["reason"],
    }


# ============================================================
# PUBLIC SYNCHRONOUS FUNCTION
# ============================================================

def run_judge_agent(
    topic: str,
    pro_opening: str,
    con_opening: str,
    pro_rebuttal: str,
    con_rebuttal: str,
) -> dict:

    return asyncio.run(
        _run_judge_agent(
            topic,
            pro_opening,
            con_opening,
            pro_rebuttal,
            con_rebuttal,
        )
    )