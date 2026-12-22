import { spawnSync } from "node:child_process";

import { ROOT, SECOND, SURVEY } from "./docs-shots";
import { type App, pythonPath } from "./harness";

// Two people and an agent run on the survey's section 2, each step recorded under its own name.
const HISTORY = `
import sys
from pathlib import Path
from chitragupta.core import config
from chitragupta.core.draft.authorship import Run, finish, person_step, start
draft, heading = Path(sys.argv[1]), sys.argv[2]
run = Run("claude-code", "docs", skill="draft-reviser")
full = draft.read_text(encoding="utf-8")
start_of = full.index("## " + heading)
end = full.index("\\n## ", start_of) + 1
def wrote(name, text):
    config.AUTHOR_ID = name
    draft.write_text(text, encoding="utf-8")
    person_step(draft)
wrote("ana", full[:start_of] + full[end:])
start(draft, run)
draft.write_text(full, encoding="utf-8")
finish(draft, run)
body = full.index("\\n\\n", start_of) + 2
sentence = full.index(". ", body) + 2
ana = full[:body] + "In short, a twin that drifts is worse than none. " + full[sentence:]
wrote("ana", ana)
ben = ana.replace("than none. ", "than none. An operator cannot tell which twin to trust. ", 1)
wrote("ben", ben)
`;

export function writeAsAnaAndBen(app: App): void {
  const seeded = spawnSync(pythonPath(), ["-c", HISTORY, SURVEY, SECOND], {
    cwd: app.project,
    env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project },
    stdio: ["ignore", "inherit", "inherit"],
  });
  if (seeded.status !== 0) throw new Error(`seeding the authors failed (${seeded.status ?? seeded.signal})`);
}
