# Reader read-through: content/drafts/dt-overview/staleness-chapter.md

> **Review aid, not a gate.** This report is evidence for a human judgement, never a verdict. A driver may read it back; no draft is blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's "Layer 4: the review layer".

- Draft: `content/drafts/dt-overview/staleness-chapter.md`
- Command: `python -m chitragupta.review reader content/drafts/dt-overview/staleness-chapter.md --card my-engineers --json`
- chitragupta 9.60.0

A model read this draft as each reader below. A finding is its judgement: check a
correction before you use it.

## my-engineers

Read: the whole draft. 7 wording, 1 correction.

### Corrections

- **line 43** (`feff4b4a2711`)
  > `(The first is fresh by one second; the second exceeds the report's budget by five minutes.)`

  `Read at 09:00:02 after a write at 09:00:00, s = 2 s, and the control loop's budget is B = 2 s. Staleness is only stale when s > B, so this read is fresh with no margin (0 s), not by one second. The second read is right: s = 20 min, B = 15 min, over by 5 min.`

  Instead: `(The first is fresh, with no margin: s = 2 s equals B = 2 s and is not greater than it; the second exceeds the report's budget by five minutes.)`


### Wording

- **line 12** (`c3035cf3ebad`, `digital twin`)
  > `A digital twin promises a current picture of a physical asset,`

  `New to this reader, and the chapter's first sentence uses it without saying what it is.`

  The card: `Explain at first use: digital twin`

  Instead: `A digital twin, a computer model kept in step with a real machine by the readings its sensors send, promises a current picture of a physical asset,`

- **line 15** (`2638c2122512`, `publishers`)
  > `publishers pause, clocks drift.`

  `'Publisher' is software vocabulary from publish/subscribe and is never explained.`

  The card: `Explain at first use: publish/subscribe`

  Instead: `publishers (the programs that send each new sensor reading on) pause, clocks drift.`

- **line 15** (`7182ff4506c6`, `drift`)
  > `publishers pause, clocks drift.`

  `The card lists drift as of a sensor, of a machine, or a mean wear rate; here it means a clock gaining or losing time, a further sense.`

  The card: `Say which meaning is intended: drift`

  Instead: `clocks drift (gain or lose time against true time).`

- **line 13** (`cbe12050d374`, `dashboards`)
  > `dashboards, predictions, schedules`

  `'Dashboard' is not on the card and is assumed known.`

  The card: `Loses patience when: software knowledge is assumed`

  Instead: `dashboards (screens of live readings), predictions, schedules`

- **line 5** (`fb4c753565f5`, `timestamped reading`)
  > `compute it from a timestamped reading;`

  `'Timestamp' is software vocabulary used in the objectives before it is explained; 3.2 defines the pair only later.`

  The card: `Loses patience when: software knowledge is assumed`

  Instead: `compute it from a reading stored with the time it was taken (its timestamp);`

- **line 25** (`55214f533bc2`, `reading`)
  > `Let a reading be a pair $v, t_w$: a value and the time it was written. A reader at time $t_r$ observes`

  `'Written' and 'reader' mean a program putting a value into a store and another fetching it, but the reader is never told a store sits between sensor and user. 'Reading' also shifts between the sensor value and the act of fetching it (a 'read').`

  The card: `Start from: Data: one reading on its way from a sensor to a stored table.`

  Instead: `Let a reading be a pair $v, t_w$: a value from a sensor and the time $t_w$ at which it was written into the twin's stored table. A reader, any program or person fetching that value from the table at time $t_r$, observes`

- **line 58** (`ea2a457b8424`, `Serve silently`)
  > `*Serve silently*: present the last value as current`

  `'Serve' is used in the software sense (a program handing a stored value to a requester), which the card flags for 'service' and the chapter does not explain.`

  The card: `Say which meaning is intended: service`

  Instead: `*Serve silently* (the twin hands the requesting program its stored value): present the last value as current`
