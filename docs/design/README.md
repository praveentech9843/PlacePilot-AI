# PlacePilot AI design system

The [approved dashboard](dashboard.png) is the visual reference. The React dashboard renders its own text, actions, navigation, timeline and cards. The reference stays in documentation.

## Composition

- On desktop, reserve roughly one sixth of the page for a fixed navigation rail with an ivory-to-campus transition. Place the preparation header above the eyebrow and wide photographic hero. Use a wider left column for drives and progress, with the journey and mentor on the right.
- At 1150 px and below, use a modal navigation drawer. At 850 px and below, put the journey and mentor together between the full-width drives and progress cards. At 640 px and below, use one column with the photo below the hero copy.
- Account screens pair the study photograph with a labeled form. Narrow layouts place the photo above the form. Keep inputs at 16 px and preserve visible focus, native form validation, meaningful errors and keyboard dismissal of dialogs.
- Use a real name and graduation year from the active account. The guide explains future preparation steps. Render the reviewed company and goals from the catalogue, mark the saved choice and show availability when a version is withdrawn. Keep assessment history and mentorship empty until their services exist.

## Visual tokens

| Element | Treatment |
| --- | --- |
| Canvas and cards | Warm ivory #F9F6F0, subtle white surfaces, #DBD4C6 borders |
| Hero and primary actions | Forest #0D3629, hero base #072F24, warm white text |
| Accents | Champagne #C7A363, golden hero action, muted olive active navigation |
| Typography | Locally bundled Source Serif 4 for display, DM Sans for controls and body |
| Rhythm | Hero radius about 2.45% of content width, card radius at least 16 px, desktop gaps about 1.5% of content width |
| Symbols | Lucide outline icons, custom compass and book illustration |

## Assessment surfaces

The briefing and finalized result use a wide forest banner with the study photograph on desktop and a compact forest panel on phones. The briefing groups the historical campaign and practice rules with the current server blockers. The exam removes the sidebar and photograph. Use the compass, section title, server countdown and answer progress above the current question. On desktop, place the palette alongside objective questions. Pair the coding prompt with a Python editor and put navigation below. Stack the panels at 900 px.

Use text and shape alongside color. A forest tile is answered, white is unanswered, dashed amber is unsaved, a flag marks review and a gold outline marks the current item. Every question button names its state. Show numeric marks alongside native meters only after finalization. Keep private interview notes in a separate disclosure.

## Photography

The built-in image generator used the dashboard reference to make two standalone photographs. The web app serves local JPEGs. The generation prompts are retained for future visual work.

**[Study photograph](../../apps/web/src/assets/study.jpg)**

> Use the attached dashboard only as a visual reference. Generate just the standalone photograph from the right side of the green hero at the top: a warm premium cinematic editorial 16:9 landscape photograph of the same adult Indian university student with dark tied-back hair in a forest-green sweatshirt, sitting at a wooden table writing with a pen in an open notebook with laptop to her right, afternoon side light through leafy tall library windows, blurred bookshelves and other students, plant foreground left. Match the pose, rich forest and amber sunlight, softness and crop in the reference. Place her face at 57% across and 35% down with her pen and notebook near bottom, head fully in frame. Entire canvas is edge-to-edge real photography. No text, graphics, borders, gradients, UI, logos or watermark.

**[Campus photograph](../../apps/web/src/assets/campus.jpg)**

> Generate ONLY the photograph at the bottom of the left sidebar of this reference. A tall narrow portrait photograph, 1:2, edge to edge, hazy golden afternoon in an Indian university courtyard, a handsome sunlit cream sandstone arched colonnade receding from lower left to lower right, green tree canopy entering from left near middle, rich green trees distant right and a sliver of lawn at the bottom. Like the reference leave generous plain warm ivory sky at the top, branches first appear 25 percent down on left edge, the building starts halfway down. Dreamy warm cinematic realistic photography. No people, no copy, borders, buttons, UI or illustration.
