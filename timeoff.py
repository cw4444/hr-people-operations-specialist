from datetime import date, timedelta
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box
import database
import employees as emp_module

console = Console()

LEAVE_TYPES = {"1": "annual", "2": "sick", "3": "other"}

def _header(title):
    console.clear()
    console.print(Panel(f"[bold cyan]{title}[/bold cyan]", box=box.ROUNDED, border_style="cyan"))

def _pause():
    console.input("\n[dim]Press Enter to continue...[/dim]")

def _working_days(start: date, end: date) -> int:
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)
    return days

def _get_balance(emp_id):
    with database.get_conn() as conn:
        return conn.execute(
            "SELECT * FROM time_off_balances WHERE employee_id = ?", (emp_id,)
        ).fetchone()

def view_balance(emp):
    bal = _get_balance(emp["id"])
    if not bal:
        console.print("[yellow]No balance record found for this employee.[/yellow]")
        return

    annual_remaining = bal["annual_total"] - bal["annual_used"]
    sick_remaining = bal["sick_total"] - bal["sick_used"]

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("Leave Type")
    table.add_column("Total Days", justify="right")
    table.add_column("Used", justify="right")
    table.add_column("Remaining", justify="right")

    table.add_row(
        "Annual Leave",
        str(bal["annual_total"]),
        str(bal["annual_used"]),
        f"[{'green' if annual_remaining > 5 else 'yellow' if annual_remaining > 0 else 'red'}]{annual_remaining}[/]"
    )
    table.add_row(
        "Sick Leave",
        str(bal["sick_total"]),
        str(bal["sick_used"]),
        f"[{'green' if sick_remaining > 3 else 'yellow' if sick_remaining > 0 else 'red'}]{sick_remaining}[/]"
    )

    console.print(f"\n[bold]{emp['first_name']} {emp['last_name']}[/bold] — Leave Balances\n")
    console.print(table)

def submit_request(emp):
    bal = _get_balance(emp["id"])
    if not bal:
        console.print("[red]No balance record found. Has this employee been properly added?[/red]")
        _pause()
        return

    console.print(f"\nSubmitting leave request for [bold]{emp['first_name']} {emp['last_name']}[/bold]\n")
    console.print(" [1] Annual Leave")
    console.print(" [2] Sick Leave")
    console.print(" [3] Other\n")
    type_choice = Prompt.ask("Leave type", default="1").strip()
    leave_type = LEAVE_TYPES.get(type_choice, "annual")

    start_str = Prompt.ask("Start date (YYYY-MM-DD)")
    end_str = Prompt.ask("End date (YYYY-MM-DD)")
    reason = Prompt.ask("Reason / notes (optional)", default="").strip()

    try:
        start_d = date.fromisoformat(start_str)
        end_d = date.fromisoformat(end_str)
    except ValueError:
        console.print("[red]Invalid date format. Use YYYY-MM-DD.[/red]")
        _pause()
        return

    if end_d < start_d:
        console.print("[red]End date cannot be before start date.[/red]")
        _pause()
        return

    days = _working_days(start_d, end_d)
    if days == 0:
        console.print("[yellow]No working days in that range (weekend/same-day?).[/yellow]")
        _pause()
        return

    if leave_type == "annual":
        remaining = bal["annual_total"] - bal["annual_used"]
        if days > remaining:
            console.print(f"[red]Insufficient annual leave balance. Requested {days} days, but only {remaining} remaining.[/red]")
            _pause()
            return

    console.print(f"\n  Type:       {leave_type.title()}")
    console.print(f"  From:       {start_str}")
    console.print(f"  To:         {end_str}")
    console.print(f"  Working days: {days}")
    if reason:
        console.print(f"  Reason:     {reason}")

    if not Confirm.ask("\nSubmit this request?"):
        return

    with database.get_conn() as conn:
        conn.execute(
            """INSERT INTO time_off_requests
               (employee_id, type, start_date, end_date, days, reason, status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
            (emp["id"], leave_type, start_str, end_str, days, reason or None)
        )

    console.print(f"\n[green]✓ Request submitted ({days} working days). Pending approval.[/green]")

def review_requests():
    with database.get_conn() as conn:
        requests = conn.execute("""
            SELECT r.*, e.first_name, e.last_name
            FROM time_off_requests r
            JOIN employees e ON r.employee_id = e.id
            WHERE r.status = 'pending'
            ORDER BY r.requested_at
        """).fetchall()

    if not requests:
        console.print("\n[green]No pending time-off requests.[/green]")
        _pause()
        return

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Employee")
    table.add_column("Type", width=8)
    table.add_column("From", width=12)
    table.add_column("To", width=12)
    table.add_column("Days", justify="right", width=5)
    table.add_column("Reason")
    table.add_column("Submitted", width=12)

    for i, r in enumerate(requests, 1):
        table.add_row(
            str(i),
            f"{r['first_name']} {r['last_name']}",
            r["type"].title(),
            r["start_date"], r["end_date"],
            str(r["days"]),
            r["reason"] or "—",
            r["requested_at"][:10] if r["requested_at"] else "—"
        )

    console.print(f"\n[bold]Pending Requests ({len(requests)})[/bold]\n")
    console.print(table)

    choice = Prompt.ask("\nEnter request number to approve/deny (or 0 to skip)", default="0")
    try:
        idx = int(choice) - 1
        if not (0 <= idx < len(requests)):
            return
    except ValueError:
        return

    req = requests[idx]
    action = Prompt.ask(f"[A]pprove or [D]eny request #{idx+1}?", choices=["a", "d", "A", "D"])

    if action.lower() == "a":
        with database.get_conn() as conn:
            conn.execute(
                "UPDATE time_off_requests SET status = 'approved', reviewed_at = date('now') WHERE id = ?",
                (req["id"],)
            )
            if req["type"] == "annual":
                conn.execute(
                    "UPDATE time_off_balances SET annual_used = annual_used + ? WHERE employee_id = ?",
                    (req["days"], req["employee_id"])
                )
            elif req["type"] == "sick":
                conn.execute(
                    "UPDATE time_off_balances SET sick_used = sick_used + ? WHERE employee_id = ?",
                    (req["days"], req["employee_id"])
                )
        console.print(f"[green]✓ Approved. {req['days']} day(s) deducted from {req['first_name']}'s balance.[/green]")
    else:
        with database.get_conn() as conn:
            conn.execute(
                "UPDATE time_off_requests SET status = 'denied', reviewed_at = date('now') WHERE id = ?",
                (req["id"],)
            )
        console.print(f"[yellow]Request denied.[/yellow]")

def view_history(emp):
    with database.get_conn() as conn:
        requests = conn.execute(
            "SELECT * FROM time_off_requests WHERE employee_id = ? ORDER BY start_date DESC",
            (emp["id"],)
        ).fetchall()

    if not requests:
        console.print(f"\n[yellow]No leave history for {emp['first_name']}.[/yellow]")
        return

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("Type", width=8)
    table.add_column("From", width=12)
    table.add_column("To", width=12)
    table.add_column("Days", justify="right", width=5)
    table.add_column("Status", width=10)
    table.add_column("Reason")

    status_colours = {"pending": "yellow", "approved": "green", "denied": "red"}

    for r in requests:
        colour = status_colours.get(r["status"], "white")
        table.add_row(
            r["type"].title(),
            r["start_date"], r["end_date"],
            str(r["days"]),
            f"[{colour}]{r['status']}[/{colour}]",
            r["reason"] or "—"
        )

    console.print(f"\n[bold]{emp['first_name']} {emp['last_name']}[/bold] — Leave History\n")
    console.print(table)

def menu():
    while True:
        _header("Time-Off Management")
        console.print(" [1] Submit leave request")
        console.print(" [2] Review pending requests (approve / deny)")
        console.print(" [3] View leave balance for an employee")
        console.print(" [4] View leave history for an employee")
        console.print(" [0] Back\n")

        choice = console.input("[bold]> [/bold]").strip()

        if choice == "1":
            _header("Submit Leave Request")
            emp = emp_module.pick_employee("Select employee")
            if emp:
                submit_request(emp)
            _pause()

        elif choice == "2":
            _header("Pending Leave Requests")
            review_requests()
            _pause()

        elif choice == "3":
            _header("Leave Balance")
            emp = emp_module.pick_employee("Select employee")
            if emp:
                view_balance(emp)
            _pause()

        elif choice == "4":
            _header("Leave History")
            emp = emp_module.pick_employee("Select employee", status_filter=None)
            if emp:
                view_history(emp)
            _pause()

        elif choice == "0":
            break
