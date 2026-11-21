# LCO Equipment System

Flask equipment reservation application with student and admin panels.

## Run locally
1. Install Python 3.10+.
2. Run `pip install -r requirements.txt`.
3. Run `python app.py` and open the local URL printed by Flask.

## Recent feature updates
- Reliability tier comparison is presented on the student Profile page (the dashboard retains a concise tier status).
- Students can borrow up to 2 individual equipment items per day; students with an active warning are limited to 1 item per day.
- Student waitlist entries display status and staff comments on the dashboard.
- Admins can manage waitlist statuses, queue priority, and comments from the Waitlists page linked in the navigation.
- Student-facing navigation and page headings use Equipment terminology.

Waitlist priority is an ordering value (0–100), with higher values listed first; chronological join time breaks ties.
