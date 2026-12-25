# Demo walkthrough

The [approval walkthrough GIF](../assets/readme/approval-demo.gif) uses frames captured from a running local app in offline replay. The edit preview is prepared replay data. Approval, timeline, and outbox records come from the sandbox runtime.

## Event request

1. Open the default event request workflow and inspect its form trigger, coordinator approval, and two decision branches.
2. Enter **Add a reminder before approval** and review the proposed change. Confirm it to insert the reminder.
3. Choose **Test run**, enter a fictional campus event request, then open the waiting approval.
4. Approve it and inspect **Send confirmation** in the outbox. The other branch is skipped.
5. Run it again and choose **Request revisions** to record the alternative output.

## Verified live voice example

In reviewer mode, record or upload:

> Create a workflow called Request Intake. Start with a manual trigger. Then save a record named Received.

Review the transcript, submit it, confirm the graph, and test a run. The verified browser run used synthetic English audio passed through a simulated microphone and wrote **Received** to the local outbox. [Integration evidence](SARVAM_INTEGRATIONS.md)

## Examination decision

Ask for a pass/fail flowchart for examinations, answer **50%**, and confirm the graph. Test with 49% and 50% to see **Fail** and **Pass** respectively. This example uses the local exam template.
