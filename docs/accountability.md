# Accountability layer

**State.** One JSON store (`data/state.json`): messages, judgments, routes,
actions, audit log. Inspectable with any text editor; nothing lives only in
memory.

**Sources.** Every judgment carries provenance: the signals that produced
the risk score are listed on the judgment itself and shown to the guardian
in the console ("display_name_spoof +0.55; payment_request +0.22 ...").
Sender provenance (known number / spoofed display name / bank shortcode) is
checked before content, because who speaks decides more than what is said.

**Permissions.** Codified in `policy.py`: one automatic action (`allow`),
four human-only actions, four never-actions with no code path. The
permission check runs between every decision and every side effect; the
executor cannot be reached without passing it.

**Confidence policy.** A judgment knows when it does not know: no matching
signals or an unfamiliar language mix pulls confidence down, and below 0.60
nothing routes itself. The floor, the bands and the escalation threshold are
named constants a family can tune, not weights buried in a model.

**Human handoff.** Held messages and staged actions appear in one queue with
the evidence attached. The guardian approves, rejects or releases with one
tap. Escalations are raised on consequence × confidence divergence, not on
volume.

**Undo path.** Quarantine is protective and instant but always reversible
("Release to parent"); the audit log is append-only, so a wrong release is
itself visible and correctable; purges never happen without approval; the
kill switch halts the agent mid-feed and every refusal is itself audited.

**The executor rail is simulated and labeled.** `[SIMULATED RAIL]` appears in
every execution audit line. Deploying on a real phone means swapping the
executor behind the same interface; the permission check stands either way.
