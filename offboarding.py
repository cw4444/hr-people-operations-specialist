from datetime import date, timedelta
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box
import database
import employees as emp_module

console = Console()

# (category, task, days_relative_to_end, assigned_to)
# negative = N working days BEFORE end date, 0 = on last day, positive = after
TASK_TEMPLATES = [
    ("Admin",      "Acknowledge resignation formally in writing",           -20, "HR"),
    ("Finance",    "Calculate final pay, bonuses, and unused holiday",      -15, "Finance"),
    ("Management", "Create and agree knowledge transfer plan",              -15, "Manager"),
    ("IT",         "Prepare account and system deactivation schedule",      -14, "IT"),
    ("Management", "Begin knowledge transfer sessions",                     -10, "Manager"),
    ("Admin",      "Notify relevant benefits providers of leaving date",     -7, "HR"),
    ("Admin",      "Schedule exit interview",                                -7, "HR"),
    ("Finance",    "Process final expenses claim",                           -5, "Finance"),
    ("Management", "Handover of ongoing projects and responsibilities",      -3, "Manager"),
    ("Admin",      "Collect and return company equipment checklist",         -1, "HR"),
    ("Admin",      "Conduct exit interview",                                  0, "HR"),
    ("IT",         "Revoke all system access and disable accounts",           0, "IT"),
    ("IT",         "Retrieve laptop, phone, and all company equipment",       0, "IT"),
    ("IT",         "Set up email auto-reply and forwarding",                  0, "IT"),
    ("Admin",      "Send reference policy and what to expect next",           0, "HR"),
    ("Finance",    "Remove from payroll and cancel benefits",                 0, "Finance"),
    ("Admin",      "Archive employee records and update HR system",           1, "HR"),
]

def _header(title):
    console.clear()
    console.print(Panel(f"[bold cyan]{title}[/bold cyan]", box=box.ROUNDED, border_style="cyan"))

def _pause():
    console.input("\n[dim]Press Enter to continue...[/dim]")

def _add_working_days(start: date, days: int) -> date:
    if days == 0:
        return start
    direction = 1 if days > 0 else -1
    current = start
    remaining = abs(days)
    while remaining > 0:
        current += timedelta(days=direction)
        if current.weekday() < 5:
            remaining -= 1
    return current

def start_offboarding(emp):
    if emp["status"] == "offboarding":
        console.print(f"[yellow]{emp['first_name']} is already in the offboarding process.[/yellow]")
        _pause()
        return

    console.print(f"\nStarting offboarding for [bold]{emp['first_name']} {emp['last_name']}[/bold].\n")
    end_date_str = Prompt.ask("Last working day (YYYY-MM-DD)")

    try:
        end_date = date.fromisoformat(end_date_str)
    except ValueError:
        console.print("[red]Invalid date format. Use YYYY-MM-DD.[/red]")
        _pause()
        return

    if not Confirm.ask(f"\nConfirm: {emp['first_name']} {emp['last_name']}'s last day is {end_date_str}?"):
        return

    with database.get_conn() as conn:
        conn.execute(
            "UPDATE employees SET status = 'offboarding', end_date = ? WHERE id = ?",
            (end_date_str, emp["id"])
        )

        existing = conn.execute(
            "SELECT COUNT(*) FROM offboarding_tasks WHERE employee_id = ?", (emp["id"],)
        ).fetchone()[0]
        if existing > 0:
            conn.execute("DELETE FROM offboarding_tasks WHERE employee_id = ?", (emp["id"],))

        tasks = []
        for category, task, offset, assigned_to in TASK_TEMPLATES:
            due = _add_working_days(end_date, offset)
            if due < date.today():
                due = date.today()
            tasks.append((emp["id"], task, category, due.isoformat(), assigned_to))

        conn.executemany(
            "INSERT INTO offboarding_tasks (employee_id, task, category, due_date, assigned_to) VALUES (?, ?, ?, ?, ?)",
            tasks
        )

    console.print(f"\n[green]✓ Offboarding started. {len(tasks)} tasks generated.[/green]")

def view_checklist(emp):
    with database.get_conn() as conn:
        tasks = conn.execute(
            "SELECT * FROM offboarding_tasks WHERE employee_id = ? ORDER BY due_date, category",
            (emp["id"],)
        ).fetchall()

    if not tasks:
        console.print("[yellow]No offboarding tasks found. Start offboarding first.[/yellow]")
        return

    today = date.today().isoformat()
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Category", width=12)
    table.add_column("Task")
    table.add_column("Assigned To", width=10)
    table.add_column("Due Date", width=12)
    table.add_column("Status", width=10)

    for i, t in enumerate(tasks, 1):
        if t["completed"]:
            status = "[green]Done[/green]"
            row_style = "dim"
        elif t["due_date"] and t["due_date"] < today:
            status = "[red]Overdue[/red]"
            row_style = ""
        else:
            status = "[yellow]Pending[/yellow]"
            row_style = ""

        table.add_row(
            str(i), t["category"], t["task"],
            t["assigned_to"] or "—", t["due_date"] or "—", status,
            style=row_style
        )

    done = sum(1 for t in tasks if t["completed"])
    console.print(f"\n[bold]{emp['first_name']} {emp['last_name']}[/bold] — Last day: {emp['end_date'] or '?'}\n")
    console.print(table)
    console.print(f"\n[dim]{done}/{len(tasks)} tasks completed.[/dim]")

def mark_task_complete(emp):
    with database.get_conn() as conn:
        tasks = conn.execute(
            "SELECT * FROM offboarding_tasks WHERE employee_id = ? AND completed = 0 ORDER BY due_date",
            (emp["id"],)
        ).fetchall()

    if not tasks:
        console.print("[green]All offboarding tasks are complete![/green]")
        _pause()
        return

    table = Table(box=box.SIMPLE, show_header=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Category", width=12)
    table.add_column("Task")
    table.add_column("Assigned To", width=10)
    table.add_column("Due", width=12)

    for i, t in enumerate(tasks, 1):
        table.add_row(str(i), t["category"], t["task"], t["assigned_to"] or "—", t["due_date"] or "—")

    console.print(table)
    choice = Prompt.ask("Mark task number as complete (or 0 to cancel)", default="0")
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(tasks):
            task = tasks[idx]
            with database.get_conn() as conn:
                conn.execute(
                    "UPDATE offboarding_tasks SET completed = 1, completed_at = date('now') WHERE id = ?",
                    (task["id"],)
                )
            console.print(f"[green]✓ Marked as complete: {task['task']}[/green]")

            with database.get_conn() as conn:
                remaining = conn.execute(
                    "SELECT COUNT(*) FROM offboarding_tasks WHERE employee_id = ? AND completed = 0",
                    (emp["id"],)
                ).fetchone()[0]
                if remaining == 0:
                    conn.execute(
                        "UPDATE employees SET status = 'inactive' WHERE id = ?", (emp["id"],)
                    )
                    console.print(f"[bold]All offboarding tasks complete. {emp['first_name']} marked as inactive.[/bold]")
    except ValueError:
        console.print("[yellow]Cancelled.[/yellow]")

def menu():
    while True:
        _header("Offboarding")
        console.print(" [1] Start offboarding for a leaver")
        console.print(" [2] View offboarding checklist")
        console.print(" [3] Mark a task as complete")
        console.print(" [0] Back\n")

        choice = console.input("[bold]> [/bold]").strip()

        if choice == "1":
            _header("Start Offboarding")
            emp = emp_module.pick_employee("Select employee", status_filter="active")
            if emp:
                start_offboarding(emp)
            _pause()

        elif choice == "2":
            _header("Offboarding Checklist")
            emp = emp_module.pick_employee("Select employee", status_filter="offboarding")
            if emp:
                view_checklist(emp)
            _pause()

        elif choice == "3":
            _header("Mark Offboarding Task Complete")
            emp = emp_module.pick_employee("Select employee", status_filter="offboarding")
            if emp:
                mark_task_complete(emp)
            _pause()

        elif choice == "0":
            break
