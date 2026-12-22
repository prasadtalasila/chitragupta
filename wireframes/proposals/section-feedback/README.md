# Feedback on one section (#1483)

The real webapp at 9.34.0 on the sample project, with a mock Feedback card type added. The comments and the agent's turn are made up; the other card types are the sample's own. The model and effort control sits beside Send: a button until the first prompt is sent, then plain text, because a conversation's model is fixed once it starts. Sources: `wireframes/src/section-feedback/`.

| Picture | What it shows |
| --- | --- |
| `01-ask-section` | **Feedback…** beside Save. The section is preset to the one holding the cursor |
| `02-ask-with-prompt` | The optional prompt, in the person's own words |
| `03-prompt-ready` | The request in the agent box. Nothing is sent until Send is pressed |
| `04-comments` | Comments beside their sentences, one rewrite open |
| `05-dropped-citation` | A rewrite that drops a citation carries a warning |
| `06-accepted` | After Accept: the text has changed but is not saved. Feedback… waits for a Save |
| `07-with-other-cards` | Feedback cards grouped with the other card types |
| `08-filters` | Feedback in the Filters menu |
| `09-narrow` | A 620 px window: the cards sit under the text |
