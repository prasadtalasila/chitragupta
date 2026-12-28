from chitragupta.core.draft._passage_at import passage_at

TOP = "The efﬁciency of a digi- tal twin [3, 4] grows with use."
LOW = "A shadow only follows its asset."


def _passages(*texts, page=1):
    return [{"page": page, "label": "text", "text": text, "quotable": True} for text in texts]


TWO = _passages(TOP, LOW)
BOXES = [[50, 700, 300, 600], [50, 580, 300, 500]]


def _at(points, words=None, passages=TWO, boxes=BOXES, page=1):
    return passage_at(passages, boxes, page, points, words)


def test_points_inside_one_box_name_its_passage():
    assert _at([(60, 570), (200, 510)]) == ("one", 1)


def test_points_in_two_boxes_are_several():
    assert _at([(60, 610), (60, 570)]) == ("several", None)


def test_a_box_nested_in_another_wins():
    boxes = [*BOXES, [60, 575, 200, 560]]
    assert _at([(70, 570)], passages=_passages(TOP, LOW, "Inner."), boxes=boxes) == ("one", 2)


def test_the_same_place_on_another_page_is_not_a_match():
    assert _at([(60, 570)], page=2) == ("none", None)


def test_most_points_outside_every_box_is_none():
    assert _at([(60, 570), (400, 570), (400, 510)]) == ("none", None)


def test_three_points_in_five_are_enough():
    points = [(60, 570), (60, 560), (60, 550), (400, 570), (400, 510)]
    assert _at(points) == ("one", 1)


def test_a_point_just_outside_a_box_still_counts():
    assert _at([(48.5, 570)]) == ("one", 1)


def test_words_find_the_passage_when_no_box_does():
    assert _at([(400, 20)], "shadow only follows") == ("one", 1)


def test_hyphens_ligatures_and_reference_marks_do_not_stop_the_words():
    assert _at([(400, 20)], "efficiency of a digital twin grows") == ("one", 0)


def test_words_in_two_passages_are_none():
    same = _passages("One digital twin here.", "Another digital twin here.")
    assert _at([(400, 20)], "digital twin", passages=same) == ("none", None)


def test_words_on_another_page_are_none():
    assert _at([(400, 20)], "shadow only follows", page=2) == ("none", None)


def test_seven_characters_are_too_few_for_words():
    assert _at([(400, 20)], "follows") == ("none", None)


def test_a_paper_without_boxes_uses_the_words():
    assert _at([(60, 610)], "efficiency of a", boxes=[None, None]) == ("one", 0)


def test_a_box_with_top_below_bottom_still_holds_its_points():
    assert _at([(60, 610)], boxes=[[50, 600, 300, 700], None]) == ("one", 0)
