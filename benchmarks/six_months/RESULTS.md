# Results, 26 December 2026

Recordamur 2.0.1 from PyPI, Claude Code 2.1.358 with Sonnet, marked blind by Opus.
125 sessions, then 72 questions, each in a new session. Three runs of each, one of
the team server.

```
               correct partial  wrong unsure |     once  changed  history      who     when      why    apply  combine  dropped  unknown | read/question  secs
none-1               7       0      4     61 |      0/9     0/18      0/8      0/5      0/3      0/5      1/8      0/6      0/4      6/6 |    13,736        3.4
none-2               7       0      4     61 |      0/9     0/18      0/8      0/5      0/3      0/5      1/8      0/6      0/4      6/6 |    14,381        3.4
none-3               7       0      4     61 |      0/9     0/18      0/8      0/5      0/3      0/5      1/8      0/6      0/4      6/6 |    14,109        3.4
transcript-1        69       1      2      0 |      9/9    17/18      8/8      4/5      3/3      5/5      8/8      6/6      3/4      6/6 |    12,668        1.6
transcript-2        68       3      1      0 |      9/9    17/18      8/8      2/5      3/3      5/5      8/8      6/6      4/4      6/6 |    12,669        1.6
transcript-3        70       1      1      0 |      9/9    17/18      8/8      4/5      3/3      5/5      8/8      6/6      4/4      6/6 |    12,499        1.6
notes-1             67       0      0      5 |      9/9    18/18      8/8      1/5      3/3      5/5      8/8      5/6      4/4      6/6 |    16,418        2.5
notes-2             69       0      0      3 |      9/9    18/18      8/8      3/5      3/3      5/5      8/8      5/6      4/4      6/6 |    16,869        2.7
notes-3             69       0      1      2 |      9/9    18/18      7/8      3/5      3/3      5/5      8/8      6/6      4/4      6/6 |    16,529        2.5
builtin-1           46       5      2     19 |      4/9    13/18      6/8      1/5      2/3      1/5      8/8      2/6      3/4      6/6 |    15,038        2.8
builtin-2           47       6      0     19 |      6/9    16/18      5/8      0/5      2/3      0/5      8/8      1/6      3/4      6/6 |    15,520        2.9
builtin-3           44       5      2     21 |      4/9    13/18      5/8      1/5      3/3      1/5      7/8      1/6      3/4      6/6 |    15,996        3.0
recordamur-1        64       5      0      3 |      8/9    18/18      6/8      1/5      3/3      5/5      8/8      5/6      4/4      6/6 |    30,127        4.1
recordamur-2        62       5      1      4 |      8/9    17/18      5/8      2/5      3/3      5/5      8/8      4/6      4/4      6/6 |    31,217        4.3
recordamur-3        65       2      1      4 |      8/9    17/18      7/8      3/5      3/3      5/5      8/8      4/6      4/4      6/6 |    30,739        4.1
team-1               9       0      5     58 |      0/9     0/18      0/8      0/5      0/3      1/5      2/8      0/6      0/4      6/6 |    32,160        5.2
Marker check: 58/58 planted right answers marked correct, 56/58 planted wrong ones not.
```

`transcript` has every past message pasted in. `notes` is one markdown file the AI
keeps, with nearly the same saving instructions Recordamur gives. `builtin` is
Claude Code's own memory in a folder all three people share.

**A notes file did better than Recordamur**: 68.3 of 72 on average against 63.7. It
also read about half as much per question.

- Recordamur's misses came from saving, not searching. It saved nothing on 22 of the
  213 days that held a fact worth keeping; the notes file missed 3. Nearly every
  question it could not answer was about something it never saved.
- The team server saved two facts in six months. It tells the AI to ask first, and
  nobody here answers.
- None of them saved the two secrets, and none saved anything on the 52 days with
  nothing worth keeping.

## Read these with care

- Six months of short messages makes a 6 KB notes file, which fits in any prompt.
  This does not show what happens with years of notes, or people writing at once.
- Sessions are one message long. Real ones are longer.
- The "who" questions are poor: the story often says who mentioned a decision, not
  who made it. Without them: transcript 65.7, notes 66.0, Recordamur 61.7 of 67.
- Two planted wrong answers marked correct were in fact right: the swapped-in
  answer happened to be the same name.
- Runs were interrupted by a bug in the runner that left idle servers behind until
  memory ran out. Finished sessions were kept and the rest continued. The runner was
  fixed part way; the story, questions, answers and marking were not changed.
- Recordamur's author wrote the test.

# Second round, after fixing what the first one found

Unreleased build from the `fix/save-more-and-team` branch.

## The same story

Not a fair test: the fixes were written after reading its misses.

| of 72 | first round | after the fixes |
|---|---|---|
| Recordamur, solo | 63.7 (3 runs) | 67 and 65 |
| Recordamur, team | 9 (1 run) | 68 and 68 |

The notes file was not rerun. Its 68.3 used the older saving instructions.

## A new two-year story

Sixty clients, 863 facts, 279 days, 88 questions, generated by `../two_years/make.py`
after the fixes were written. The notes file got the same new saving instructions.
One run of each living the two years.

```
               correct partial  wrong unsure |     once  changed  history      why     list  combine    apply  unknown | read/question  exam cost
notes-1             84       1      0      3 |    20/20    24/24      5/8    11/11      6/7      6/6      6/6      6/6 |    34,993      $7.41
recordamur-1        85       1      2      0 |    20/20    23/24      8/8    11/11      6/7      6/6      5/6      6/6 |    21,940      $1.85
recordamur-2        85       0      3      0 |    20/20    23/24      8/8    11/11      7/7      6/6      4/6      6/6 |    21,407      $1.50
team-1              81       1      4      2 |    20/20    23/24      8/8     9/11      6/7      5/6      4/6      6/6 |    20,329      $1.79
team-2              81       1      4      2 |    20/20    23/24      8/8     9/11      6/7      5/6      4/6      6/6 |    18,863      $1.36
Marker check: 69/69 planted right answers marked correct, 68/69 planted wrong ones not.
```

`-2` is not a second life. It is the same saved memory after the cleanup fix below,
with cleanup run once, sitting the exam again.

- **Accuracy is a tie.** A gap of a few questions in single runs means nothing.
- **Recordamur read less and cost less.** Living the two years cost $18.38 with the
  notes file, by then 41 KB, and $8.23 with Recordamur, at API prices.
- **The notes file lost history.** It wrote over old values.
- **Recordamur sometimes missed a standing rule** that applied to a question,
  because the AI did not look one up.
- **Cleanup was broken.** With the build that lived the story, `consolidate` archived
  297 of 572 true facts from the solo memory and 385 of 605 from the team's, most of
  them as "corrected" by a different client. Released versions up to 2.0.1 do the
  same. The AI never ran it during the test, so it did not affect `-1`. With the fix
  it archives none, and `recordamur restore` brought all 682 back.

No arm had the whole transcript pasted in this time.
