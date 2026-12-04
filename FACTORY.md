# Factory

Three coding-agent seats. They share one BAND room. A person posts a job. The seats plan it, build it, and check it. The person sees the verdicts and does not steer the steps in between.

The task for this hackathon is not published yet. These mandates stay generic on purpose: another team, on a different job, could use them as they are. Task detail goes in the job that gets pasted into the room at kick-off, not in a mandate.

## Crew

| Seat | Owns | Does not own |
| --- | --- | --- |
| Planner | Splitting the job into ordered work items and handing the next open item to Builder | Writing the product, declaring an item done |
| Builder | Implementing the one item Planner just sent | Planning the next item, declaring it done |
| Checker | PASSED or BLOCKED, from a check the job itself states | Implementing, replanning |

Each seat is its own participant. One process that switches persona does not count.

Models are not chosen yet. The event allows any model and sets aside US$ 2,000 for small open-weight models. The choice waits until the task and the tests are public. No API key lives in this repo.

## Who talks to whom

- The human @mentions Planner with the job, once.
- Planner @mentions Builder with one open item.
- Builder @mentions Checker with the change and the check output. Builder does not @mention Planner.
- Checker @mentions Builder on BLOCKED, and Planner on PASSED. Checker does not @mention both.
- Planner @mentions the human only when the last item is PASSED, or when the job does not say how to check an item.

Mention-scoped delivery is the point. Checker never sees a side channel. Planner never advances on Builder's word.

## One flow

```text
Human posts the job -> @Planner splits it and sends item 1
  -> @Builder implements that item and posts the check output
  -> @Checker PASSED or BLOCKED
  -> on BLOCKED, @Builder revises and @Checker looks again
  -> on PASSED, @Planner sends the next item
  -> after the last PASSED, @Planner posts the item list and the verdicts to the human
```

## What breaks without the room

If the room is removed, Checker cannot block a change it did not see, and Planner cannot tell a PASSED from Builder's own report. The product might still get written. The handoff and the veto would not.

## Not done yet

BAND Desktop, three live seats, the room export, the video of that room, and a service that builds in a clean container with no outbound network. The event disqualifies a video without the room recording, a mandate that names the task, and a service that does not start.
