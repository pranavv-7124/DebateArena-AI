from backend.debate import scoring
from backend.debate.flow import FlowSheet
from backend.debate.formats import FORMATS
from backend.debate.parsing import citations, clean_speech, find_quote, split_points, unsourced_figures
from backend.debate.repair import LiveTidy, first_line, short_title, tidy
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


NAMES = {"pro": "Meera", "con": "Tara"}
FACTS = "Reviews find small associations. 4 in 10 workers asked. A trial lasted four weeks. Fines reach 49.5 million."


def _tidy(text, **more):
    return tidy(text, names=NAMES, side="pro", facts=FACTS, sources={"E1": "4 in 10 workers asked and were refused. Fines reach 49.5 million.", "E2": "Reviews find small associations with depression in adolescents."}, **more)


def test_invented_statistics_are_cut_in_digits_and_in_words():
    kept = "Look at who is on the bus."
    for lie in ("Sixty percent of studies show links [E2].", "One study ran for six weeks.", "9 in 10 agree.",
                "It costs 300 rupees.", "Half of all teenagers are miserable."):
        assert _tidy(f"{lie} {kept}") == kept, lie
    for fine in ("Four in ten asked and were refused [E1].", "Fines reach 49.5 million [E1].", "I have two children.", "The trial lasted four weeks."):
        assert _tidy(f"{fine} {kept}") == f"{fine} {kept}", fine


def test_tidying_removes_what_small_models_leak():
    assert _tidy("MEERA opens.\nBans *work*. [laughter] They do. [E2]\n\nTARA chimes in quickly.\nNo they don't.") == "Bans work. They do."
    assert _tidy("Real line here. That is not a choice, that is a rota, friends.", examples="That is not a choice, that is a rota.") == "Real line here."
    assert _tidy("A finished thought. And then she went to the") == "A finished thought."
    assert _tidy("Good point. This is backed by nothing [E9].") == "Good point."


def test_the_thinking_line_is_split_from_the_speech():
    assert first_line("**HOLE:** The trial was on adults\nThat study was adults.", "HOLE") == ("The trial was on adults", "That study was adults.")
    assert first_line("No label here.", "HOLE") == ("", "No label here.")


def test_source_tags_move_to_the_sentence_that_uses_them():
    assert _tidy("Dramatic much? [E2] It's a tiny association with depression, okay? Fine.") == (
        "Dramatic much? It's a tiny association with depression, okay [E2]? Fine.")
    assert _tidy("Look at that hand. [E1] It moves.") == "Look at that hand. It moves."


def test_narration_quote_marks_and_filler_go():
    assert _tidy("“Seriously? You blame one app for that.”") == "Seriously? You blame one app for that."
    assert _tidy("Meera laughs, a little nervously. You blame one app.") == "You blame one app."
    novel = "“We’d escalate,” she’d say firmly. “We’d push for stricter checks at sign-up.” She pauses. “And it’ll cost a fortune.”"
    assert _tidy(novel) == "We’d escalate. We’d push for stricter checks at sign-up. And it’ll cost a fortune."
    assert short_title("You’re painting a terrifying picture, but you have not considered why kids use it") == "You’re painting a terrifying picture"
    long = "The girl in the back row has not eaten lunch since Monday and nobody but her teacher has noticed it, because the app only counts whether she logged in."
    assert _tidy(f"We need to be proactive about this. {long}") == long


def test_sentences_are_released_one_behind_and_add_up_to_the_whole():
    text = "Dramatic much? [E2] It's a tiny association with depression, okay? Sixty percent of people lie. Look at who is on that bus. She is tired."
    live = LiveTidy(names=NAMES, side="pro", facts=FACTS, sources={"E2": "Reviews find small associations with depression in adolescents."})
    released = []
    for end in range(5, len(text), 7):
        released += live.feed(text[:end])
    assert released and "She is tired." not in released
    released += live.feed(text, finished=True)
    assert " ".join(released) == _tidy(text)


def test_nobody_starts_every_thought_the_same_way():
    assert _tidy("Look, buses run late. Look, trains do too.") == "Look, buses run late. Trains do too."
    assert _tidy("Look, trains run late.", earlier="Look, buses do.") == "Trains run late."


def test_sources_that_wander_off_the_motion_are_left_out():
    pool = [{"title": "Four-day workweek", "url": "a", "text": "Trials of a four-day workweek kept output steady in many firms."},
            {"title": "US restaurants", "url": "b", "text": "Restaurants in the industry projected losses and staff cuts in the epidemic."}]
    picked = select(["four-day workweek", "restaurant industry staff"], pool, subject="The four-day workweek should be standard")
    assert [p["url"] for p in picked] == ["a"]


def test_scorecards_are_read_however_they_are_punctuated():
    from backend.debate.scoring import card_reason, read_card, JUDGES

    raw = "REASONING: ANA 7, BEN 5, she priced every step\n**EVIDENCE:** ANA 6/10, BEN 8/10 – he quoted the survey exactly\nREBUTTAL: ANA _8_, BEN _6_, she met the rota point"
    card = read_card(raw, ("con", "pro"))
    assert (card["con"]["reasoning"], card["pro"]["evidence"], card["pro"]["rebuttal"]) == (7, 8, 6)
    assert card["con"]["clarity"] == 7, "a missing line takes the average"
    assert card_reason(card, JUDGES["evidence"]) == "He quoted the survey exactly."
    assert read_card("I think Ana won.", ("pro", "con")) is None


def test_stock_phrases_and_talk_about_oneself_are_trimmed():
    from backend.debate.repair import tidy

    how = dict(names={"pro": "Tara", "con": "Meera"}, side="con", facts="", sources={})
    assert tidy("It's not about the numbers; it's about who gets hurt. Tara, ask them.", **how) == "It's about who gets hurt. Tara, ask them."
    assert tidy("Meera's insistence on this was telling. I asked who pays.", **how) == "I asked who pays."


def test_questions_become_statements():
    from backend.debate.parsing import as_statement

    assert as_statement("Should social media be banned for children under 16?") == "Social media should be banned for children under 16"
    assert as_statement("Should we have a four-day week?") == "We should have a four-day week"
    assert as_statement("Is space travel worth it?") == "Is space travel worth it"
    assert as_statement("Cash is no longer needed.") == "Cash is no longer needed"
