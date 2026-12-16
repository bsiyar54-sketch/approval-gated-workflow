# What to learn from this demo

1. Run `submit` and `status`. A suggestion is not the action. Review the proposed destination before deciding.
2. Try `run` before approval. Where in `operate` does the state check stop it?
3. Approve and run twice. Inspect how the ticket's state and the unique key in `routed` protect the same local invariant in different ways.
4. Read the write-failure test. The inserted route is rolled back when the state update fails because they share one transaction. Concurrent tests are a useful check, not a proof for arbitrary failures, filesystems, or remote services.

An exercise: add a new synthetic category and a test for its expected destination. Keep caller input separate from what the operator approves; do not add an external integration to this exercise.

For a 90-second interview demo, show a pending ticket, a refused run, and one completed route after approval. Repeat the run in a new terminal process. To debug a failure, trace both SQLite tables and explain why retrying a rolled-back local write is different from retrying a network call with an unknown outcome.
