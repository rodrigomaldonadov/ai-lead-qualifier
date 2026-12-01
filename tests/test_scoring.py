import pytest

from app.scoring import classify, score_lead


def test_hot_lead_scores_high():
    result = score_lead(
        message=(
            "We need to automate our quote process. We have a budget approved for this "
            "quarter and need an API integration with our ERP. Can you send a proposal "
            "and timeline? This is urgent for the board."
        ),
        email="laura@northwind.io",
        company="Northwind Logistics",
        budget=8500,
        timeline_days=21,
        source="referral",
    )
    assert result.score >= 70
    assert result.intent == "ready_to_buy"
    names = {s["name"] for s in result.signals}
    assert {"budget", "timeline", "buying_keywords", "business_domain"} <= names


def test_negative_keywords_penalize_students():
    result = score_lead(
        message="Hi, this is my university homework assignment, can you help for free?",
        email="student@gmail.com",
        company=None,
        budget=None,
        timeline_days=None,
        source=None,
    )
    assert result.score < 20
    assert any(s["name"] == "negative_intent" for s in result.signals)


def test_free_email_gets_no_domain_bonus():
    with_free = score_lead(
        message="Need a website build with a quote and timeline.",
        email="someone@gmail.com",
        company=None,
        budget=1000,
        timeline_days=10,
        source=None,
    )
    with_corp = score_lead(
        message="Need a website build with a quote and timeline.",
        email="cto@acme.co",
        company=None,
        budget=1000,
        timeline_days=10,
        source=None,
    )
    assert with_corp.score == with_free.score + 8


def test_score_is_clamped_to_range():
    # Deterministic ceiling: 30 budget + 18 timeline + 20 keywords + 8 depth
    # + 8 domain + 4 company + 6 source = 94 (the remaining points come from the LLM).
    huge = score_lead(
        message="budget proposal deadline asap urgent hire quote api integration " * 5,
        email="a@b.io",
        company="B",
        budget=99999,
        timeline_days=1,
        source="referral",
    )
    assert huge.score == 94
    assert 0 <= huge.score <= 100

    floor = score_lead(message="university homework assignment for free", email="x@gmail.com")
    assert floor.score == 0


def test_message_depth_signal():
    short = score_lead(message="hi there", email="a@b.io")
    long = score_lead(message="detail " * 40, email="a@b.io")
    assert all(s["name"] != "message_depth" for s in short.signals)
    assert any(s["name"] == "message_depth" and s["points"] == 8 for s in long.signals)


@pytest.mark.parametrize(
    ("score", "expected"),
    [(85, "hot"), (70, "hot"), (55, "warm"), (40, "warm"), (12, "cold")],
)
def test_classify_thresholds(score, expected):
    tier, intent, action = classify(score, hot_threshold=70, warm_threshold=40)
    assert tier == expected
    assert intent  # never empty
    assert action  # never empty
