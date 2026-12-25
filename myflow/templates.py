from .schema import Graph


def template(title, form, reviewer, positive, negative):
    return Graph.model_validate({
        "title": title,
        "description": "Collect a request, review it and record the outcome in the sandbox outbox.",
        "nodes": [
            dict(id="intake", kind="form", label="Form submitted", detail=form),
            dict(id="approval", kind="approval", label=reviewer, detail="Review the submitted request"),
            dict(id="decision", kind="decision", label="Approved?", detail="Route by the recorded decision"),
            dict(id="yes", kind="notify", label=positive, detail="Notify requester"),
            dict(id="no", kind="notify", label=negative, detail="Ask for changes"),
        ],
        "edges": [
            dict(source="intake", target="approval"),
            dict(source="approval", target="decision"),
            dict(source="decision", target="yes", branch="yes"),
            dict(source="decision", target="no", branch="no"),
        ],
    })


TEMPLATES = [
    template("Event request approval", "Event request form", "Coordinator approval",
             "Send confirmation", "Send revision request"),
    template("Inventory replenishment", "Stock request form", "Stock manager approval",
             "Confirm replenishment", "Request stock details"),
    template("Club membership", "Membership application", "Committee approval",
             "Send welcome message", "Request application changes"),
    template("Invoice review", "Invoice intake form", "Finance review",
             "Record accepted invoice", "Request corrected invoice"),
    template("Meeting intake", "Meeting request form", "Host approval",
             "Confirm meeting request", "Suggest revision"),
]
