# Acme People design note

## Architecture

Acme People is a small employee self-service app. The browser uses React and
TypeScript, the API is FastAPI, and PostgreSQL stores employee, leave, and
policy data. Docker Compose starts the database, loads the demo data, and runs
the app.

The application is structured as a modular monolith and not as separate services.
The API handles authentication, validation, and error responses. Services
apply business rules, repositories own database access, and response builders
create the messages and widgets shown by the frontend. The frontend validates
API responses before rendering them.

### A request follows a short path:

1. The backend verifies the session and constructs an employee identity from it.
2. Quick actions like viewing the profile, balance, or history directly access the backend.
 Services; they do not call Gemini.
3. In typed chat, input validation and safety filters run before passing input to Gemini.
4. Gemini will select one of the permitted functions. The backend validates this choice, invokes
invokes the appropriate service, and constructs the response.

The backend uses synchronous FastAPI handlers and SQLAlchemy. This keeps the
demo straightforward to run and test, though it is not intended for high
concurrency.

## Database design

PostgreSQL is the source of truth for employee, leave, session, and policy
records. The schema uses foreign keys, unique constraints, and checks for
valid leave dates and non-negative balances. Remaining is a generated
column, so there is no possibility of drift from allocated - used.

Balance queries start from active leave types and left-join the employee's
balance rows. That makes a missing balance visible as missing data rather
than displaying it as zero. Approved requests reduce the balance; pending
requests are shown separately. The app uses a least-privilege database role
The seed process has its own dedicated admin connection.

## Keeping answers grounded

Gemini never sees database rows, and its own text is never shown to the
employee. It only routes a question. The backend builds messages and widgets
from validated database rows. It calculates totals itself and checks that
leave numbers agree. A missing balance is not treated as zero, and database
errors are not presented as empty results. Policy answers use approved text
If a question is not explicitly covered in our flow, we do not attempt to infer it.

## Access and guardrails

The server gets the employee identity from the validated session, not from a
chat message or a client-supplied employee ID. Employee data is read through
parameterized repository queries. Opaque session tokens are stored as hashes
and checked for expiry and revocation. The app's runtime database role cannot
change employee or leave records; only the seed process uses the administrator
connection.

Inputs and model function calls are validated. A prefilter and name checks
refuse common injection attempts and requests about other employees before
The backend invokes Gemini. The model is allowed to select just one of the declared functions.
Our error and log policy avoids logging raw messages, secrets, SQL queries, or stack traces.
After a retryable failure, the UI can offer a retry with a fixed alternate
The backend determines the model; it doesn't take a model name from the browser.

## Limits and next steps

Sign-in is mocked for the demo and should be replaced with company SSO before
production. Gemini can be slow or unavailable. The in-memory history and rate
limiter are suitable for one app instance, not a scaled deployment. Model
routing can also be wrong, though backend authorization still limits data to
the signed-in employee.

With more time, I would add SSO, shared rate limiting and session state, and
monitoring for provider delays. I would also expand live routing tests before
depending on the model at larger scale.
