from backend.debate import scoring
from backend.debate.flow import FlowSheet
from backend.debate.formats import FORMATS
from backend.debate.parsing import citations, clean_speech, find_quote, split_points, unsourced_figures
from backend.research.ranking import passages, select

SOURCE = [{"id": "E1", "text": "Output rose by 8.0% across 61 firms in the trial."}]


def test_headings_become_points_in_every_style_models_use():
    text = "## C2: Costs fall\nBecause.\n\n**2. Second claim here**\nBody.\n\n### 3. Third\nMore."
    points = split_points(text)
    assert [(p["ref"], p["title"]) for p in points] == [
        ("C2", "Costs fall"), (None, "Second claim here"), (None, "Third")]


def test_plain_typed_speech_still_becomes_points():
    text = "I think C1 is wrong because hospitals already run on rotas every day.\n\nSecond, families need real time in daylight for care and errands."
    points = split_points(text)
    assert len(points) == 2 and points[0]["ref"] == "C1"


def test_citations_are_read_in_groups_and_once():
    assert citations("a [E1] b [E2, E3] c [e1]") == ["E1", "E2", "E3"]


def test_only_figures_missing_from_sources_are_flagged():
    text = "Output rose by 8% in 61 firms. Burnout fell by 71% last year. We have 3 points."
    flagged = unsourced_figures(text, SOURCE)
    assert [f["figures"] for f in flagged] == [["71"]]


def test_quotes_must_have_been_spoken():
    speech = "A nurse cannot treat five days of patients in four [E2]. That is the problem."
    assert find_quote("a nurse can't treat five days of patients in four", speech).startswith("A nurse")
    assert find_quote("Robots will take every job by next year", speech) is None


def test_flow_tracks_answers_defences_and_drops():
    flow = FlowSheet()
    flow.add_speech("t1", "pro", "constructive", "## Rest cuts errors\nx y\n\n## Output holds up\nx y")
    flow.add_speech("t2", "con", "constructive", "## Hospitals need cover\nx y")
    flow.add_speech("t3", "con", "rebuttal", "## P1: Rest is not output\nx y")
    flow.add_speech("t4", "pro", "rebuttal", "## P1: Tired staff err more\nx y")
    flow.close({"pro", "con"})
    status = {t["id"]: t["status"] for t in flow.threads}
    assert status == {"P1": "defended", "P2": "dropped", "C1": "dropped"}
    assert flow.dropped_by("con") == ["P2"]


def _reading(pro, con):
    side = lambda n: dict.fromkeys(scoring.CRITERIA, n)
    return {"pro": side(pro), "con": side(con), "reason": "r"}


def test_reading_both_orders_cancels_position_bias():
    # A judge that always gives +2 to whoever it reads first.
    ballot = scoring.merge_orders("logic", scoring.JUDGES["logic"], _reading(8, 6), _reading(6, 8))
    assert ballot["pro_total"] == ballot["con_total"]
    assert ballot["order_sensitive"]


def test_a_dead_heat_goes_to_the_side_without_the_burden_of_proof():
    ballot = scoring.merge_orders("solo", scoring.SOLO, _reading(7, 7), _reading(7, 7))
    assert scoring.decide([ballot], {})["winner"] == "con"


def test_checked_errors_cost_points_and_can_flip_a_close_debate():
    ballot = scoring.merge_orders("solo", scoring.SOLO, _reading(7, 7), _reading(8, 7))
    result = scoring.decide([ballot], {"pro": {"fake_citations": 2}, "con": {}})
    assert result["winner"] == "con"
    assert result["penalties"]["pro"][0]["points"] == 0.6


def test_deductions_are_capped():
    assert sum(p["points"] for p in scoring.penalties({"fake_citations": 9, "dropped": 9})) == 1.0


def test_floor_starts_level_and_stays_in_bounds():
    assert scoring.floor_share({"pro": {}, "con": {}}) == 50
    assert scoring.floor_share({"pro": {"answered": 40}, "con": {}}) == 85


def test_passages_skip_reference_lists_and_selection_spreads_across_pages():
    article = "Trials of shorter weeks kept output level. " * 8 + "\n== References ==\nTrials of shorter weeks junk. " * 8
    chunks = passages(article)
    assert chunks and not any("junk" in c for c in chunks)
    pool = [{"title": str(u), "url": u, "text": f"shorter week trial number {i}"} for u in "ab" for i in range(4)]
    assert len(select(["shorter week trial"], pool, limit=8, per_page=2)) == 4


def test_every_format_gives_both_sides_a_case_and_a_reply():
    for f in FORMATS.values():
        turns = [t for p in f.phases for t in p.turns]
        for side in ("pro", "con"):
            assert any(t.side == side and t.kind == "constructive" for t in turns), f.id
        assert len({p.id for p in f.phases}) == len(f.phases)


def test_stage_directions_and_name_labels_are_not_spoken():
    assert clean_speech("**Meera:** *leans forward* No.", "Meera") == "No."
    assert clean_speech("(pauses) Look, it is simple.\n\n## Costs rise\nMeera pays (and so do you).", "Meera") == (
        "Look, it is simple.\n\n## Costs rise\nMeera pays (and so do you).")
