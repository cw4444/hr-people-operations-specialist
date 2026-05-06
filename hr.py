#!/usr/bin/env python3
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box
from datetime import date
import database

console = Console()

def dashboard_summary():
    try:
        with database.get_conn() as conn:
            active = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'active'").fetchone()[0]
            onboarding = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'onboarding'").fetchone()[0]
            offboarding = conn.execute("SELECT COUNT(*) FROM employees WHERE status = 'offboarding'").fetchone()[0]
            pending_leave = conn.execute("SELECT COUNT(*) FROM time_off_requests WHERE status = 'pending'").fetchone()[0]
            overdue_onboarding = conn.execute("""
                SELECT COUNT(*) FROM onboarding_tasks
                WHERE completed = 0 AND due_date < date('now')
            """).fetchone()[0]
            overdue_offboarding = conn.execute("""
                SELECT COUNT(*) FROM offboarding_tasks
                WHERE completed = 0 AND due_date < date('now')
            """).fetchone()[0]

        stats = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
        stats.add_column("Metric")
        stats.add_column("Value", justify="right")

        stats.add_row("[dim]Active employees[/dim]", f"[bold]{active}[/bold]")
        stats.add_row("[dim]In onboarding[/dim]", f"[yellow]{onboarding}[/yellow]" if onboarding else "0")
        stats.add_row("[dim]In offboarding[/dim]", f"[orange3]{offboarding}[/orange3]" if offboarding else "0")
        stats.add_row("[dim]Pending leave requests[/dim]", f"[yellow]{pending_leave}[/yellow]" if pending_leave else "[green]0[/green]")

        alerts = []
        if overdue_onboarding:
            alerts.append(f"[red]⚠ {overdue_onboarding} overdue onboarding task(s)[/red]")
        if overdue_offboarding:
            alerts.append(f"[red]⚠ {overdue_offboarding} overdue offboarding task(s)[/red]")

        return stats, alerts
    except Exception:
        return None, []

def main():
    database.init_db()

    while True:
        console.clear()

        console.print(Panel.fit(
            "[bold cyan]HR Operations[/bold cyan]\n[dim]People Operations Automation[/dim]",
            box=box.DOUBLE_EDGE,
            border_style="cyan",
            padding=(1, 4),
        ))
        console.print(f"[dim]  Today: {date.today().strftime('%A, %d %B %Y')}[/dim]\n")

        stats, alerts = dashboard_summary()
        if stats:
            console.print(stats)
        for alert in alerts:
            console.print(f"  {alert}")
        console.print()

        console.print(" [bold][1][/bold]  Employee Records")
        console.print(" [bold][2][/bold]  Onboarding")
        console.print(" [bold][3][/bold]  Offboarding")
        console.print(" [bold][4][/bold]  Time-Off Management")
        console.print(" [bold][5][/bold]  HR Reports")
        console.print(" [bold][0][/bold]  Exit\n")

        choice = console.input("[bold cyan]>[/bold cyan] ").strip()

        if choice == "1":
            import employees
            employees.menu()
        elif choice == "2":
            import onboarding
            onboarding.menu()
        elif choice == "3":
            import offboarding
            offboarding.menu()
        elif choice == "4":
            import timeoff
            timeoff.menu()
        elif choice == "5":
            import reports
            reports.menu()
        elif choice == "0":
            console.print("\n[dim]Goodbye.[/dim]\n")
            sys.exit(0)
        else:
            console.print("[red]Invalid option.[/red]")
            console.input("[dim]Press Enter to continue...[/dim]")

if __name__ == "__main__":
    main()
