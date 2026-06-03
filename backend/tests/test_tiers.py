from app.recognition.engine import MatchStatus, classify, to_result
from app.recognition.faiss_index import Candidate


def test_classify_thresholds():
    assert classify(0.95, True) is MatchStatus.LIKELY
    assert classify(0.90, True) is MatchStatus.LIKELY
    assert classify(0.80, True) is MatchStatus.POSSIBLE
    assert classify(0.70, True) is MatchStatus.POSSIBLE
    assert classify(0.60, True) is MatchStatus.LOW_CONFIDENCE
    assert classify(0.30, True) is MatchStatus.UNKNOWN  # below floor
    assert classify(0.99, False) is MatchStatus.UNKNOWN  # no candidate


def test_to_result_unknown_has_no_customer():
    res = to_result(Candidate(customer_id="c1", score=0.30))
    assert res.status is MatchStatus.UNKNOWN
    assert res.customer_id is None  # don't leak a customer id on an unknown


def test_to_result_likely_keeps_customer():
    res = to_result(Candidate(customer_id="c1", score=0.93))
    assert res.status is MatchStatus.LIKELY
    assert res.customer_id == "c1"
    assert res.confidence_pct == 93


def test_to_result_none_candidate():
    res = to_result(None)
    assert res.status is MatchStatus.UNKNOWN
    assert res.confidence_pct == 0
