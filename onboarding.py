from datetime import date, timedelta
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box
import database
import employees as emp_module

console = Console()

# (category, task, days_offset_from_start)
# negative = before start date, 0 = on start date, positive = after start
TASK_TEMPLATES = [
    ("Admin",      "Prepare employment contract and new starter paperwork",    -3),
    ("IT",         "Set up laptop and required software",                       -2),
    ("IT",         "Create email and system accounts",                          -2),
    ("Admin",      "Send welcome email with first day instructions",            -1),
    ("Management", "Brief the team on the new starter",                        -1),
    ("Admin",      "Add employee to payroll system",                             0),
    ("Management", "Assign buddy or mentor",                                     0),
    ("Admin",      "Verify right-to-work documentation",                         1),
    ("Admin",      "Confirm bank details for payroll",                           1),
    ("Management", "Share org chart and team overview",                          1),
    ("Management", "Schedule first 1-to-1 meeting",                             1),
    ("Training",   "Complete company policy and compliance training",            5),
    ("Admin",      "Confirm benefits scheme enrolment",                          5),
    ("Admin",      "Confirm all system access is working correctly",             5),
    ("Management", "30-day check-in: how is it going?",                         21),
    ("Training",   "Complete all mandatory training modules",                   21),
    ("Admin",      "Send probation period confirmation letter",                  30),
    ("Management", "60-day performance and settling-in review",                  42),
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

def generate_checklist(emp):
    start = date.fromisoformat(emp["start_date"])

    with database.get_conn() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) FROM onboarding_tasks WHERE employee_id = ?", (emp["id"],)
        ).fetchone()[0]

        if existing > 0:
            if not Confirm.ask(f"Onboarding tasks already exist for {emp['first_name']}. Regenerate?"):
                return
            conn.execute("DELETE FROM onboarding_tasks WHERE employee_id = ?", (emp["id"],))

        tasks = []
        for category, task, offset in TASK_TEMPLATES:
            due = _add_working_days(start, offset)
            tasks.append((emp["id"], task, category, due.isoformat()))

        conn.executemany(
            "INSERT INTO onboarding_tasks (employee_id, task, category, due_date) VALUES (?, ?, ?, ?)",
            tasks
        )
        conn.execute("UPDATE employees SET status = 'onboarding' WHERE id = ?", (emp["id"],))

    console.print(f"\n[green]✓ Generated {len(tasks)} onboarding tasks for {emp['first_name']} {emp['last_name']}.[/green]")

def view_checklist(emp):
    with database.get_conn() as conn:
        tasks = conn.execute(
            "SELECT * FROM onboarding_tasks WHERE employee_id = ? ORDER BY due_date, category",
            (emp["id"],)
        ).fetchall()

    if not tasks:
        console.print("[yellow]No onboarding tasks found. Generate a checklist first.[/yellow]")
        return

    today = date.today().isoformat()
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Category", width=12)
    table.add_column("Task")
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
            str(i),
            t["category"],
            t["task"],
            t["due_date"] or "—",
            status,
            style=row_style
        )

    done = sum(1 for t in tasks if t["completed"])
    console.print(f"\n[bold]{emp['first_name']} {emp['last_name']}[/bold] — Onboarding Checklist\n")
    console.print(table)
    console.print(f"\n[dim]{done}/{len(tasks)} tasks completed.[/dim]")

def mark_task_complete(emp):
    with database.get_conn() as conn:
        tasks = conn.execute(
            "SELECT * FROM onboarding_tasks WHERE employee_id = ? AND completed = 0 ORDER BY due_date",
            (emp["id"],)
        ).fetchall()

    if not tasks:
        console.print("[green]All onboarding tasks are already complete![/green]")
        return

    table = Table(box=box.SIMPLE, show_header=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Category", width=12)
    table.add_column("Task")
    table.add_column("Due", width=12)

    for i, t in enumerate(tasks, 1):
        table.add_row(str(i), t["category"], t["task"], t["due_date"] or "—")

    console.print(table)
    choice = Prompt.ask("Mark task number as complete (or 0 to cancel)", default="0")
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(tasks):
            task = tasks[idx]
            with database.get_conn() as conn:
                conn.execute(
                    "UPDATE onboarding_tasks SET completed = 1, completed_at = date('now') WHERE id = ?",
                    (task["id"],)
                )
            console.print(f"[green]✓ Marked as complete: {task['task']}[/green]")

            with database.get_conn() as conn:
                remaining = conn.execute(
                    "SELECT COUNT(*) FROM onboarding_tasks WHERE employee_id = ? AND completed = 0",
                    (emp["id"],)
                ).fetchone()[0]
                if remaining == 0:
                    conn.execute("UPDATE employees SET status = 'active' WHERE id = ?", (emp["id"],))
                    console.print(f"[bold green]🎉 All onboarding tasks complete! {emp['first_name']} is now fully active.[/bold green]")
    except ValueError:
        console.print("[yellow]Cancelled.[/yellow]")

def generate_welcome_email(emp):
    start = emp["start_date"] or "your start date"
    manager = emp["manager"] or "your manager"
    role = emp["role"] or "your new role"

    email = f"""
Subject: Welcome to the team, {emp['first_name']}! 🎉

Hi {emp['first_name']},

We are thrilled to welcome you to the team as our new {role}!

Your first day is confirmed as {start}. Here is what to expect:

• You will receive a calendar invite from {manager} for your Day 1 onboarding session.
• Your laptop and system access will be ready on arrival.
• Please bring identification documents for our right-to-work verification.
• Dress code is smart casual — feel free to dress comfortably.

In the meantime, if you have any questions or need anything before you start, please do not hesitate to reach out to us at this email address.

We are really looking forward to having you on board!

Best wishes,
HR & People Operations Team
"""
    console.print(Panel(email.strip(), title="[bold]Generated Welcome Email[/bold]", border_style="green", box=box.ROUNDED))
    console.print("[dim]Copy the above and paste into your email client.[/dim]")

def menu():
    while True:
        _header("Onboarding")
        console.print(" [1] Generate onboarding checklist for new starter")
        console.print(" [2] View onboarding checklist")
        console.print(" [3] Mark a task as complete")
        console.print(" [4] Generate welcome email template")
        console.print(" [0] Back\n")

        choice = console.input("[bold]> [/bold]").strip()

        if choice == "1":
            _header("Generate Onboarding Checklist")
            emp = emp_module.pick_employee("Select new starter", status_filter=None)
            if emp:
                generate_checklist(emp)
            _pause()

        elif choice == "2":
            _header("View Onboarding Checklist")
            emp = emp_module.pick_employee("Select employee", status_filter=None)
            if emp:
                view_checklist(emp)
            _pause()

        elif choice == "3":
            _header("Mark Onboarding Task Complete")
            emp = emp_module.pick_employee("Select employee", status_filter="onboarding")
            if emp:
                mark_task_complete(emp)
            _pause()

        elif choice == "4":
            _header("Generate Welcome Email")
            emp = emp_module.pick_employee("Select new starter", status_filter=None)
            if emp:
                generate_welcome_email(emp)
            _pause()

        elif choice == "0":
            break
