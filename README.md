# Approval-gated ticket routing

A small Python CLI that demonstrates a common business workflow: propose where to route a ticket, let an operator approve or reject it, then record the approved routing once. All ticket data is fictional. The router is a fixed rule, not an LLM or an external service. The only simulated effect is a row in a local SQLite database.

## Try it

Requires Python 3.9+; no third-party dependencies. From this folder:

```sh
python3 workflow.py --db example.db submit DEMO-1 billing
python3 workflow.py --db example.db status DEMO-1
python3 workflow.py --db example.db run DEMO-1
python3 workflow.py --db example.db approve DEMO-1
python3 workflow.py --db example.db run DEMO-1
python3 workflow.py --db example.db run DEMO-1
python3 workflow.py --db example.db status DEMO-1
```

Start with a fresh filename or ticket ID. The first run is deliberately refused (exit 2); continue to the approval step. After approval, one run records the destination `accounts`; the retry returns `"duplicate": true`. Each command is a separate process and the state persists in the selected database. To see refusal after rejection, submit another ID, run `reject` on it, then try `run`. The other sample category, `technical`, proposes `support`.

```sh
python3 -m unittest -v
```

## How it works

`pending → approved → completed`, or `pending → rejected`.

The local operator explicitly approves the frozen category and destination already on the ticket. The CLI refuses attempts to reuse the ticket ID for a different category. SQLite serialises writers; the approval check, unique effect insert, and state update share one transaction. The tests exercise a restart across CLI processes, concurrent retries, refusal, and a simulated database write failure.

This is not authentication: anyone who can invoke the local CLI or edit the database can bypass the intended role. There is no external effect, tamper-resistant audit trail, queue service, personal data, or production deployment. The single-effect property applies only to the local database, not to email, payments, or other remote actions.

This is an AI-assisted portfolio starter. Run the demo yourself and document the changes and tests you personally complete before presenting it. See [LEARNING.md](LEARNING.md).
