import csv
import os
from datetime import date, timedelta
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Confirm
from rich import box
import database

console = Console()

EXPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")

def _header(title):
    console.clear()
    console.print(Panel(f"[bold cyan]{title}[/bold cyan]", box=box.ROUNDED, border_style="cyan"))

def _pause():
    console.input("\n[dim]Press Enter to continue...[/dim]")

def _ensure_export_dir():
    os.makedirs(EXPORT_DIR, exist_ok=True)

def headcount_report():
    with database.get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM employees WHERE status != 'inactive'").fetchone()[0]
        active = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'active'").fetchone()[0]
        onboarding = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'onboarding'").fetchone()[0]
        offboarding = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'offboarding'").fetchone()[0]
        by_dept = conn.execute("""
            SELECT department, COUNT(*) as count
            FROM employees WHERE status != 'inactive'
            GROUP BY department ORDER BY count DESC
        """).fetchall()

    console.print(f"\n[bold]Headcount Report[/bold] — {date.today()}\n")

    summary = Table(box=box.SIMPLE, show_header=False)
    summary.add_column("Metric", style="bold")
    summary.add_column("Count", justify="right")
    summary.add_row("Total headcount", str(total))
    summary.add_row("  Active", f"[green]{active}[/green]")
    summary.add_row("  In onboarding", f"[yellow]{onboarding}[/yellow]")
    summary.add_row("  In offboarding", f"[orange3]{offboarding}[/orange3]")
    console.print(summary)

    if by_dept:
        console.print("\n[bold]By Department[/bold]\n")
        dept_table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
        dept_table.add_column("Department")
        dept_table.add_column("Headcount", justify="right")
        for row in by_dept:
            dept_table.add_row(row["department"] or "Unassigned", str(row["count"]))
        console.print(dept_table)

def new_starters_report():
    thirty_days_ago = (date.today() - timedelta(days=30)).isoformat()
    with database.get_conn() as conn:
        starters = conn.execute("""
            SELECT first_name, last_name, role, department, manager, start_date
            FROM employees
            WHERE start_date >= ?
            ORDER BY start_date DESC
        """, (thirty_days_ago,)).fetchall()

    console.print(f"\n[bold]New Starters — Last 30 Days[/bold]\n")

    if not starters:
        console.print("[yellow]No new starters in the last 30 days.[/yellow]")
        return

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Role")
    table.add_column("Department")
    table.add_column("Manager")
    table.add_column("Start Date")

    for s in starters:
        table.add_row(
            f"{s['first_name']} {s['last_name']}",
            s["role"] or "—", s["department"] or "—",
            s["manager"] or "—", s["start_date"] or "—"
        )

    console.print(table)
    console.print(f"\n[dim]{len(starters)} new starter(s) in the last 30 days.[/dim]")

def timeoff_report():
    with database.get_conn() as conn:
        pending = conn.execute(
            "SELECT COUNT(*) FROM time_off_requests WHERE status = 'pending'"
        ).fetchone()[0]
        approved_this_month = conn.execute("""
            SELECT COUNT(*) FROM time_off_requests
            WHERE status = 'approved' AND start_date >= date('now', 'start of month')
        """).fetchone()[0]
        top_balances = conn.execute("""
            SELECT e.first_name, e.last_name, e.department,
                   b.annual_total, b.annual_used, (b.annual_total - b.annual_used) AS remaining
            FROM time_off_balances b
            JOIN employees e ON b.employee_id = e.id
            WHERE e.status = 'active'
            ORDER BY remaining ASC
            LIMIT 10
        """).fetchall()

    console.print(f"\n[bold]Time-Off Report[/bold] — {date.today()}\n")

    summary = Table(box=box.SIMPLE, show_header=False)
    summary.add_column("Metric", style="bold")
    summary.add_column("", justify="right")
    summary.add_row("Pending requests", f"[yellow]{pending}[/yellow]")
    summary.add_row("Approved this month", str(approved_this_month))
    console.print(summary)

    if top_balances:
        console.print("\n[bold]Annual Leave Balances (lowest remaining first)[/bold]\n")
        table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
        table.add_column("Name")
        table.add_column("Department")
        table.add_column("Total", justify="right")
        table.add_column("Used", justify="right")
        table.add_column("Remaining", justify="right")

        for b in top_balances:
            remaining = b["remaining"]
            colour = "green" if remaining > 10 else "yellow" if remaining > 5 else "red"
            table.add_row(
                f"{b['first_name']} {b['last_name']}",
                b["department"] or "—",
                str(b["annual_total"]),
                str(b["annual_used"]),
                f"[{colour}]{remaining}[/{colour}]"
            )
        console.print(table)

def onboarding_pipeline_report():
    with database.get_conn() as conn:
        employees_in_pipeline = conn.execute("""
            SELECT e.id, e.first_name, e.last_name, e.start_date,
                   COUNT(t.id) AS total_tasks,
                   SUM(t.completed) AS done_tasks
            FROM employees e
            JOIN onboarding_tasks t ON e.id = t.employee_id
            WHERE e.status = 'onboarding'
            GROUP BY e.id
        """).fetchall()

    console.print(f"\n[bold]Onboarding Pipeline[/bold]\n")

    if not employees_in_pipeline:
        console.print("[yellow]No employees currently in onboarding.[/yellow]")
        return

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("Name")
    table.add_column("Start Date")
    table.add_column("Progress")
    table.add_column("Tasks Done", justify="right")

    for e in employees_in_pipeline:
        total = e["total_tasks"] or 0
        done = e["done_tasks"] or 0
        pct = int((done / total) * 100) if total > 0 else 0
        bar = ("█" * (pct // 10)).ljust(10, "░")
        colour = "green" if pct >= 80 else "yellow" if pct >= 40 else "red"
        table.add_row(
            f"{e['first_name']} {e['last_name']}",
            e["start_date"] or "—",
            f"[{colour}]{bar} {pct}%[/{colour}]",
            f"{done}/{total}"
        )

    console.print(table)

def export_employee_csv():
    _ensure_export_dir()
    with database.get_conn() as conn:
        employees = conn.execute(
            "SELECT * FROM employees ORDER BY last_name, first_name"
        ).fetchall()

    filename = os.path.join(EXPORT_DIR, f"employees_{date.today().isoformat()}.csv")
    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "First Name", "Last Name", "Email", "Department", "Role", "Manager", "Start Date", "End Date", "Status"])
        for e in employees:
            writer.writerow([e["id"], e["first_name"], e["last_name"], e["email"],
                             e["department"], e["role"], e["manager"],
                             e["start_date"], e["end_date"], e["status"]])

    console.print(f"\n[green]✓ Exported {len(employees)} employees to:[/green]")
    console.print(f"  [cyan]{filename}[/cyan]")

def export_timeoff_csv():
    _ensure_export_dir()
    with database.get_conn() as conn:
        requests = conn.execute("""
            SELECT e.first_name, e.last_name, e.department, r.*
            FROM time_off_requests r
            JOIN employees e ON r.employee_id = e.id
            ORDER BY r.start_date DESC
        """).fetchall()

    filename = os.path.join(EXPORT_DIR, f"timeoff_{date.today().isoformat()}.csv")
    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["First Name", "Last Name", "Department", "Type", "Start", "End", "Days", "Reason", "Status", "Requested", "Reviewed"])
        for r in requests:
            writer.writerow([r["first_name"], r["last_name"], r["department"],
                             r["type"], r["start_date"], r["end_date"], r["days"],
                             r["reason"], r["status"], r["requested_at"], r["reviewed_at"]])

    console.print(f"\n[green]✓ Exported {len(requests)} time-off records to:[/green]")
    console.print(f"  [cyan]{filename}[/cyan]")

def menu():
    while True:
        _header("HR Reports")
        console.print(" [1] Headcount by department")
        console.print(" [2] New starters (last 30 days)")
        console.print(" [3] Time-off summary")
        console.print(" [4] Onboarding pipeline")
        console.print(" [5] Export employee records to CSV")
        console.print(" [6] Export time-off records to CSV")
        console.print(" [0] Back\n")

        choice = console.input("[bold]> [/bold]").strip()

        if choice == "1":
            _header("Headcount Report")
            headcount_report()
            _pause()
        elif choice == "2":
            _header("New Starters Report")
            new_starters_report()
            _pause()
        elif choice == "3":
            _header("Time-Off Report")
            timeoff_report()
            _pause()
        elif choice == "4":
            _header("Onboarding Pipeline")
            onboarding_pipeline_report()
            _pause()
        elif choice == "5":
            _header("Export Employee Records")
            export_employee_csv()
            _pause()
        elif choice == "6":
            _header("Export Time-Off Records")
            export_timeoff_csv()
            _pause()
        elif choice == "0":
            break
