# Architecture

One state machine, and one small pipeline for every state.

```text
Receiving (reads the command, ties the account to its provider)
  look      Reading | Downloading | CheckingStatus
  draft     Drafting (new) | Uploading (saved earlier) -> Verifying        Deleting (drafts only)
  send      Queueing <-> Claiming -> Sending -> Reconciling
  accounts  Connecting (new) | SigningIn (set up earlier) -> Identifying    ServingToken (for Ortie)
Failing (failures meet here, right before the answer)
Answering (one JSON answer)
```

| Place | Job |
|---|---|
| `src/main.py` | The loop over the states, and the only place that picks adapters |
| `src/machine/pipelines.py` | Which pipeline runs in which state, by the same name. After `post` it asks the gate and hands back the next state. `main.py` knows no pipeline |
| `src/machine/gate.py` | Every transition, in one table |
| `src/pipelines/<state>/flow.py` | The order of the steps: `pre`, nodes, `post` |
| `src/shared/` | Steps that several states use |
| `src/ports/` | What a pipeline may read, and what only `post` may write |
| `src/adapters/` | Everything outside: vendors, credential stores, SQLite, screen |

Rules, checked by `patternlint check`: only `post` lets something out, pipelines never call each other, no loops
outside `main.py`, and only adapters know the outside.

**A new provider** is one file in `src/adapters/providers/` and one line in `registry.py`. No state changes, because
Receiving puts a `Binding` (account and provider) in the Job and the states only pass it on.

**Two ways in, no chain.** Connecting and SigningIn both come straight from Receiving, and so do Drafting and
Uploading. Neither leads to the other: what they share is an effect (`run_sign_in`, `save_copy`), and they meet again in
the state that checks the result.

**Failing** takes every failure, from every state, and only leads to Answering. Answering itself is the one exception:
it ends the run, or a failure there would go round in circles. A send that broke off stays locked, and the next run
looks in the sent mail (Reconciling) before anything else.

**After a failure** adapters say what is known: `NotStarted` (nothing happened), `CallFailed` (the other side said no)
or `CallTimeout` (not known). Uploads settle ten minutes after a lost answer. Sends never do, because trying again
could send the same mail twice.
