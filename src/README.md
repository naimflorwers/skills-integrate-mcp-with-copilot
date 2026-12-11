# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Create the local teacher credential store and add an assigned teacher account:

   ```
   cp src/teachers.example.json src/teachers.json
   python -m src.manage_teachers teacher-name
   ```

   The password is requested interactively and stored as a salted PBKDF2 hash. The local `teachers.json` file is git-ignored.

3. Configure a persistent session signing key of at least 32 bytes. For local development, the server generates a temporary key if `SESSION_SECRET` is unset; users must sign in again after a restart. In production, set `SESSION_SECRET` and set `COOKIE_SECURE=true` when serving over HTTPS.

4. Run the application from the repository root:

   ```
   uvicorn src.app:app --reload
   ```

5. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| GET    | `/auth/session`                                                   | Check whether the current browser session is signed in as a teacher |
| POST   | `/auth/login`                                                      | Sign in with a teacher username and password                        |
| POST   | `/auth/logout`                                                     | Sign out the current teacher session                                |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Teacher registers a student for an activity                         |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Teacher unregisters a student                                       |

Only teachers can register or unregister students. Activity listings and participant names remain visible without signing in.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

Activity and participant data remains in memory and resets when the server restarts. Teacher accounts are loaded from the local `src/teachers.json` file.
