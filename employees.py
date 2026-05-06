from datetime import date
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich import box
import database

console = Console()

DEPARTMENTS = ["Engineering", "Finance", "HR", "Marketing", "Operations", "Product", "Sales", "Other"]

def _header(title):
    console.clear()
    console.print(Panel(f"[bold cyan]{title}[/bold cyan]", box=box.ROUNDED, border_style="cyan"))

def _pause():
    console.input("\n[dim]Press Enter to continue...[/dim]")

def list_employees(status_filter=None):
    with database.get_conn() as conn:
        if status_filter:
            rows = conn.execute(
                "SELECT * FROM employees WHERE status = ? ORDER BY last_name, first_name",
                (status_filter,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM employees ORDER BY status, last_name, first_name"
            ).fetchall()
    return rows

def get_employee(emp_id):
    with database.get_conn() as conn:
        return conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()

def pick_employee(prompt_text="Select employee", status_filter="active"):
    employees = list_employees(status_filter)
    if not employees:
        console.print(f"[yellow]No {status_filter} employees found.[/yellow]")
        return None

    table = Table(box=box.SIMPLE, show_header=True, header_style="bold")
    table.add_column("#", style="dim", width=4)
    table.add_column("Name")
    table.add_column("Role")
    table.add_column("Department")

    for i, e in enumerate(employees, 1):
        table.add_row(str(i), f"{e['first_name']} {e['last_name']}", e['role'] or "—", e['department'] or "—")

    console.print(table)
    choice = Prompt.ask(prompt_text, default="0")
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(employees):
            return employees[idx]
    except ValueError:
        pass
    console.print("[red]Invalid selection.[/red]")
    return None

def add_employee():
    _header("Add New Employee")
    console.print("[dim]Fill in the new starter details below.[/dim]\n")

    first_name = Prompt.ask("First name").strip()
    last_name = Prompt.ask("Last name").strip()
    email = Prompt.ask("Work email").strip()
    role = Prompt.ask("Job title / role").strip()

    console.print("\nDepartments: " + ", ".join(f"[cyan]{i+1}[/cyan]. {d}" for i, d in enumerate(DEPARTMENTS)))
    dept_choice = Prompt.ask("Department number", default="8")
    try:
        department = DEPARTMENTS[int(dept_choice) - 1]
    except (ValueError, IndexError):
        department = "Other"

    manager = Prompt.ask("Manager name (leave blank if none)", default="").strip()
    start_date = Prompt.ask("Start date (YYYY-MM-DD)", default=date.today().isoformat())

    console.print(f"\n[bold]Confirm new starter:[/bold]")
    console.print(f"  Name:       {first_name} {last_name}")
    console.print(f"  Email:      {email}")
    console.print(f"  Role:       {role}")
    console.print(f"  Department: {department}")
    console.print(f"  Manager:    {manager or '—'}")
    console.print(f"  Start date: {start_date}")

    if not Confirm.ask("\nAdd this employee?"):
        console.print("[yellow]Cancelled.[/yellow]")
        return

    try:
        with database.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO employees (first_name, last_name, email, department, role, manager, start_date, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'active')""",
                (first_name, last_name, email, department, role, manager or None, start_date)
            )
            emp_id = cur.lastrowid
            conn.execute(
                "INSERT INTO time_off_balances (employee_id) VALUES (?)",
                (emp_id,)
            )
        console.print(f"\n[green]✓ {first_name} {last_name} added (ID: {emp_id}).[/green]")
        console.print("[dim]Head to Onboarding to generate their onboarding checklist.[/dim]")
    except Exception as e:
        if "UNIQUE" in str(e):
            console.print(f"[red]An employee with email {email} already exists.[/red]")
        else:
            console.print(f"[red]Error: {e}[/red]")

def view_employees():
    _header("All Employees")
    employees = list_employees()

    if not employees:
        console.print("[yellow]No employees on record yet.[/yellow]")
        _pause()
        return

    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("ID", style="dim", width=4)
    table.add_column("Name")
    table.add_column("Role")
    table.add_column("Department")
    table.add_column("Manager")
    table.add_column("Start Date")
    table.add_column("Status")

    status_colours = {"active": "green", "onboarding": "yellow", "offboarding": "orange3", "inactive": "red"}

    for e in employees:
        colour = status_colours.get(e["status"], "white")
        table.add_row(
            str(e["id"]),
            f"{e['first_name']} {e['last_name']}",
            e["role"] or "—",
            e["department"] or "—",
            e["manager"] or "—",
            e["start_date"] or "—",
            f"[{colour}]{e['status']}[/{colour}]",
        )

    console.print(table)
    console.print(f"\n[dim]{len(employees)} employee(s) total.[/dim]")
    _pause()

def update_employee():
    _header("Update Employee")
    emp = pick_employee("Select employee to update", status_filter=None)
    if not emp:
        _pause()
        return

    console.print(f"\nEditing [bold]{emp['first_name']} {emp['last_name']}[/bold]. Leave blank to keep current value.\n")

    first_name = Prompt.ask("First name", default=emp["first_name"]).strip() or emp["first_name"]
    last_name = Prompt.ask("Last name", default=emp["last_name"]).strip() or emp["last_name"]
    email = Prompt.ask("Email", default=emp["email"]).strip() or emp["email"]
    role = Prompt.ask("Role", default=emp["role"] or "").strip() or emp["role"]
    manager = Prompt.ask("Manager", default=emp["manager"] or "").strip() or emp["manager"]

    with database.get_conn() as conn:
        conn.execute(
            "UPDATE employees SET first_name=?, last_name=?, email=?, role=?, manager=? WHERE id=?",
            (first_name, last_name, email, role, manager, emp["id"])
        )

    console.print(f"\n[green]✓ Employee record updated.[/green]")
    _pause()

def menu():
    while True:
        _header("Employee Records")
        console.print(" [1] View all employees")
        console.print(" [2] Add new employee")
        console.print(" [3] Update employee details")
        console.print(" [0] Back\n")

        choice = console.input("[bold]> [/bold]").strip()
        if choice == "1":
            view_employees()
        elif choice == "2":
            add_employee()
            _pause()
        elif choice == "3":
            update_employee()
        elif choice == "0":
            break
