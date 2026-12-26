# AI-PAWS

AI-Powered Academic Writing Support

### Running the App

1. Position yourself into the `backend` directory.
2. Add a `.env` file in the `backend` directory based on the `.env.template` file.
3. Run the following command: `docker compose up`.
4. Access the backend at the ```localhost:8080``` address in the web browser.

- Alembic migrations (`alembic upgrade head`) run automatically on container startup, after the database reports healthy — no manual migration step needed.


# Endpoints

- Endpoints are separated into many subgroups. For each subgroup, brief summary, body examples, and return values are present below.
- It should be noted that all of the return values have the same wrapper, which looks like the one provided below, with the status code also being present. In the "return value" sections, the "data" object structure will be provided.
- Only the endpoints that should be used in the app are presented here.
- All of the timestamps in the request bodies and the output should be UTC. The conversion to the local time should be done on the FE.
```json
{
    "message": "Some message",
    "data": {
        "Some object structure..": "..."
    }
}
```

## /assignments
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST    | `/`            | Creation of a new assignment           | TA screen for creating assignments                            |
| GET    | `/`            | Retrieval of all assignments           | TA screen for retrieving all assignments before downloading a zip of all submissions for a specific assignment                            |
| GET    | `/active`       | Retrieval of currently active assignments for submission      | Student screen when taking a look at active assignments                    |
| GET   | `/previous`            | Retrieval of assignments whose end date has passed, with the student's latest submission            | Student screen when taking a look at previous assignments                          |
| GET   | `/{assignment_id}/rules`            | Retrieval of all the rules of an assignment, grouped by rule group            | Page showing an assignment's rules, for students and instructors                          |
| POST   | `/{assignment_id}/chapters/{chapter_id}/interactive`            | Upload of the currently-written research paper and retrieval of the received feedback            | Student screen when uploading a research paper as an assignment, after the upload, view of all of the received feedback                          |
| POST   | `/{assignment_id}/submissions/evaluative`            | Student upload of a paper (PDF) for an evaluative assignment. The AI grades it in the background against the assignment's rule groups            | Student screen when submitting a paper for an evaluative assignment; the student gets no feedback right away — the instructor reviews/finalises the AI's grades first (`/courses/{course_id}/submissions/{submission_id}/evaluation`).
### Body Examples
#### `POST /`

```json
{
  "name": "string",
  "start_date": "2025-06-18T00:00:00.000Z",
  "end_date": "2025-07-18T23:59:59.000Z",
  "min_words": 1500,
  "max_words": 2500,
  "submission_mode_id": 0,
  "chapter_id": 0,
  "group_ids": [1, 2]
}
```
#### `POST /{assignment_id}/chapters/{chapter_id}/interactive`
```
A pdf file upload is expected
```
#### `POST /{assignment_id}/submissions/evaluative`
```
multipart/form-data with a single "file" field containing the PDF
```
### Return Value Examples
#### `POST /`
```json
{
  "id": 1,
  "name": "Problem Interactive 2025",
  "start_date": "2025-07-01T00:00:00Z",
  "end_date": "2025-07-15T23:59:00Z",
  "min_words": 1500,
  "max_words": 2500,
  "submission_mode_id": 2,
  "submission_mode_name": "Interactive mode",
  "chapter_id": 1,
  "chapter_name": "Problem"
}
```
#### `GET /active`
- Assignments open right now in the courses the student is enrolled in (i.e. they're in a group on that course). Deleted courses are left out.
- `submission` is the student's latest submission for the assignment, or `{}` if they haven't submitted yet.
- `status` is the assignment's status for the student, and is always present, even when nothing was submitted. `submission` has no status of its own:

| `status` | Mode | When |
|---|---|---|
| `NOT_SUBMITTED` | both | The student hasn't submitted anything (`submission` is `{}`) |
| `PENDING` | both | The latest submission is still being processed |
| `FAILED` | both | Processing the latest submission failed |
| `COMPLETED` | interactive | The latest submission was processed |
| `IN_GRADING` | evaluative | Processed, not yet graded by the instructor, and the assignment is still open |
| `NOT_GRADED` | evaluative | Processed, not yet graded by the instructor, and the assignment has ended |
| `GRADED` | evaluative | The instructor has finalised the grades |

- For an evaluative submission, `rule_feedbacks` is `[]`, and `fulfillment_ratio` (0–1) and `achieved_points` are `null`, until the instructor has finalised the grades. `rule_feedbacks` then holds the instructor's final grades and explanations. Interactive feedback is returned right away.
- `max_points` and `achieved_points` come from the stored points (see **Stored points** under `GET /courses/{course_id}/submissions/{submission_id}/evaluation`). `max_points` is filled once the AI has graded the submission; both are `null` for interactive submissions.
- `course` is the assignment's course with the logged-in student's total for it (see **Course totals** under `GET /courses/{course_id}/submissions/{submission_id}/evaluation`). It's the same total the instructor sees in `summary` on `GET /courses/{course_id}/students/mine/submissions/evaluative`, and `0`/`0` if the student has no completed evaluative submission in that course.
```json
[{
  "id": 1,
  "name": "Final Research Essay",
  "description": "Write a 2000-word essay on the causes of the French Revolution.",
  "start_date": "2025-06-01T09:00:00Z",
  "end_date": "2025-06-15T23:59:00Z",
  "min_words": 1500,
  "max_words": 2500,
  "course": { "id": 10, "name": "Academic Writing", "achieved_points": 26.4, "max_points": 45 },
  "submission_mode": "Evaluative mode",
  "status": "GRADED",
  "submission": {
    "id": 101,
    "submitted_at": "2025-06-15T18:45:00Z",
    "text": "This is the submitted essay text...",
    "fulfillment_ratio": 0.32,
    "max_points": 20,
    "achieved_points": 6.4,
    "submission_mode": "Evaluative mode",
    "file_bytes": "base-64-string",
    "rule_feedbacks": [
      {
        "feedback_id": 1,
        "is_valid": true,
        "rule_name": "Thesis Statement Clarity",
        "rule_description": "Evaluate how clear and focused the thesis is.",
        "feedback_text": "The thesis is clear but could be more specific.",
        "additional_feedback_text": "Consider rewording to make the scope narrower.",
        "fulfillment_value": 0.8,
        "initially_fulfilled": true,
      },
      {
        "feedback_id": 2,
        "is_valid": true,
        "rule_name": "Evidence and Examples",
        "rule_description": "Check whether the essay uses strong evidence.",
        "feedback_text": "Good examples used throughout.",
        "additional_feedback_text": "",
        "fulfillment_value": 1.0,
        "initially_fulfilled": true,
      }
    ]
  }
},
{
    ...
}
]
```
#### `GET /previous`
- Same as `GET /active`, for assignments whose end date has passed, including those the student never submitted.
```json
[{
  "id": 1,
  "name": "Final Research Essay",
  "description": "Write a 2000-word essay on the causes of the French Revolution.",
  "start_date": "2025-06-01T09:00:00Z",
  "end_date": "2025-06-15T23:59:00Z",
  "min_words": 1500,
  "max_words": 2500,
  "course": { "id": 10, "name": "Academic Writing", "achieved_points": 26.4, "max_points": 45 },
  "submission_mode": "Evaluative mode",
  "status": "GRADED",
  "submission": {
    "id": 101,
    "submitted_at": "2025-06-15T18:45:00Z",
    "text": "This is the submitted essay text...",
    "fulfillment_ratio": 0.32,
    "max_points": 20,
    "achieved_points": 6.4,
    "submission_mode": "Evaluative mode",
    "file_bytes": "base-64-string",
    "rule_feedbacks": [
      {
        "feedback_id": 1,
        "is_valid": true,
        "rule_name": "Thesis Statement Clarity",
        "rule_description": "Evaluate how clear and focused the thesis is.",
        "feedback_text": "The thesis is clear but could be more specific.",
        "additional_feedback_text": "Consider rewording to make the scope narrower.",
        "fulfillment_value": 0.8,
        "initially_fulfilled": true,
      },
      {
        "feedback_id": 2,
        "is_valid": true,
        "rule_name": "Evidence and Examples",
        "rule_description": "Check whether the essay uses strong evidence.",
        "feedback_text": "Good examples used throughout.",
        "additional_feedback_text": "",
        "fulfillment_value": 1.0,
        "initially_fulfilled": true,
      }
    ]
  }
},
{
    ...
}
]
```

#### `GET /{assignment_id}/rules`
```json
{
  "message": "Successfully retrieved the assignment's rules.",
  "data": {
    "course": { "id": 10, "name": "Academic Writing" },
    "assignment": {
      "id": 201,
      "name": "Results",
      "description": "Summarize the results and outline future work.",
      "start_date": "2026-03-01T00:00:00",
      "end_date": "2026-12-01T00:00:00",
      "min_words": 1500,
      "max_words": 2500
    },
    "rule_groups": [
      {
        "id": 3,
        "name": "Chapter rules",
        "percentage_of_points_in_assignment": 60.0,
        "rules": [
          {
            "id": 12,
            "name": "Final Paragraph",
            "user_description": "Results must be summarized and future work outlined.",
            "generated_description": "The final paragraph summarizes the results and outlines future work.",
            "include_in_prompt": true,
            "competencies": ["CON", "ORG"]
          }
        ]
      }
    ]
  }
}
```
- `user_description` is what the instructor wrote. `generated_description` is its more precise version (see `## /rule-groups`), and is `null` until generated.
- Rule groups are sorted alphabetically by name, and rules alphabetically by name inside each rule group, in the same order as the evaluation page. Deleted rule groups are left out.
- **Access:** students enrolled in the assignment's course (i.e. they're in a group on that course), and instructors who created or were added to the course.
- Errors use the V2 error format (see **Endpoints V2** below):
  - `404 Not Found`, code `ASSIGNMENT_NOT_FOUND`, if the assignment doesn't exist or its course was deleted.
  - `403 Forbidden`, code `ASSIGNMENT_ACCESS_DENIED`, if the user has no access to the course.
  - `401 Unauthorized`, code `UNAUTHORIZED`, if the token is missing or invalid.

#### `POST /{assignment_id}/chapters/{chapter_id}/interactive`
```json
{
  "submission_id": 1
}
```

#### `POST /{assignment_id}/submissions/evaluative`
```json
{
  "id": 2
}
```
- `201 Created`. The submission is stored as `PENDING` and the response returns right away; the AI grades it in the background. It then becomes `COMPLETED` (ready for the instructor to grade), or `FAILED` if the AI call or processing failed.
- Only students can submit, and only to evaluative assignments of courses they're enrolled in (i.e. they're in a group on that course). Submitting again is allowed; the grading page uses the latest completed submission.
- The rules graded are those of the assignment's rule groups. Rules with `include_in_prompt: false` aren't sent to the AI — their row is still created, with no AI grade, for the instructor to grade.
- How the AI grades: one LLM call per rule group, with the results merged by rule ID. The first group runs on its own and the rest then run in parallel, because the shared paper text can only be read from the prompt cache once the first call has finished. A group whose answer is invalid is retried on its own, up to 3 attempts in total. If a group still has no valid answer, the submission becomes `FAILED`.
- Each call grades only its own group, but also sees the names and descriptions of all the assignment's rules that are sent to the AI, so a grade or suggestion doesn't contradict another group's rule.
- If the assignment has a `description`, it's sent to the AI in every call as extra context about the task. It isn't a rule: the AI is told the rules alone decide the grades. The description is read when the submission is graded, so a later edit applies to new submissions only.
- **Reading the PDF** (also for the interactive mode's uploads): PyMuPDF Layout recognises what each region of a page is (heading, table, caption, picture, header, footer). The order of the text is decided from the geometry of the page, so it's always the same: column by column (left, then right), and whatever spans both columns splits the page into parts which are read one after another. One- and two-column papers are supported. Tables are given to the AI as markdown tables. Scanned PDFs aren't read (no OCR).
- **Word limits:** before anything is stored or sent to the AI, the words of the PDF are counted and compared with the assignment's `min_words` / `max_words`, with a 10% tolerance both ways. A word is anything between whitespace that contains a letter or a digit; a word split at the end of a line is one word. Not counted: the reference list and everything after it (a heading such as "Literatura", "Spisak korišćene literature", "Izvori" or "References", numbered or not, which is either in the second half of the document or followed by `[1]`), tables, captions of figures and tables, text inside pictures, running page headers and footers, and lists of figures and tables ("Spisak slika", "Popis tabela"). Everything else is counted, including the title page and the table of contents. Tables and captions are recognised by a model, so a rare one can be missed (a caption starting with "Slika 1" or "Tabela 1" is also recognised by its text). The limits are for the whole uploaded document, so if students upload all chapters so far, set them cumulatively. A rejected upload isn't stored.
- Hyphens, spacing and line breaks that PDF extraction could have caused aren't graded.
- Explanations are written in the course's `feedback_language`, addressed to the student in a formal tone with no gendered forms. A rule graded 2 always gets exactly `Pravilo je važeće`. A rule graded 1 or 0 gets at most three sentences: why the grade was reduced, what is missing, and a concrete example of the fix on an unrelated topic, so the student's own text is never rewritten.
- The student's history (knowledge profile) plays no part in evaluative grading.
- Errors use the V2 error format (see **Endpoints V2** below):
  - `404 Not Found`, code `ASSIGNMENT_NOT_FOUND`, if the assignment doesn't exist, isn't evaluative, or its course was deleted.
  - `403 Forbidden`, code `ASSIGNMENT_ACCESS_DENIED`, if the student isn't enrolled in the assignment's course.
  - `409 Conflict`, code `ASSIGNMENT_HAS_NO_RULES`, if the assignment has no rule groups/rules to grade against. Deleted rule groups don't count and are never graded.
  - `400 Bad Request`, code `VALIDATION_ERROR`, if the file isn't a PDF or can't be read.
  - `400 Bad Request`, code `WORD_COUNT_OUT_OF_RANGE`, if the paper is too short or too long, with `data: { "word_count": 2900, "min_words": 1500, "max_words": 2500, "tolerance_percent": 10 }`.
  - `401 Unauthorized`, code `UNAUTHORIZED`, if the token is missing or invalid.
  - `403 Forbidden`, code `FORBIDDEN`, if the logged-in user isn't a student.

## /auth
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST    | `/login`            | Login into the system           | An overall screen for logging into the application                            |

### Call Example: `POST /login`
```javascript
const formData = new URLSearchParams();
formData.append("username", "user@example.com");
formData.append("password", "your_password");

fetch("http://localhost:8080/auth/login", {
  method: "POST",
  headers: {
    "Content-Type": "application/x-www-form-urlencoded",
  },
  body: formData,
})
  .then(response => response.json())
  .then(data => {
    console.log("Token:", data.access_token);
  })
  .catch(error => {
    console.error("Login error:", error);
  });
```
### Return Value Examples
#### `POST /login`
```json
{
  "access_token": "<your-jwt-token>",
  "token_type": "bearer"
}
```

## /feedbacks
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST    | `/{feedback_id}/additional`            | Request for the additional feedback explanation in interactive mode            | Student screen when going over the received feedback in interactive mode and pressing the "request additional explanation"-like button                            |
| PUT    | `/{feedback_id}/invalid`       | Invalidation of the LLM received feedback      | Student screen when going over the received feedback in interactive mode and pressing the "invalidate feedback"-like button                    |
### Return Value Examples
#### `POST /{feedback_id}/additional`
```json
{
  "id": 42,
  "feedback_text": "The system accurately detected the edge case in user input.",
  "initially_fulfilled": true,
  "rule_name": "InputEdgeValidation",
  "rule_description": "Checks whether edge cases in user inputs are handled properly.",
  "additional_feedback_text": "Consider enhancing the regex for better email validation coverage.",
  "is_valid": true
}
```
#### `PUT /{feedback_id}/invalidate`
```
data part is None, only the message gets returned.
```
## /groups
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST    | `/`            | Creation of a new group           | TA screen for creating student groups for a specific semester                            |
| GET    | `/`            | Retrieval of all non-deleted groups in the system, regardless of their `valid_from`/`valid_until` dates and of the logged-in instructor           | Used for the TA assignment creation, and for the "student groups" select on the course creation screen (V2)                            |
| GET    | `/instructor`            | Retrieval of the groups on the logged-in instructor's courses (see `GET /instructor` in the second `## /groups` section below)           | A "my groups" view                            |
 
### Body Examples
#### `POST /`
```json
{
    "name": "G_1_2025",
    "short_name": "G1-2025",
    "valid_from": "2025-01-01T00:00:00",
    "valid_until": "2025-12-31T23:59:59",
}
```
- `short_name` is optional.
### Return Value Examples
#### `POST /`
```json
{
  "id": 7
}
```
- `409 Conflict`, code `GROUP_NAME_ALREADY_EXISTS`, if the name is taken (see the Endpoints V2 error-format note below for the shape of this error).
#### `GET /`
- Instructors only: send the token. `401`, code `UNAUTHORIZED`, if it's missing or invalid; `403`, code `FORBIDDEN`, if the user isn't an instructor.
```json
[
    {
      "id": 1,
      "name": "G_1_2025",
      "short_name": "G1-2025",
      "valid_from": "2025-01-01T00:00:00",
      "valid_until": "2025-12-31T23:59:59",
      "course_id": 17,
      "course_name": "Web Programming"
    },
    {
      "id": 3,
      "name": "G_1_2024-6",
      "short_name": null,
      "valid_from": "2024-01-01T00:00:00",
      "valid_until": "2026-12-31T23:59:59",
      "course_id": null,
      "course_name": null
    }
  ]
```
#### `PUT /{group_id}` and `DELETE /{group_id}`
- `204 No Content` on success.
- `404 Not Found`, code `GROUP_NOT_FOUND`, if the group doesn't exist.
- `PUT` also returns `409 Conflict`, code `GROUP_NAME_ALREADY_EXISTS`, if renaming to an already-used name.

## /roles
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of the present roles in the system            | Role IDs are needed when registering new TAs via TA screen                           |
### Return Value Examples
#### `GET /`
```json
[
  {
    "id": 1,
    "name": "Student"
  },
  {
    "id": 2,
    "name": "TA" 
  }
]
```
## /submission-modes
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of the present submission modes in the system            | Used for the TA assignment creation                            |
### Return Value Examples
#### `GET /`
```json
 [
    {
      "id": 1,
      "name": "Interactive mode",
      "description": "Mode in which students receive information about the quality of their submitted chapters."
    },
    {
      "id": 2,
      "name": "Evaluative mode",
      "description": "Mode in which students receive grades (and reasons behind them) for their submitted chapters."
    }
  ]
```
## /competencies
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of the academic writing competencies            | Choosing a rule's `competencies` and an assignment's `competency_order`                            |
### Return Value Examples
#### `GET /`
```json
[
  { "code": "CON", "name": "Content" },
  { "code": "ORG", "name": "Organisation" },
  { "code": "MCH", "name": "Mechanics" },
  { "code": "GRM", "name": "Grammar" },
  { "code": "VOC", "name": "Vocabulary" }
]
```
- Everywhere else, a competency is sent and returned as its `code`.
## /chapters
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of the present chapters in the system            | Used for the TA assignment creation                            |
### Return Value Examples
#### `GET /`
```json
[
    {
      "id": 1,
      "name": "Problem"
    },
    {
      "id": 2,
      "name": "Teorijske osnove"
    },
    {
      "id": 3,
      "name": "Rešenje"
    },
    {
      "id": 4,
      "name": "Rezultati"
    }
  ]
```
## /users
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST    | `/registration`            | Registration of a new user (TA only)            | TA screen, where the TA is able to register a new TA if needed. Should incorporate GET /roles endpoint                           |
| GET    | `/me`       | Retrieval of the personal user info      | Home page for Students (maybe even TAs) should have personal info showage                    |
| PUT    | `/password`            | Password update            | Student screen if password change is wanted. Maybe same for the TA.                            |
| POST    | `/batch`       | Batch creation of students      | TA screen with the csv file upload button.                    |
| GET    | `/my-students/submissions/evaluative`            | TA Retrieval of evaluative submissions of his assigned students            | For each TA's student, all of the evaluative-assignment submissions are present.                        |
| POST   | `/initial-knowledge`       | TA submission of pretest results      | Students will have a pretest, which will be graded by the TAs. Afterwards, the results (which are going to be written in a csv file) should be uploaded via this endpoint by a TA, so that the initial student knowledge is present in the database.                    |

### Body Examples
#### `POST /registration`
```json
{
    "email": "example@email.com",
    "password": "Example123!",
    "name": "Name",
    "surname": "Surname",
    "role_id": 2,
    "faculty_ids": [1, 2]
}
```
- `faculty_ids` come from `GET /faculties`. An instructor needs at least one, a student exactly one; otherwise `400`.

#### `PUT /password`
```json
{
  "password": "NewPassword123!",
  "confirmed_password": "NewPassword123!"
}
```

#### `POST /batch`
```
A csv file is expected, with the following header columns: 
- Ime,
- Prezime,
- Email, 
- Grupa,
- Indeks,
- Asistent.

```
- Optional column `Fakultet`: the short name of one of the uploading instructor's faculties (see `GET /instructors/me/faculties`). It may be left out or empty only if the instructor has exactly one faculty, which is then used. The same applies to `POST /groups/{group_id}/students/batch`.

#### `POST /batch`
```
A csv file is expected, with the following header columns: 
- Indeks,
- Other fields should be the names of the rules that are being evaluated.
```

### Return Value Examples
#### `POST /registration`
```json
{
    "email": "example@email.com",
    "is_active": true,
    "name": "Name",
    "surname": "Surname",
    "role": "TA",
    "student_index": null
}
```

#### `GET /me`
```json
{
    "email": "example@email.com",
    "is_active": true,
    "name": "Name",
    "surname": "Surname",
    "role": "Student",
    "student_index": "SV-1-2025"
}
```

#### `PUT /password`
- Probably not needed
```json
{
    "email": "example@email.com",
    "is_active": true,
    "name": "Name",
    "surname": "Surname",
    "role": "Student",
    "student_index": "SV-1-2025"
}
```

#### `POST /batch`
```
data part is None, only the message gets returned.
```

#### `GET /my-students/submissions/evaluative`
```json
{
  "users_with_submissions": [
    {
      "user_id": 101,
      "user_index": "SV-1-2025",
      "name": "Name",
      "surname": "Surname",
      "submissions": [
        {
          "submission_id": 501,
          "status": "COMPLETED",
          "submitted_at": "2025-07-20T14:30:00",
          "assignment_name": "Literature Review",
          "assignment_start_date": "2025-07-01T08:00:00",
          "assignment_end_date": "2025-07-15T23:59:00",
          "fulfillment_ratio": 0.875,
          "rules": [
            {
              "rule_id": 201,
              "name": "Clarity",
              "description": "Writing should be clear and precise.",
              "feedback": {
                "feedback_id": 301,
                "feedback_text": "Some sentences could be rephrased for clarity.",
                "final_feedback_text": "Improved clarity after revision."
              },
              "fulfillment": {
                "fulfillment_id": 401,
                "initial_fulfillment_value": 0,
                "final_fulfillment_value": 1
              }
            },
            {
              "rule_id": 202,
              "name": "Structure",
              "description": "Proper organisation of paragraphs.",
              "feedback": {
                "feedback_id": 302,
                "feedback_text": "Paragraphs are well-structured overall.",
                "final_feedback_text": "No further comments."
              },
              "fulfillment": {
                "fulfillment_id": 402,
                "initial_fulfillment_value": 2,
                "final_fulfillment_value": 2
              }
            }
          ]
        }
      ]
    },
    {
      ...
    },
  ]
}
```

#### `POST /initial-knowledge`
```
data part is None, only the message gets returned.
```

# Endpoints V2

- These endpoints replace the initial course-creation cut. Success responses still use the same `{ "message": ..., "data": ... }` wrapper as above, and all timestamps are UTC.
- Rule groups are now independent, reusable entities managed entirely through `/rule-groups` — creating or updating a course only *links* to existing rule groups by id (with a per-assignment `percentage_of_points_in_assignment`); it never creates, edits, or deletes a rule group or its rules.
- **Errors** on these endpoints do *not* use the `{ "message", "data" }` wrapper. They return the raw body shown in each section below, e.g.:
```json
{
  "code": "COURSE_NOT_FOUND",
  "message": "Course not found."
}
```
  `400` is always `VALIDATION_ERROR` (invalid/missing request data, or a request that references a deleted/nonexistent related record), `403` is `FORBIDDEN` (logged in, but without the required role) or a `*_ACCESS_DENIED` code (no access to that resource), `404` is a `*_NOT_FOUND` code, `409` is a `*_ALREADY_EXISTS` code (duplicate name) or a state conflict described in the endpoint's section.
- Across **all** endpoints (V1 included), a missing/invalid token returns `401` with `{"code": "UNAUTHORIZED", "message": ...}` (the FE should ask the user to log in again), a logged-in user without the required role gets `403` with `{"code": "FORBIDDEN", "message": ...}` (the FE should show "no access" and keep the user logged in; `GET /students/me/dashboard` uses its own code, `STUDENT_DASHBOARD_FORBIDDEN`), an unexpected server error returns `500` with `{"code": "INTERNAL_SERVER_ERROR", "message": ...}`, and if the database is unreachable the response is `503` with `{"code": "SERVICE_UNAVAILABLE", "message": ...}`.
- `PUT` and `DELETE` endpoints below return `204 No Content` (no body) on success.
- **Deletes are soft deletes** (an `is_active` flag under the hood). A deleted course/rule group/language: disappears from its `GET` list and `GET /{id}` (404s), frees up its name for reuse, and can no longer be newly *referenced* (linking a deleted rule group into a course, or a deleted language as a course's feedback/submission language, is rejected with `400 VALIDATION_ERROR`). It is **not** retroactively removed from courses that already reference it — those keep displaying it as before.

## /courses
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST   | `/`            | Creation of a new course and its (new) assignments. All `assignments` must be new (no `id`); all `assignments[].rule_groups` must reference existing rule groups by `id` — this endpoint never creates/edits rule groups | Course creation screen |
| PUT    | `/{course_id}`            | Update of a course. `assignments` with `id` are updated, without `id` are created, and existing ones not sent are deleted. `rule_groups` are always references to existing rule groups by `id` | Course edit screen |
| DELETE | `/{course_id}`            | Soft-delete of a course           | Course list "delete" action                            |
| GET    | `/`            | Retrieval of all (active) courses, unscoped           | Admin-style overview of every course in the system                            |
| GET    | `/instructor`            | Retrieval of all courses the logged-in instructor created or was added to           | Instructor's "My courses" screen                            |
| GET    | `/student`            | Retrieval of all courses for the logged-in student's group           | Student's "My courses" screen                            |
| GET    | `/{course_id}`            | Retrieval of a single course by id           | Course edit screen, populating the form when an instructor opens an existing course                            |
| GET    | `/check-name?name=&exclude_id=`            | Check whether a course name is already in use. `exclude_id` is optional and excludes the course being edited from the check           | Called on blur of the "Course name" field when creating/editing a course                            |
| GET    | `/{course_id}/students/mine`            | Retrieval of the logged-in instructor's own assigned students for this course           | Instructor's "my students" view for a course                            |
| GET    | `/{course_id}/students/unassigned`            | Retrieval of every student across **all** of this course's groups that has no instructor yet — a course can have multiple groups, and an instructor doesn't care which group a student is in, just whether they're picked | Instructor's "pick your students" screen, course-wide            |
| GET    | `/{course_id}/students/available-for-group?excluded_ids=57,61`            | Retrieval of every registered, active student **not already in a group on this course**, minus any `excluded_ids` sent (comma-separated). Returns the full matching list, unpaginated | The "add students" picker when creating or editing a student group |
| PUT    | `/{course_id}/students/mine`            | Sets the logged-in instructor's complete list of students for this course (from any of the course's groups). Students added to the list are assigned, students removed from it are unassigned           | Confirming the instructor's course-wide selection            |
| GET    | `/{course_id}/students/mine/submissions/evaluative`            | Retrieval of the logged-in instructor's assigned students on this course, each with their completed evaluative submissions for this course and a points summary. Students with no completed evaluative submissions are included too           | Grading page, after the instructor picks a course (from `GET /instructor`)            |
| GET    | `/{course_id}/assignments/submission-overview`            | Retrieval of every assignment of the course with how many students submitted it and its rule groups           | Submitted assignments list, after the instructor picks a course            |
| GET    | `/{course_id}/assignments/{assignment_id}/submissions/zip`            | Download of a zip with each student's latest submitted PDF for the assignment, in one folder per instructor           | "Download submissions" action on the submitted assignments list            |
| GET    | `/{course_id}/points/export`            | Download of an Excel file with every student of the course, one row each, and their points on each evaluative assignment           | "Export points" action for a course            |
| GET    | `/{course_id}/submissions/{submission_id}/evaluation`            | Everything needed to view and grade one evaluative submission: course, student, assignment, the submitted file, the AI's suggested grades and the instructor's final grades per rule (grouped by rule group), points, and what the instructor is allowed to do           | Submission evaluation page (create/edit/view)            |
| POST   | `/{course_id}/submissions/{submission_id}/evaluation/final`            | First grading of a submission: the instructor's final grade and feedback for every rule           | "Save" on the evaluation page when `grading_status` is `NOT_GRADED` and `permissions.can_grade` is `true`            |
| PUT    | `/{course_id}/submissions/{submission_id}/evaluation/final`            | Replaces an existing final evaluation. Every rule must be sent again, changed or not           | "Save" on the evaluation page when `grading_status` is `GRADED` and `permissions.can_edit_grade` is `true`            |

### Body Examples
#### `POST /`
```json
{
  "name": "Web Programming",
  "start_date": "2026-02-16T00:00:00.000Z",
  "end_date": "2026-06-30T23:59:59.000Z",
  "max_amount_of_points": 100,
  "feedback_language_id": 1,
  "submission_language_ids": [1, 2],
  "instructor_ids": [1, 4],
  "assignments": [
    {
      "name": "HTML & CSS Fundamentals",
      "description": "Build a semantic page and style it with CSS.",
      "start_date": "2026-03-02T00:00:00.000Z",
      "end_date": "2026-03-22T23:59:59.000Z",
      "submission_mode_id": 2,
      "percentage_of_points_in_course": 20,
      "min_words": 500,
      "max_words": 900,
      "builds_on_previous": false,
      "initial_text": null,
      "competency_order": [["CON", "ORG"], ["GRM"]],
      "rule_groups": [
        { "id": 3, "percentage_of_points_in_assignment": 60 }
      ]
    }
  ]
}
```
- An assignment's `description` is optional text shown to students and instructors. Whitespace is trimmed, and an empty or missing value is stored as `null`.
- `min_words` and `max_words` are **required** for every assignment (whole numbers, 1 to 200,000, `min_words` ≤ `max_words`). For an evaluative assignment they apply to the whole uploaded document; for an interactive one to the text written in the editor, where only the maximum is enforced.
- `submission_mode_id`: `1` interactive, `2` evaluative, `3` both. With `3`, two separate assignments are created with everything else the same: an interactive one and an evaluative one. From then on `GET` returns them with `1` and `2`, and each is edited on its own. An assignment that already has an `id` can't be sent with `3` (`400 VALIDATION_ERROR`).
- `percentage_of_points_in_course`: only evaluative assignments carry points. For an interactive one it's always `null`, whatever is sent. If it's missing for an evaluative one, that one gets 100 / the number of evaluative assignments.
- `builds_on_previous` (default `false`): interactive mode gives the AI the student's earlier chapters as context (see `## Interactive mode`).
- `initial_text` (default `null`): a text the student starts from in interactive mode, e.g. one with mistakes to correct. It's in the editor's own format, like `draft.content`, stored as it is, up to 2,000,000 characters; a blank one is stored as `null`.
- `competency_order` (default `[]`): in which order interactive mode checks the rules, as a list of steps, each a list of competencies: `[["CON", "ORG"], ["GRM"], ["MCH", "VOC"]]` (see **Order of checking** in `## Interactive mode`). The codes are listed in `## /rule-groups`. A competency can be in only one step (`400 VALIDATION_ERROR`); empty steps are dropped. Neither this nor `initial_text` affects evaluative assignments.
#### `PUT /{course_id}`
- Same shape as `POST /`, except assignments may carry an `id` (update) or omit it (create); any existing assignment not present in the payload is deleted.
- An assignment's `description` is replaced like every other field: leave it out (or send `null`) and the stored one is cleared.
- An assignment a student has already written in (interactive mode) can't be removed: `409 ASSIGNMENT_HAS_STUDENT_WORK` with `data: { "assignments": [ { "id": 12, "name": "Introduction" } ] }`.
#### `POST /{course_id}/submissions/{submission_id}/evaluation/final` and `PUT /{course_id}/submissions/{submission_id}/evaluation/final`
```json
{
  "rule_evaluations": [
    {
      "rule_id": 201,
      "final_feedback_text": "Siri problem je dobro predstavljen, ali kontekst treba dodatno razraditi.",
      "final_fulfillment_value": 1
    },
    {
      "rule_id": 202,
      "final_feedback_text": "Osnovni koncepti su jasno definisani i pravilno upotrebljeni.",
      "final_fulfillment_value": 2
    }
  ]
}
```
- `rule_evaluations` must contain **every** rule of the submission (the rules listed in `GET .../evaluation`) exactly once — on `PUT` too, including unchanged ones.
- `final_fulfillment_value` is `0`, `1` or `2` (see `fulfillment_scale` in `GET .../evaluation`).

### Return Value Examples
#### `POST /`
```json
{
  "id": 17
}
```
- `409 Conflict`, code `COURSE_NAME_ALREADY_EXISTS`, if the name is taken.
- `400 Bad Request`, code `VALIDATION_ERROR`, if the body is invalid, or references a rule group / language id that doesn't exist (or has been deleted).

#### `PUT /{course_id}`
- `204 No Content` on success.
- `404 Not Found`, code `COURSE_NOT_FOUND`.
- `409 Conflict`, code `COURSE_NAME_ALREADY_EXISTS`.
- `409 Conflict`, code `ASSIGNMENT_HAS_STUDENT_WORK` (see the body example above).
- `400 Bad Request`, code `VALIDATION_ERROR` (same cases as `POST /`).

#### `DELETE /{course_id}`
- `204 No Content` on success.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if it doesn't exist or was already deleted.

#### `GET /`
```json
[
  {
    "id": 1,
    "name": "Web Programming",
    "start_date": "2026-02-16T00:00:00Z",
    "end_date": "2026-06-30T23:59:59Z",
    "max_amount_of_points": 100,
    "feedback_language": {
      "id": 1,
      "name": "Serbian",
      "short_name": "SR"
    },
    "submission_languages": [
      {
        "id": 1,
        "name": "Serbian",
        "short_name": "SR"
      }
    ],
    "student_groups": [
      {
        "id": 1,
        "name": "Business Informatics 2026 - Group A",
        "short_name": "BI 2026-A"
      }
    ],
    "instructors": [
      {
        "id": 4,
        "name": "Ulrich",
        "surname": "Pantic"
      }
    ],
    "assignments": [
      {
        "id": 1,
        "name": "HTML & CSS Fundamentals",
        "description": "Build a semantic page and style it with CSS.",
        "start_date": "2026-03-02T00:00:00Z",
        "end_date": "2026-03-22T23:59:59Z",
        "submission_mode_id": 2,
        "submission_mode_name": "Evaluative mode",
        "percentage_of_points_in_course": 20,
        "min_words": 500,
        "max_words": 900,
        "builds_on_previous": false,
        "initial_text": null,
        "competency_order": [["CON", "ORG"], ["GRM"]],
        "rule_groups": [
          {
            "id": 3,
            "name": "HTML & CSS",
            "percentage_of_points_in_assignment": 60,
            "rules": [
              {
                "id": 1,
                "name": "Semantic Elements",
                "user_description": "Use semantic tags like main.",
                "generated_description": "Use semantic HTML tags such as main.",
                "include_in_prompt": true,
                "competencies": ["CON", "ORG"]
              }
            ]
          }
        ]
      }
    ],
    "audit": {
      "created_at": "2026-08-19T10:42:15Z",
      "created_by": { "id": 4, "name": "Ulrich", "surname": "Pantic" },
      "updated_at": "2026-08-20T14:17:03Z",
      "updated_by": { "id": 7, "name": "Ana", "surname": "Petrovic" }
    }
  },
  {
    ...
  }
]
```
#### `GET /instructor`
- Same shape (and same objects) as `GET /`, just filtered to the courses the logged-in instructor created or was added to as an instructor.
#### `GET /student`
- Same shape (and same objects) as `GET /`, just filtered to the courses whose groups the logged-in student belongs to. Returns an empty array (with `data: []`) if the student isn't in a group.
#### `GET /{course_id}`
- Same shape as a single object from `GET /`.
- Deleted rule groups aren't listed under an assignment.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the id doesn't exist or was deleted.
#### `GET /check-name`
```json
{
  "name_available": true
}
```
- `name_available: true` means the name is free to use (this includes names freed up by a deleted course).
#### `GET /{course_id}/students/mine`
```json
[
  {
    "id": 57,
    "name": "Petar",
    "surname": "Petrovic",
    "email": "petar@example.com",
    "index": "SV-1-2026",
    "faculty": "FTN",
    "is_active": true
  },
  {
    ...
  }
]
```
#### `GET /{course_id}/assignments/submission-overview`
- Deleted rule groups aren't listed under an assignment.
```json
{
  "course": {
    "id": 1,
    "name": "Probni naziv kursa"
  },
  "assignments": [
    {
      "id": 201,
      "name": "Zadatak 1",
      "description": "Opis zadatka.",
      "start_date": "2026-08-03T00:00:00",
      "end_date": "2026-08-07T00:00:00",
      "submission_mode_id": 2,
      "percentage_of_points_in_course": 80,
      "min_words": 500,
      "max_words": 900,
      "submitted_count": 12,
      "rule_groups": [
        {
          "id": 31,
          "name": "UX/UI Design",
          "percentage_of_points_in_assignment": 20,
          "rules_count": 15
        }
      ]
    }
  ]
}
```
- `min_words` / `max_words`: the assignment's word limits (see `## /courses`).
- Every assignment of the course is listed (evaluative and interactive), ordered by start date. An assignment nobody submitted has `submitted_count: 0`.
- `submitted_count` is the number of students with at least one `COMPLETED` submission for the assignment. A student who submitted several times counts once; uploads still processing (`PENDING`) or `FAILED` don't count.
- `rule_groups` are the rule groups linked to the assignment, sorted by name (same order as on the evaluation page). `rules_count` is the number of rules in the rule group.
- Access: the instructor must have created the course or been added to it.
- `400 Bad Request`, code `INVALID_COURSE_ID`, if `course_id` isn't a positive integer.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the course doesn't exist or was deleted.
- `403 Forbidden`, code `COURSE_ACCESS_DENIED`, if the logged-in instructor has no access to the course.
#### `GET /{course_id}/assignments/{assignment_id}/submissions/zip`
```
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Disposition: attachment; filename="assignment-201-submissions.zip"
```
- Returns the zip file itself, not wrapped in `{ "message", "data" }`. Like every endpoint it needs the login token, so the FE has to download it with an authenticated request (e.g. `fetch` → blob) rather than a plain link.
- Contains each student's **latest** uploaded PDF for the assignment, whatever its status (an upload that's still processing or whose AI grading failed is still the student's latest paper). Older uploads are left out.
- Files are in one folder per instructor (`{name}_{surname}/`), the instructor the student is assigned to on this course, or `Unassigned/` if none. Each file is named `{index}_{name}_{surname}.pdf`.
- Includes all students of the course, not only the logged-in instructor's.
- An assignment with no submissions returns `200` with an empty zip.
- Access: the instructor must have created the course or been added to it.
- `400 Bad Request`, code `INVALID_COURSE_ID` / `INVALID_ASSIGNMENT_ID`, if `course_id` / `assignment_id` isn't a positive integer.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the course doesn't exist or was deleted.
- `404 Not Found`, code `ASSIGNMENT_NOT_FOUND`, if the assignment doesn't exist or belongs to a different course.
- `403 Forbidden`, code `COURSE_ACCESS_DENIED`, if the logged-in instructor has no access to the course.
#### `GET /{course_id}/points/export`
```
HTTP/1.1 200 OK
Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
Content-Disposition: attachment; filename="course-12-points.xlsx"
```
- Returns the `.xlsx` file itself, not wrapped in `{ "message", "data" }`. Like the zip download, the FE has to fetch it with the login token (e.g. `fetch` → blob) and name the saved file itself or rely on the default.
- One sheet, `Points`:

| Index | Name | Surname | Essay 1 (max 20) | Essay 2 (max 30) | Total (max 50) |
|---|---|---|---|---|---|
| SW 1/2026 | Ana | Anić | 16.5 | 24 | 40.5 |
| SW 2/2026 | Marko | Marković | 12 |  | 12 |

- **Rows:** every active student who is in one of the course's groups (not only the logged-in instructor's students), including students with no submissions, sorted by surname and name.
- **Assignment columns:** every evaluative assignment of the course, including upcoming ones and ones nobody submitted, ordered by start date. Interactive assignments are left out.
- **Cells:** the final points of the student's latest completed submission. Empty if there is no such submission, it isn't graded yet, or the assignment has no points set up. `0` means graded with zero points.
- **Total:** the sum of the points in the row. Its `(max …)` covers all listed assignments, graded or not, so it differs from `summary.max_points` of `GET /{course_id}/students/mine/submissions/evaluative`.
- A `(max …)` is left out of a header if the course or the assignment has no points set up, and out of the `Total` header if any assignment has none. The `Total` cells are empty if no assignment has points set up.
- A course with no students has only the header row; a course with no evaluative assignments has no assignment columns.
- Access: the instructor must have created the course or been added to it.
- `400 Bad Request`, code `INVALID_COURSE_ID`, if `course_id` isn't a positive integer.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the course doesn't exist or was deleted.
- `403 Forbidden`, code `COURSE_ACCESS_DENIED`, if the logged-in instructor has no access to the course.
#### `GET /{course_id}/students/mine/submissions/evaluative`
```json
{
  "students_with_submissions": [
    {
      "student_id": 101,
      "student_index": "SV_13_2022",
      "name": "Mihajlo",
      "surname": "Orlovic",
      "summary": {
        "completed_submissions_count": 2,
        "ungraded_submissions_count": 1,
        "achieved_points": 19.34,
        "max_points": 45
      },
      "submissions": [
        {
          "submission_id": 501,
          "submission_status": "COMPLETED",
          "grading_status": "GRADED",
          "submitted_at": "2026-03-30T12:27:00",
          "assignment": {
            "id": 201,
            "name": "Poglavlje Problem 2026 (Evaluativni)",
            "description": "Opis zadatka.",
            "start_date": "2026-03-23T00:00:00",
            "end_date": "2026-04-06T23:59:00",
            "max_points": 22.5
          },
          "result": {
            "fulfillment_ratio": 0.8596,
            "achieved_points": 19.34
          }
        },
        {
          "submission_id": 502,
          "submission_status": "COMPLETED",
          "grading_status": "NOT_GRADED",
          "submitted_at": "2026-04-18T09:40:00",
          "assignment": {
            "id": 202,
            "name": "Poglavlje Resenje 2026 (Evaluativni)",
            "start_date": "2026-04-08T00:00:00",
            "end_date": "2026-05-04T23:59:00",
            "max_points": 22.5
          },
          "result": null
        }
      ]
    },
    {
      "student_id": 102,
      "student_index": "SV_21_2022",
      "name": "Katalin",
      "surname": "Nagy",
      "summary": {
        "completed_submissions_count": 0,
        "ungraded_submissions_count": 0,
        "achieved_points": 0,
        "max_points": 0
      },
      "submissions": []
    }
  ]
}
```
- Each `assignment` (also on the evaluation page, `GET .../evaluation`) has `min_words` and `max_words`, the assignment's word limits.
- Only students assigned to the logged-in instructor on this course are returned (see `PUT /{course_id}/students/mine`), ordered by surname and name.
- Only `COMPLETED` submissions are returned (the only ones an instructor can grade), for assignments of this course whose submission mode is evaluative. Submissions are ordered by assignment start date.
- If a student has more than one completed submission for the same assignment, only the latest one is returned and counted in `summary`. Older ones (and newer `PENDING`/`FAILED` uploads) are left out.
- `grading_status` is `GRADED` once the instructor has graded the submission (`POST /{course_id}/submissions/{submission_id}/evaluation/final`), otherwise `NOT_GRADED`. `result` is `null` until it's graded.
- `assignment.max_points` = the course's `max_amount_of_points` × the assignment's `percentage_of_points_in_course` / 100. It's `null` if either value isn't set.
- `result.fulfillment_ratio` is the submission's grade (0–1, weighted by rule group — see `GET /{course_id}/submissions/{submission_id}/evaluation` below), and `result.achieved_points` = `fulfillment_ratio` × `max_points`, rounded to 2 decimals.
- `assignment.max_points` and `result.achieved_points` are read from the stored points (see **Stored points** under `GET /{course_id}/submissions/{submission_id}/evaluation`).
- `summary.max_points` adds up `max_points` over all of the student's completed submissions, graded or not; `summary.achieved_points` adds up `achieved_points` over the graded ones only. Both are read from the stored course totals (see **Course totals** under `GET /{course_id}/submissions/{submission_id}/evaluation`), and are `0` for a student with no completed evaluative submissions. The student sees the same numbers in `course` on `GET /assignments/active` and `/previous`.
- Access: the instructor must have created the course or been added to it as an instructor.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the course doesn't exist or was deleted.
- `403 Forbidden`, code `COURSE_ACCESS_DENIED`, if the logged-in instructor has no access to the course.
- `401 Unauthorized`, code `UNAUTHORIZED`, if the token is missing or invalid.
- `403 Forbidden`, code `FORBIDDEN`, if the logged-in user isn't an instructor.
- A valid course with no assigned students returns `200` with `"students_with_submissions": []`.
#### `GET /{course_id}/submissions/{submission_id}/evaluation`
```json
{
  "course": { "id": 1, "name": "Probni naziv kursa" },
  "student": {
    "student_id": 101,
    "student_index": "SV_13_2022",
    "name": "Mihajlo",
    "surname": "Orlovic"
  },
  "assignment": {
    "id": 201,
    "name": "Poglavlje Problem 2026 (Evaluativni)",
    "description": "Opis zadatka.",
    "start_date": "2026-03-23T00:00:00",
    "end_date": "2026-04-06T23:59:00",
    "max_points": 22.5
  },
  "submission": {
    "id": 501,
    "status": "COMPLETED",
    "submitted_at": "2026-03-30T12:27:00",
    "file": {
      "name": "poglavlje-problem.pdf",
      "mime_type": "application/pdf",
      "download_url": "/submissions/501/file"
    }
  },
  "evaluation": {
    "grading_status": "GRADED",
    "ai_suggested_result": { "fulfillment_ratio": 0.75, "achieved_points": 16.88 },
    "final_result": { "fulfillment_ratio": 0.85, "achieved_points": 19.13 },
    "graded_at": "2026-04-19T10:35:00",
    "graded_by": { "instructor_id": 7, "name": "Teodor", "surname": "Sakal Franciskovic" }
  },
  "fulfillment_scale": [
    { "value": 0, "code": "NOT_FULFILLED" },
    { "value": 1, "code": "PARTIALLY_FULFILLED" },
    { "value": 2, "code": "FULFILLED" }
  ],
  "rule_groups": [
    {
      "id": 31,
      "name": "Sadrzaj i relevantnost",
      "position": 1,
      "percentage_of_points_in_assignment": 60,
      "summary": {
        "rules_count": 2,
        "finalized_rules_count": 2,
        "max_points": 13.5,
        "ai_suggested_achieved_points": 10.13,
        "final_achieved_points": 10.13
      },
      "rules": [
        {
          "id": 201,
          "position": 1,
          "name": "Siri problem",
          "include_in_prompt": true,
          "competencies": ["CON", "ORG"],
          "description": "Siri problem koji rad obradjuje treba da bude jasno predstavljen.",
          "evaluation": {
            "ai_suggestion": {
              "feedback_text": "Siri problem je delimicno predstavljen.",
              "fulfillment_value": 1
            },
            "final": {
              "feedback_text": "Siri problem je dobro predstavljen, ali kontekst treba razraditi.",
              "fulfillment_value": 1
            }
          }
        },
        {
          ...
        }
      ]
    },
    {
      ...
    }
  ],
  "permissions": {
    "can_view": true,
    "can_grade": false,
    "can_edit_grade": true
  }
}
```
- **Access:** only the instructor the student is assigned to on this course (see `PUT /{course_id}/students/mine`), who must also have created or been added to the course, can view or grade the evaluation. Everyone else gets `403`.
- **Which rules:** the rules the AI evaluated for this submission, even if the rule group was edited later. Rule groups are sorted alphabetically by name, and rules alphabetically by name inside each rule group, using the language-neutral Unicode order: upper/lower case and accents are ignored (so `Č` sorts with `C` and `Á` with `A`), and other scripts (Greek, Cyrillic, …) come after Latin. `position` is that order, starting at 1 (for rules, restarting in each rule group). A rule's `description` is its instructor-written description, and `generated_description` is its more precise version for display (see `## /rule-groups`), `null` until generated.
- **`include_in_prompt`:** `false` means the rule isn't part of the AI prompt, so the AI doesn't grade it (the FE can show "Ovo pravilo nije uključeno u AI prompt."). It's the rule's **current** setting: if the rule was edited after the AI evaluated this submission, it can differ from what applied then.
- **Grades per rule:** `ai_suggestion` is the AI's grade and explanation. `final` is the instructor's, and is `null` until the submission is graded.
- **Points:** `assignment.max_points` = the course's `max_amount_of_points` × the assignment's `percentage_of_points_in_course` / 100 (`null` if either isn't set). Each rule group's `summary.max_points` is its share of that, based on `percentage_of_points_in_assignment`.
- **How the score is computed:** each rule group's score is the sum of its rules' grades divided by 2 × its number of graded rules, and the groups are combined using their `percentage_of_points_in_assignment`. Example: group A (60%) fully met and group B (40%) half met gives 0.6 × 1 + 0.4 × 0.5 = 0.8. If any rule group has no percentage set, all rule groups count equally; percentages that don't add up to 100 are scaled so a fully met submission always gets 1. `ai_suggested_result` applies this to the AI's grades and `final_result` to the instructor's (`null` until graded). `achieved_points` = `fulfillment_ratio` × `max_points`, rounded to 2 decimals.
- **Stored points:** each evaluative submission's `max_points`, AI-suggested points and final points are calculated on the backend and stored in the `submission_points` table. They're written when the AI finishes grading, updated when the instructor saves or edits the final grades, and recalculated for every completed submission of the course whenever the course is saved (`PUT /courses/{course_id}`), since its `max_amount_of_points`, assignment `percentage_of_points_in_course` or rule group percentages may have changed. A recalculation uses the current settings for both the AI's and the instructor's grades. `assignment.max_points`, `ai_suggested_result.achieved_points` and `final_result.achieved_points` here, the grading list and the student's `GET /assignments/active` and `/previous` all read from this table. Rule group points in `summary` are still calculated on each request.
- **Course totals:** each student's total for a course is stored in the `user_course_points` table: `max_points` adds up the maximum of the student's latest completed evaluative submission for each assignment, graded or not, and `achieved_points` adds up the final points of the graded ones. It's updated together with the submission points (when the AI finishes, when final grades are saved or edited, and for every student of the course when the course is saved).
- **`graded_at` / `graded_by`:** the last time the final evaluation was saved, and by whom (`null` for submissions graded before this was tracked).
- **`submission.file`:** `null` if no file was stored. `name` is the original upload's file name; older submissions get a generated one (`{student_index}-{assignment-name}.pdf`). Download it with `GET /submissions/{submission_id}/file` (needs the login token).
- **`permissions`:** `can_grade` is `true` for a `COMPLETED`, not yet graded submission (→ `POST .../evaluation/final`); `can_edit_grade` is `true` for a graded one (→ `PUT .../evaluation/final`). Submissions that aren't `COMPLETED` can be viewed but not graded.
- `404 Not Found`, code `COURSE_NOT_FOUND`, if the course doesn't exist or was deleted.
- `404 Not Found`, code `SUBMISSION_NOT_FOUND`, if the submission doesn't exist, isn't in this course, or isn't on an evaluative assignment.
- `403 Forbidden`, code `SUBMISSION_EVALUATION_ACCESS_DENIED`, see **Access** above.
#### `POST /{course_id}/submissions/{submission_id}/evaluation/final` and `PUT /{course_id}/submissions/{submission_id}/evaluation/final`
```json
{
  "grading_status": "GRADED",
  "ai_suggested_result": { "fulfillment_ratio": 0.75, "achieved_points": 16.88 },
  "final_result": { "fulfillment_ratio": 0.85, "achieved_points": 19.13 },
  "graded_at": "2026-04-19T10:35:00",
  "graded_by": { "instructor_id": 7, "name": "Teodor", "surname": "Sakal Franciskovic" }
}
```
- Returns the updated `evaluation` object (same shape as in `GET .../evaluation`). `POST` returns `201 Created`, `PUT` returns `200 OK`.
- `PUT` fully replaces the existing final evaluation, and both set `graded_by`/`graded_at` to the current instructor and time.
- Saving is all-or-nothing: if anything fails validation, nothing is saved.
- `400 Bad Request`, code `VALIDATION_ERROR`, if the body is invalid (e.g. a value outside 0–2), or `rule_evaluations` doesn't contain every rule of the submission exactly once. In the second case, `data` lists the problem rule ids:
```json
{
  "code": "VALIDATION_ERROR",
  "message": "rule_evaluations must contain every rule of this submission exactly once.",
  "data": { "duplicate_rule_ids": [], "unknown_rule_ids": [999], "missing_rule_ids": [204] }
}
```
- `404 Not Found`, code `COURSE_NOT_FOUND` / `SUBMISSION_NOT_FOUND`, same as `GET .../evaluation`.
- `403 Forbidden`, code `SUBMISSION_EVALUATION_ACCESS_DENIED`, same as `GET .../evaluation`.
- `409 Conflict`, code `SUBMISSION_NOT_READY_FOR_GRADING`, if the submission isn't `COMPLETED`.
- `POST` only: `409 Conflict`, code `EVALUATION_ALREADY_GRADED`, if the submission is already graded (use `PUT`).
- `PUT` only: `404 Not Found`, code `FINAL_EVALUATION_NOT_FOUND`, if the submission hasn't been graded yet (use `POST`).
#### `GET /{course_id}/students/unassigned`
- Same shape as `GET /{course_id}/students/mine` above, but the unassigned pool — aggregated across every group linked to this course.
- Only students of the logged-in instructor's faculties are returned.
- `404 Not Found`, code `COURSE_NOT_FOUND`.
#### `GET /{course_id}/students/available-for-group`
- Only students of the logged-in instructor's faculties are returned.
- Same item shape as `GET /{course_id}/students/mine` above (`id`, `name`, `surname`, `email`, `index`, `faculty`, `is_active`).
- `excluded_ids` is an optional single query param holding a comma-separated list of ids (`?excluded_ids=57,61`)
- `404 Not Found`, code `COURSE_NOT_FOUND`.
#### `PUT /{course_id}/students/mine`
```json
{
  "student_ids": [79, 81]
}
```
- `student_ids` is the logged-in instructor's **complete** new list of students for this course, not a delta. Students in the list who aren't yet yours get assigned to you; students currently yours who are missing from the list get unassigned. Send `[]` to unassign all of your students.
- Only your own assignments are affected — you can't unassign another instructor's students by leaving them out.
- Students can come from **any** of the course's groups — no need to know which group a student belongs to.
- All-or-nothing: if anything fails validation, nothing changes.
- `204 No Content` on success.
- `404 Not Found`, code `COURSE_NOT_FOUND`.
- `400 Bad Request`, code `VALIDATION_ERROR`, if `student_ids` has duplicates, or a newly added student isn't in any group linked to this course.
- `409 Conflict`, code `STUDENT_ALREADY_ASSIGNED`, if one or more newly added students are already assigned to another instructor (including a genuine race between two instructors — the loser gets this error). The conflicting students are listed in `data`:
```json
{
  "code": "STUDENT_ALREADY_ASSIGNED",
  "message": "One or more students are already assigned to another instructor for this course.",
  "data": { "student_ids": [81] }
}
```

## /rule-groups
- When a rule group is saved, an LLM call in the background turns each new or changed rule's `user_description` into two generated texts. The call covers the whole group, so rules don't overlap. Rules whose description didn't change keep their existing texts.
- `competencies` (default `[]`): which academic writing competencies a rule covers, any of `CON` (content), `ORG` (organisation), `MCH` (mechanics), `GRM` (grammar) and `VOC` (vocabulary). Returned in that order, without duplicates; an unknown code gives `400 VALIDATION_ERROR`. `PUT` replaces them like every other field, so leaving them out clears them. They don't affect evaluative grading.
  - **Grading criteria**, used only by the AI grader and not returned by the API: up to 4 yes/no checks, plus a line defining grades 2, 1 and 0.
  - **`generated_description`**: the instructor's description restated for display. It keeps the meaning and is only made more precise where needed. It's returned on rules in `/rule-groups`, `/courses`, `/assignments/{assignment_id}/rules` and the evaluation page, and is `null` until generated.
- Both are written in the language of the rule's description.
- If generation fails or hasn't finished when a paper is graded, grading generates them first. If that also fails, the AI grades from the instructor's description directly.
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST   | `/`            | Creation of a new, standalone rule group and its rules           | Rule group creation screen, or "create a new rule group" flow while building a course |
| PUT    | `/{rule_group_id}`            | Update of a rule group. Rules with `id` are updated, without `id` are created, existing ones not sent are deleted | Rule group edit screen |
| DELETE | `/{rule_group_id}`            | Soft-delete of a rule group           | Rule group library "delete" action                            |
| GET    | `/`            | Retrieval of all (active) rule groups           | Library of all rule groups, for picking existing ones when building a course            |
| GET    | `/instructor`            | Retrieval of the rule groups created by the logged-in instructor, plus rule groups used in any course they created or were added to (mirrors `GET /courses/instructor`)           | A "my rule groups" view/filter            |
| GET    | `/{rule_group_id}`            | Retrieval of a single rule group           | Rule group edit screen            |
| GET    | `/check-name?name=&exclude_id=`            | Check whether a rule group name is already in use. `exclude_id` is optional and excludes the rule group being edited from the check           | Called on blur of the "Rule group name" field                            |

### Body Examples
#### `POST /`
```json
{
  "name": "JavaScript Coding Style",
  "rules": [
    {
      "name": "Use Const",
      "user_description": "Always prefer const",
      "include_in_prompt": true,
      "competencies": ["CON", "ORG"]
    }
  ]
}
```
#### `PUT /{rule_group_id}`
```json
{
  "name": "JavaScript Coding Standards",
  "rules": [
    {
      "id": 11,
      "name": "Use Const",
      "user_description": "Prefer const whenever possible",
      "include_in_prompt": true,
      "competencies": ["CON", "ORG"]
    },
    {
      "name": "Use Strict Equality",
      "user_description": "Prefer === over ==",
      "include_in_prompt": true,
      "competencies": ["CON", "ORG"]
    }
  ]
}
```

### Return Value Examples
#### `POST /`
```json
{
  "id": 17
}
```
- `409 Conflict`, code `RULE_GROUP_NAME_ALREADY_EXISTS`, if the name is taken.
- `400 Bad Request`, code `VALIDATION_ERROR`, if the body is invalid.

#### `PUT /{rule_group_id}`
- `204 No Content` on success.
- `404 Not Found`, code `RULE_GROUP_NOT_FOUND`.
- `409 Conflict`, code `RULE_GROUP_NAME_ALREADY_EXISTS`.

#### `DELETE /{rule_group_id}`
- `204 No Content` on success.
- `404 Not Found`, code `RULE_GROUP_NOT_FOUND`, if it doesn't exist or was already deleted.
- `409 Conflict`, code `RULE_GROUP_IN_USE`, if an assignment of a (non-deleted) course still links the rule group. Nothing is deleted, and the courses that use it are listed in `data`. Remove the rule group from those assignments (`PUT /courses/{course_id}`) first. `number_of_courses` on the rule group (`GET /`) is how many courses use it; `0` means it can be deleted.
```json
{
  "code": "RULE_GROUP_IN_USE",
  "message": "The rule group is used by assignments and can't be deleted.",
  "data": { "courses": [ { "id": 10, "name": "Web Programming" } ] }
}
```
- A rule group is only deletable while no assignment links it, so every assignment keeps all its rule groups and the percentages still add up. Links in deleted courses don't count.
- Saving a course and deleting a rule group are serialised, so a delete racing with a course save either fails with `409` or makes the save fail with `400` (rule group not found); neither leaves a broken link.

#### `GET /`
```json
[
  {
    "id": 3,
    "name": "HTML & CSS",
    "number_of_courses": 1,
    "courses": [
      {
        "id": 1,
        "name": "Web Programming",
        "start_date": "2026-02-16T00:00:00",
        "end_date": "2026-06-30T23:59:59",
        "audit": {
          "created_at": "2026-08-19T10:42:15Z",
          "created_by": { "id": 4, "name": "Ulrich", "surname": "Pantic" },
          "updated_at": "2026-08-20T14:17:03Z",
          "updated_by": { "id": 7, "name": "Ana", "surname": "Petrovic" }
        }
      }
    ],
    "rules": [
      {
        "id": 1,
        "name": "Semantic Elements",
        "user_description": "Use semantic tags like main.",
        "generated_description": "Use semantic HTML tags such as main.",
        "include_in_prompt": true,
        "competencies": ["CON", "ORG"]
      }
    ],
    "audit": {
      "created_at": "2026-08-19T10:42:15Z",
      "created_by": { "id": 12, "name": "Ulrich", "surname": "Pantic" },
      "updated_at": "2026-08-20T14:17:03Z",
      "updated_by": { "id": 7, "name": "Ana", "surname": "Petrovic" }
    }
  },
  {
    ...
  }
]
```
- Note: `number_of_courses` (`= courses.length`) is kept alongside the new `courses` array — the array is the actual list of courses that link this rule group (via one of their assignments), each with its own `id`/`name`/`audit` (the *course's* audit, not the rule group's). Empty array (and `number_of_courses: 0`) if it isn't linked to any course yet.
- Note: `percentage_of_points_in_assignment` is not part of the rule group anymore (a rule group can be linked to several assignments, each with its own percentage) — it only appears nested inside a course's `assignments[].rule_groups[]` (see `GET /courses/{course_id}`).
#### `GET /instructor`
- Same shape (and same objects) as `GET /`, filtered to rule groups the logged-in instructor created **or** that are used in a course they created or were added to as an instructor — same "created or added to" logic as `GET /courses/instructor`.
#### `GET /{rule_group_id}`
- Same shape as a single object from `GET /`.
- `404 Not Found`, code `RULE_GROUP_NOT_FOUND`, if the id doesn't exist or was deleted.
#### `GET /check-name`
```json
{
  "name_available": false
}
```

## /groups
- "Student groups" are the same `Group` entity documented in the `## /groups` section above (v1) — there's no separate `/student_groups` endpoint.
- A group is tied to exactly one course at a time. The course it's tied to **can be changed later** via `PUT /{group_id}`.
- Membership rule: a student can belong to groups on **different** courses at the same time (e.g. one group for "Web Programming", another for "Databases"), but can only be in **one** group per course. 
- Instructor self-assignment (picking which students are "theirs") is **course-scoped, not group-scoped** — a course can have multiple groups, and an instructor doesn't care which group a student came from. See `GET /courses/{course_id}/students/unassigned`, `GET /courses/{course_id}/students/mine`, and `PUT /courses/{course_id}/students/mine` in the `## /courses` section above.
- Authorization: any authenticated `Instructor` can create/view/edit a group on any active course — there's no per-course ownership check (matches every other course-linked endpoint in this API, e.g. the course-scoped assign/unassign above). Admin-level restrictions (limiting group management to specific instructors) are a known open item, not yet designed.
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST   | `/`            | Creation of a new student group tied to a course, with a pre-selected student list           | Final step of the "create student group" flow, after searching/filtering students            |
| GET    | `/{group_id}`            | Full detail of one student group: its course, its current roster, and audit info           | Student group view/edit screen, loading an existing group            |
| PUT    | `/{group_id}`            | Update of a student group. `course_id`, if sent, re-links the group to a different course. `student_ids`, if sent, fully replaces the group's roster (add/remove); omit either to leave it untouched           | Student group edit screen            |
| DELETE | `/{group_id}`            | Soft-delete of a student group           | Student group list "delete" action            |
| GET    | `/`            | Retrieval of all non-deleted student groups in the system, regardless of their `valid_from`/`valid_until` dates (includes `short_name`). Instructors only           | Used for the "student groups" select on the course creation screen                            |
| GET    | `/instructor`            | Retrieval of the student groups on courses the logged-in instructor created or was added to, grouped by course           | Instructor's "My groups" screen                            |

### Body Examples
#### `POST /`
```json
{
    "name": "G_1_2025",
    "short_name": "G1-2025",
    "valid_from": "2025-01-01T00:00:00",
    "valid_until": "2025-12-31T23:59:59",
    "course_id": 1,
    "student_ids": [57, 58, 59]
}
```
- `short_name` is optional. `course_id` is required. `student_ids` defaults to `[]` (an empty group can be filled in later via `PUT`).
#### `PUT /{group_id}`
```json
{
    "name": "Business Informatics 2026 - Group A",
    "short_name": "BI 2026-A",
    "valid_from": "2026-02-16T00:00:00",
    "valid_until": "2026-06-30T23:59:59",
    "course_id": 22,
    "student_ids": [57, 61, 73]
}
```
- Every field is optional — only send what should change.
- `course_id`, if omitted, leaves the group on its current course. If sent, the group is re-linked to that course, and **every current member is re-validated against the new course** (rejected with `409` if any of them is already in a different group there).
- `student_ids`, if omitted, leaves the roster untouched (even if `course_id` changes — existing members just move over to the new course with the group). If sent, it's the group's *complete* new roster, not a delta of adds/removes.

### Return Value Examples
#### `POST /`
```json
{
  "id": 7
}
```
- `409 Conflict`, code `GROUP_NAME_ALREADY_EXISTS`, if the name is taken.
- `400 Bad Request`, code `VALIDATION_ERROR`, if `course_id` doesn't exist/isn't active, `student_ids` has duplicates, or any entry doesn't exist / isn't a `Student`.
- `409 Conflict`, code `STUDENT_ALREADY_IN_COURSE_GROUP`, if any `student_ids` entry already belongs to a *different* group on this course:
```json
{
  "code": "STUDENT_ALREADY_IN_COURSE_GROUP",
  "message": "One or more students already belong to another group in this course.",
  "data": { "student_ids": [61, 73] }
}
```
#### `GET /instructor`
```json
[
  {
    "course_id": 17,
    "course_name": "Web Programming",
    "groups": [
      {
        "id": 7,
        "name": "Business Informatics 2026 - Group A",
        "short_name": "BI 2026-A",
        "valid_from": "2026-02-16T00:00:00",
        "valid_until": "2026-06-30T23:59:59"
      }
    ]
  },
  { "course_id": 22, "course_name": "Databases", "groups": [] }
]
```
- Instructors only: `401` `UNAUTHORIZED` (missing/invalid token), `403` `FORBIDDEN` (not an instructor).
- Covers the same courses as `GET /courses/instructor`: active (non-deleted) courses the instructor created or was added to. A course without groups has an empty `groups` array.
- Deleted groups are left out. Groups that aren't linked to any of these courses don't appear. Groups aren't filtered by `valid_from`/`valid_until`.
#### `GET /{group_id}`
```json
{
  "id": 7,
  "name": "Business Informatics 2026 - Group A",
  "short_name": "BI 2026-A",
  "valid_from": "2026-02-16T00:00:00",
  "valid_until": "2026-06-30T23:59:59",
  "course_id": 17,
  "course_name": "Web Programming",
  "students": [
    {
      "id": 57,
      "name": "Petar",
      "surname": "Petrovic",
      "email": "petar@example.com",
      "index": "SV-1-2026",
      "faculty": "FTN",
      "is_active": true
    }
  ],
  "audit": {
    "created_at": "2026-08-23T16:24:35.009585",
    "created_by": { "id": 1, "name": "Teodor", "surname": "Sakal Franciskovic" },
    "updated_at": "2026-08-24T09:20:44.844673",
    "updated_by": { "id": 1, "name": "Teodor", "surname": "Sakal Franciskovic" }
  }
}
```
- `404 Not Found`, code `GROUP_NOT_FOUND`.
#### `PUT /{group_id}`
- `204 No Content` on success.
- `404 Not Found`, code `GROUP_NOT_FOUND`.
- `409 Conflict`, code `GROUP_NAME_ALREADY_EXISTS`, if renaming to an already-used name.
- `400 Bad Request`, code `VALIDATION_ERROR` (same `student_ids`/`course_id` validation as `POST /`).
- `409 Conflict`, code `STUDENT_ALREADY_IN_COURSE_GROUP` (same shape as `POST /`) — either from a `student_ids` conflict, or because changing `course_id` puts an existing member in conflict with a group they're already in on the new course.
#### `DELETE /{group_id}`
- `204 No Content` on success.
- `404 Not Found`, code `GROUP_NOT_FOUND`, if it doesn't exist or was already deleted.
#### `GET /`
```json
[
  {
    "id": 1,
    "name": "Business Informatics 2026 - Group A",
    "short_name": "BI 2026-A",
    "valid_from": "2025-01-01T00:00:00",
    "valid_until": "2025-12-31T23:59:59",
    "course_id": 17,
    "course_name": "Web Programming"
  },
  {
    ...
  }
]
```
- `course_id`/`course_name` are the group's course (same fields as `GET /{group_id}`). Both are `null` if the group isn't linked to a course, or its course was deleted.

## /languages
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| DELETE | `/{language_id}`            | Soft-delete of a language           | Language admin "delete" action                            |
| GET    | `/`            | Retrieval of the present (active) languages in the system           | Used for the feedback/submission language selects on the course creation screen                            |

### Return Value Examples
#### `DELETE /{language_id}`
- `204 No Content` on success.
- `404 Not Found`, code `LANGUAGE_NOT_FOUND`, if it doesn't exist or was already deleted.
- Deleting a language does not affect courses that already reference it as their feedback/submission language — it just stops appearing in `GET /` and can't be referenced by *new*/updated courses (`POST`/`PUT /courses` will 400 if you try).
#### `GET /`
```json
[
  {
    "id": 1,
    "name": "Serbian",
    "short_name": "SR"
  },
  {
    "id": 2,
    "name": "English",
    "short_name": "EN"
  }
]
```

## /instructors
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of all active users with the Instructor role           | Used to populate the instructor picker on the course creation screen                            |
| GET    | `/me/dashboard`            | Retrieval of the logged-in instructor's grading overview: totals, plus per-course student and evaluative submission counts           | Instructor's dashboard / home screen                            |
| GET    | `/me/faculties`            | Retrieval of the faculties the logged-in instructor can register students for           | Faculty select on the student registration screen                            |

### Return Value Examples
#### `GET /`
```json
[
  {
    "id": 4,
    "name": "Ulrich",
    "surname": "Pantic"
  },
  {
    ...
  }
]
```
#### `GET /me/dashboard`
```json
{
  "summary": {
    "enrollments_count": 5,
    "active_course_count": 2,
    "ungraded_submissions_count": 3,
    "longest_waiting_days": 12
  },
  "courses": [
    {
      "id": 101,
      "name": "Objektno-orijentisano programiranje",
      "student_count": 3,
      "students_without_submissions_count": 1,
      "completed_submissions_count": 5,
      "graded_submissions_count": 3,
      "ungraded_submissions_count": 2,
      "longest_waiting_days": 12
    },
    {
      "id": 102,
      "name": "Analiza finansijskih izvestaja",
      "student_count": 2,
      "students_without_submissions_count": 0,
      "completed_submissions_count": 3,
      "graded_submissions_count": 2,
      "ungraded_submissions_count": 1,
      "longest_waiting_days": 4
    }
  ]
}
```
- `courses` lists every non-deleted course the instructor created or was added to (the same courses as `GET /courses/instructor`), ordered by id. A course with no assigned students is included, with zeros.
- All counts cover only the students assigned to the logged-in instructor on that course (see `PUT /courses/{course_id}/students/mine`), so they match `GET /courses/{course_id}/students/mine/submissions/evaluative`.
- Submissions count the same way as on that page: only `COMPLETED` submissions on evaluative assignments, and only the latest one per student and assignment.
- `student_count` is the number of assigned students. `students_without_submissions_count` is how many of them have no completed evaluative submission.
- `longest_waiting_days` is the age, in whole days, of the oldest ungraded submission, counted from when it was submitted. It's `0` if nothing is waiting, or if the oldest one was submitted less than a day ago.
- `summary.enrollments_count` is the sum of `student_count` over all `courses`, so a student on two courses counts twice. `summary.active_course_count` is the number of `courses`. `summary.ungraded_submissions_count` is the total across `courses`, and `summary.longest_waiting_days` is the highest value across them.
- `401 Unauthorized`, code `UNAUTHORIZED`, if the token is missing or invalid.
- `403 Forbidden`, code `FORBIDDEN`, if the logged-in user isn't an instructor.
#### `GET /me/faculties`
```json
[
  { "id": 1, "short_name": "FTN", "name": "Fakultet tehničkih nauka" },
  { "id": 2, "short_name": "PMF", "name": "Prirodno-matematički fakultet" }
]
```
- Sorted by `name`. Usually one faculty; the array allows for instructors working at several.
- `401` `UNAUTHORIZED` (missing/invalid token), `403` `FORBIDDEN` (not an instructor), `500` `INTERNAL_SERVER_ERROR`, `503` `SERVICE_UNAVAILABLE`.

## /faculties
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/`            | Retrieval of all predefined faculties / organisational units (instructors only)           | Faculty multi-select when creating an instructor                            |

### Return Value Examples
#### `GET /`
- Same item shape and order as `GET /instructors/me/faculties`.
- Faculties are predefined by database migrations; there are no endpoints to create or change them.

## /students
- Registration is now a standalone step, separate from group creation — a registered student has no group and no assigned instructor until later steps (`POST /groups/` and `PUT /courses/{course_id}/students/mine`).
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| POST   | `/batch`            | Bulk registration of students from a JSON list (built from manual entry, CSV/Excel import, or a clipboard paste — the FE normalizes all of those to the same JSON shape before sending)           | Student registration screen            |
| GET    | `/search?email=&name=&surname=&faculty=&index=`            | Filterable search over registered students. Returns the full matching list, unpaginated (by design — the FE table handles filtering/sorting/pagination client-side)           | "Find my students" screen when building a group — filter by faculty/index/etc. before adding to a group            |
| GET    | `/me/dashboard`            | The logged-in student's overview: evaluative and interactive assignments, running courses with counts           | Student home page            |
| GET    | `/me/assignments/current/evaluative`            | The logged-in student's evaluative assignments with rules, status and grades           | "Current assignments", "Evaluative assignments" tab            |
| GET    | `/me/assignments/ended/evaluative`            | The same for the student's courses that have ended           | "Ended assignments", "Evaluative assignments" tab            |

### Body Examples
#### `POST /batch`
```json
{
  "students": [
    {
      "name": "Ana",
      "surname": "Nadj",
      "email": "ana@gmail.com",
      "faculty_id": 1,
      "index": "00100"
    },
    {
      "name": "Pera",
      "surname": "Kis",
      "email": "pera@gmail.com",
      "faculty_id": 1,
      "index": "00101"
    }
  ]
}
```
- All 5 fields are required per student.
- `students` must contain between 1 and 500 entries.
- `faculty_id` must be one of the logged-in instructor's faculties (`GET /instructors/me/faculties`).
- Processing is atomic: if any student in the batch fails validation, nothing in the batch is registered.
- Credential emails are sent as a background task after the response is returned — the request doesn't wait on SMTP, so the FE isn't blocked by slow/failed email delivery. A failed send is logged server-side but doesn't affect the registration result the FE already received.

### Return Value Examples
#### `POST /batch`
```json
{
  "message": "Successfully registered 2 students.",
  "data": {
    "registered_count": 2
  }
}
```
- `400 Bad Request`, code `STUDENT_BATCH_EMPTY`, if `students` is an empty array.
- `400 Bad Request`, code `STUDENT_BATCH_LIMIT_EXCEEDED`, if `students` has more than 500 entries.
- `400 Bad Request`, code `VALIDATION_ERROR`, if the request body doesn't match the expected JSON shape (missing/wrong-typed fields) — the app-wide generic validation response.
- `400 Bad Request`, code `STUDENT_BATCH_VALIDATION_FAILED`, if one or more students fail business validation. All errors found are returned together:
```json
{
  "code": "STUDENT_BATCH_VALIDATION_FAILED",
  "message": "Student batch contains validation errors.",
  "data": {
    "errors": [
      {
        "row_number": 2,
        "field": "email",
        "code": "STUDENT_EMAIL_ALREADY_EXISTS",
        "message": "A student with this email already exists."
      },
      {
        "row_number": 3,
        "field": "index",
        "code": "STUDENT_INDEX_ALREADY_EXISTS",
        "message": "A student with this index already exists."
      }
    ]
  }
}
```
  - `row_number` is 1-indexed into the `students` array from the request, for the FE to map an error back to a row.
  - Possible per-row `code`s: `STUDENT_FACULTY_NOT_ALLOWED`, `STUDENT_EMAIL_INVALID`, `STUDENT_EMAIL_DUPLICATED_IN_BATCH`, `STUDENT_INDEX_DUPLICATED_IN_BATCH`, `STUDENT_EMAIL_ALREADY_EXISTS`, `STUDENT_INDEX_ALREADY_EXISTS`.
#### `GET /search`
```json
[
  {
    "id": 58,
    "name": "Ana",
    "surname": "Anic",
    "email": "ana@example.com",
    "index": "SV-2-2026",
    "faculty": "FTN",
    "is_active": true
  },
  {
    ...
  }
]
```
- All filters are optional and match as case-insensitive substrings. `faculty` matches a faculty's name or short name.
- Only students of the logged-in instructor's faculties are returned.
- `faculty` in responses is the faculty's short name (comma-separated if a user has several).
- No pagination or server-side limit: the full matching list is returned in one response (expected to be at most a few thousand rows), for the FE table (e.g. Tabulator) to filter/sort/paginate client-side — same convention as `GET /courses/{course_id}/students/available-for-group` above.

#### `GET /me/dashboard`
```json
{
  "server_time": "2026-12-01T13:49:34Z",
  "evaluative": {
    "total_current_count": 2,
    "awaiting_grade_count": 1,
    "not_submitted": [
      {
        "id": 21,
        "name": "Zadatak 01",
        "course": { "id": 13, "name": "Kurs Teodor 01" },
        "deadline": "2026-12-09T00:00:00Z"
      }
    ]
  },
  "interactive": {
    "total_active_count": 1,
    "upcoming_count": 0,
    "active": [
      {
        "id": 40,
        "name": "Rekurzivne funkcije",
        "course": { "id": 13, "name": "Kurs Teodor 01" },
        "end_date": "2026-12-03T23:59:00Z"
      }
    ]
  },
  "courses": [
    {
      "id": 13,
      "name": "Kurs Teodor 01",
      "start_date": "2026-09-30T00:00:00Z",
      "end_date": "2027-02-21T23:59:00Z",
      "instructor": { "id": 7, "name": "Teodor", "surname": "Sakal Francišković" },
      "achieved_points": 25,
      "max_amount_of_points": 100,
      "evaluative": {
        "assignment_count": 2,
        "submitted_count": 1,
        "active_not_submitted_count": 1,
        "upcoming_count": 0,
        "missed_count": 0
      },
      "interactive": {
        "assignment_count": 1,
        "active_count": 1,
        "upcoming_count": 0,
        "expired_count": 0
      }
    }
  ]
}
```
- No query parameters.
- `server_time` is the reference time (UTC) for computing deadlines.
- **Running** course: `start_date` ≤ `server_time` ≤ `end_date`. **Open** assignment: `start_date` ≤ `server_time` < `end_date`. **Upcoming**: `start_date` not reached yet.
- **Submitted** means the student has at least one upload that didn't fail (`PENDING` or `COMPLETED`). A `FAILED` upload alone doesn't count.
- `evaluative.total_current_count`: all evaluative assignments (upcoming, open and past deadline) in running courses; the same assignments as `GET /me/assignments/current/evaluative`.
- `evaluative.not_submitted`: open, unsubmitted evaluative assignments, nearest `deadline` first. `deadline` is the assignment's end date (there are no per-student deadline extensions).
- `evaluative.awaiting_grade_count`: evaluative assignments whose latest processed (`COMPLETED`) upload isn't graded, i.e. `IN_GRADING` or `NOT_GRADED`. An assignment whose only upload is still `PENDING` is submitted but not counted here yet.
- `interactive.active`: all open interactive assignments, whether or not the student has uploaded anything, nearest `end_date` first. `total_active_count` is its length.
- `interactive.upcoming_count`: upcoming interactive assignments in running courses.
- `not_submitted`, `active` and `awaiting_grade_count` cover every non-deleted course the student is in a group on.
- `courses` lists only the running ones, ordered by name.
  - `instructor` is the instructor the student is assigned to on the course, or `null`. The FE orders `name` and `surname` for the selected language.
  - `max_amount_of_points` is `null` if the course has none set.
  - `evaluative`: `assignment_count` = `submitted_count` + `active_not_submitted_count` + `upcoming_count` + `missed_count` (`missed` = past deadline, not submitted).
  - `interactive`: `assignment_count` = `active_count` + `upcoming_count` + `expired_count`, by dates only.
- `401` `UNAUTHORIZED`, `403` `STUDENT_DASHBOARD_FORBIDDEN` (not a student), `500` `STUDENT_DASHBOARD_ERROR`, `503` `SERVICE_UNAVAILABLE`.

#### `GET /me/assignments/current/evaluative`
- `data` is `{ "server_time", "fulfillment_scale", "courses", "assignments" }`. `fulfillment_scale` is the same as on the instructor's evaluation page.
- **Current** means all evaluative assignments in running courses (course `start_date` ≤ now ≤ `end_date`): upcoming, open and past deadline. One flat `assignments` array, ordered by deadline.
- The backend doesn't group assignments or compute a deadline category. The frontend derives it from the assignment's `start_date`, `end_date` and `server_time`.
- Each assignment: `id`, `name`, `description` (the assignment's description, or `null`), `course`, `start_date`, `end_date`, `max_points`, `min_words`, `max_words`, `submission_mode_name`, `status`, `submission`. `status` follows the table under `GET /assignments/active`, based on the latest upload, so an upcoming assignment with no upload is `NOT_SUBMITTED`.
- `course` has the course's `id`, `name`, `start_date`, `end_date` (dates in the same UTC format as the assignment's) and `instructor_name`, the full name of the instructor the logged-in student is assigned to on that course, or `null`:
```json
"course": {
  "id": 2,
  "name": "Analiza finansijskih izveštaja",
  "start_date": "2026-10-01T08:00:00Z",
  "end_date": "2026-12-20T23:00:00Z",
  "instructor_name": "Teodor Sakal Francišković"
}
```
- Unless `GRADED`: `rule_groups` (current setup) is on the **assignment**, and `submission` is `{}` if nothing was uploaded, otherwise `id`, `submitted_at`, `file`, and `achieved_points`, `achieved_points_percentage`, `graded_by` all `null`.
- When `GRADED`: the assignment has no `rule_groups`. `submission` has `id`, `submitted_at`, `file`, `achieved_points`, `achieved_points_percentage` (0–1), `graded_by`, and `rule_groups` with the rules that were graded.
- `submission.file`: `{ "name", "mime_type", "download_url" }`, as on the instructor's evaluation page, or `null` if no file was stored. The student downloads it from `GET /submissions/{submission_id}/file`.
- `courses`: one element for each course that has an assignment in `assignments`, with the student's points on it:
```json
"courses": [
  {
    "id": 13,
    "name": "Academic Writing",
    "start_date": "2026-09-30T00:00:00Z",
    "end_date": "2027-02-21T23:59:00Z",
    "instructor_name": "Petar Petrovic",
    "points": {
      "max_points": 70,
      "achieved_points": 20,
      "graded_max_points": 40,
      "awaiting_grade_max_points": 30,
      "not_submitted_max_points": 0
    }
  }
]
```
  - `max_points`: all evaluative assignments of the course, also those not submitted or not started. It isn't the course's `max_amount_of_points`, and it isn't `course.max_points` from `GET /assignments/active`, which counts only submitted papers.
  - Each assignment's `max_points` is in exactly one of the other three, by its `status`: `graded_max_points` (`GRADED`), `awaiting_grade_max_points` (`PENDING`, `IN_GRADING`, `NOT_GRADED`) or `not_submitted_max_points` (`NOT_SUBMITTED`, `FAILED`). `achieved_points` covers the `GRADED` ones, and is `0` if there are none.
  - Unrounded points are added up and each total is then rounded to 2 decimals, so the three may differ from `max_points` by 0.01.
  - If any of the course's evaluative assignments has `max_points: null`, all five are `null`.
- Rule group: `id`, `name`, `percentage_of_points_in_assignment`, `max_points`, `rules`; graded ones add `achieved_points`. Rule: `id`, `name`, `user_description`, `generated_description` (the more precise version of it, `null` until generated), `max_points` (the group's points split equally); graded ones add `achieved_points`, `fulfillment_value`, `feedback_text`.
- Points are rounded to 2 decimals, so rules may differ from their group's total by 0.01. All `max_points` are `null` if the course or assignment has no points set.
- `401` `UNAUTHORIZED` (missing/invalid token), `403` `FORBIDDEN` (not a student), `500` `INTERNAL_SERVER_ERROR`, `503` `SERVICE_UNAVAILABLE`.
#### `GET /me/assignments/ended/evaluative`
- Same shape as `GET /me/assignments/current/evaluative`, for courses that have ended (course `end_date` < now). A course is never in both, and moving its `end_date` to the future brings it back to the current ones. Whether the student's group is still valid doesn't matter. Deleted courses are left out.
- Ordered by the course's `end_date`, then the assignment's `end_date` (both newest first), then `id`.
- `status` and `submission` are based on the latest **processed** upload, so a later failed one doesn't hide it. `FAILED` or `PENDING` is returned only if no upload was processed. `IN_GRADING` never appears here.
- With no ended courses, `courses` and `assignments` are empty.

## Interactive mode

Endpoints of the interactive mode, for students only. The student writes in an editor, presses a button, and the AI checks the text against the assignment's rules. Errors use the V2 error format (see **Endpoints V2** above).

### Brief Summary
| Method | Path | Description | FE Usage |
|--------|------|-------------|----------|
| GET    | `/students/me/assignments/current/interactive` | All interactive assignments of the student's running courses | "Current assignments", "Interactive assignments" tab |
| GET    | `/students/me/assignments/ended/interactive` | The same for the student's courses that have ended | "Ended assignments", "Interactive assignments" tab |
| GET    | `/assignments/{assignment_id}/interactive` | Everything the writing page needs | Opening the writing page, and after a check finishes |
| PUT    | `/assignments/{assignment_id}/draft` | Saves what the student has typed | Autosave while typing |
| POST   | `/assignments/{assignment_id}/interactive-checks` | Starts an AI check of the text | The "check" button |
| GET    | `/assignments/{assignment_id}/interactive-checks` | The history of checks | History list |
| GET    | `/assignments/{assignment_id}/interactive-checks/{check_id}` | One check: what the student wrote and the remarks | Polling a running check, and opening a history item |
| GET    | `/assignments/{assignment_id}/previous-paper` | The latest PDF of the earlier parts of the paper | Side panel "show my paper" while writing |
| POST   | `/assignments/{assignment_id}/context-versions` | Uploads the current version of the earlier parts of the paper (PDF) | "Upload current version" |
| GET    | `/assignments/{assignment_id}/context-versions` | The uploaded versions | Version history |
| GET    | `/assignments/{assignment_id}/context-versions/{version_id}/file` | Download of an uploaded version | Download link in the version history |

### Rules for all of them
- Only students (`403 FORBIDDEN` otherwise). Every `/assignments/{assignment_id}/...` endpoint returns `404 ASSIGNMENT_NOT_FOUND` if the assignment doesn't exist, isn't interactive, or its course was deleted, and `403 ASSIGNMENT_ACCESS_DENIED` if the student isn't enrolled in the course.
- Saving a draft, starting a check and uploading a version work only while the assignment is open (`start_date` to `end_date`) and its course hasn't ended, otherwise `409 ASSIGNMENT_NOT_OPEN`. Reading, including the history, works afterwards too, also after the course has ended and the student's group is no longer valid.
- **Word count:** a word is anything between whitespace that contains a letter or a digit. The FE should count the same way: `text.split(/\s+/).filter(t => /[\p{L}\p{N}]/u.test(t)).length`.
- **Word limits:** interactive mode has no minimum. Above the assignment's `max_words` the student can still type and the draft is still saved, but a check is rejected (the FE should disable the button).

### Rules and their states
The rules in the workspace and in a check have this shape:
```json
{
  "id": 3,
  "name": "Terminology",
  "user_description": "Use one term for one concept.",
  "generated_description": "Each concept is named by the same term throughout the chapter.",
  "competencies": ["VOC"],
  "state": "PARTIALLY_FULFILLED",
  "explanation": "...",
  "anchors": [
    { "start": 120, "end": 143, "quote": "sistem za preporučivanje", "prefix": "U ovom radu opisan je ", "suffix": " koji koristi podatke" }
  ]
}
```
- `state`: `FULFILLED`, `PARTIALLY_FULFILLED`, `NOT_FULFILLED` or `NOT_CHECKED`. No numbers; the FE shows them visually.
- Only rules the AI checks are listed (`include_in_prompt: true`).
- `explanation`:
  - `FULFILLED`: always exactly `Pravilo je važeće`.
  - `PARTIALLY_FULFILLED` / `NOT_FULFILLED`: written in the course's `feedback_language`, in a formal tone. It says what is wrong and guides the student's thinking, without giving the solution or examples.
  - `NOT_CHECKED`: `null` if the rule was never checked. If the AI couldn't assess it, a fixed sentence: the text isn't long enough yet (a rule about the whole chapter, while the text is shorter than `min_words`), there is no text of the earlier chapters, or the rules of an earlier step have to be fulfilled first (see **Order of checking** below).
- `anchors` are the passages to highlight (empty if the remark isn't about a specific passage, or the passage couldn't be found). `start`/`end` are positions in the `text` that was checked, in UTF-16 units (JavaScript string positions). If the student's text has changed since, find the passage by `quote`, using `prefix` and `suffix` to tell identical passages apart.

### Order of checking
- With a `competency_order`, the rules are checked in steps. A rule with several competencies belongs to the earliest of their steps. Competencies left out of the order, and rules without competencies, come in one last step.
- While any rule of a step is `PARTIALLY_FULFILLED` or `NOT_FULFILLED`, the rules of the later steps aren't checked and stay `NOT_CHECKED`. Once all of them are fulfilled, the next step is checked too, in the same check.
- Every check starts from the first step again, so breaking an earlier rule brings the student back to it.
- A rule the AI couldn't assess doesn't hold the later steps back.
- Without a `competency_order`, every rule is checked at once.
- Each step that gets checked makes the check longer, so two or three are best.

### `GET /students/me/assignments/current/interactive`
```json
{
  "server_time": "2026-10-05T10:00:00Z",
  "assignments": [
    {
      "id": 12,
      "name": "Introduction",
      "description": "Describe the problem.",
      "course": { "id": 2, "name": "Academic Writing", "start_date": "2026-10-01T08:00:00Z", "end_date": "2027-01-20T23:00:00Z", "instructor_name": "Petar Petrovic" },
      "start_date": "2026-10-01T08:00:00Z",
      "end_date": "2026-10-20T22:00:00Z",
      "min_words": 500,
      "max_words": 900,
      "builds_on_previous": false,
      "submission_mode_name": "Interactive mode",
      "last_edited_at": "2026-10-04T18:20:11Z",
      "word_count": 620,
      "checks_count": 4,
      "last_check": {
        "id": 42,
        "check_number": 4,
        "created_at": "2026-10-04T18:00:00Z",
        "summary": { "fulfilled": 6, "partially_fulfilled": 2, "not_fulfilled": 1, "not_checked": 0 }
      },
      "rule_groups": [
        { "id": 5, "name": "Chapter rules", "rules": [ { "id": 3, "name": "Terminology", "user_description": "...", "generated_description": "...", "competencies": ["VOC"] } ] }
      ]
    }
  ]
}
```
- All interactive assignments of running courses (upcoming, open and past), without status, points or uploads. `last_edited_at` is when the draft was last saved, or `null`.
- `word_count`: words in the saved draft, or `null` without one. `checks_count`: the number of `COMPLETED` checks. `last_check`: the last `COMPLETED` one, or `null`; its `check_number` and `summary` are the same as in the history of checks, where failed checks are numbered too.

### `GET /students/me/assignments/ended/interactive`
- Same shape as `GET /students/me/assignments/current/interactive`, for courses that have ended (course `end_date` < now). Which courses and in what order: as in `GET /students/me/assignments/ended/evaluative`.

### `GET /assignments/{assignment_id}/interactive`
```json
{
  "server_time": "2026-10-05T10:00:00Z",
  "assignment": { "id": 12, "name": "Introduction", "description": "...", "course": { "id": 2, "name": "Academic Writing" }, "start_date": "...", "end_date": "...", "min_words": 500, "max_words": 900, "builds_on_previous": false, "initial_text": "<the editor's own format>", "competency_order": [["CON", "ORG"], ["GRM"]] },
  "draft": {
    "content": "<the editor's own format>",
    "text": "Plain text of what was typed.",
    "updated_at": "2026-10-04T18:20:11Z",
    "word_count": 5,
    "check_id": 41,
    "highlights": [ { "rule_id": 3, "segments": [[120, 130], [136, 143]] } ],
    "hidden_rule_ids": [7]
  },
  "last_check": { "id": 41, "check_number": 3, "created_at": "2026-10-04T18:00:00Z", "text_changed_since": true },
  "pending_check_id": null,
  "context": { "source": "EVALUATIVE_SUBMISSION", "uploaded_at": "2026-09-20T12:00:00Z", "update_reminder": true },
  "previous_paper": { "source": "EVALUATIVE_SUBMISSION", "uploaded_at": "2026-09-20T12:00:00Z", "file_name": "uvod.pdf" },
  "rule_groups": [ { "id": 5, "name": "Chapter rules", "rules": [ "see Rules and their states" ] } ]
}
```
- `draft` and `last_check` are `null` if there is nothing yet. `content` and `text` are what the FE last sent. While `draft` is `null`, the FE shows `assignment.initial_text`, if there is one.
- `rule_groups` are the assignment's rules as they are now, with the results of the last **completed** check. Rules it didn't cover are `NOT_CHECKED`.
- `pending_check_id` is set while a check is running (e.g. after a page refresh); poll that check.
- `context` is `null` unless the assignment `builds_on_previous`. `source` is the earlier text the AI will use: `EVALUATIVE_SUBMISSION`, `UPLOADED_VERSION`, or `null` if there is none. `update_reminder: true` means the instructor has graded the earlier submission and no version was uploaded since; the FE can remind the student to upload one. Nothing is blocked.

### `PUT /assignments/{assignment_id}/draft`
```json
{
  "content": "<the editor's own format>",
  "text": "Plain text; paragraphs separated by new lines.",
  "check_id": 41,
  "highlights": [ { "rule_id": 3, "segments": [[120, 130], [136, 143]] } ],
  "hidden_rule_ids": [7]
}
```
- `200 OK`, `data`: `{ "updated_at": "..." }`. Meant to be called a few seconds after the student stops typing, and when leaving the page.
- The whole draft is replaced, so send all five every time (`check_id`, `highlights` and `hidden_rule_ids` default to `null` / empty).
- `highlights`: what is still highlighted, as `[from, to]` pairs in UTF-16 units of `text`, after the student's edits. `hidden_rule_ids`: remarks the student hid ("Hide" / "Show"); hiding doesn't change a rule's state.
- Both belong to the check `check_id`. If `draft.check_id` differs from `last_check.id`, there is a newer check: ignore the stored highlights and hidden rules, and use the check's `anchors`.
- `400 VALIDATION_ERROR` for an unknown `check_id`, a segment without `0 <= from < to`, or a text over 400,000 characters.

### `POST /assignments/{assignment_id}/interactive-checks`
```json
{
  "content": "<the editor's own format>",
  "text": "Plain text; paragraphs separated by new lines."
}
```
```json
{ "id": 42, "status": "PENDING" }
```
- `202 Accepted`: the check runs in the background. Poll `GET .../interactive-checks/{id}` (every few seconds) until `status` is `COMPLETED` or `FAILED`. The text is saved as the draft too.
- `200 OK` with the **previous** check's `id` if the text, the rules, their steps and the earlier-chapters context are all unchanged since the last completed check. The AI isn't called.
- The number of checks isn't limited, but only one can run at a time: `409 CHECK_IN_PROGRESS` with `data.check_id` (`data` may be `null`).
- `400 TEXT_EMPTY`; `400 WORD_LIMIT_EXCEEDED` with `data: { "word_count", "max_words" }`; `409 ASSIGNMENT_HAS_NO_RULES`; `409 ASSIGNMENT_NOT_OPEN`.
- A check that is still `PENDING` after 15 minutes (e.g. the server restarted) becomes `FAILED`.
- The AI gets one call per rule group, in parallel. It checks the text against every rule it can; for a text shorter than `min_words` (a part of the chapter), rules about the whole chapter stay `NOT_CHECKED`. With a `competency_order`, that's repeated for each step that gets checked.

### `GET /assignments/{assignment_id}/interactive-checks`
```json
[
  { "id": 42, "check_number": 4, "status": "COMPLETED", "created_at": "2026-10-05T10:00:00Z", "word_count": 620,
    "summary": { "fulfilled": 6, "partially_fulfilled": 2, "not_fulfilled": 1, "not_checked": 0 } }
]
```
- Newest first. `summary` is `null` for a check that is `PENDING` or `FAILED`.

### `GET /assignments/{assignment_id}/interactive-checks/{check_id}`
```json
{
  "id": 42,
  "check_number": 4,
  "status": "COMPLETED",
  "created_at": "2026-10-05T10:00:00Z",
  "content": "<the editor's own format>",
  "text": "What the student had written.",
  "word_count": 620,
  "context": { "source": "UPLOADED_VERSION", "uploaded_at": "2026-10-02T09:00:00Z" },
  "rule_groups": [ { "id": 5, "name": "Chapter rules", "rules": [ "see Rules and their states" ] } ]
}
```
- A snapshot: the text and the rules as they were at that check; it never changes afterwards. Until `COMPLETED`, every rule is `NOT_CHECKED`.
- `404 CHECK_NOT_FOUND` if it doesn't exist or isn't the student's check of this assignment.

### `GET /assignments/{assignment_id}/previous-paper`
- The PDF itself (`Content-Type: application/pdf`, `Content-Disposition: inline`), not wrapped. It needs the login token, so the FE fetches it as a blob and shows that (e.g. `URL.createObjectURL` in an `iframe`).
- It is the **newer** of the student's latest evaluative upload for an assignment of the course that started before this one, and the latest version the student uploaded here. It works whether or not the assignment `builds_on_previous`, and also after the assignment closes.
- Whether there is one is told by `previous_paper` in the workspace (`null` if not; hide the option then).
- `404 PREVIOUS_PAPER_NOT_FOUND`.

### Earlier chapters (`builds_on_previous`)
- For an assignment with `builds_on_previous: true`, the AI also gets the earlier part of the paper as context: the **newer** of (a) the student's latest evaluative upload for an assignment of the course that started before this one, and (b) the latest version the student uploaded here. The AI never grades, quotes or criticizes it.

#### `POST /assignments/{assignment_id}/context-versions`
- `multipart/form-data` with a PDF in `file`. `201 Created`, `data`: `{ "id", "uploaded_at", "file_name", "word_count" }`. The version isn't evaluated.
- The word limits are the cumulative ones of the last evaluative assignment before this one (with the same 10% tolerance as an evaluative upload); if there is none, at most the sum of the earlier assignments' `max_words`.
- `400 WORD_COUNT_OUT_OF_RANGE` (same `data` as for an evaluative upload); `400 VALIDATION_ERROR` (not a readable PDF); `409 CONTEXT_NOT_USED` (the assignment doesn't build on the previous ones); `409 NO_PREVIOUS_ASSIGNMENT`; `409 ASSIGNMENT_NOT_OPEN`.

#### `GET /assignments/{assignment_id}/context-versions`
- A list of the objects above, newest first. They belong to the course, so every assignment of the course shows the same list.

#### `GET /assignments/{assignment_id}/context-versions/{version_id}/file`
- The PDF itself, with `Content-Disposition: attachment`, not wrapped. `404 CONTEXT_VERSION_NOT_FOUND`.

## /submissions
### Brief Summary
| Method | Path                      | Description                                   | FE Usage                                 |
|--------|---------------------------|-----------------------------------------------|----------------------------------------------|
| GET    | `/{submission_id}/file`            | Download of the PDF the student submitted           | The file link on the submission evaluation page (`submission.file.download_url` in `GET /courses/{course_id}/submissions/{submission_id}/evaluation`)            |

### Return Value Examples
#### `GET /{submission_id}/file`
```
The PDF file itself (Content-Type: application/pdf), with Content-Disposition: attachment and the file name. Not wrapped in the { "message", "data" } object.
```
- Needs the login token like every other endpoint, so the FE has to download it with an authenticated request (e.g. `fetch` → blob) instead of a plain link. The file name to show is `submission.file.name` from the evaluation endpoint.
- Access: the student who submitted the paper, and the instructor that student is assigned to on that course.
- `404 Not Found`, code `SUBMISSION_NOT_FOUND`, if the submission doesn't exist or its course was deleted.
- `404 Not Found`, code `SUBMISSION_FILE_NOT_FOUND`, if the submission has no stored file.
- `403 Forbidden`, code `SUBMISSION_ACCESS_DENIED`, if it's another student's paper, or the student isn't assigned to the logged-in instructor on that course.
