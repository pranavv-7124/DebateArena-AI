import asyncio
from typing import Any

from backend.agents.moderator_agent import _run_moderator_agent
from backend.agents.pro_agent import (
    _run_pro_agent,
    _run_pro_rebuttal,
)
from backend.agents.con_agent import (
    _run_con_agent,
    _run_con_rebuttal,
)
from backend.agents.judge_agent import _run_judge_agent


# ============================================================
# DEBATE COORDINATOR
# ============================================================

async def run_debate_async(
    topic: str,
) -> dict[str, Any]:

    topic = topic.strip()

    if not topic:
        raise ValueError(
            "Debate topic cannot be empty."
        )

    print("\n" + "=" * 70)
    print("DEBATEARENA AI - ADK ORCHESTRATION")
    print("=" * 70)

    print(f"\nTOPIC: {topic}")


    # ========================================================
    # STAGE 1 - MODERATOR
    # ========================================================

    print("\n[1/4] Moderator preparing debate...")

    moderator_response = await _run_moderator_agent(
        topic
    )

    print("Moderator complete.")


    # ========================================================
    # STAGE 2 - OPENING ARGUMENTS
    # ========================================================

    print(
        "\n[2/4] PRO and CON generating "
        "opening arguments..."
    )

    pro_opening, con_opening = await asyncio.gather(
        _run_pro_agent(topic),
        _run_con_agent(topic),
    )

    print("Opening arguments complete.")


    # ========================================================
    # STAGE 3 - REBUTTALS
    # ========================================================

    print(
        "\n[3/4] PRO and CON generating "
        "rebuttals..."
    )

    pro_rebuttal, con_rebuttal = await asyncio.gather(

        # PRO receives CON's opening
        _run_pro_rebuttal(
            topic,
            con_opening,
        ),

        # CON receives PRO's opening
        _run_con_rebuttal(
            topic,
            pro_opening,
        ),
    )

    print("Rebuttals complete.")


    # ========================================================
    # STAGE 4 - JUDGE
    # ========================================================

    print("\n[4/4] Judge evaluating debate...")

    judge_result = await _run_judge_agent(
        topic,
        pro_opening,
        con_opening,
        pro_rebuttal,
        con_rebuttal,
    )

    print("Judgement complete.")


    # ========================================================
    # FINAL STRUCTURED RESPONSE
    # ========================================================

    debate_result = {

        "topic": topic,

        "moderator": {
            "response": moderator_response,
        },

        "rounds": {

            "opening": {
                "pro": pro_opening,
                "con": con_opening,
            },

            "rebuttal": {
                "pro": pro_rebuttal,
                "con": con_rebuttal,
            },
        },

        "judge": judge_result,
    }


    print("\n" + "=" * 70)
    print("DEBATE COMPLETE")
    print("=" * 70)

    return debate_result


# ============================================================
# SYNCHRONOUS WRAPPER
# ============================================================

def run_debate(
    topic: str,
) -> dict[str, Any]:

    return asyncio.run(
        run_debate_async(topic)
    )