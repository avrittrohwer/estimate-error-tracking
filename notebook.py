# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "aiohttp==3.13.2",
#     "altair==5.5.0",
#     "gql==4.0.0",
#     "marimo",
#     "polars==1.35.1",
# ]
# ///

import marimo

__generated_with = "0.19.9"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import os
    import polars
    import altair
    import datetime

    import gql
    import gql.transport.aiohttp

    import textwrap
    import pprint

    return altair, datetime, gql, mo, os, polars, pprint, textwrap


@app.cell
def _(gql, os):
    client = gql.Client(
        transport=gql.transport.aiohttp.AIOHTTPTransport(
            url="https://api.github.com/graphql",
            headers={"Authorization": f"bearer {os.getenv('GITHUB_TOKEN')}"},
        )
    )
    return (client,)


@app.cell
async def _(client, datetime, gql, pprint, textwrap):
    async with client as session:
        result = await session.execute(
            gql.gql(
                textwrap.dedent("""
                query {
                  organization(login: "bloom-housing") {
                    projectV2(number: 5) {
                      # Docs on the search syntax:
                      # https://docs.github.com/en/issues/planning-and-tracking-with-projects/customizing-views-in-your-project/filtering-projects
                      items(query: "status:'In progress','Done','In review'") {
                        nodes {
                          createdAt
                          estimate_days: fieldValueByName(name: "Estimate (days)") {
                            ... on ProjectV2ItemFieldNumberValue {
                                number
                            }
                          }
                          content {
                            ... on Issue {
                              number
                              title
                              closedAt
                              timelineItems(
                                itemTypes: [PROJECT_V2_ITEM_STATUS_CHANGED_EVENT],
                                last: 250 # max, issues should have less status updates then this
                              ) {
                                nodes {
                                  ... on ProjectV2ItemStatusChangedEvent {
                                    updatedAt: createdAt
                                    status
                                  }
                                }
                              }
                            }
                          }
                        }
                      }
                    }
                  }
                }
                """)
            )
        )
    pprint.pprint(result)
    last_queried = datetime.datetime.now(datetime.UTC)
    return last_queried, result


@app.cell
def _(datetime, last_queried, polars, result):
    def dt(iso_date):
        return datetime.datetime.fromisoformat(iso_date)


    # def days(diff: datetime.timedelta):
    #     # Always return at least 1 day, even if the actual time difference is less than a day.
    #     return max(1, diff.days)

    OOO_RANGES = [
        (datetime.date(2025, 12, 22), datetime.date(2026, 1, 1)),
    ]

    # Thanks claude!
    def working_days(start: datetime.datetime, end: datetime.datetime) -> int:
        """Count Mon-Thu working days between start and end (inclusive), excluding OOO."""
        count = 0
        current = start.date()
        end_date = end.date()
        while current <= end_date:
            if current.weekday() < 4 and not any(
                ooo_start <= current <= ooo_end for ooo_start, ooo_end in OOO_RANGES
            ):
                count += 1
            current += datetime.timedelta(days=1)
        return max(1, count)


    class Status:
        IN_PROGRESS = "In progress"
        BACKLOG = "Backlog"
        DONE = "Done"
        IN_REVIEW = "In review"

    # Thanks claude!
    def first_started(node):
        statuses = node["content"]["timelineItems"]["nodes"]
        statuses.sort(key=lambda obj: dt(obj["updatedAt"]))
        for s in statuses:
            if s["status"] == Status.IN_PROGRESS:
                return dt(s["updatedAt"])
        return None


    def issue_duration(node, current_time):
        statuses = node["content"]["timelineItems"]["nodes"]

        # If the issue never transitions to in progress or in review,
        # just use creation and close times
        has_in_progress = False
        for s in statuses:
            if (
                s["status"] == Status.IN_PROGRESS
                or s["status"] == Status.IN_REVIEW
            ):
                has_in_progress = True
                break
        if not has_in_progress:
            return working_days(dt(node["createdAt"]), dt(node["content"]["closedAt"]))

        # Otherwise, return the time the issue spend in in progress or in review status.
        statuses.sort(key=lambda obj: dt(obj["updatedAt"]))

        currently_working = False
        current_work_start = None
        worked_days = 0
        issue_closed = False
        for s in statuses:
            if (
                s["status"] == Status.IN_PROGRESS
                or s["status"] == Status.IN_REVIEW
            ):
                if currently_working:
                    continue

                issue_closed = False
                currently_working = True
                current_work_start = dt(s["updatedAt"])
                continue

            if currently_working and (
                s["status"] == Status.BACKLOG or s["status"] == Status.DONE
            ):
                issue_closed = True
                worked_days += working_days(current_work_start, dt(s["updatedAt"]))
                currently_working = False
                current_work_start = None

        if not issue_closed:
            worked_days += working_days(current_work_start, current_time)
        return worked_days


    def error(est, actual):
        return round((est - actual) / actual, 2)


    data = []
    for node in result["organization"]["projectV2"]["items"]["nodes"]:
        if len(node["content"]) == 0:
            # filter out nodes that are not issues.
            continue

        title = node["content"]["title"]
        url = f"https://github.com/bloom-housing/bloom/issues/{node['content']['number']}"
        estimate = None
        if node["estimate_days"] is not None:
            estimate = node["estimate_days"]["number"]
        actual = issue_duration(node, last_queried)
        started = first_started(node)
        closed = datetime.datetime.today() + datetime.timedelta(days=1)
        if node["content"]["closedAt"] is not None:
            closed = dt(node["content"]["closedAt"])
        err = error(estimate, actual) if estimate else None
        est_accounted_for = 1+err if estimate else None
        data.append(
            [
                title,
                url,
                last_queried,
                started,
                closed,
                estimate,
                actual,
                err,
                est_accounted_for,
            ]
        )


    df = polars.DataFrame(
        schema={
            "title": polars.String,
            "url": polars.String,
            "data_freshness": polars.Datetime,
            "started_at": polars.Datetime,
            "closed_at": polars.Datetime,
            "estimate_days": polars.Float32,
            "actual_days": polars.Float32,
            "error": polars.Float32,
            "est_accounted_for": polars.Float32,
        },
        data=data,
        orient="row",
    )
    return (df,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    All issues, sorted by closed date ascending. Issues that have not been closed yet show a closed date of tomorrow:
    """)
    return


@app.cell
def _(df):
    df.sort(by="closed_at")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    Issues that do not have estimates:
    """)
    return


@app.cell
def _(df, polars):
    df.filter(polars.col("estimate_days").is_null())
    return


@app.cell
def _(altair, datetime, df, mo):
    c = altair.Chart(df).properties(
        title={
            "text": "Issue estimation error. Vertical line is the time of analysis. Issues to the right are still open.",
            "subtitle": "positive: over-estimation, negative: under-estimation",
        }
    )
    marks = c.mark_circle(size=88).encode(
        x=altair.X("closed_at:T"),
        y=altair.Y("error:Q", axis=altair.Axis(format="%")),
        tooltip=["title", "estimate_days", "actual_days", altair.Tooltip("error", format=".1%")]
    )
    err_line = c.mark_rule(strokeDash=[2, 2]).encode(y=altair.datum(0))
    not_closed_line = c.mark_rule(strokeDash=[2,2]).encode(x=altair.datum(datetime.datetime.today()))
    mo.ui.altair_chart(err_line + not_closed_line + marks)
    return (c,)


@app.cell
def _(altair, c, datetime, df, mo):
    c2 = altair.Chart(df).properties(
        title={
            "text": "Issue estimation accounted for % of actual time to complete. Vertical line is the time of analysis. Issues to the right are still open.",
            "subtitle": "Above 100%: over-estimation, Below 100%: under-estimation",
        }
    )
    marks2 = c.mark_circle(size=88).encode(
        x=altair.X("closed_at:T"),
        y=altair.Y("est_accounted_for:Q", axis=altair.Axis(format="%")),
        tooltip=["title", "estimate_days", "actual_days", altair.Tooltip("est_accounted_for", format=".1%")]
    )
    err_line2 = c.mark_rule(strokeDash=[2, 2]).encode(y=altair.datum(1))
    not_closed_line2 = c.mark_rule(strokeDash=[2,2]).encode(x=altair.datum(datetime.datetime.today()))
    mo.ui.altair_chart(err_line2 + not_closed_line2 + marks2)
    return


if __name__ == "__main__":
    app.run()
