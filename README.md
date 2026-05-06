# HR Operations

A simple tool that automates the repetitive day-to-day tasks of a People Operations role — onboarding, offboarding, time-off tracking, employee records, and reporting. Everything runs from a menu in your terminal. No accounts, no subscriptions, no internet connection required. All data is stored locally on your computer.

---

## What it does

**Employee Records**
Keep a central database of all staff. Add new employees, update their details, and track their status (active, onboarding, offboarding).

**Onboarding**
Add a new starter and the tool instantly generates a full onboarding checklist — 18 tasks spread across Admin, IT, Management, and Training, each with a due date calculated from their start date. It also generates a ready-to-send welcome email with their name, role, start date, and manager already filled in.

**Offboarding**
Enter a leaver's last working day and the tool generates a 17-task offboarding checklist covering HR, Finance, IT, and their manager — with every due date worked out automatically from the end date. Tick tasks off as they are completed.

**Time-Off Management**
Log annual leave and sick leave requests. The tool checks whether the employee has enough balance, calculates working days automatically (no weekends counted), and lets you approve or deny requests. Approved leave is deducted from the employee's balance straight away.

**HR Reports**
One-click reports for headcount by department, new starters in the last 30 days, leave balances across the team, and the current onboarding pipeline with progress bars. Reports can also be exported to CSV to open in Excel.

---

## Requirements

- A Mac, Windows (via WSL), or Linux computer
- Python 3 installed ([download here](https://www.python.org/downloads/) — tick "Add to PATH" during install on Windows)
- That is it

---

## How to run it

Open a terminal, navigate to this folder, and run:

```
bash start.sh
```

The very first time you run it, it will take about 30 seconds to set itself up. After that it opens instantly every time.

You will see a menu like this:

```
  HR Operations
  People Operations Automation

  Today: Wednesday, 06 May 2026

  Active employees       3
  In onboarding          1
  Pending leave requests 2

 [1]  Employee Records
 [2]  Onboarding
 [3]  Offboarding
 [4]  Time-Off Management
 [5]  HR Reports
 [0]  Exit
```

Type a number and press Enter to navigate. Follow the prompts — the tool will ask for information step by step.

---

## Typical workflows

### Adding a new starter and getting them set up

1. Go to **Employee Records → Add new employee** and fill in their details
2. Go to **Onboarding → Generate onboarding checklist** and select them — tasks are created automatically
3. Go to **Onboarding → Generate welcome email** to get a ready-to-send email you can copy and paste
4. As tasks get done, go to **Onboarding → Mark a task as complete** to tick them off

### Processing a leaver

1. Go to **Offboarding → Start offboarding** and select the employee
2. Enter their last working day — the checklist is generated automatically
3. Tick off tasks as they are completed across HR, IT, and Finance

### Managing a leave request

1. Go to **Time-Off Management → Submit leave request** and enter the details
2. Go to **Review pending requests** to approve or deny it — the balance updates automatically

### Running a monthly report

1. Go to **HR Reports → Headcount by department** for a current snapshot
2. Go to **New starters** to see who has joined in the last 30 days
3. Go to **Export employee records to CSV** to pull data into Excel

---

## Where is my data stored?

Everything is saved in a file called `hr_data.db` in this folder. This is your database — back it up regularly by copying it somewhere safe (a shared drive, email it to yourself, etc.). If you delete it, all data will be lost.

Exported CSVs are saved in an `exports` folder inside this directory.

---

## Troubleshooting

**"bash: start.sh: command not found"**
Make sure you are in the right folder. In your terminal, type `cd` followed by the path to this folder, then try again.

**"Python 3 is required"**
Download and install Python 3 from [python.org](https://www.python.org/downloads/). On Windows, make sure to tick "Add Python to PATH" during installation, then restart your terminal.

**Something looks broken or you see an error in red**
Close the terminal and run `bash start.sh` again. If the problem persists, delete the `.venv` folder and run `start.sh` again — it will reinstall itself cleanly.
