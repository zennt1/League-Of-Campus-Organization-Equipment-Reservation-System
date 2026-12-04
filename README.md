# League of Campus Organization Equipment Reservation System

A Flask-based equipment reservation and management system developed for the League of Campus Organization (LCO).

The system provides students with an organized way to browse equipment, submit reservations, monitor borrowing activities, and manage their accounts. It also provides administrators with tools for managing equipment, reservations, users, waitlists, and reports.

---

## 1. Features

### Student Features
- Student registration and login.
- Student dashboard and profile management.
- Browse available equipment.
- Submit equipment reservations.
- View current and previous reservations.
- Cancel eligible reservations.
- Request reservation extensions.
- Join equipment waitlists.
- View reservation and waitlist status.
- Account recovery and password changing.
- Profile photo management.
- View borrowing limits, warnings, and reliability information.

### Administrator Features
- Administrative dashboard.
- Equipment inventory management.
- Add, edit, and manage equipment records.
- Upload and manage equipment photos.
- Reservation approval and management.
- Manage reservation statuses.
- Monitor overdue equipment.
- Manage waitlists and queue priorities.
- Manage student accounts and warnings.
- Manage equipment repairs and penalties.
- View reports and system statistics.
- Export available system reports.
- Manage administrator accounts.

### System Features
- Object-oriented Python implementation.
- Flask application with organized route modules.
- JSON-based data storage.
- Independent browser-tab sessions.
- Shared data synchronization between users.
- Password hashing and authentication security.
- Responsive user interface for desktop and mobile devices.

---

## 2. Technologies Used

- **Python** – Main programming language.
- **Flask** – Web application framework.
- **HTML** – Page structure.
- **CSS** – Interface styling and responsive layouts.
- **JavaScript** – Client-side interactions.
- **JSON** – Data storage.
- **Pillow** – Image processing and upload support.

---

## 3. Project Structure

```text
League-Of-Campus-Organization-Equipment-Reservation-System/
│
├── app.py
├── config.py
├── exceptions.py
├── sessions.py
├── utils.py
├── requirements.txt
├── README.md
│
├── data/
│   └── JSON database files
│
├── models/
│   └── Application data models
│
├── routes/
│   └── Flask route modules
│
├── services/
│   └── Application business logic
│
├── storage/
│   └── JSON storage implementation
│
├── templates/
│   ├── admin/
│   ├── client/
│   └── Shared HTML templates
│
├── static/
│   ├── css/
│   ├── js/
│   ├── img/
│   └── uploads/
│
└── test_*.py
```

---

## 4. Installation and Setup

### Prerequisites

- Python 3.10 or newer.
- pip (Python package installer).
- Windows PowerShell or another terminal.

### Step 1: Clone the Repository

```powershell
git clone YOUR_GITHUB_REPOSITORY_URL
cd League-Of-Campus-Organization-Equipment-Reservation-System
```

Replace the repository URL with your actual GitHub repository address.

If you already downloaded the project ZIP, extract it and open PowerShell inside the project folder instead.

### Step 2: Create a Virtual Environment

```powershell
py -m venv .venv
```

### Step 3: Activate the Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 5: Run the Application

```powershell
python app.py
```

Open your browser and visit:

http://127.0.0.1:5000

---

## 5. Data Storage

The application uses JSON files to store its records.

The `data/` directory contains the system's persistent records, including:

- User accounts.
- Equipment inventory.
- Reservations.
- Waitlists.
- Appointments.
- Penalties.
- Application settings.
- Login attempt records.

Uploaded equipment and profile images are stored under:

`static/uploads/`

**Important:** Do not delete, reset, or overwrite the existing `data/` and `static/uploads/` directories when updating the application. These directories contain existing system records and uploaded files.

---

## 6. Running Automated Tests

The project includes automated tests using Python's `unittest` framework.

To run the test suite:

```powershell
python -m unittest discover -v
```

The test files cover authentication security, dashboard functionality, equipment uploads, profile uploads, and reservations.

Run tests using a separate backup of the project's data whenever a test may interact with persistent application records.

---

## 7. Important Notes

- Keep the `requirements.txt` file updated when adding dependencies.
- Do not commit virtual environments or Python cache files.
- Preserve existing JSON records and uploaded images.
- Keep sensitive credentials and production configuration out of public repositories.
- Back up the project before applying major modifications.

---

## 8. Project Information

**Project Name:** League of Campus Organization Equipment Reservation System

**Framework:** Flask

**Language:** Python

**Architecture:** Object-Oriented Programming (OOP)

**Storage:** JSON-based data storage

**Purpose:** To provide an organized platform for managing campus organization equipment reservations, inventory, and borrowing activities.

---

## 9. Object-Oriented Programming (OOP)

This project applies four fundamental OOP principles:

### 1. Encapsulation
The `User`, `Equipment`, and `Reservation` classes use internal attributes and properties to control access to object data.

### 2. Abstraction
The abstract `Storage` class defines common storage operations. `JsonStorage` implements these operations using JSON files.

### 3. Inheritance
`StandardStudent`, `TrustedCreator`, and `CampusVIP` inherit from the abstract `Tier` class.

### 4. Polymorphism
The different tier classes implement the same methods:
- `max_reservations()`
- `max_borrow_days()`
- `advance_booking_days()`

Each tier provides its own behavior.

### UML Class Diagram

The diagram illustrates the relationships between the model, storage, and service layers.

![UML Class Diagram](UML_Class_Diagram.png)

### OOP Demonstration

The project includes `oop_demonstration.py`, which demonstrates the OOP concepts using existing JSON records.

To run the demonstration:

```powershell
python oop_demonstration.py
```