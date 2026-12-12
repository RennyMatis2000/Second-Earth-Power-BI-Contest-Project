# Accessibility

What each accessibility check proves and where it lives, for the three pages (The Census, The Shortlist and The method) and the one hover card, the Planet card. Every automated test named here runs in `uv run pytest`; colour-vision simulation runs through `checks/colour_vision.py`, and keyboard traversal, page routing and click checks were run against the rendered report in Power BI Desktop and inspected visually.

## Alt text

Every visible visual that `checks/decorative/<page>.json` does not list binds its alt text to an `Alt` measure, so a screen reader hears the current state of the page: the title and deck, the counts with their live numbers and, after a click, the selection. On data visuals the text opens with the finding and its numbers, and the kind of visual follows in a few words. The page navigator says it links the three pages and which one is filled in ink, and each button says where it goes.

The registered queries export the texts: `census-alt` (both arrangements), `shortlist-alt` and `three-tests-alt-text`, with the texts that follow a selection in `census-panel-alt`, `census-seat`, `shortlist-panel` (all 21 seats for `Alt Seat Panel`) and the Planet card's `file-all`.

- `checks/test_report_lint.py::test_every_visible_visual_has_alt_text` finds alt text on every shown visual that `checks/decorative/` does not list.
- `test_every_registered_visual_exports_alt_text_with_a_number` takes each registered visual, reads the alt measure it binds and requires every exported text of that measure to contain a digit outside a planet or star name.
- `test_every_alt_text_on_every_page_is_under_250_characters` takes every visual on the three pages and the Planet card and requires its literal alt text, or every exported text of its alt measure, to be under 250 characters. The longest are The Census's slice bar alt text by star type (242), The method's sensitivity matrix (235), and, with the "Evidence needed:" phrasing, The Shortlist's dossier panel and the Planet card's telescope line for Teegarden's Star c (224 each). `test_alt_text_rule_fails_an_over_long_text` plants a longer text and expects exactly that failure.
- `checks/test_recount.py::test_every_registered_number_matches_the_recount` requires each exported text to equal the one `checks/recount.py` builds from the CSVs, which is what makes the numbers live.
- `checks/fab-inspector-rules.json` defines the PBIR Inspector rule set (`ALT_TEXT_ON_TAB_ORDER_VISUALS`, `AT_MOST_FIVE_VISIBLE_PAGES`, `PAGES_1920_BY_1080` and `STARTER_PAGES_DELETED`), verifying that every visible visual in tab order carries alt text while decorative layers stay out of tab order.

## Tab order

Power BI moves Tab from the highest `tabOrder` to the next lower one, and enters a page at the highest. So each page numbers its reading order downwards: the title has the highest `tabOrder` and the source line the lowest, every visual that is not decorative is at 1 or more, and decorative layers keep negative numbers, so Tab reaches them after every real visual and reading view leaves them out.

`checks/test_report_lint.py::test_tab_order_follows_the_reading_order_of_each_page` derives each visible page's reading order by a recursive XY-cut and requires the visuals sorted by descending `tabOrder` to give the same sequence. It takes every visual on the page that `checks/decorative/` does not list, splits them at a horizontal line no box crosses, top part first, or failing that at a vertical line, left part first, and recurses; boxes no line separates read by y, then x, and layers stacked in one box read from the bottom up. `test_tab_order_rule_fails_two_swapped_visuals` and `test_tab_order_rule_fails_two_layers_of_one_box_out_of_stacking_order` show that it reports two visuals, or two layers of one box, whose tab positions are swapped; `test_every_visible_visual_is_in_tab_order` keeps every other visual at 1 or more and `test_decorative_layers_sit_out_of_tab_order` keeps the decorative layers negative.

| Page | Tab order, by `tabOrder` |
|---|---|
| The Census | 900 title and deck, 800 page navigator, 798 Showing, 790 Arrange by, 780 to 750 the ring's layers (placed planets, in-zone planets that are not rocky-sized, the 21, the Sun's planets), 700 hero button to The method, 690 the 6,470 hero, 650 "Discoveries per year", 600 "How they were found", 550 transit-bias note, 500 "Share in the habitable zone", 400 "See its rank", 390 the panel, 200 the formula footer, 100 the source line |
| The Shortlist | 1300 title and deck, 1200 page navigator, 1100 Showing, 1000 definition line, 990 its button to The method, 800 the 21-row ranked table, 700 "Similarity against distance" scatter, 600 "What is estimated or missing for the 21", 500 the dossier panel, 400 Earth size and starlight bars, 300 "The ask" bar, 200 extrapolated-zone footer, 100 the source line |
| The method | 2000 title and deck, 1900 page navigator, 1800 the three circles, 1700 the size-fail label, 1600 the zone card, 1500 its button to The Census, 1400 the rocky card, 1300 the zone-fail label, 1200 the star card, 1100 its button to The Census, 1050 the hero 21, 1000 the notes, 900 "Top picks across five rankings" sensitivity matrix, 600 the seat label, 500 "See its rank", 400 "Starlight ranges across the habitable zone" strip, 200 the definition footer, 100 the source line |

The Census once tabbed its top layer, the 21's transparent hit layer (760), before the Sun's planets (750) under it. The keyboard run found it; the lint had compared boxes only, so four layers in one box passed. The lint now orders layers in one box by z. The hit layer has since left tab order as a decorative layer, and the 21's outlines (z 3000) hold 760, below the Sun's planets (z 4000) at 750, which is their stacking order.

## Contrast

Every colour comes from `theme/roles.json` (`test_every_hex_comes_from_theme_roles`), constant lines are opaque (`test_every_constant_line_is_opaque`) and theme text is at least 12 pt (`test_theme_text_is_at_least_12_pt`). `checks/test_contrast.py::test_role_pair_meets_wcag` computes the WCAG 2 contrast ratio of each of the 46 drawn pairs listed in `theme/roles.json` and requires 4.5:1 for text and 3:1 for marks across the 13-role green, black and white palette (`canvas` `#FFFFFF`, `paper` `#F5F5F5`, `ink` `#111111`, `bar grey` `#949494` and the three drawn image bands: `band:ring`, `band:protractor` and `band:ink_circle`). `test_every_role_on_every_ground_is_a_checked_pair_or_exempt` requires every role on every ground (`canvas`, `ink`, `band:ring`, `band:protractor`, `band:ink_circle`) to be a checked pair or an exemption with its reason, `checks/test_layers.py::test_every_drawn_layer_meets_three_to_one_on_white` holds each scatter layer's marks at 3:1 after transparency on every ground it is drawn on, and the composited gouache band in `census-ring.png` (`225 <= r <= 285`) was verified at >= 3.0:1 against the dark disc (`120 <= r <= 190`, `#111111`) as well as >= 3.0:1 for `#FFFFFF`, `#D6D6D6` and `#111111` marks drawn on the band.

| Kind | Foreground on background | Ratio |
|---|---|---|
| text | ink on canvas | 18.9:1 |
| text | grey on canvas | 6.7:1 |
| text | charcoal on canvas | 15.1:1 |
| text | habitable green on canvas | 5.0:1 |
| text | green dark on canvas | 8.1:1 |
| text | blue on canvas | 7.6:1 |
| text | ink on paper | 17.3:1 |
| text | grey on paper | 6.1:1 |
| text | charcoal on paper | 13.9:1 |
| text | habitable green on paper | 4.6:1 |
| text | green dark on paper | 7.4:1 |
| text | canvas on ink | 18.9:1 |
| text | ghost on ink | 13.0:1 |
| text | green light on ink | 10.3:1 |
| text | ink on band:protractor | 18.9:1 |
| text | grey on band:protractor | 6.7:1 |
| text | habitable green on band:protractor | 5.0:1 |
| text | ink on bar grey | 6.2:1 |
| mark | ink on canvas | 18.9:1 |
| mark | grey on canvas | 6.7:1 |
| mark | charcoal on canvas | 15.1:1 |
| mark | context dot on canvas | 3.0:1 |
| mark | habitable green on canvas | 5.0:1 |
| mark | green dark on canvas | 8.1:1 |
| mark | blue on canvas | 7.6:1 |
| mark | bar grey on canvas | 3.0:1 |
| mark | ink on paper | 17.3:1 |
| mark | grey on paper | 6.1:1 |
| mark | charcoal on paper | 13.9:1 |
| mark | habitable green on paper | 4.6:1 |
| mark | green dark on paper | 7.4:1 |
| mark | ink on band:ring | 3.7:1 |
| mark | canvas on band:ring | 5.1:1 |
| mark | ghost on band:ring | 3.5:1 |
| mark | ink on band:protractor | 18.9:1 |
| mark | habitable green on band:protractor | 5.0:1 |
| mark | blue on band:protractor | 7.6:1 |
| mark | context dot on band:protractor | 3.0:1 |
| mark | band:ink_circle on canvas | 11.4:1 |
| mark | band:ring on canvas | 5.1:1 |
| mark | band:ring on ink | 3.7:1 |
| mark | canvas on ink | 18.9:1 |
| mark | ghost on ink | 13.0:1 |
| mark | context dot on ink | 6.2:1 |
| mark | habitable green on ink | 3.8:1 |
| mark | green light on ink | 10.3:1 |

The exemptions in `theme/roles.json` give each reason, such as the ghost layer on white, which is decorative and sits under the plotted layer that carries each planet at 3:1.

## Colour is never the only signal

Each colour that carries a meaning has a second cue in shape, position or words:

- The 21 on The Census are solid white discs with a 2 px ink outline, the brightest marks inside the dark circle; the deck says "White discs: 21 rocky in-zone (0.32% of 6,470)" and the alt text gives their count by slice. Venus, Earth and Mars sit on their orbit rings as hollow white rings, distinct from the solid white discs.
- The habitable zone on The Census is a solid green gouache band on the dark ink disc, labelled "habitable zone", "too hot" and "too cold" in words where no points fall; a planet's place in or out of it is its distance from the centre star.
- The action tiers on The Shortlist carry distinct symbols and full words in the ranked table (`◉ Observe now`, `● Re-measure first`, `◌ Measure size first`, `⊘ Hold`), and on the trade-off scatter differ by BOTH marker size and fill inside `#111111` ink outlines: Observe now is large (`10`) and green (`#1A8040`), Re-measure first is medium (`3`) and dark charcoal (`#262626`), Measure size first is medium (`3`) and hollow white (`#FFFFFF`), and Hold is small (`0.5`) and light grey (`#949494`), with a direct key in the scatter's subtitle ("large: Observe now, small: Hold").
- The three TRAPPIST-1 candidates, whose zone edges are extrapolated, carry a ◇ by their name in the ranked table, as does the flag bar's label.
- On The method, rank 1 cells in the sensitivity matrix carry a filled dot (`● 1`, `● 1=`) as well as habitable green text, while excluded cells read `out` in words.
- On The method, the horizontal starlight zone strip ("Starlight ranges across the habitable zone") uses physical range position and luminance alongside hue: inside-zone ranges in habitable green (`#1A8040`) stay strictly between the solid `Hot edge` (`0`) and `Cold edge` (`1`) lines, while edge-crossing ranges in dark ink (`#111111`) physically extend past the `Hot edge` line at `0` and have higher luminance contrast, with `error given as 0` written in words beside `Kepler-62 f`.
- On The method the green overlap of the rocky and zone circles is the 21; the hero says "21 pass all three tests, as Earth does" and the sensitivity matrix tests the top picks across five rankings.

## Colour-vision run

The colour-vision simulation runs protanopia, deuteranopia and greyscale transforms on all three 1920 x 1080 page renders in `images/` into an output directory (for example `<out-dir>`):

```
uv run python checks/colour_vision.py images/the-census.png <out-dir> --name census
uv run python checks/colour_vision.py images/the-shortlist.png <out-dir> --name shortlist
uv run python checks/colour_vision.py images/the-method.png <out-dir> --name three-tests
```

Each writes `NAME.protanopia.png`, `NAME.deuteranopia.png` and `NAME.greyscale.png` in the output folder. `checks/colour_vision.py` decodes each pixel from sRGB to linear RGB, transforms it, clips it to [0, 1] and encodes it back to sRGB. Protanopia and deuteranopia multiply by the protanomaly and deuteranomaly matrices at severity 1.0 of Machado, Oliveira and Fernandes (2009), "A Physiologically-based Model for Simulation of Color Vision Deficiency", IEEE Transactions on Visualization and Computer Graphics 15(6), 1291-1298, copied from the table on the authors' page, https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html. Greyscale is the relative luminance 0.2126 R + 0.7152 G + 0.0722 B (the Rec. 709 weights), written to all three channels.

No visual uses blue (`#2A33EA`). The habitable green turns olive under protanopia and deuteranopia and mid grey in greyscale. Every image was read at full size. In all of them every meaning reads by its second cue:

| Page and meaning | What the three images show |
|---|---|
| The Census, the habitable zone | The green gouache band turns olive or mid grey over the dark ink circle and stays distinct from the fine spacing rings and light solar orbits, labelled "habitable zone", "too hot" and "too cold". |
| The Census, the 21 | The solid white discs remain the brightest marks inside the dark circle in all three, distinct from the grey context dots, the dark in-zone circles with light borders and the hollow white rings for Venus, Earth and Mars. |
| The Census, "in the zone" on the slice bar | The green in-zone rate bars turn olive or mid grey on white and read directly by their count-of-placed labels ("45 of 560" and the rest), clear of every bar under every filter. |
| The Shortlist, the action tiers in the ranked table | Each row carries its distinct symbol and written tier name (`◉ Observe now`, `● Re-measure first`, `◌ Measure size first`, `⊘ Hold`), independent of text colour. |
| The Shortlist, the action tiers on the scatter | In greyscale Observe now (`#1A8040`) and Hold (`#949494`) have similar mid-grey luminance, so marker size separates them cleanly: Observe now markers are large, Re-measure first are medium dark charcoal, Measure size first are medium hollow white, and Hold are small light grey, explained by the subtitle key ("large: Observe now, small: Hold"). |
| The Shortlist, the dossier Earth line and rank | The green dashed Earth line turns olive or light grey against the dark card and carries its "Earth" label above the bars; the rank subtitle reads "Rank 1" (and the selected rank) in words. |
| The method, the 21 | The overlap of the rocky and zone circles turns olive or mid grey and stays the one filled part of the circles; the zone card ("21 of them rocky-sized") and dark hero ("21 pass all three tests, as Earth does") name it. |
| The method, rank 1 in the sensitivity matrix | Rank 1 cells carry a filled dot (`● 1`, `● 1=`) as well as green text, and excluded cells read `out` in words. |
| The method, starlight zone strip | Inside-zone ranges turn olive or mid grey and stay strictly between the solid `Hot edge` (`0`) and `Cold edge` (`1`) lines; edge-crossing ranges stay dark ink with higher luminance contrast and physically extend past the `Hot edge` line at `0`, with `error given as 0` written in words beside `Kepler-62 f`. |

## Keyboard-only verification

Keyboard navigation was verified end-to-end against the rendered report in Power BI Desktop (Microsoft Store 2.160.1233.0) using keyboard events alone: no mouse clicks, no programmatic `focus()` calls and no DOM edits. Keys were dispatched directly to the report WebView2 over localhost remote debugging while recording `document.activeElement`, each visual container's `tab-order` and `visualsLabel-<folder>` attributes, and canvas screenshots after every focus transition.

`checks/keyboard_expected.py` defines the expected specification that the keyboard verification validates against: each page's reading order from `checks/test_report_lint.py`, its decorative layers from `checks/decorative/<page>.json`, whether it draws its background from an image (which allows one Ctrl+F6 after the page change onto it, `pane_presses_allowed`), and every table listed under `tables` in `checks/keyboard/<page>.json`, with the ranks to reach, the column that holds the rank and the planet the table's export puts at each rank. A table left `by_hand` fails the check, so no table is walked by hand. Validation via `checks/keyboard_expected.py --check` fails a page reached with an unaccounted Ctrl+F6, any page reached with two, a listed rank not walked, or a row that reads another rank. `checks/test_keyboard.py` plants each of those mistakes to verify the check itself.

The final keyboard-only verification passed with zero errors across all three pages. It opens on The Census, reaches The Shortlist and The method through the page navigator, and no page needs a Ctrl+F6 after a page change, since none draws its background from an image.

### Keys

| Keys | What they did in Desktop |
|---|---|
| Ctrl+F6 | moved between Desktop's regions; from the page as it opens: Save, the File tab, the Report view button, then the canvas, with the focus on the title |
| Tab | moved to the next visual on the canvas and wrapped round the page; it never left the canvas |
| Ctrl+Right | entered the focused visual: The Shortlist's ranked table at its first cell, the page navigator at its first button |
| ArrowRight, ArrowDown | moved one cell right or one row down in the table |
| Escape | left the table for its container |
| Tab inside the page navigator | moved to the next page's button |
| Ctrl+Enter on a navigator button | went to that page, with the focus on its canvas |

To reach a candidate row on The Shortlist from The Census: Tab to the navigator, Ctrl+Right, Tab to The Shortlist button, Ctrl+Enter, then Tab to the ranked table, Ctrl+Right and ArrowDown to the row.

### Focus sequences

Every visual that is not decorative takes the focus once, each page's Tab traversal matches its reading order, and the decorative layers come after its last real visual, as the Tab order table lists. Inside The Shortlist's 21-row ranked table (`22a00000000000000007`), keyboard navigation walks ranks 1, 6, 11, 12, 16 and 21 with visible focus confirmed on each walked cell.

### What Desktop does with the keyboard

- Tab runs from the highest `tabOrder` to the lowest, and enters a page at the highest.
- The decorative layers take the focus in editing mode. Their tab-order is negative, but Desktop's editing mode gives every visual container tabindex 0; reading view gives a negative tab-order tabindex -1. The run records these stops and checks that no layer takes the focus before a visual that is not decorative.
- Tab reaches a table only as a whole; Ctrl+Right enters it and the arrow keys then move between cells.
- Desktop's editing mode acts on a page navigator button only with Ctrl+Enter, as it does with Ctrl+click.
- When Ctrl+Enter opens a page that has a background image, Desktop puts the focus on its Report view button, and one Ctrl+F6 returns it to the page. No page of the report has one, so the run allows no press.
- In editing mode a Tab stop also selects the visual for editing: on a text box Desktop opens its formatting toolbar.
- Keys cannot raise the Planet card, which shows on hover only; a reader using keys alone reaches every candidate's rank and measurements in the ranked table on The Shortlist and the top picks in the sensitivity matrix on The method.

## Routes and clicks

Every inter-page link and cross-filtering interaction was exercised against the rendered report in Power BI Desktop. Because Desktop raises a clicked visual over any card or blank button in its box, each route was tested immediately after clicking a point in each chart on its source page: the page navigator on each page to each other page, The Census's 6,470 hero to The method, "See its rank" to The Shortlist on the planet The Census names (and, for a planet outside the 21 such as GJ 876 e, verifying that The Census stays open with a blank label), The Shortlist's definition line to The method, the zone and star cards on The method to The Census, and a sensitivity-matrix planet followed by "See its rank" to The Shortlist on that planet. Buttons take Ctrl+click in Desktop's editing view (plain click in reading view and the Power BI service), and charts take a plain click. Every route landed on the expected page and planet with no failures.

On The Census, clicking the orbit ring, discovery-method bars and habitable-zone slice bars was also verified end-to-end to confirm what each click filters and labels, that resting the pointer on one of the 21 opens its Planet card, and that following "See its rank" lands on the selected planet's dossier on The Shortlist (verified through Proxima Cen b).

## Hover cards

The Planet card shows when the pointer rests on a planet on The Census, a row of the ranked table or a point on the trade-off scatter on The Shortlist, or a cell of the sensitivity matrix on The method. `test_every_tooltip_visual_opens_its_tooltip_page` holds the bindings, and `test_tooltip_rule_fails_an_unbound_layer_a_hidden_entry_a_selector_and_a_hidden_visual` fails a copy without them. On The Census, `checks/test_census.py::test_only_the_21s_layer_opens_the_planet_card` keeps the full card to the 21; on The Shortlist the ranked table and trade-off scatter open it (`test_only_the_ranked_table_and_tradeoff_scatter_open_the_planet_card`), and on The method the sensitivity matrix alone (`test_only_the_sensitivity_matrix_carries_the_planet_card`). Keys cannot raise the card.
