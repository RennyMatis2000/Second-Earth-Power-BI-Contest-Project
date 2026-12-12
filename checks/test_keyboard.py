from keyboard_expected import (
    by_hand_problems,
    expected,
    keyboard_files,
    pane_press_problems,
    table_walk,
    walk_problems,
)
from test_report_lint import page_visuals, visible_pages

NOT_RANKED: set[str] = set()

PRESS_WITHOUT_IMAGE = (
    "Plain: reached with 1 press of Ctrl+F6 after the page change; the page "
    "has no background image, so its page change must leave the focus on its canvas"
)
SECOND_PRESS = (
    "Pictured: reached with 2 presses of Ctrl+F6 after the page change; a page "
    "with a background image allows one"
)
PLANTED_PAGES = {
    "pages": [
        {"name": "Pictured", "background_image": True, "pane_presses_allowed": 1},
        {"name": "Plain", "background_image": False, "pane_presses_allowed": 0},
    ]
}


def record(pages: dict, presses: dict[str, int]) -> dict:
    return {
        "pages": [
            {"page": page["name"], "pane_presses": presses.get(page["name"], 0)}
            for page in pages["pages"]
        ]
    }


def test_pane_press_check_fails_a_press_on_a_page_without_a_background_image():
    pages = PLANTED_PAGES
    assert pane_press_problems(pages, record(pages, {"Pictured": 1})) == []
    assert pane_press_problems(pages, record(pages, {"Plain": 1})) == [
        PRESS_WITHOUT_IMAGE
    ]


def test_pane_press_check_fails_a_second_press():
    pages = PLANTED_PAGES
    assert pane_press_problems(pages, record(pages, {"Pictured": 2})) == [SECOND_PRESS]


def test_every_visible_page_has_one_keyboard_file():
    held = sorted(entry["page"] for entry in keyboard_files())
    assert held == sorted(page["name"] for _, page in visible_pages())


def test_the_run_expects_each_visible_page_with_its_navigator():
    walk = expected()
    assert [page["name"] for page in walk["pages"]] == [
        page["displayName"] for _, page in visible_pages()
    ]
    assert all(page["navigator"] for page in walk["pages"])
    assert {table["page"] for table in walk["tables"]} <= {
        page["id"] for page in walk["pages"]
    }


def test_every_table_on_a_visible_page_is_walked_and_none_by_hand():
    tables = {
        (page["name"], visual["name"])
        for folder, page in visible_pages()
        for visual in page_visuals(folder)
        if visual["visual"]["visualType"] == "tableEx"
        and visual["name"] not in NOT_RANKED
    }
    walked = {(table["page"], table["table"]) for table in expected()["tables"]}
    assert walked == tables
    assert by_hand_problems(keyboard_files()) == []


def test_by_hand_rule_fails_a_table_left_to_be_walked_by_hand():
    held = [{"page": "page", "tables": [], "by_hand": {"entry": "ranked"}}]
    assert by_hand_problems(held) == [
        "page: a table is walked by hand (ranked); list it under tables so the run walks it"
    ]


def test_table_walk_reads_each_rank_from_its_place_in_its_export(monkeypatch):
    entries = [
        {"id": "ranked", "visual": "page/table"},
        {"id": "later", "visual": "page/second"},
    ]
    monkeypatch.setattr("keyboard_expected.registry_entries", lambda: entries)
    first = {"entry": "ranked", "rank_text": "rank_text", "planet": "PlanetName"}
    second = {**first, "entry": "later", "first_rank": 4, "rank_column": 1}
    rows = [
        {"rank_text": f"{rank}", "PlanetName": f"Planet {rank}"} for rank in range(1, 7)
    ]
    exported = {"ranked": rows[:3], "later": rows[3:]}
    assert table_walk([{"tables": []}], exported) == []
    walks = table_walk(
        [{"tables": [{**first, "ranks": [1, 3]}, {**second, "ranks": [4, 6]}]}],
        exported,
    )
    assert walks == [
        {
            "page": "page",
            "table": "table",
            "rank_column": 0,
            "ranks": [
                {"rank": 1, "row": 1, "rank_text": "1", "planet": "Planet 1"},
                {"rank": 3, "row": 3, "rank_text": "3", "planet": "Planet 3"},
            ],
        },
        {
            "page": "page",
            "table": "second",
            "rank_column": 1,
            "ranks": [
                {"rank": 4, "row": 1, "rank_text": "4", "planet": "Planet 4"},
                {"rank": 6, "row": 3, "rank_text": "6", "planet": "Planet 6"},
            ],
        },
    ]


def test_walk_check_fails_a_table_not_walked_and_a_wrong_row():
    walks = {
        "tables": [
            {"table": "left", "ranks": [{"rank": 1, "row": 1, "rank_text": "1"}]},
            {"table": "right", "ranks": [{"rank": 12, "row": 1, "rank_text": "12"}]},
        ]
    }
    walked = {"rows": [{"table": "left", "rank": 1, "row_text": "1"}]}
    assert walk_problems(walks, walked) == ["right: rank 12 was not walked"]
    walked["rows"].append({"table": "right", "rank": 12, "row_text": "13"})
    assert walk_problems(walks, walked) == ["right: row 1 reads '13', not rank '12'"]
